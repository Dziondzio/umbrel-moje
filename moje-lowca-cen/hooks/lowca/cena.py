"""Pobieranie strony produktu i odczyt ceny z danych, które sklepy wystawiają dla wyszukiwarek."""
import ipaddress, json, re, socket, zlib
from html import unescape
from html.parser import HTMLParser
from urllib.error import HTTPError
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

# Program przedstawia się wprost. Sklepów, które nie wpuszczają programów, nie obchodzimy.
AGENT = "LowcaCen/1.0 (prywatny monitor cen)"
LIMIT = 8_000_000
NUMBER = re.compile(r"\d[\d\s\u00a0\u202f.,']*")

def tidy(text):
    """Pierwszy adres z wklejonego tekstu, bez znaczników śledzących."""
    m = re.search(r"https?://[^\s<>\"]+", str(text))
    if not m:
        raise ValueError("Wklej pełny link, zaczynający się od https://")
    u = urlsplit(m[0])
    query = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
             if not re.match(r"utm_|gclid|fbclid|msclkid|gad_|srsltid", k)]
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(query), ""))

def guard(url):
    """Tylko publiczne adresy, żeby wklejony link nie czytał urządzeń w domowej sieci."""
    u = urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("Zły link")
    try:
        found = socket.getaddrinfo(u.hostname, u.port or 443, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        raise ValueError("Nie ma takiej strony albo nie działa internet")
    if not all(ipaddress.ip_address(a[4][0].split("%")[0]).is_global for a in found):
        raise ValueError("Link prowadzi do sieci domowej")

class Redirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        guard(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def fetch(url):
    guard(url)
    req = Request(url, headers={"User-Agent": AGENT, "Accept": "text/html,application/xhtml+xml",
                                "Accept-Language": "pl-PL,pl;q=0.9", "Accept-Encoding": "gzip"})
    try:
        with build_opener(Redirects).open(req, timeout=25) as r:
            raw, final = r.read(LIMIT), r.geturl()
            if r.headers.get("Content-Encoding") == "gzip":
                raw = zlib.decompressobj(31).decompress(raw, LIMIT)
            charset = r.headers.get_content_charset()
    except HTTPError as e:
        if e.code in (404, 410):
            raise ValueError("Strona produktu już nie istnieje")
        if e.code in (401, 403, 429, 503):
            raise ValueError("Ten sklep nie wpuszcza programów. Cenę wpiszesz ręcznie")
        raise ValueError(f"Sklep odpowiedział błędem {e.code}")
    except ValueError:
        raise
    except Exception:
        raise ValueError("Sklep nie odpowiada")
    m = re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", raw[:4096])
    for enc in (charset, m and m[1].decode(), "utf-8"):
        try:
            return raw.decode(enc), final
        except (LookupError, UnicodeDecodeError, TypeError):
            pass
    return raw.decode("utf-8", "replace"), final

def money(v):
    """„1 899,00 zł”, „1,899.00”, 1899.0 → 1899.0; 0 gdy to nie cena."""
    if isinstance(v, bool) or v is None:
        return 0
    if isinstance(v, (int, float)):
        return round(float(v), 2) if 0 < v < 1e8 else 0
    m = NUMBER.search(str(v))
    if not m:
        return 0
    s = re.sub(r"[\s\u00a0\u202f']", "", m[0]).rstrip(".,")
    last = max(s.rfind(","), s.rfind("."))
    # ostatni separator dzieli grosze, chyba że stoją za nim dokładnie trzy cyfry (1.899)
    if last >= 0 and (len(s) - last - 1 != 3 or s.startswith("0")):
        s = re.sub(r"[.,]", "", s[:last]) + "." + s[last + 1:]
    else:
        s = re.sub(r"[.,]", "", s)
    n = round(float(s), 2)
    return n if 0 < n < 1e8 else 0

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta, self.props, self.ld, self.title = {}, {}, [], ""
        self.grab = self.buf = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        prop = a.get("itemprop")
        if tag == "meta":
            k = (a.get("property") or a.get("name") or "").lower()
            if k and a.get("content"):
                self.meta.setdefault(k, a["content"])
        if prop in ("price", "lowPrice", "priceCurrency", "availability", "name"):
            v = a.get("content") or a.get("href")
            if v:
                self.props.setdefault(prop, v)
            elif tag not in ("meta", "link") and self.grab is None and prop not in self.props:
                self.grab, self.buf = (tag, prop), []
        if tag == "script" and "ld+json" in (a.get("type") or ""):
            self.grab, self.buf = ("script", "ld"), []
        elif tag == "title" and not self.title and self.grab is None:
            self.grab, self.buf = ("title", "title"), []

    def handle_data(self, data):
        if self.grab:
            self.buf.append(data)

    def handle_endtag(self, tag):
        if self.grab and tag == self.grab[0]:
            kind, text = self.grab[1], "".join(self.buf).strip()
            self.grab = None
            if kind == "ld":
                self.ld.append(text)
            elif kind == "title":
                self.title = text
            elif text:
                self.props.setdefault(kind, text)

def walk(x):
    if isinstance(x, list):
        for i in x:
            yield from walk(i)
    elif isinstance(x, dict):
        yield x
        for k, v in x.items():
            # polecane i podobne produkty mają własne ceny, więc ich nie czytamy
            if k not in ("isRelatedTo", "isSimilarTo", "isAccessoryOrSparePartFor", "itemListElement", "review"):
                yield from walk(v)

def kind(x, *names):
    t = x.get("@type")
    return any(str(i).split("/")[-1] in names for i in (t if isinstance(t, list) else [t]))

def same(a, b):
    return bool(a) and urlsplit(str(a)).path.rstrip("/") == urlsplit(b).path.rstrip("/")

def listed(x):
    return [i for i in (x if isinstance(x, list) else [x]) if isinstance(i, dict)]

def offer_prices(offers, url):
    """[(cena, waluta, dostępny, czy oferta dotyczy tego adresu)]. Nie zaglądamy głębiej, bo w ofercie
    bywają zagnieżdżone inne kwoty: dostawa, przedłużona gwarancja, rata."""
    out = []
    for o in listed(offers):
        # cena przekreślona i najniższa z 30 dni to nie jest cena zakupu
        spec = [s for s in listed(o.get("priceSpecification")) if not re.search(r"ListPrice|Strikethrough|SRP", str(s.get("priceType", "")))]
        p = money(o.get("price")) or money(o.get("lowPrice")) or next((money(s.get("price")) for s in spec if money(s.get("price"))), 0)
        if p:
            cur = o.get("priceCurrency") or next((s.get("priceCurrency") for s in spec if s.get("priceCurrency")), "")
            out.append((p, cur, not re.search(r"OutOfStock|SoldOut|Discontinued", str(o.get("availability", ""))), same(o.get("url"), url)))
        else:
            out += offer_prices(o.get("offers"), url)
    return out

def first(x):
    while isinstance(x, list):
        x = x[0] if x else ""
    return (x.get("url") or x.get("contentUrl") or "") if isinstance(x, dict) else x or ""

def read(html, url):
    """{name, price, currency, image, stock} ze strony produktu."""
    page = Page()
    try:
        page.feed(html)
    except AssertionError:  # uszkodzony HTML: zostaje to, co już odczytano
        pass
    m, out = page.meta, {"price": 0, "currency": "", "stock": True, "name": "", "image": ""}
    found = []
    for raw in page.ld:
        try:
            data = json.loads(raw, strict=False)
        except ValueError:
            continue
        for x in walk(data):
            if kind(x, "Product", "ProductGroup", "IndividualProduct", "Vehicle", "Book", "VideoGame"):
                own = same(x.get("url") or x.get("@id"), url)
                found += [(not (o[3] or own), not o[2], o, x) for o in offer_prices(x.get("offers"), url)]
    if found:
        # najpierw oferta z adresem tej strony (inny rozmiar lub kolor ma własny), potem pierwszy produkt na stronie
        mine = [f for f in found if not f[0]] or [f for f in found if f[3] is found[0][3]]
        _, _, best, x = min(mine, key=lambda f: (f[1], f[2][0]))
        out.update(price=best[0], currency=best[1], stock=best[2], name=str(x.get("name") or ""), image=str(first(x.get("image"))))
    if not out["price"]:
        out["price"] = money(m.get("product:sale_price:amount")) or money(m.get("product:price:amount")) or money(m.get("og:price:amount")) \
            or money(page.props.get("price")) or money(page.props.get("lowPrice"))
        out["currency"] = m.get("product:price:currency") or m.get("og:price:currency") or page.props.get("priceCurrency") or ""
        out["stock"] = not re.search(r"OutOfStock|SoldOut|oos\b", m.get("product:availability", "") + page.props.get("availability", ""))
    if not out["price"] and re.search(r"(^|\.)amazon\.", urlsplit(url).hostname or ""):
        # Amazon nie podaje ceny w danych strukturalnych; bierzemy ją z głównego bloku ceny
        box = re.search(r'id="corePrice(?:Display)?_[^>]*>(.{0,6000})', html, re.S)
        p = box and re.search(r'class="a-offscreen">\s*([^<]+)<', box[1]) or re.search(r'"priceAmount":\s*([\d.]+)', html)
        out["price"], out["currency"] = money(unescape(p[1])) if p else 0, "PLN" if ".pl" in url else ""
    book = re.search(r"empik\.com/.*,p(\d+),", url)
    if not out["price"] and book:
        # Empik trzyma cenę w danych strony: cena wyjściowa i, jeśli jest, cena po rabacie
        o = re.search(r'"offerId":"[^"]*p%s:[^"]*","originalPrice":"([\d.]+)"(?:,"appliedDiscount":\{[^{}]*?"price":"([\d.]+)")?' % book[1], html)
        if o:
            out["price"], out["currency"] = money(o[2] or o[1]), "PLN"
    out["name"] = re.sub(r"\s+", " ", unescape(out["name"] or m.get("og:title") or page.props.get("name") or page.title)).strip()[:200]
    image = urljoin(url, unescape(out["image"] or m.get("og:image") or ""))
    out["image"] = image if image.startswith("https://") else ""
    out["currency"] = (str(out["currency"]).upper() or "PLN")[:3]
    return out

def check(url):
    html, final = fetch(url)
    out = read(html, final)
    if not out["price"]:
        raise ValueError("Nie widzę ceny na tej stronie. Sprawdź, czy link prowadzi do jednego produktu")
    return out
