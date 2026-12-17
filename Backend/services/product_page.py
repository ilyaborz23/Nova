"""The product described on a store's page.

Stores describe each product for Google inside its page (schema.org data in JSON-LD, or Open Graph tags):
name, price, pictures, stock. Nova reads that data; nothing is guessed from the page's text."""
import hashlib
import html
import json
import re
import urllib.parse
from services.site_reader import _site
from services.store_service import _plain


def quote_url(url):
    """Hebrew / Russian addresses must be percent-encoded, or the request fails."""
    return urllib.parse.quote(url.split("#")[0].strip(), safe=":/?&=%+@!$'()*,;~[]")


def page_key(url):
    """A product's id in Nova: its page's address (store numbers are missing or repeat on many sites)."""
    parts = urllib.parse.urlsplit(url)
    path = urllib.parse.unquote(parts.path).rstrip("/").lower()
    return hashlib.sha1(f"{_site(parts.hostname)}{path}?{parts.query}".encode()).hexdigest()


def _number(value):
    """1299, "1,299.00", "1.299,00 ₪" -> 1299.0; None for anything else (and for 0: "ask for the price")."""
    text = re.sub(r"[^\d.,]", "", str(value if value is not None else "")).strip(".,")
    if re.search(r",\d{1,2}$", text):  # a decimal comma
        text = text.replace(".", "").replace(",", ".")
    try:
        return float(text.replace(",", "")) or None
    except ValueError:
        return None


def _list(value):
    return value if isinstance(value, list) else [] if value is None else [value]


def _dicts(value):
    return [v for v in _list(value) if isinstance(v, dict)]


def _text(value):
    """A schema.org text, also when it comes as a list or {"name": ...}."""
    value = (_list(value) or [None])[0]
    if isinstance(value, dict):
        value = value.get("name") or value.get("@value")
    return re.sub(r"\s+", " ", _plain(str(value))).strip() if isinstance(value, (str, int, float)) else ""


def _is(node, *types):
    kinds = _list(node.get("@type")) if isinstance(node, dict) else []
    return any(re.split("[/:#]", str(k))[-1] in types for k in kinds)


def _nodes(page):
    """The top-level schema.org objects of the page (broken blocks are skipped)."""
    nodes = []
    for block in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page, re.I | re.S):
        block = re.sub(r"<!--|-->|(//\s*)?<!\[CDATA\[|(//\s*)?\]\]>", "", block).strip().rstrip(";")
        try:
            data = json.loads(block, strict=False)
        except (ValueError, RecursionError):
            continue
        for item in _dicts(data):
            nodes += _dicts(item["@graph"]) if "@graph" in item else [item]
    return nodes + [n["mainEntity"] for n in nodes if _is(n.get("mainEntity"), "Product", "ProductGroup")]


def _offer(product):
    """(price, price before the sale, currency, in stock) of a product's offers: the cheapest one."""
    offers = _dicts(product.get("offers"))
    offers += [inner for o in offers for inner in _dicts(o.get("offers"))]
    best, old, currency, stock = None, None, None, []
    for o in offers:
        price, before, code = _number(o.get("price")) or _number(o.get("lowPrice")), None, o.get("priceCurrency")
        for spec in _dicts(o.get("priceSpecification")):
            code = code or spec.get("priceCurrency")
            if re.search("ListPrice|Strikethrough|RegularPrice|MSRP", str(spec.get("priceType") or "")):
                before = _number(spec.get("price"))
            else:
                price = price or _number(spec.get("price"))
        if o.get("availability"):
            stock.append(not re.search("OutOfStock|SoldOut|Discontinued", str(o["availability"]), re.I))
        if price and (best is None or price < best):
            best, old = price, before
        currency = currency or code
    return best, old, _currency(currency), any(stock) if stock else True


def _currency(code):
    code = str(code or "").strip().upper()
    return {"NIS": "ILS", "₪": "ILS"}.get(code, code) or None


def _images(value, page_url):
    found = []
    for item in _list(value):
        if isinstance(item, dict):
            item = (_list(item.get("url") or item.get("contentUrl")) or [None])[0]
        if isinstance(item, str) and item.strip():
            link = quote_url(urllib.parse.urljoin(page_url, html.unescape(item.strip())))
            found.append(re.sub(r"^http://", "https://", link))
    return list(dict.fromkeys(found))


def _breadcrumbs(nodes):
    """["Home", "Audio", "Headphones", "JBL 520"], or []."""
    for node in nodes:
        crumbs = node if _is(node, "BreadcrumbList") else node.get("breadcrumb")
        items = _dicts(crumbs.get("itemListElement")) if isinstance(crumbs, dict) else []
        items.sort(key=lambda i: _number(i.get("position")) or 0)
        names = [n for n in (_text(i.get("name")) or _text(i.get("item")) for i in items) if n]
        if names:
            return names
    return []


def _breadcrumb_category(nodes, title):
    """The last breadcrumb before the product itself: "Headphones"."""
    names = _breadcrumbs(nodes)
    if len(names) > 2 or (names and names[-1].lower() == title.lower()):
        names.pop()  # the product itself
    return names[-1] if len(names) > 1 else None  # the first one is the home page


def _longer_name(title, page_title):
    """The page's title if it is the product's name with more in it ("3D printer" -> "3D printer Creality K2")."""
    return page_title if page_title.lower().startswith(title.lower() + " ") else title


def _meta(page):
    """The page's <meta> tags: {"og:title": ...}."""
    tags = {}
    for tag in re.findall(r"<meta\b[^>]*>", page, re.I):
        attrs = {k.lower(): html.unescape(a or b) for k, a, b in
                 re.findall(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""", tag)}
        key = (attrs.get("property") or attrs.get("name") or "").lower()
        if key and attrs.get("content"):
            tags.setdefault(key, attrs["content"].strip())
    return tags


def _main_product(url, products, page_title):
    """The product the page is about, or None when it just lists several (a category)."""
    def names(items):
        return {_text(p["name"]).lower() for p in items}

    if len(names(products)) > 1:
        # A product with its "you may also like" next to it, or a category
        same_page = [p for p in products if isinstance(p.get("url"), str)
                     and page_key(urllib.parse.urljoin(url, p["url"])) == page_key(url)]
        same_title = [p for p in products if page_title.lower().startswith(_text(p["name"]).lower())]
        for choice in ([p for p in products if _is(p, "ProductGroup")], same_page, same_title):
            if len(names(choice)) == 1:
                products = choice
                break
        else:
            return None
    return max(products, key=lambda p: (bool(p.get("offers")), len(p)), default=None)


def _canonical(url, page):
    """The page's own "canonical" address when it is the same page without extras (/shoes/nike?from=menu ->
    /nike), else `url`: some stores put one wrong canonical address on every page."""
    tag = re.search(r"<link\b[^>]*rel=[\"']?canonical\b[^>]*>", page, re.I)
    href = tag and re.search(r"href=[\"']([^\"']+)", tag.group(0), re.I)
    if not href:
        return url
    own, other = urllib.parse.urlsplit(url), None
    try:
        link = quote_url(urllib.parse.urljoin(url, html.unescape(href.group(1))))
        other = urllib.parse.urlsplit(link)
    except ValueError:
        return url

    def last(parts):
        return urllib.parse.unquote(parts.path).rstrip("/").rsplit("/", 1)[-1].lower()
    same = last(own) and last(own) == last(other) and _site(own.hostname) == _site(other.hostname)
    if not same or other.scheme not in ("http", "https"):
        return url
    # /product.php?id=5 with the canonical /product.php would make all products one
    script = re.search(r"\.(php|aspx?|jsp|cfm|html?)$", other.path, re.I)
    return url if script and own.query != other.query else link


def product_of_page(url, page):
    """(product dict, currency) of a product page, or None: a category, an article, or a page without the data."""
    nodes, meta = _nodes(page), _meta(page)
    products = [n for n in nodes if _is(n, "Product", "ProductGroup") and _text(n.get("name"))]
    if products:
        main = _main_product(url, products, meta.get("og:title") or "")
        found = _from_schema(url, main, nodes, meta) if main else None
    else:
        found = _from_meta(url, nodes, meta)
    if not found:
        return None
    product, currency = found
    url = _canonical(url, page)
    return {**product, "external_id": page_key(url), "url": url}, currency


def _from_schema(url, main, nodes, meta):
    # Some stores call every product by its kind ("3D printer") and keep the model for the breadcrumbs
    title = _longer_name(_text(main["name"]), "".join(_breadcrumbs(nodes)[-1:]))
    page_title = _plain(meta.get("og:title"))
    store = _plain(meta.get("og:site_name"))
    page_title = re.sub(r"\s+[|–—-]\s+" + re.escape(store) + r"\s*$", "", page_title) if store else page_title
    variants = _dicts(main.get("hasVariant"))
    price, old, currency, in_stock = _offer(main)
    if variants and not price:
        offers = [_offer(v) for v in variants]
        price, old, currency, _ = min(offers, key=lambda o: o[0] or float("inf"))
        in_stock = any(o[3] for o in offers)
    category = re.split(r"\s*[>/|]\s*", _text(main.get("category")))[-1]
    if not category or category.isdigit():
        category = _breadcrumb_category(nodes, title)
    description, brand = _text(main.get("description")) or _plain(meta.get("og:description")), _text(main.get("brand"))
    if brand and brand.lower() not in f"{title} {description}".lower():
        description = f"{description} ({brand})".strip()
    # Out of 5 in Nova; a store that rates out of 10 or 100 says so in bestRating
    rating = (_dicts(main.get("aggregateRating")) or [{}])[0]
    score, best = _number(rating.get("ratingValue")), _number(rating.get("bestRating")) or 5
    count = _number(rating.get("reviewCount")) or _number(rating.get("ratingCount"))
    images = (_images(main.get("image"), url) or _images([i for v in variants for i in _list(v.get("image"))], url)
              or _images(meta.get("og:image"), url))
    return {
        "title": title, "long_title": _longer_name(title, page_title), "description": description,
        "category": category, "price": price, "compare_price": old,
        "images": images, "in_stock": in_stock,
        "rating": round(score / best * 5, 1) if score and count else None, "rating_count": count,
    }, currency


def _from_meta(url, nodes, meta):
    """Open Graph's product tags (Facebook's catalog uses them)."""
    price = _number(meta.get("product:price:amount") or meta.get("og:price:amount"))
    title = _plain(meta.get("og:title"))
    if not price or not title:
        return None
    stock = meta.get("product:availability") or meta.get("og:availability") or ""
    return {
        "title": title, "description": _plain(meta.get("og:description")),
        "category": _breadcrumb_category(nodes, title), "price": price, "images": _images(meta.get("og:image"), url),
        "in_stock": not re.search("out|oos", stock, re.I),
    }, _currency(meta.get("product:price:currency") or meta.get("og:price:currency"))
