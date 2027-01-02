"""Zdjęcia, kopie zapasowe, powiadomienia i raport serwisowy."""
import base64, html, json, os, re, secrets, shutil, sqlite3, tempfile, threading, time, zipfile
from contextlib import closing
from datetime import date, datetime, timezone
from urllib.request import Request, urlopen

core = None  # moduł serwera, ustawiany przy starcie
PHOTO_NAME = re.compile(r"[0-9a-f]{32}\.jpg")
lock = threading.Lock()

def path(*p):
    return os.path.join(core.DATA, *p)

def init():
    os.makedirs(path("photos"), exist_ok=True)
    os.makedirs(path("backups"), exist_ok=True)
    with closing(core.db()) as c, c:
        c.execute("CREATE TABLE IF NOT EXISTS photos (id INTEGER PRIMARY KEY, kind TEXT, ref_id INTEGER, file TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")

def setting(key, value=None):
    with closing(core.db()) as c, c:
        if value is None:
            r = c.execute("SELECT value FROM settings WHERE key=?", [key]).fetchone()
            return r[0] if r else ""
        c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", [key, str(value)])

# ---------- zdjęcia ----------
def add_photo(body):
    kind, ref = body.get("kind"), int(body.get("ref_id") or 0)
    if kind not in ("fills", "costs"):
        raise ValueError("Zły rodzaj wpisu")
    raw = base64.b64decode(str(body.get("data", "")).split(",", 1)[-1], validate=True)
    if not raw.startswith(b"\xff\xd8\xff"):
        raise ValueError("To nie jest zdjęcie JPEG")
    with closing(core.db()) as c, c:
        if not c.execute(f"SELECT 1 FROM {kind} WHERE id=?", [ref]).fetchone():
            raise ValueError("Nie ma takiego wpisu")
        name = secrets.token_hex(16) + ".jpg"
        with open(path("photos", name), "wb") as f:
            f.write(raw)
        return c.execute("INSERT INTO photos (kind,ref_id,file) VALUES (?,?,?)", [kind, ref, name]).lastrowid

def photos():
    with closing(core.db()) as c:
        return [dict(r) for r in c.execute("SELECT * FROM photos")]

def photo_bytes(pid):
    with closing(core.db()) as c:
        r = c.execute("SELECT file FROM photos WHERE id=?", [pid]).fetchone()
    if not r or not PHOTO_NAME.fullmatch(r[0]) or not os.path.exists(path("photos", r[0])):
        raise ValueError("Nie ma takiego zdjęcia")
    with open(path("photos", r[0]), "rb") as f:
        return f.read()

def cleanup(photo_id=None):
    """Usuwa wskazane zdjęcie oraz zdjęcia skasowanych wpisów."""
    with closing(core.db()) as c, c:
        gone = c.execute("""SELECT id,file FROM photos WHERE id=?
            OR (kind='fills' AND ref_id NOT IN (SELECT id FROM fills))
            OR (kind='costs' AND ref_id NOT IN (SELECT id FROM costs))""", [photo_id or 0]).fetchall()
        for r in gone:
            c.execute("DELETE FROM photos WHERE id=?", [r["id"]])
            if PHOTO_NAME.fullmatch(r["file"]) and os.path.exists(path("photos", r["file"])):
                os.remove(path("photos", r["file"]))

# ---------- kopie ----------
def snapshot(target):
    with closing(core.db()) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)

def daily_backup():
    target = path("backups", f"tankuj-{date.today()}.db")
    if not os.path.exists(target):
        snapshot(target)
    for old in sorted(n for n in os.listdir(path("backups")) if n.startswith("tankuj-"))[:-14]:
        os.remove(path("backups", old))

def full_backup():
    """Zip z bazą (bez ustawień powiadomień, czyli bez tokenów) i zdjęciami."""
    out = tempfile.TemporaryFile()
    with tempfile.TemporaryDirectory() as d:
        db = os.path.join(d, "tankuj.db")
        snapshot(db)
        with closing(sqlite3.connect(db)) as c:
            c.execute("DELETE FROM settings")
            c.execute("DELETE FROM sessions")
            c.commit()
            c.execute("VACUUM")
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(db, "tankuj.db")
            for n in os.listdir(path("photos")):
                if PHOTO_NAME.fullmatch(n):
                    z.write(path("photos", n), "photos/" + n)
    out.seek(0)
    return out

def restore(stream, length):
    if not 0 < length <= 500_000_000:
        raise ValueError("Zły rozmiar pliku")
    with lock, tempfile.TemporaryDirectory(dir=core.DATA) as d:
        zpath, db = os.path.join(d, "in.zip"), os.path.join(d, "in.db")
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
                with z.open("tankuj.db") as s, open(db, "wb") as f:
                    shutil.copyfileobj(s, f)
                with closing(sqlite3.connect(db)) as c:
                    names = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                    if not {"vehicles", "fills", "costs", "reminders"} <= names:
                        raise ValueError("To nie jest kopia Tankuj")
                snapshot(path("backups", "przed-przywroceniem.db"))
                keep = {k: setting(k) for k in ("ntfy_server", "ntfy_topic", "tg_token", "tg_chat", "tg_backup")}
                for n in z.namelist():
                    if n.startswith("photos/") and PHOTO_NAME.fullmatch(n[7:]):
                        with z.open(n) as s, open(path("photos", n[7:]), "wb") as f:
                            shutil.copyfileobj(s, f)
                with closing(sqlite3.connect(db)) as src, closing(core.db()) as dst:
                    src.backup(dst)
        except (zipfile.BadZipFile, KeyError, sqlite3.DatabaseError):
            raise ValueError("To nie jest kopia Tankuj")
        core.init()
        init()
        core.auth.init()
        for k, v in keep.items():
            setting(k, v)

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

def notify(text):
    sent = 0
    if setting("ntfy_topic"):
        post(setting("ntfy_server") or "https://ntfy.sh",
             json.dumps({"topic": setting("ntfy_topic"), "title": "Tankuj", "message": text}).encode(),
             {"Content-Type": "application/json"})
        sent += 1
    if setting("tg_token") and setting("tg_chat"):
        telegram("sendMessage", {"chat_id": setting("tg_chat"), "text": text})
        sent += 1
    if not sent:
        raise ValueError("Najpierw ustaw ntfy albo Telegram")

def send_backup():
    with full_backup() as f:
        raw = f.read()
    if len(raw) > 49_000_000:
        return notify("Kopia jest za duża na Telegram. Pobierz ją ręcznie z aplikacji.")
    b = secrets.token_hex(16)
    body = (f'--{b}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{setting("tg_chat")}\r\n'
            f'--{b}\r\nContent-Disposition: form-data; name="document"; filename="tankuj-{date.today()}.zip"\r\n'
            f'Content-Type: application/zip\r\n\r\n').encode() + raw + f"\r\n--{b}--\r\n".encode()
    post(f"https://api.telegram.org/bot{setting('tg_token')}/sendDocument", body,
         {"Content-Type": f"multipart/form-data; boundary={b}"})

def due_messages(today):
    """Zwraca [(klucz, treść)]: po jednym na każdy próg 30/7/1/0 dni i 1000/0 km."""
    out = []
    with closing(core.db()) as c:
        for r in c.execute("SELECT r.*, v.name AS car FROM reminders r JOIN vehicles v ON v.id=r.vehicle_id"):
            parts, keys = [], []
            if r["due_date"]:
                days = (date.fromisoformat(r["due_date"]) - today).days
                stage = next((s for s in (-1, 0, 1, 7, 30) if days <= s), None)
                if stage is not None:
                    keys.append(f"d{stage}:{r['due_date']}")
                    parts.append(f"po terminie od {-days} dni" if days < 0 else "to dzisiaj" if days == 0 else f"za {days} dni")
            if r["due_odo"]:
                odo = c.execute("""SELECT MAX(odo) FROM (SELECT odo FROM fills WHERE vehicle_id=?1
                    UNION ALL SELECT odo FROM costs WHERE vehicle_id=?1)""", [r["vehicle_id"]]).fetchone()[0] or 0
                left = r["due_odo"] - odo
                stage = next((s for s in (0, 1000) if left <= s), None)
                if stage is not None:
                    keys.append(f"k{stage}:{r['due_odo']}")
                    parts.append(f"przekroczone o {-left:.0f} km" if left < 0 else f"zostało {left:.0f} km")
            if keys:
                out.append((f"{r['id']}:{'|'.join(keys)}", f"⏰ {r['car']}: {r['title']}, {', '.join(parts)}"))
    return out

def tick(now):
    with lock:
        daily_backup()
        if now.hour < 8:  # czas UTC, czyli od 9-10 w Polsce
            return
        if setting("ntfy_topic") or setting("tg_chat"):
            for key, text in due_messages(date.today()):
                if not setting("sent:" + key):
                    notify(text)
                    setting("sent:" + key, 1)
        week = "%d-%d" % now.isocalendar()[:2]
        if setting("tg_backup") == "1" and setting("tg_chat") and setting("tg_week") != week:
            send_backup()
            setting("tg_week", week)

def worker():
    while True:
        try:
            tick(datetime.now(timezone.utc))
        except Exception as e:
            print("Zadanie w tle:", e)
        time.sleep(900)

def public_settings():
    return {"ntfy_server": setting("ntfy_server"), "ntfy_topic": setting("ntfy_topic"),
            "tg_set": bool(setting("tg_token")), "tg_chat": bool(setting("tg_chat")),
            "tg_backup": setting("tg_backup") == "1"}

def action(name, body):
    if name == "settings":
        server = str(body.get("ntfy_server", "")).strip().rstrip("/")
        if server and not re.match(r"https?://", server):
            raise ValueError("Adres serwera ntfy musi zaczynać się od http:// lub https://")
        topic = str(body.get("ntfy_topic", "")).strip()
        if topic and not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", topic):
            raise ValueError("Temat ntfy: tylko litery, cyfry, - i _")
        setting("ntfy_server", server)
        setting("ntfy_topic", topic)
        token = str(body.get("tg_token", "")).strip()
        if token:
            if not re.fullmatch(r"\d+:[A-Za-z0-9_-]+", token):
                raise ValueError("To nie wygląda na token bota")
            setting("tg_token", token)
            setting("tg_chat", "")
        if body.get("tg_off"):
            setting("tg_token", "")
            setting("tg_chat", "")
        setting("tg_backup", "1" if body.get("tg_backup") else "0")
    elif name == "detect":
        chats = [u["message"]["chat"] for u in telegram("getUpdates", {}).get("result", [])
                 if u.get("message", {}).get("chat", {}).get("type") == "private"]
        if not chats:
            raise ValueError("Napisz najpierw cokolwiek do swojego bota i spróbuj ponownie")
        setting("tg_chat", chats[-1]["id"])
    elif name == "test":
        notify("✅ Powiadomienia z Tankuj działają")
    else:
        raise ValueError("Nieznana akcja")
    return public_settings()

# ---------- raport dla kupującego ----------
def report(vid, prices):
    e = html.escape
    with closing(core.db()) as c:
        v = c.execute("SELECT * FROM vehicles WHERE id=?", [vid]).fetchone()
        if not v:
            raise ValueError("Nie ma takiego auta")
        rows = c.execute("""SELECT * FROM costs WHERE vehicle_id=? AND category IN ('Serwis','Naprawa')
            ORDER BY date DESC""", [vid]).fetchall()
        pics = {}
        for p in c.execute("SELECT id,ref_id FROM photos WHERE kind='costs' ORDER BY id"):
            pics.setdefault(p["ref_id"], []).append(p["id"])
    items = []
    for r in rows:
        imgs = ""
        for pid in pics.get(r["id"], []):
            try:
                imgs += f'<img src="data:image/jpeg;base64,{base64.b64encode(photo_bytes(pid)).decode()}" alt="dokument">'
            except ValueError:
                pass
        meta = [r["date"][:10], f"{r['odo']:,.0f} km".replace(",", " ") if r["odo"] else ""]
        if prices:
            meta.append(f"{r['amount']:.2f} zł".replace(".", ","))
        items.append(f"<section><h2>{e(r['title'] or r['category'])}</h2><p>{e(' · '.join(m for m in meta if m))}</p>"
                     f"<p>{e(r['notes'] or '')}</p>{imgs}</section>")
    return f"""<!doctype html><html lang="pl"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Książka serwisowa</title>
<style>:root{{color-scheme:light}}*{{box-sizing:border-box}}body{{font:17px/1.35 -apple-system,system-ui,sans-serif;max-width:720px;margin:auto;padding:20px 16px;color:#000;background:#f2f2f7}}
h1{{font-size:34px;font-weight:800;letter-spacing:-.02em;margin:10px 0 4px}}h2{{font-size:19px;margin:0}}p{{margin:4px 0;color:#6c6c70;font-size:15px}}
section{{background:#fff;border-radius:18px;padding:16px;margin-bottom:12px}}
img{{width:calc(50% - 8px);margin:8px 8px 0 0;border-radius:14px;vertical-align:top}}
.top{{display:flex;gap:8px;margin:16px 0}}.top>*{{flex:1;text-align:center;font-family:inherit;font-size:15px;font-weight:600;line-height:1.3;padding:14px 6px;border:0;border-radius:16px;background:#fff;color:#007aff;text-decoration:none;cursor:pointer}}.top button{{background:#007aff;color:#fff}}
@media print{{body{{background:#fff;padding:0}}.top{{display:none}}section{{break-inside:avoid;border:1px solid #c6c6c8}}}}</style>
<h1>Książka serwisowa</h1><p>{e(v['name'])} {e(v['plate'] or '')} · wygenerowano {date.today()}</p>
<div class="top"><button onclick="print()">Drukuj / zapisz PDF</button> <a href="?ceny={0 if prices else 1}">{'Ukryj ceny' if prices else 'Pokaż ceny'}</a></div>
{''.join(items) or '<p>Brak wpisów serwisowych.</p>'}</html>"""
