"""Wspólny rdzeń serwera: baza, HTTP, zdjęcia, kopie i powiadomienia. Tylko biblioteka standardowa.
Edytuj w wspolne/, potem uruchom: python wspolne/kopiuj.py

Moduł aplikacji podaje: NAME, SLUG, TABLES, PHOTOS (tabele ze zdjęciami), clean(tabela, wiersz),
state(), tick(now), action(nazwa, dane), oraz opcjonalnie schema(c), SETTINGS {klucz: (domyślna, regex)}."""
import base64, json, mimetypes, os, re, secrets, shutil, sqlite3, sys, tempfile, threading, time, traceback, zipfile
from contextlib import closing
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from urllib.request import Request, urlopen

app = None
DATA = os.environ.get("DATA_DIR", "./data")
PHOTO_NAME = re.compile(r"[0-9a-f]{32}\.jpg")
NOTIFY_KEYS = ("ntfy_server", "ntfy_topic", "tg_token", "tg_chat", "tg_backup")
lock = threading.Lock()
static = {}

def path(*p):
    return os.path.join(DATA, *p)

def db():
    c = sqlite3.connect(path(app.SLUG + ".db"), timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def rows(sql, args=()):
    with closing(db()) as c:
        return [dict(r) for r in c.execute(sql, args)]

def run(sql, args=()):
    with closing(db()) as c, c:
        return c.execute(sql, args).lastrowid

def drop_root():
    """Kontener startuje jako root tylko po to, by oddać folder danych użytkownikowi 1000."""
    if os.getuid() != 0:
        return
    os.makedirs(DATA, exist_ok=True)
    os.chown(DATA, 1000, 1000)
    for base, dirs, files in os.walk(DATA):
        for n in dirs + files:
            os.chown(os.path.join(base, n), 1000, 1000, follow_symlinks=False)
    os.setgroups([])
    os.setgid(1000)
    os.setuid(1000)

def init():
    for d in ("photos", "backups"):
        os.makedirs(path(d), exist_ok=True)
    sql = {int: "INTEGER DEFAULT 0", float: "REAL DEFAULT 0", str: "TEXT DEFAULT ''"}
    with closing(db()) as c, c:
        for t, cols in app.TABLES.items():
            c.execute(f"CREATE TABLE IF NOT EXISTS {t} (id INTEGER PRIMARY KEY, {', '.join(f'{k} {sql[v]}' for k, v in cols.items())})")
            have = {r[1] for r in c.execute(f"PRAGMA table_info({t})")}
            for k, v in cols.items():
                if k not in have:
                    c.execute(f"ALTER TABLE {t} ADD COLUMN {k} {sql[v]}")
        c.execute("CREATE TABLE IF NOT EXISTS photos (id INTEGER PRIMARY KEY, kind TEXT, ref_id INTEGER, file TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS sent (key TEXT PRIMARY KEY, at TEXT)")
        if hasattr(app, "schema"):
            app.schema(c)

def setting(key, value=None):
    if value is None:
        r = rows("SELECT value FROM settings WHERE key=?", [key])
        return r[0]["value"] if r else getattr(app, "SETTINGS", {}).get(key, ("",))[0]
    run("INSERT OR REPLACE INTO settings VALUES (?,?)", [key, str(value)])

def num(s):
    s = str(s if s is not None else "").strip().replace("\u00a0", "").replace(" ", "").replace(",", ".")
    return float(s) if s else 0.0

def iso_date(s):
    try:
        return date.fromisoformat(str(s)[:10]).isoformat()
    except ValueError:
        raise ValueError("Zła data")

def clean(table, body):
    out = {}
    for k, typ in app.TABLES[table].items():
        v = body.get(k)
        if typ is str:
            out[k] = str(v or "").strip()[:4000]
        else:
            n = num(v)
            if not 0 <= n < 1e9:
                raise ValueError(f"Zła liczba w polu {k}")
            out[k] = typ(n)
    app.clean(table, out)
    return out

# ---------- zdjęcia ----------
def add_photo(body):
    kind, ref = body.get("kind"), int(body.get("ref_id") or 0)
    if kind not in app.PHOTOS:
        raise ValueError("Zły rodzaj wpisu")
    raw = base64.b64decode(str(body.get("data", "")).split(",", 1)[-1], validate=True)
    if not raw.startswith(b"\xff\xd8\xff"):
        raise ValueError("To nie jest zdjęcie JPEG")
    if not rows(f"SELECT 1 FROM {kind} WHERE id=?", [ref]):
        raise ValueError("Nie ma takiego wpisu")
    name = secrets.token_hex(16) + ".jpg"
    with open(path("photos", name), "wb") as f:
        f.write(raw)
    return run("INSERT INTO photos (kind,ref_id,file) VALUES (?,?,?)", [kind, ref, name])

def photo_bytes(pid):
    r = rows("SELECT file FROM photos WHERE id=?", [pid])
    if not r or not PHOTO_NAME.fullmatch(r[0]["file"]) or not os.path.exists(path("photos", r[0]["file"])):
        raise ValueError("Nie ma takiego zdjęcia")
    with open(path("photos", r[0]["file"]), "rb") as f:
        return f.read()

def cleanup(photo_id=0):
    """Usuwa wskazane zdjęcie oraz zdjęcia skasowanych wpisów."""
    orphans = "".join(f" OR (kind='{t}' AND ref_id NOT IN (SELECT id FROM {t}))" for t in app.PHOTOS)
    for r in rows("SELECT id,file FROM photos WHERE id=?" + orphans, [photo_id]):
        run("DELETE FROM photos WHERE id=?", [r["id"]])
        if PHOTO_NAME.fullmatch(r["file"]) and os.path.exists(path("photos", r["file"])):
            os.remove(path("photos", r["file"]))

# ---------- kopie ----------
def snapshot(target):
    with closing(db()) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)

def daily_backup():
    target = path("backups", f"{app.SLUG}-{date.today()}.db")
    if not os.path.exists(target):
        snapshot(target)
    for old in sorted(n for n in os.listdir(path("backups")) if n.startswith(app.SLUG + "-"))[:-14]:
        os.remove(path("backups", old))

def full_backup():
    """Zip z bazą (bez ustawień, czyli bez tokenów) i zdjęciami."""
    out = tempfile.TemporaryFile()
    with tempfile.TemporaryDirectory() as d:
        copy = os.path.join(d, "kopia.db")
        snapshot(copy)
        with closing(sqlite3.connect(copy)) as c:
            c.execute("DELETE FROM settings")
            c.commit()
            c.execute("VACUUM")
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(copy, app.SLUG + ".db")
            for n in os.listdir(path("photos")):
                if PHOTO_NAME.fullmatch(n):
                    z.write(path("photos", n), "photos/" + n)
    out.seek(0)
    return out

def restore(stream, length):
    if not 0 < length <= 500_000_000:
        raise ValueError("Zły rozmiar pliku")
    bad = ValueError(f"To nie jest kopia aplikacji {app.NAME}")
    with lock, tempfile.TemporaryDirectory(dir=DATA) as d:
        zpath, copy = os.path.join(d, "in.zip"), os.path.join(d, "in.db")
        with open(zpath, "wb") as f:
            while length:
                chunk = stream.read(min(length, 1 << 20))
                if not chunk:
                    raise ValueError("Plik przerwany")
                f.write(chunk)
                length -= len(chunk)
        try:
            with zipfile.ZipFile(zpath) as z:
                if sum(i.file_size for i in z.infolist()) > 1_000_000_000:
                    raise ValueError("Kopia jest za duża")
                with z.open(app.SLUG + ".db") as s, open(copy, "wb") as f:
                    shutil.copyfileobj(s, f)
                with closing(sqlite3.connect(copy)) as c:
                    if not set(app.TABLES) <= {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}:
                        raise bad
                snapshot(path("backups", "przed-przywroceniem.db"))
                keep = rows("SELECT * FROM settings")
                for n in z.namelist():
                    if n.startswith("photos/") and PHOTO_NAME.fullmatch(n[7:]):
                        with z.open(n) as s, open(path("photos", n[7:]), "wb") as f:
                            shutil.copyfileobj(s, f)
                with closing(sqlite3.connect(copy)) as src, closing(db()) as dst:
                    src.backup(dst)
        except (zipfile.BadZipFile, KeyError, sqlite3.DatabaseError):
            raise bad
        init()
        for r in keep:
            setting(r["key"], r["value"])

# ---------- powiadomienia ----------
def post(url, data, headers):
    try:
        with urlopen(Request(url, data=data, headers=headers), timeout=30) as r:
            return json.load(r)
    except Exception as e:
        # bez adresu w komunikacie, bo w adresie Telegrama jest token
        raise ValueError(f"Nie udało się połączyć ({getattr(e, 'code', type(e).__name__)})")

def telegram(method, payload):
    return post(f"https://api.telegram.org/bot{setting('tg_token')}/{method}",
                json.dumps(payload).encode(), {"Content-Type": "application/json"})

def can_notify():
    return bool(setting("ntfy_topic") or (setting("tg_token") and setting("tg_chat")))

def notify(text, link=""):
    if not can_notify():
        raise ValueError("Najpierw ustaw ntfy albo Telegram")
    errors, sent = [], 0
    def attempt(fn):
        nonlocal sent
        try:
            fn()
            sent += 1
        except ValueError as e:
            errors.append(e)
    if setting("ntfy_topic"):
        msg = {"topic": setting("ntfy_topic"), "title": app.NAME, "message": text, **({"click": link} if link else {})}
        attempt(lambda: post(setting("ntfy_server") or "https://ntfy.sh", json.dumps(msg).encode(), {"Content-Type": "application/json"}))
    if setting("tg_token") and setting("tg_chat"):
        attempt(lambda: telegram("sendMessage", {"chat_id": setting("tg_chat"), "text": f"{text}\n{link}".strip()}))
    # jeden działający kanał wystarczy, inaczej awaria drugiego powtarzałaby wiadomość w kółko
    if not sent:
        raise errors[0]

def once(key):
    """True, jeśli tej wiadomości jeszcze nie wysłano. Po wysłaniu wywołaj mark(key)."""
    return not rows("SELECT 1 FROM sent WHERE key=?", [key])

def mark(key):
    run("INSERT OR REPLACE INTO sent VALUES (?,?)", [key, datetime.now().isoformat(timespec="seconds")])

def send_backup():
    with full_backup() as f:
        raw = f.read()
    if len(raw) > 49_000_000:
        return notify("Kopia jest za duża na Telegram. Pobierz ją ręcznie z aplikacji.")
    b = secrets.token_hex(16)
    body = (f'--{b}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{setting("tg_chat")}\r\n'
            f'--{b}\r\nContent-Disposition: form-data; name="document"; filename="{app.SLUG}-{date.today()}.zip"\r\n'
            f'Content-Type: application/zip\r\n\r\n').encode() + raw + f"\r\n--{b}--\r\n".encode()
    post(f"https://api.telegram.org/bot{setting('tg_token')}/sendDocument", body,
         {"Content-Type": f"multipart/form-data; boundary={b}"})

def public_settings():
    return {"ntfy_server": setting("ntfy_server"), "ntfy_topic": setting("ntfy_topic"),
            "tg_set": bool(setting("tg_token")), "tg_chat": bool(setting("tg_chat")),
            "tg_backup": setting("tg_backup") == "1",
            **{k: setting(k) for k in getattr(app, "SETTINGS", {})}}

def action(name, body):
    if name == "settings":
        server = str(body.get("ntfy_server", "")).strip().rstrip("/")
        if server and not re.match(r"https?://", server):
            raise ValueError("Adres serwera ntfy musi zaczynać się od http:// lub https://")
        topic = str(body.get("ntfy_topic", "")).strip()
        if topic and not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", topic):
            raise ValueError("Temat ntfy: tylko litery, cyfry, - i _")
        token = str(body.get("tg_token", "")).strip()
        if token and not re.fullmatch(r"\d+:[A-Za-z0-9_-]+", token):
            raise ValueError("To nie wygląda na token bota")
        for k, (_, rule) in getattr(app, "SETTINGS", {}).items():
            if k in body and not re.fullmatch(rule, str(body[k])):
                raise ValueError("Zła wartość ustawienia")
        for k in getattr(app, "SETTINGS", {}):
            if k in body:
                setting(k, body[k])
        setting("ntfy_server", server)
        setting("ntfy_topic", topic)
        if token or body.get("tg_off"):
            setting("tg_token", "" if body.get("tg_off") else token)
            setting("tg_chat", "")
        setting("tg_backup", "1" if body.get("tg_backup") else "0")
    elif name == "detect":
        chats = [u["message"]["chat"] for u in telegram("getUpdates", {}).get("result", [])
                 if u.get("message", {}).get("chat", {}).get("type") == "private"]
        if not chats:
            raise ValueError("Napisz najpierw cokolwiek do swojego bota i spróbuj ponownie")
        setting("tg_chat", chats[-1]["id"])
    elif name == "test":
        notify(f"✅ Powiadomienia z aplikacji {app.NAME} działają")
    else:
        return app.action(name, body)
    return public_settings()

def tick(now):
    with lock:
        daily_backup()
    app.tick(now)
    week = "%d-%d" % now.isocalendar()[:2]
    if now.hour >= 9 and setting("tg_backup") == "1" and setting("tg_chat") and setting("tg_week") != week:
        send_backup()
        setting("tg_week", week)

def worker():
    while True:
        try:
            tick(datetime.now())
        except ValueError as e:
            print("Zadanie w tle:", e)
        except Exception:
            traceback.print_exc()
        time.sleep(300)

# ---------- HTTP ----------
class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, ctype="application/json; charset=utf-8", extra=(), cache="no-store"):
        if not isinstance(body, bytes):
            body = (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        for k, v in [("Content-Type", ctype), ("Content-Length", str(len(body))), ("Cache-Control", cache),
                     ("X-Content-Type-Options", "nosniff"), *extra]:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path).path
        try:
            if url == "/api/state":
                return self.send(200, {**{t: rows(f"SELECT * FROM {t}") for t in app.TABLES}, "photos": rows("SELECT * FROM photos"),
                                       "settings": public_settings(), **app.state()})
            m = re.fullmatch(r"/photo/(\d+)", url)
            if m:
                return self.send(200, photo_bytes(int(m[1])), "image/jpeg", cache="private, max-age=86400")
            if url == "/api/backup":
                with full_backup() as f:
                    return self.send(200, f.read(), "application/zip",
                                     [("Content-Disposition", f'attachment; filename="{app.SLUG}-kopia.zip"')])
            m = re.fullmatch(r"/api/export/(\w+)", url)
            if m and hasattr(app, "export"):
                return self.send(200, app.export(m[1]), "text/csv; charset=utf-8",
                                 [("Content-Disposition", f'attachment; filename="{app.SLUG}-{m[1]}.csv"')])
            name = static.get("/index.html" if url == "/" else url)
            if name:
                ctype = {".js": "text/javascript", ".webmanifest": "application/manifest+json"}.get(
                    os.path.splitext(name)[1]) or mimetypes.guess_type(name)[0] or "application/octet-stream"
                if name.endswith(".gz"):  # dane OCR: przeglądarka ma dostać plik spakowany, bez rozpakowywania po drodze
                    ctype = "application/octet-stream"
                with open(name, "rb") as f:
                    return self.send(200, f.read(), ctype + ("; charset=utf-8" if ctype.startswith("text/") else ""),
                                     cache="public, max-age=2592000" if url.startswith("/ocr/") else "no-store")
            self.send(404, {"error": "Nie znaleziono"})
        except ValueError as e:
            self.send(404, {"error": str(e)})

    def change(self):
        try:
            # nagłówek, którego obca strona nie wyśle bez zgody CORS
            if self.headers.get("X-App") != "1":
                return self.send(403, {"error": "Brak nagłówka"})
            n = int(self.headers.get("Content-Length") or 0)
            url = urlparse(self.path).path
            if url == "/api/restore" and self.command == "POST":
                restore(self.rfile, n)
                return self.send(200, {"ok": True})
            if n > 8_000_000:
                return self.send(413, {"error": "Plik za duży"})
            raw = self.rfile.read(n).decode()
            body = json.loads(raw) if raw else {}
            if url == "/api/photo" and self.command == "POST":
                return self.send(200, {"id": add_photo(body)})
            m = re.fullmatch(r"/api/photo/(\d+)", url)
            if m and self.command == "DELETE":
                cleanup(int(m[1]))
                return self.send(200, {"ok": True})
            m = re.fullmatch(r"/api/do/(\w+)", url)
            if m and self.command == "POST":
                return self.send(200, action(m[1], body))
            m = re.fullmatch(r"/api/(\w+)(?:/(\d+))?", url)
            if not m or m[1] not in app.TABLES:
                return self.send(404, {"error": "Nie znaleziono"})
            table, rid = m[1], int(m[2] or 0)
            if self.command == "DELETE" and rid:
                run(f"DELETE FROM {table} WHERE id=?", [rid])
                cleanup()
            elif self.command == "PUT" and rid:
                row = clean(table, body)
                run(f"UPDATE {table} SET {','.join(k + '=?' for k in row)} WHERE id=?", [*row.values(), rid])
            elif self.command == "POST" and not rid:
                row = clean(table, body)
                rid = run(f"INSERT INTO {table} ({','.join(row)}) VALUES ({','.join('?' * len(row))})", list(row.values()))
            else:
                return self.send(405, {"error": "Niedozwolone"})
            self.send(200, {"id": rid})
        except (ValueError, KeyError, TypeError, AttributeError, sqlite3.IntegrityError) as e:
            self.send(400, {"error": str(e)})

    do_POST = do_PUT = do_DELETE = change

    def log_message(self, *args):
        pass

def start(module):
    global app
    app = module
    root = os.path.join(os.path.dirname(os.path.abspath(module.__file__)), "static")
    for base, _, files in os.walk(root):
        for n in files:
            full = os.path.join(base, n)
            static["/" + os.path.relpath(full, root).replace(os.sep, "/")] = full
    drop_root()
    init()
    threading.Thread(target=worker, daemon=True).start()
    port = int(os.environ.get("PORT", 8000))
    print(f"{app.NAME} działa na porcie {port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
