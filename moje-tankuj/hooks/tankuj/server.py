"""Tankuj: dziennik tankowań. Tylko biblioteka standardowa Pythona."""
import csv, io, json, os, re, sqlite3, sys, threading
from contextlib import closing
from datetime import datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

import auth, extras, promo

DATA = os.environ.get("DATA_DIR", "./data")
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

# tabela -> {kolumna: typ}
TABLES = {
    "vehicles": {"name": str, "plate": str, "fuel1": str, "fuel2": str},
    "fills": {"vehicle_id": int, "date": str, "odo": float, "liters": float, "total": float,
              "full": int, "missed": int, "tank": int, "station": str, "notes": str},
    "costs": {"vehicle_id": int, "date": str, "odo": float, "category": str, "title": str,
              "amount": float, "notes": str},
    "rides": {"vehicle_id": int, "date": str, "person": str, "title": str, "km": float,
              "amount": float, "paid": int},
    "routes": {"vehicle_id": int, "name": str, "start": str, "dest": str, "km": float,
               "round": int, "extra": float, "people": int},
    "reminders": {"vehicle_id": int, "title": str, "due_date": str, "due_odo": float},
}

def db():
    c = sqlite3.connect(os.path.join(DATA, "tankuj.db"), timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def drop_root():
    """Kontener startuje jako root tylko po to, by oddać folder danych użytkownikowi 1000."""
    if os.getuid() != 0:
        return
    os.makedirs(DATA, exist_ok=True)
    for path in [DATA, *(os.path.join(DATA, n) for n in os.listdir(DATA))]:
        os.chown(path, 1000, 1000, follow_symlinks=False)
    os.setgroups([])
    os.setgid(1000)
    os.setuid(1000)

def init():
    os.makedirs(DATA, exist_ok=True)
    sql = {int: "INTEGER", float: "REAL", str: "TEXT"}
    with closing(db()) as c, c:
        for t, cols in TABLES.items():
            defs = ["id INTEGER PRIMARY KEY"]
            for k, v in cols.items():
                d = f"{k} {sql[v]}"
                if k == "vehicle_id":
                    d += " NOT NULL REFERENCES vehicles(id) ON DELETE CASCADE"
                defs.append(d)
            c.execute(f"CREATE TABLE IF NOT EXISTS {t} ({', '.join(defs)})")

def num(s):
    s = str(s if s is not None else "").strip().replace("\u00a0", "").replace(" ", "").replace(",", ".")
    return float(s) if s else 0.0

def clean(table, body):
    out = {}
    for k, typ in TABLES[table].items():
        v = body.get(k)
        if typ is str:
            out[k] = str(v or "").strip()[:500]
        else:
            n = num(v)
            if not (0 <= n < 1e9):
                raise ValueError(f"Zła liczba w polu {k}")
            out[k] = typ(n)
    if "date" in out:
        datetime.strptime(out["date"][:10], "%Y-%m-%d")
    if table == "vehicles" and not out["name"]:
        raise ValueError("Podaj nazwę auta")
    if table == "rides" and not (out["person"] and out["amount"] > 0):
        raise ValueError("Podaj imię i kwotę")
    if table == "routes" and not (out["name"] and out["km"] > 0):
        raise ValueError("Podaj nazwę i kilometry")
    if table == "fills":
        out["tank"] = 2 if out["tank"] == 2 else 1
        if out["liters"] <= 0:
            raise ValueError("Ilość paliwa musi być większa od zera")
    if table == "reminders" and not (out["due_date"] or out["due_odo"]):
        raise ValueError("Podaj datę lub przebieg")
    if out.get("due_date"):
        datetime.strptime(out["due_date"], "%Y-%m-%d")
    return out

def insert(c, table, row):
    keys = list(row)
    return c.execute(f"INSERT INTO {table} ({','.join(keys)}) VALUES ({','.join('?' * len(keys))})",
                     [row[k] for k in keys]).lastrowid

def state():
    with closing(db()) as c:
        return {t: [dict(r) for r in c.execute(f"SELECT * FROM {t}")] for t in TABLES}

# ---------- Fuelio CSV ----------
def sections(text):
    out, name = {}, None
    for row in csv.reader(io.StringIO(text.lstrip("\ufeff"))):
        if not row:
            continue
        if row[0].startswith("##"):
            name = row[0].lstrip("# ").strip()
            out[name] = []
        elif name:
            out[name].append(row)
    return {k: [dict(zip(v[0], r)) for r in v[1:]] for k, v in out.items() if v}

def pick(row, *prefixes):
    for p in prefixes:
        # najpierw dokładna nazwa: "Cost" nie może trafić w "CostTitle"
        for k, v in row.items():
            if k.strip().lower() == p.lower():
                return v
        for k, v in row.items():
            if k.strip().lower().startswith(p.lower()):
                return v
    return ""

def iso(s):
    s = s.strip()
    for f in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d.%m.%Y %H:%M", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, f).strftime("%Y-%m-%d %H:%M")
        except ValueError:
            pass
    raise ValueError(f"Nieznany format daty: {s!r}")

def import_fuelio(text, vehicle_id):
    s = sections(text)
    if "Log" not in s:
        raise ValueError("To nie wygląda na plik CSV z Fuelio (brak sekcji ## Log)")
    head = s["Log"][0] if s["Log"] else {}
    if any(re.search(r"\((mi|.*gal.*)\)", k, re.I) for k in head):
        raise ValueError("Plik jest w milach lub galonach. Ustaw w Fuelio km i litry i wyeksportuj ponownie")
    added = skipped = 0
    with closing(db()) as c, c:
        if not vehicle_id:
            v = (s.get("Vehicle") or [{}])[0]
            vehicle_id = insert(c, "vehicles", clean("vehicles", {
                "name": pick(v, "Name") or "Import z Fuelio", "plate": pick(v, "Plate"),
                "fuel1": "Paliwo", "fuel2": ""}))
        def add(table, row, keys):
            nonlocal added, skipped
            row = clean(table, row)
            where = " AND ".join(f"{k}=?" for k in keys)
            if c.execute(f"SELECT 1 FROM {table} WHERE {where}", [row[k] for k in keys]).fetchone():
                skipped += 1
            else:
                insert(c, table, row)
                added += 1
        tank2 = False
        for i, r in enumerate(s["Log"], 1):
            try:
                liters = num(pick(r, "Fuel ("))
                total = num(pick(r, "Price"))
                if not total:
                    total = round(num(pick(r, "VolumePrice")) * liters, 2)
                tank = int(num(pick(r, "TankNumber")) or 1)
                tank2 |= tank == 2
                add("fills", {"vehicle_id": vehicle_id, "date": iso(pick(r, "Data", "Date")),
                              "odo": pick(r, "Odo"), "liters": liters, "total": total,
                              "full": pick(r, "Full"), "missed": pick(r, "Missed"), "tank": tank,
                              "station": pick(r, "City"), "notes": pick(r, "Notes")},
                    ["vehicle_id", "date", "odo", "liters", "tank"])
            except ValueError as e:
                raise ValueError(f"Tankowanie nr {i}: {e}")
        cats = {pick(r, "CostTypeID"): pick(r, "Name") for r in s.get("CostCategories", [])}
        for i, r in enumerate(s.get("Costs", []), 1):
            # szablony kosztów cyklicznych i przychody pomijamy
            if num(pick(r, "isTemplate")) or num(pick(r, "isIncome")):
                skipped += 1
                continue
            try:
                add("costs", {"vehicle_id": vehicle_id, "date": iso(pick(r, "Date")), "odo": pick(r, "Odo"),
                              "category": cats.get(pick(r, "CostTypeID"), "Inne"),
                              "title": pick(r, "CostTitle"), "amount": pick(r, "Cost"),
                              "notes": pick(r, "Notes")},
                    ["vehicle_id", "date", "title", "amount"])
            except ValueError as e:
                raise ValueError(f"Koszt nr {i}: {e}")
        if tank2:
            c.execute("UPDATE vehicles SET fuel2='LPG' WHERE id=? AND fuel2=''", [vehicle_id])
    return {"added": added, "skipped": skipped, "vehicle_id": vehicle_id}

def export_fuelio(vid):
    with closing(db()) as c:
        v = c.execute("SELECT * FROM vehicles WHERE id=?", [vid]).fetchone()
        if not v:
            raise ValueError("Nie ma takiego auta")
        fills = c.execute("SELECT * FROM fills WHERE vehicle_id=? ORDER BY date", [vid]).fetchall()
        costs = c.execute("SELECT * FROM costs WHERE vehicle_id=? ORDER BY date", [vid]).fetchall()
    out = io.StringIO()
    w = csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writerows([["## Vehicle"], ["Name", "Description", "DistUnit", "FuelUnit", "ConsumptionUnit", "Plate"],
                 [v["name"], "", 0, 0, 0, v["plate"]], ["## Log"],
                 ["Data", "Odo (km)", "Fuel (litres)", "Full", "Price (optional)", "City (optional)",
                  "Notes (optional)", "Missed", "TankNumber"]])
    w.writerows([[f["date"], f["odo"], f["liters"], f["full"], f["total"], f["station"], f["notes"],
                  f["missed"], f["tank"]] for f in fills])
    cats = sorted({k["category"] or "Inne" for k in costs})
    w.writerows([["## CostCategories"], ["CostTypeID", "Name"]] + [[i, n] for i, n in enumerate(cats, 1)])
    w.writerows([["## Costs"], ["CostTitle", "Date", "Odo", "CostTypeID", "Notes", "Cost"]])
    w.writerows([[k["title"], k["date"], k["odo"], cats.index(k["category"] or "Inne") + 1, k["notes"],
                  k["amount"]] for k in costs])
    return out.getvalue()

# ---------- HTTP ----------
class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, ctype="application/json; charset=utf-8", extra=()):
        if not isinstance(body, bytes):
            body = (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        for k, v in [("Content-Type", ctype), ("Content-Length", str(len(body))),
                     ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), *extra]:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def session(self, token):
        age = 30 * 86400 if token else 0
        self.send(200, {"ok": True}, extra=[("Set-Cookie", f"tankuj={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={age}")])

    def do_GET(self):
        path = urlparse(self.path).path
        try:
            me = None
            if path.startswith(("/api/", "/photo/", "/report/")):
                me = auth.who(self.headers.get("Cookie"))
            if path == "/api/state":
                data = auth.visible(me, {**state(), "photos": extras.photos(), "settings": extras.public_settings()})
                data.update(me=me, profiles=auth.listing())
                if me and me["admin"]:
                    data["admin"] = auth.overview()
                return self.send(200, data)
            if path == "/api/promo":
                return self.send(200, promo.current())
            m = re.fullmatch(r"/photo/(\d+)", path)
            if m:
                if me and not any(x["id"] == int(m[1]) for x in auth.visible(me, {**state(), "photos": extras.photos()})["photos"]):
                    raise auth.Denied("Brak dostępu")
                return self.send(200, extras.photo_bytes(int(m[1])), "image/jpeg")
            m = re.fullmatch(r"/report/(\d+)", path)
            if m:
                auth.car_allowed(me, int(m[1]))
                return self.send(200, extras.report(int(m[1]), "ceny=0" not in self.path), "text/html; charset=utf-8")
            if path == "/api/backup":
                auth.admin(me)
                with extras.full_backup() as f:
                    return self.send(200, f.read(), "application/zip",
                                     [("Content-Disposition", 'attachment; filename="tankuj-kopia.zip"')])
            m = re.fullmatch(r"/api/export/(\d+)", path)
            if m:
                auth.car_allowed(me, int(m[1]))
                return self.send(200, export_fuelio(int(m[1])), "text/csv; charset=utf-8",
                                 [("Content-Disposition", f'attachment; filename="tankuj-{m[1]}.csv"')])
            files = {"/": ("index.html", "text/html; charset=utf-8"),
                     "/manifest.json": ("manifest.json", "application/manifest+json"),
                     "/icon.svg": ("icon.svg", "image/svg+xml"),
                     "/icon.png": ("icon.png", "image/png"),
                     "/ui.css": ("ui.css", "text/css; charset=utf-8"),
                     "/ui.js": ("ui.js", "text/javascript; charset=utf-8"),
                     "/more.js": ("more.js", "text/javascript; charset=utf-8"),
                     "/fill.js": ("fill.js", "text/javascript; charset=utf-8"),
                     "/promo.js": ("promo.js", "text/javascript; charset=utf-8"),
                     "/trip.js": ("trip.js", "text/javascript; charset=utf-8"),
                     "/leaflet.js": ("leaflet.js", "text/javascript; charset=utf-8"),
                     "/leaflet.css": ("leaflet.css", "text/css; charset=utf-8")}
            if path in files:
                name, ctype = files[path]
                with open(os.path.join(STATIC, name), "rb") as f:
                    return self.send(200, f.read(), ctype)
            self.send(404, {"error": "Nie znaleziono"})
        except auth.Denied as e:
            self.send(401, {"error": str(e) or "Zaloguj się", "profiles": auth.listing()})
        except ValueError as e:
            self.send(404, {"error": str(e)})

    def change(self):
        try:
            # nagłówek, którego obca strona nie wyśle bez zgody CORS
            if self.headers.get("X-Tankuj") != "1":
                return self.send(403, {"error": "Brak nagłówka"})
            n = int(self.headers.get("Content-Length") or 0)
            path = urlparse(self.path).path
            cookie = self.headers.get("Cookie")
            public = path == "/api/login" and self.command == "POST"
            me = None if public else auth.who(cookie)
            if path == "/api/restore" and self.command == "POST":
                auth.admin(me)
                extras.restore(self.rfile, n)
                return self.send(200, {"ok": True})
            if n > 5_000_000:
                return self.send(413, {"error": "Plik za duży"})
            raw = self.rfile.read(n).decode("utf-8-sig")
            body = json.loads(raw) if raw else {}
            if public:
                return self.session(auth.login(body))
            if path == "/api/logout" and self.command == "POST":
                auth.logout(cookie)
                return self.session("")
            if path == "/api/profile" and self.command == "POST":
                token = auth.save(me, {**body, "_token": auth.token_of(cookie)})
                return self.session(token) if token else self.send(200, {"ok": True})
            m = re.fullmatch(r"/api/profile/(\d+)", path)
            if m and self.command == "DELETE":
                auth.delete(me, int(m[1]))
                return self.send(200, {"ok": True})
            if path == "/api/photo" and self.command == "POST":
                if body.get("kind") in ("fills", "costs"):
                    auth.row_allowed(me, body["kind"], int(body.get("ref_id") or 0))
                return self.send(200, {"id": extras.add_photo(body)})
            m = re.fullmatch(r"/api/photo/(\d+)", path)
            if m and self.command == "DELETE":
                if me and not any(x["id"] == int(m[1]) for x in auth.visible(me, {**state(), "photos": extras.photos()})["photos"]):
                    raise auth.Denied("Brak dostępu")
                extras.cleanup(int(m[1]))
                return self.send(200, {"id": int(m[1])})
            m = re.fullmatch(r"/api/do/(\w+)", path)
            if m and self.command == "POST":
                auth.admin(me)
                return self.send(200, extras.action(m[1], body))
            if path == "/api/import" and self.command == "POST":
                vid = int(body.get("vehicle_id") or 0)
                if vid:
                    auth.car_allowed(me, vid)
                result = import_fuelio(body["csv"], vid)
                if not vid:
                    auth.assign(me, result["vehicle_id"])
                return self.send(200, result)
            m = re.fullmatch(r"/api/(\w+)(?:/(\d+))?", path)
            if not m or m[1] not in TABLES:
                return self.send(404, {"error": "Nie znaleziono"})
            table, rid = m[1], m[2]
            if rid:
                auth.row_allowed(me, table, int(rid))
            if self.command in ("POST", "PUT") and table not in ("vehicles", "rides", "routes"):
                auth.car_allowed(me, int(num(body.get("vehicle_id"))))
            if self.command == "POST" and table in ("rides", "routes"):
                auth.car_allowed(me, int(num(body.get("vehicle_id"))))
            with closing(db()) as c, c:
                if self.command == "DELETE" and rid:
                    c.execute(f"DELETE FROM {table} WHERE id=?", [rid])
                elif self.command == "PUT" and rid:
                    row = clean(table, body)
                    c.execute(f"UPDATE {table} SET {','.join(k + '=?' for k in row)} WHERE id=?",
                              [*row.values(), rid])
                elif self.command == "POST" and not rid:
                    row = clean(table, body)
                    if table in ("rides", "routes"):
                        row["profile_id"] = me["id"] if me else 0
                    rid = insert(c, table, row)
                else:
                    return self.send(405, {"error": "Niedozwolone"})
            if self.command == "DELETE":
                extras.cleanup()
                if table == "vehicles":
                    with closing(db()) as c, c:
                        c.execute("DELETE FROM profile_cars WHERE vehicle_id=?", [rid])
            if self.command == "POST" and table == "vehicles":
                auth.assign(me, int(rid))
            self.send(200, {"id": int(rid)})
        except auth.Denied as e:
            self.send(401 if not str(e) else 403, {"error": str(e) or "Zaloguj się"})
        except (ValueError, KeyError, TypeError, AttributeError, sqlite3.IntegrityError) as e:
            self.send(400, {"error": str(e)})

    do_POST = do_PUT = do_DELETE = change

if __name__ == "__main__":
    drop_root()
    init()
    extras.core = sys.modules[__name__]
    extras.init()
    auth.core = sys.modules[__name__]
    auth.init()
    threading.Thread(target=extras.worker, daemon=True).start()
    promo.core = sys.modules[__name__]
    threading.Thread(target=promo.worker, daemon=True).start()
    port = int(os.environ.get("PORT", 8000))
    print(f"Tankuj działa na porcie {port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
