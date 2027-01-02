"""Łowca cen: pilnuje cen produktów i daje znać o obniżce."""
import sys, threading, time
from datetime import datetime, timedelta
from urllib.parse import urlsplit

import cena, rdzen
from rdzen import rows, run, setting, num

NAME, SLUG = "Łowca cen", "lowca"
TABLES = {"products": {"url": str, "name": str, "image": str, "currency": str, "target": float, "any_drop": int, "paused": int, "notes": str}}
PHOTOS = ()
HOUR = r"([01]?\d|2[0-3])"
SETTINGS = {"times": ("2", "[12]"), "hour": ("8", HOUR)}
busy = threading.Lock()   # jedno sprawdzanie wszystkiego naraz

def schema(c):
    have = {r[1] for r in c.execute("PRAGMA table_info(products)")}
    # told: cena, względem której liczymy kolejną obniżkę
    for k, d in (("last_check", "TEXT DEFAULT ''"), ("error", "TEXT DEFAULT ''"), ("fails", "INTEGER DEFAULT 0"),
                 ("stock", "INTEGER DEFAULT 1"), ("told", "REAL DEFAULT 0")):
        if k not in have:
            c.execute(f"ALTER TABLE products ADD COLUMN {k} {d}")
    # zapisujemy tylko zmiany ceny: między wpisami cena była taka sama
    c.execute("""CREATE TABLE IF NOT EXISTS prices (id INTEGER PRIMARY KEY,
        product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE, at TEXT, price REAL)""")
    c.execute("CREATE INDEX IF NOT EXISTS prices_product ON prices(product_id, id)")

def clean(table, r):
    r["url"] = cena.tidy(r["url"])
    r["name"] = r["name"] or urlsplit(r["url"]).hostname
    r["image"] = r["image"] if r["image"].startswith("https://") else ""
    r["currency"] = (r["currency"].upper() or "PLN")[:3]
    r["any_drop"], r["paused"] = int(bool(r["any_drop"])), int(bool(r["paused"]))

def state():
    return {"prices": rows("SELECT product_id,at,price FROM prices ORDER BY id"), "checking": busy.locked()}

def money(n, currency):
    return f"{n:,.2f}".replace(",", " ").replace(".", ",") + (" zł" if currency == "PLN" else " " + currency)

def product(pid):
    r = rows("SELECT * FROM products WHERE id=?", [int(pid)])
    if not r:
        raise ValueError("Nie ma takiego produktu")
    return r[0]

def record(p, price):
    """Zapisuje cenę i w razie potrzeby wysyła powiadomienie."""
    now = datetime.now().isoformat(timespec="minutes", sep=" ")
    last = rows("SELECT price FROM prices WHERE product_id=? ORDER BY id DESC LIMIT 1", [p["id"]])
    if not last or last[0]["price"] != price:
        run("INSERT INTO prices (product_id,at,price) VALUES (?,?,?)", [p["id"], now, price])
    run("UPDATE products SET last_check=?, error='', fails=0 WHERE id=?", [now, p["id"]])
    told, cur = p["told"], p["currency"]
    hit = p["target"] and price <= p["target"]
    if told and price < told and (hit or p["any_drop"] or not p["target"]) and rdzen.can_notify():
        head = "🎯 Cena docelowa" if hit else "📉 Obniżka"
        try:
            rdzen.notify(f"{head}: {p['name']}\n{money(price, cur)} zamiast {money(told, cur)} (−{(1 - price / told) * 100:.0f}%)", p["url"])
        except ValueError as e:
            # told zostaje, więc następne sprawdzenie spróbuje wysłać jeszcze raz
            print("Powiadomienie:", e)
            return
    run("UPDATE products SET told=? WHERE id=?", [price, p["id"]])

def check(pid):
    p = product(pid)
    try:
        got = cena.check(p["url"])
        if got["currency"] != p["currency"] and p["told"]:
            raise ValueError(f"Sklep podał cenę w innej walucie ({got['currency']})")
    except ValueError as e:
        fails = p["fails"] + 1
        run("UPDATE products SET error=?, fails=? WHERE id=?", [str(e), fails, p["id"]])
        if fails == 4 and rdzen.can_notify():
            try:
                rdzen.notify(f"⚠️ Nie mogę sprawdzić ceny: {p['name']}\n{e}", p["url"])
            except ValueError as x:
                print("Powiadomienie:", x)
        raise
    run("UPDATE products SET stock=?, currency=?, image=CASE WHEN image='' THEN ? ELSE image END WHERE id=?",
        [int(got["stock"]), got["currency"], got["image"], p["id"]])
    record({**p, "currency": got["currency"]}, got["price"])

def check_all():
    if not busy.acquire(blocking=False):
        return
    try:
        for i, p in enumerate(rows("SELECT id,url FROM products WHERE paused=0")):
            if i:
                time.sleep(4)  # spokojne tempo, żeby nie obciążać sklepów
            try:
                check(p["id"])
            except ValueError as e:
                print(urlsplit(p["url"]).hostname, "-", e, flush=True)
    finally:
        busy.release()

def slot(now):
    """Ostatnia pora sprawdzania, która już minęła, np. 2027-01-02 20."""
    hour = int(setting("hour"))
    hours = [hour] if setting("times") == "1" else [hour, hour + 12]
    times = [(now + timedelta(days=d)).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(hours=h) for d in (-1, 0) for h in hours]
    return max(t for t in times if t <= now).strftime("%Y-%m-%d %H")

def tick(now):
    s = slot(now)
    # >=, bo przestawienie godziny w opcjach nie powinno od razu uruchamiać sprawdzania
    if setting("slot") >= s:
        return
    setting("slot", s)
    check_all()

def action(name, body):
    if name == "preview":
        url = cena.tidy(body.get("url"))
        try:
            return {"url": url, **cena.check(url)}
        except ValueError as e:
            return {"url": url, "error": str(e)}
    if name == "price":
        price = round(num(body.get("price")), 2)
        if not 0 < price < 1e8:
            raise ValueError("Wpisz cenę")
        record(product(body["id"]), price)
        return {"ok": True}
    if name == "check":
        check(body["id"])
        return {"ok": True}
    if name == "check_all":
        threading.Thread(target=check_all, daemon=True).start()
        return {"ok": True}
    raise ValueError("Nieznana akcja")

if __name__ == "__main__":
    rdzen.start(sys.modules[__name__])
