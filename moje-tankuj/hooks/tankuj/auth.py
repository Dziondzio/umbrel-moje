"""Profile z PIN-em. Bez profili aplikacja działa jak dotąd, dla każdego."""
import hashlib, hmac, os, re, secrets, time
from contextlib import closing
from http.cookies import SimpleCookie

core = None
fails = {}  # profil -> (liczba błędów, zablokowany do)

class Denied(Exception):
    pass

def init():
    with closing(core.db()) as c, c:
        c.execute("CREATE TABLE IF NOT EXISTS profiles (id INTEGER PRIMARY KEY, name TEXT, salt TEXT, pin TEXT, admin INTEGER)")
        c.execute("CREATE TABLE IF NOT EXISTS profile_cars (profile_id INTEGER, vehicle_id INTEGER, UNIQUE(profile_id, vehicle_id))")
        c.execute("CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, profile_id INTEGER, expires REAL)")
        for t in ("rides", "routes"):
            if "profile_id" not in [r[1] for r in c.execute(f"PRAGMA table_info({t})")]:
                c.execute(f"ALTER TABLE {t} ADD COLUMN profile_id INTEGER DEFAULT 0")
        # zapomniany PIN: utwórz plik reset-pin w folderze danych i uruchom aplikację ponownie
        flag = os.path.join(core.DATA, "reset-pin")
        if os.path.exists(flag):
            for t in ("profiles", "profile_cars", "sessions"):
                c.execute(f"DELETE FROM {t}")
            c.execute("UPDATE rides SET profile_id=0")
            c.execute("UPDATE routes SET profile_id=0")
            os.remove(flag)

def digest(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), 200_000).hex()

def check_pin(pin):
    pin = str(pin or "")
    if not re.fullmatch(r"\d{4,8}", pin):
        raise ValueError("PIN to od 4 do 8 cyfr")
    salt = secrets.token_hex(16)
    return salt, digest(pin, salt)

def listing():
    with closing(core.db()) as c:
        return [dict(r) for r in c.execute("SELECT id,name,admin FROM profiles ORDER BY id")]

def token_of(cookie_header):
    m = SimpleCookie(cookie_header or "").get("tankuj")
    return m.value if m else ""

def who(cookie_header):
    """None: profile wyłączone. Denied: trzeba się zalogować."""
    with closing(core.db()) as c:
        if not c.execute("SELECT 1 FROM profiles").fetchone():
            return None
        r = c.execute("""SELECT p.id,p.name,p.admin FROM sessions s JOIN profiles p ON p.id=s.profile_id
            WHERE s.token=? AND s.expires>?""", [token_of(cookie_header), time.time()]).fetchone()
    if not r:
        raise Denied()
    return dict(r)

def cars(me):
    """Auta widoczne dla profilu. Administrator widzi też auta bez właściciela."""
    with closing(core.db()) as c:
        if me is None:
            return {r[0] for r in c.execute("SELECT id FROM vehicles")}
        ids = {r[0] for r in c.execute("SELECT vehicle_id FROM profile_cars WHERE profile_id=?", [me["id"]])}
        if me["admin"]:
            ids |= {r[0] for r in c.execute("SELECT id FROM vehicles WHERE id NOT IN (SELECT vehicle_id FROM profile_cars)")}
    return ids

def admin(me):
    if me is not None and not me["admin"]:
        raise Denied("Tylko główny profil może to zrobić")

def row_allowed(me, table, rid):
    if me is None:
        return
    with closing(core.db()) as c:
        r = c.execute(f"SELECT * FROM {table} WHERE id=?", [rid]).fetchone()
    ok = r and (r["profile_id"] == me["id"] if table in ("rides", "routes")
                else (r["id"] if table == "vehicles" else r["vehicle_id"]) in cars(me))
    if not ok:
        raise Denied("Brak dostępu")

def car_allowed(me, vid):
    if me is not None and vid not in cars(me):
        raise Denied("Brak dostępu do tego auta")

def assign(me, vid):
    if me is not None:
        with closing(core.db()) as c, c:
            c.execute("INSERT OR IGNORE INTO profile_cars VALUES (?,?)", [me["id"], vid])

def visible(me, data):
    if me is None:
        return data
    ids = cars(me)
    data["vehicles"] = [v for v in data["vehicles"] if v["id"] in ids]
    for t in ("fills", "costs", "reminders"):
        data[t] = [r for r in data[t] if r["vehicle_id"] in ids]
    for t in ("rides", "routes"):
        data[t] = [r for r in data[t] if r["profile_id"] == me["id"]]
    seen = {(t, r["id"]) for t in ("fills", "costs") for r in data[t]}
    data["photos"] = [p for p in data["photos"] if (p["kind"], p["ref_id"]) in seen]
    if not me["admin"]:
        data["settings"] = {}
    return data

def overview():
    """Dla administratora: wszystkie auta i przypisania."""
    with closing(core.db()) as c:
        return {"cars": [dict(r) for r in c.execute("SELECT id,name,plate FROM vehicles")],
                "links": [dict(r) for r in c.execute("SELECT * FROM profile_cars")]}

def login(body):
    pid, pin = int(body.get("id") or 0), str(body.get("pin") or "")
    count, until = fails.get(pid, (0, 0))
    if time.time() < until:
        raise ValueError("Za dużo błędnych prób. Poczekaj 5 minut")
    with closing(core.db()) as c, c:
        p = c.execute("SELECT * FROM profiles WHERE id=?", [pid]).fetchone()
        if not p or not hmac.compare_digest(digest(pin, p["salt"]), p["pin"]):
            fails[pid] = (0, time.time() + 300) if count >= 4 else (count + 1, 0)
            raise ValueError("Zły PIN")
        fails.pop(pid, None)
        return new_session(c, pid)

def new_session(c, pid):
    token = secrets.token_urlsafe(32)
    c.execute("DELETE FROM sessions WHERE expires<?", [time.time()])
    c.execute("INSERT INTO sessions VALUES (?,?,?)", [token, pid, time.time() + 30 * 86400])
    return token

def logout(cookie_header):
    with closing(core.db()) as c, c:
        c.execute("DELETE FROM sessions WHERE token=?", [token_of(cookie_header)])

def save(me, body):
    """Tworzy lub zmienia profil. Zwraca token, gdy powstaje pierwszy profil."""
    pid = int(body.get("id") or 0)
    name = str(body.get("name") or "").strip()[:40]
    own = me is not None and pid == me["id"]
    if not own:
        admin(me)
    if not name:
        raise ValueError("Podaj imię")
    with closing(core.db()) as c, c:
        first = not c.execute("SELECT 1 FROM profiles").fetchone()
        if not pid:
            salt, hashed = check_pin(body.get("pin"))
            pid = c.execute("INSERT INTO profiles (name,salt,pin,admin) VALUES (?,?,?,?)",
                            [name, salt, hashed, int(first)]).lastrowid
        else:
            c.execute("UPDATE profiles SET name=? WHERE id=?", [name, pid])
            if body.get("pin"):
                salt, hashed = check_pin(body["pin"])
                c.execute("UPDATE profiles SET salt=?, pin=? WHERE id=?", [salt, hashed, pid])
                c.execute("DELETE FROM sessions WHERE profile_id=? AND token!=?", [pid, body.get("_token", "")])
        if first:
            c.execute("INSERT OR IGNORE INTO profile_cars SELECT ?, id FROM vehicles", [pid])
            c.execute("UPDATE rides SET profile_id=?", [pid])
            c.execute("UPDATE routes SET profile_id=?", [pid])
            return new_session(c, pid)
        if "cars" in body and (me is None or me["admin"]):
            c.execute("DELETE FROM profile_cars WHERE profile_id=?", [pid])
            for vid in body["cars"]:
                c.execute("INSERT OR IGNORE INTO profile_cars VALUES (?,?)", [pid, int(vid)])

def delete(me, pid):
    admin(me)
    if me and pid == me["id"]:
        with closing(core.db()) as c, c:
            if c.execute("SELECT COUNT(*) FROM profiles").fetchone()[0] > 1:
                raise ValueError("Najpierw usuń pozostałe profile")
            c.execute("UPDATE rides SET profile_id=0")
            c.execute("UPDATE routes SET profile_id=0")
    with closing(core.db()) as c, c:
        for t in ("profile_cars", "sessions"):
            c.execute(f"DELETE FROM {t} WHERE profile_id=?", [pid])
        c.execute("DELETE FROM rides WHERE profile_id=? AND ?!=0", [pid, pid])
        c.execute("DELETE FROM routes WHERE profile_id=? AND ?!=0", [pid, pid])
        c.execute("DELETE FROM profiles WHERE id=?", [pid])
