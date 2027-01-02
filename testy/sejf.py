"""python testy/sejf.py"""
import io
from datetime import date, datetime
from wspolne import add, app

s, r, sent = app("moje-domowy-sejf/hooks/sejf")
T = date(2027, 1, 2)
assert s.nth(date(2026, 10, 31), 1, "month", 4) == date(2027, 2, 28)
assert s.nth(date(2026, 10, 31), 1, "month", 5) == date(2027, 3, 31)
assert s.add_months(date(2024, 2, 29), 24) == date(2026, 2, 28)

add(r, "events", kind="smieci", title="Papier", date="2026-12-20", every=2, unit="week", remind="1")
piec = add(r, "events", kind="przeglad", title="Piec", date="2026-12-28", every=1, unit="year", remind="30,7")
add(r, "events", kind="inne", title="Paszport", date="2027-01-05", remind="7,30")
add(r, "events", kind="inne", title="Bez przypomnień", date="2027-01-02", remind="")
add(r, "events", kind="smieci", title="Bio", dates="2026-12-01,2027-01-20", remind="1")
pralka = add(r, "receipts", date="2025-02-01", shop="Sklep", title="Pralka", amount="1 899,00", warranty=24, remind="30,7")
add(r, "receipts", date="2020-01-01", shop="Stara gwarancja", warranty=24, remind="30")
assert r.rows("SELECT amount FROM receipts WHERE id=?", [pralka])[0]["amount"] == 1899
line = [(x["date"], x["title"]) for x in s.timeline(T)]
assert line[0] == ("2026-12-28", "Piec") and ("2027-01-03", "Papier") in line and ("2027-02-01", "Pralka") in line
assert not any(t in ("Stara gwarancja",) for _, t in line) and ("2026-12-01", "Bio") not in line

# rano: bez śmieci, bo te idą wieczorem; drugi raz już nic
s.tick(datetime(2027, 1, 2, 8)); assert sent == []
s.tick(datetime(2027, 1, 2, 9)); assert len(sent) == 1 and "Papier" not in sent[0]
for part in ("Piec, po terminie od 5 dni", "Paszport, za 3 dni", "Pralka, kończy się za 30 dni"): assert part in sent[0], sent
s.tick(datetime(2027, 1, 2, 18)); assert len(sent) == 2 and "Papier, jutro" in sent[1]
s.tick(datetime(2027, 1, 2, 22)); assert len(sent) == 2
s.tick(datetime(2027, 1, 25, 9)); assert "Pralka, kończy się za 7 dni" in sent[-1]

# nieudana wysyłka ma się powtórzyć
add(r, "events", kind="inne", title="Nowy", date="2027-02-03", remind="7")
def broken(*a): raise ValueError("sieć")
ok, r.notify = r.notify, broken
try: s.tick(datetime(2027, 2, 1, 9)); assert 0
except ValueError: pass
n = len(sent); r.notify = ok
s.tick(datetime(2027, 2, 1, 9)); assert len(sent) == n + 1

s.action("done", {"id": piec, "next": "2028-01-02"})
assert r.rows("SELECT date,done FROM events WHERE id=?", [piec])[0] == {"date": "2028-01-02", "done": 0}
s.action("done", {"id": piec}); assert all(x["title"] != "Piec" for x in s.timeline(T))

# kopia i przywrócenie; tokeny nie trafiają do kopii, ustawienia zostają
r.setting("tg_token", "1:tajne")
pid = r.add_photo({"kind": "receipts", "ref_id": pralka, "data": "data:image/jpeg;base64,/9j/2Q=="})
with r.full_backup() as f: raw = f.read()
assert b"tajne" not in raw
r.run("DELETE FROM receipts"); r.cleanup()
r.restore(io.BytesIO(raw), len(raw))
assert len(r.rows("SELECT * FROM receipts")) == 2 and r.photo_bytes(pid) and r.setting("tg_token") == "1:tajne"
try: r.restore(io.BytesIO(b"abc"), 3); assert 0
except ValueError: pass
assert "Pralka" in s.export("paragony")
print("OK")
