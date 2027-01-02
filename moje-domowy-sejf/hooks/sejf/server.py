"""Domowy sejf: paragony, gwarancje i domowe terminy na jednej osi czasu."""
import calendar, csv, io, re, sys
from datetime import date, timedelta

import rdzen
from rdzen import rows, run, setting, iso_date

NAME, SLUG = "Domowy sejf", "sejf"
TABLES = {
    "receipts": {"date": str, "shop": str, "title": str, "amount": float, "warranty": int, "remind": str, "notes": str},
    "events": {"kind": str, "title": str, "date": str, "every": int, "unit": str, "dates": str, "amount": float,
               "remind": str, "notes": str, "done": int},
}
PHOTOS = ("receipts", "events")
HOUR = r"([01]?\d|2[0-3])"
SETTINGS = {"hour": ("9", HOUR), "bin_hour": ("18", HOUR)}
KINDS = {"smieci": "Wywóz śmieci", "przeglad": "Przegląd", "subskrypcja": "Subskrypcja", "inne": "Termin"}
AUTO = ("smieci", "subskrypcja")  # powtarzają się same, nie trzeba ich odhaczać
AHEAD = 60  # na tyle dni do przodu pokazujemy kolejne powtórzenia

def add_months(d, n):
    y, m = divmod(d.month - 1 + n, 12)
    y, m = d.year + y, m + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))

def nth(start, every, unit, n):
    """n-te powtórzenie liczone od początku, więc 31 stycznia nie zamienia się na stałe w 28."""
    step = every * n
    return {"day": lambda: start + timedelta(days=step), "week": lambda: start + timedelta(weeks=step),
            "month": lambda: add_months(start, step), "year": lambda: add_months(start, 12 * step)}[unit]()

def clean(table, r):
    r["remind"] = ",".join(str(n) for n in sorted({int(x) for x in re.findall(r"\d+", r["remind"]) if int(x) <= 365}, reverse=True))
    if table == "receipts":
        r["date"] = iso_date(r["date"])
        if not (r["shop"] or r["title"]):
            raise ValueError("Podaj sklep albo nazwę zakupu")
        if r["warranty"] > 1200:
            raise ValueError("Za długa gwarancja")
        return
    if r["kind"] not in KINDS:
        raise ValueError("Zły rodzaj terminu")
    if not r["title"]:
        raise ValueError("Podaj nazwę")
    r["dates"] = ",".join(sorted({iso_date(x) for x in r["dates"].split(",") if x.strip()}))
    if r["date"] or not r["dates"]:
        r["date"] = iso_date(r["date"])
    if r["unit"] not in ("day", "week", "month", "year") or not r["every"]:
        r["unit"], r["every"] = "", 0
    if r["every"] > 1000:
        raise ValueError("Za rzadkie powtarzanie")
    r["done"] = int(bool(r["done"]))

def occurrences(e, today):
    """Daty do pokazania dla jednego terminu."""
    out = {date.fromisoformat(x) for x in e["dates"].split(",") if x}
    if e["date"]:
        start = date.fromisoformat(e["date"])
        out.add(start)
        if e["every"] and e["kind"] in AUTO:
            n, d = 0, start
            while d <= today + timedelta(days=AHEAD) or d == start:
                out.add(d)
                n += 1
                d = nth(start, e["every"], e["unit"], n)
            out.add(d)
    if e["kind"] not in AUTO:
        return sorted(out)
    future = sorted(d for d in out if d >= today)
    near = [d for d in future if d <= today + timedelta(days=AHEAD)]
    return near or future[:1]

def timeline(today):
    out = []
    for r in rows("SELECT * FROM receipts WHERE warranty>0"):
        end = add_months(date.fromisoformat(r["date"]), r["warranty"])
        if end >= today:
            out.append({"src": "receipts", "id": r["id"], "kind": "gwarancja", "title": r["title"] or r["shop"],
                        "sub": r["shop"] if r["title"] else "", "date": end, "amount": 0, "remind": r["remind"]})
    for e in rows("SELECT * FROM events WHERE done=0"):
        out += [{"src": "events", "id": e["id"], "kind": e["kind"], "title": e["title"], "sub": "", "date": d,
                 "amount": e["amount"], "remind": e["remind"]} for d in occurrences(e, today)]
    for x in out:
        x["days"] = (x["date"] - today).days
        x["date"] = x["date"].isoformat()
    return sorted(out, key=lambda x: (x["date"], x["title"]))

def state():
    return {"timeline": timeline(date.today())}

def when(days):
    return f"po terminie od {-days} dni" if days < -1 else "po terminie od wczoraj" if days == -1 else \
        "dzisiaj" if days == 0 else "jutro" if days == 1 else f"za {days} dni"

def due_messages(now):
    """[(klucz, treść)]: po jednej wiadomości na każdy ustawiony próg i jedna po terminie."""
    out = []
    for x in timeline(now.date()):
        days, late = x["days"], x["days"] < 0
        if x["kind"] == "smieci" and days > 0:
            ready = now.hour >= int(setting("bin_hour"))   # wieczorem, żeby wystawić kosz
        else:
            ready = now.hour >= (6 if x["kind"] == "smieci" else int(setting("hour")))
        stage = -1 if late else min((int(s) for s in x["remind"].split(",") if s and days <= int(s)), default=None)
        if not ready or stage is None or not x["remind"]:
            continue
        kind = "Gwarancja" if x["kind"] == "gwarancja" else KINDS[x["kind"]]
        verb = "kończy się " if x["kind"] == "gwarancja" else ""
        d = date.fromisoformat(x["date"])
        money = f", {x['amount']:.2f} zł".replace(".", ",") if x["amount"] else ""
        out.append((f"{x['src']}:{x['id']}:{x['date']}:{stage}",
                    f"{kind}: {x['title']}, {verb}{when(days)} ({d:%d.%m.%Y}){money}"))
    return out

def tick(now):
    if not rdzen.can_notify():
        return
    new = [(k, t) for k, t in due_messages(now) if rdzen.once(k)]
    if new:
        rdzen.notify("\n".join(t for _, t in new))
        for k, _ in new:
            rdzen.mark(k)

def action(name, body):
    if name == "done":
        e = rows("SELECT * FROM events WHERE id=?", [int(body["id"])])
        if not e:
            raise ValueError("Nie ma takiego terminu")
        if body.get("next"):
            run("UPDATE events SET date=? WHERE id=?", [iso_date(body["next"]), e[0]["id"]])
        else:
            run("UPDATE events SET done=1 WHERE id=?", [e[0]["id"]])
        return {"ok": True}
    raise ValueError("Nieznana akcja")

def export(name):
    if name != "paragony":
        raise ValueError("Nie znaleziono")
    out = io.StringIO()
    w = csv.writer(out, delimiter=";", lineterminator="\r\n")
    w.writerow(["Data", "Sklep", "Nazwa", "Kwota", "Gwarancja (mies.)", "Notatka"])
    # apostrof przed = + - @: arkusz ma pokazać tekst, a nie wykonać formułę
    safe = lambda s: "'" + s if s[:1] in "=+-@" and s else s
    w.writerows([[r["date"], safe(r["shop"]), safe(r["title"]), f"{r['amount']:.2f}".replace(".", ","), r["warranty"], safe(r["notes"])]
                 for r in rows("SELECT * FROM receipts ORDER BY date")])
    return "\ufeff" + out.getvalue()

if __name__ == "__main__":
    rdzen.start(sys.modules[__name__])
