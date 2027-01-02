"""python testy/lowca.py"""
from datetime import datetime
from wspolne import add, app

s, r, sent = app("moje-lowca-cen/hooks/lowca")
c = s.cena
assert [c.money(x) for x in ("1 899,00 zł", "1,899.00", "1.899", "249,99", 12, "1\u00a0299\u00a0zł", "brak", None)] == [1899, 1899, 1899, 249.99, 12, 1299, 0, 0]
assert c.tidy("Zobacz: https://x.pl/a?id=5&utm_source=b#c fajne") == "https://x.pl/a?id=5"
for bad in ("http://192.168.1.1/", "http://127.0.0.1:8000/", "http://[::1]/", "file:///etc/passwd"):
    try: c.guard(bad); assert 0, bad
    except ValueError: pass

ld = '<script type="application/ld+json">%s</script>'
U = "https://x.pl/tel-czarny"
# inny wariant jest tańszy, a w ofercie siedzi kwota za dodatkową gwarancję
page = ld % '''{"@type":"ProductGroup","name":"Telefon","hasVariant":[
 {"@type":"Product","name":"Biały","offers":{"@type":"Offer","price":900,"url":"/tel-bialy"}},
 {"@type":"Product","name":"Czarny","image":["/c.jpg"],"offers":{"@type":"Offer","price":"1049.00","priceCurrency":"PLN","url":"/tel-czarny","addOn":{"@type":"Offer","price":60}}}]}'''
got = c.read(page, U)
assert (got["price"], got["name"], got["image"]) == (1049, "Czarny", "https://x.pl/c.jpg"), got
got = c.read(ld % '{"@graph":[{"@type":"Product","name":"A","offers":{"@type":"AggregateOffer","lowPrice":"10,50","offerCount":3}},{"@type":"Product","name":"B","offers":{"price":1}}]}', U)
assert (got["price"], got["name"]) == (10.5, "A")
got = c.read('<title>T &amp; X</title><meta property="product:price:amount" content="99.90"><meta property="product:price:currency" content="EUR">', U)
assert (got["price"], got["currency"], got["name"]) == (99.9, "EUR", "T & X")
assert c.read('<b itemprop="price">1 234,50 zł</b>', U)["price"] == 1234.5
assert c.read(ld % "{zepsuty" + "<p>nic", U)["price"] == 0

# powiadomienia
price = [100.0]
c.check = lambda url: {"price": price[0], "currency": "PLN", "stock": True, "name": "N", "image": ""}
def go(pid, *ps):
    for p in ps: price[0] = float(p); s.check(pid)
a = add(r, "products", url=U, name="Cel", target="80")
go(a, 100, 90); assert not sent
go(a, 79); assert len(sent) == 1 and "Cena docelowa" in sent[0] and "79,00 zł zamiast 90,00 zł (−12%)" in sent[0], sent
go(a, 79, 79); assert len(sent) == 1
go(a, 75); assert len(sent) == 2
go(a, 120, 110); assert len(sent) == 2
assert [x["price"] for x in r.rows("SELECT price FROM prices WHERE product_id=?", [a])] == [100, 90, 79, 75, 120, 110]
b = add(r, "products", url=U, name="Każda")
go(b, 50, 49); assert len(sent) == 3 and "Obniżka" in sent[2]
# nieudana wysyłka powtarza się przy następnym sprawdzeniu
def broken(*x): raise ValueError("sieć")
ok, r.notify = r.notify, broken
go(b, 40); r.notify = ok; go(b, 40); assert len(sent) == 4 and "40,00 zł zamiast 49,00 zł" in sent[3]
# błąd sklepu nie rusza historii, a po czterech z rzędu jest jedna wiadomość
c.check = broken
for _ in range(6):
    try: s.check(b); assert 0
    except ValueError: pass
assert len(sent) == 5 and s.product(b)["fails"] == 6 and len(r.rows("SELECT * FROM prices WHERE product_id=?", [b])) == 3
r.run("DELETE FROM products WHERE id=?", [b]); assert not r.rows("SELECT * FROM prices WHERE product_id=?", [b])

# pory sprawdzania
assert s.slot(datetime(2027, 1, 2, 7)) == "2027-01-01 20" and s.slot(datetime(2027, 1, 2, 8)) == "2027-01-02 08" and s.slot(datetime(2027, 1, 2, 23)) == "2027-01-02 20"
runs = []; s.check_all = lambda: runs.append(1)
for h in (8, 9, 19, 20, 21): s.tick(datetime(2027, 1, 2, h))
assert len(runs) == 2
print("OK")
