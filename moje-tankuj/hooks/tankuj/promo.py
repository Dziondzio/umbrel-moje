"""Promocje na paliwo. Lista leży w repozytorium i odświeża się stamtąd, bez aktualizacji aplikacji."""
import json, os, re, time
from datetime import date
from urllib.request import Request, urlopen

URL = "https://raw.githubusercontent.com/Dziondzio/umbrel-moje/main/moje-tankuj/hooks/tankuj/promocje.json"
BUNDLED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "promocje.json")
FUELS = {"Pb95", "Pb98", "ON", "LPG"}
core = None

def parse(raw):
    """Zwraca listę tylko wtedy, gdy cała jest poprawna."""
    d = json.loads(raw)
    date.fromisoformat(d["updated"])
    seen = set()
    for o in d["offers"]:
        for k in ("id", "chain", "color", "how", "until", "need", "notes", "src"):
            if not isinstance(o[k], str):
                raise ValueError(f"Promocja {o.get('id')}: złe pole {k}")
        if o["id"] in seen or not re.fullmatch(r"[a-z0-9-]+", o["id"]) or not re.fullmatch(r"[a-z]+", o["color"]):
            raise ValueError(f"Zły albo powtórzony identyfikator: {o['id']}")
        seen.add(o["id"])
        if o["until"]:
            date.fromisoformat(o["until"])
        if not o["src"].startswith("https://") or o["need"] not in ("", "kdr", "tmobile"):
            raise ValueError(f"Promocja {o['id']}: złe źródło albo warunek")
        if not isinstance(o["limit"], int) or o["limit"] < 0 or not all(isinstance(s, str) for s in o["steps"]):
            raise ValueError(f"Promocja {o['id']}: zły limit albo kroki")
        if not o["tiers"]:
            raise ValueError(f"Promocja {o['id']}: brak rabatu")
        for t in o["tiers"]:
            if not 0 < t["gr"] <= 200 or not set(t["fuels"]) <= FUELS or not isinstance(t["buy"], str):
                raise ValueError(f"Promocja {o['id']}: zły rabat")
    return d

def cached():
    return os.path.join(core.DATA, "promocje.json")

def current():
    """Nowsza z dwóch list: dołączona do aplikacji albo pobrana."""
    best = None
    for p in (BUNDLED, cached()):
        try:
            with open(p, encoding="utf-8") as f:
                d = parse(f.read())
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if not best or d["updated"] >= best["updated"]:
            best = d
    return best or {"updated": "", "offers": []}

def refresh():
    with urlopen(Request(URL, headers={"User-Agent": "Tankuj"}), timeout=20) as r:
        raw = r.read(300_000).decode()
    parse(raw)
    tmp = cached() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(raw)
    os.replace(tmp, cached())

def worker():
    while True:
        try:
            refresh()
            wait = 12 * 3600
        except Exception as e:
            print("Promocje:", e)
            wait = 3600
        time.sleep(wait)
