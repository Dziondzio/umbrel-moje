"""python testy/promo.py"""
import json, os, sys, tempfile, types
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent.parent / "moje-tankuj/hooks/tankuj"))
import promo

promo.core = types.SimpleNamespace(DATA=tempfile.mkdtemp())
base = promo.parse(Path(promo.BUNDLED).read_text(encoding="utf-8"))
assert promo.current() == base and base["offers"]
put = lambda d: Path(promo.cached()).write_text(d if isinstance(d, str) else json.dumps(d), encoding="utf-8")
put({**base, "updated": "2000-01-01", "offers": []}); assert promo.current() == base
put({**base, "updated": "2999-01-01", "offers": []}); assert promo.current()["offers"] == []
put("{zepsuty"); assert promo.current() == base
for k, v in (("src", "javascript:alert(1)"), ("until", "jutro"), ("need", "x"), ("color", 'a"b'), ("limit", -1), ("tiers", []), ("tiers", [{"gr": 20, "fuels": ["Woda"], "buy": ""}])):
    try: promo.parse(json.dumps({**base, "offers": [{**base["offers"][0], k: v}]}))
    except ValueError: continue
    assert 0, k
print("OK")
