"""Products of any online store, read from its pages (a made-up store instead of the network)."""
import gzip
import json
import pytest
from logic import store_import_logic
from logic.product_logic import ProductLogic, clean_product
from logic.store_import_logic import StoreImportBusyError, StoreImportLogic
from services import site_catalog_service, site_reader
from services.product_page import product_of_page
from services.site_catalog_service import parse_addresses, read_catalog
from services.store_service import StoreError
from utils.net_safety import FetchError


def ld(*objects):
    return "".join(f'<script type="application/ld+json">{json.dumps(o)}</script>' for o in objects)


def product(name, price=100, **more):
    return {"@context": "https://schema.org", "@type": "Product", "name": name,
            "offers": {"@type": "Offer", "price": price, "priceCurrency": "ILS"}, **more}


def links(*paths):
    return "".join(f'<a href="{p}">x</a>' for p in paths)


def sitemap(*paths):
    return "<urlset>" + "".join(f"<url><loc>https://shop.example{p}</loc></url>" for p in paths) + "</urlset>"


@pytest.fixture
def store(monkeypatch):
    """{path: page html, or an error status}: the pages of https://shop.example"""
    pages = {"/": links("/terms", "/about-shop")}

    def fetch(url, max_bytes, timeout=10, max_redirects=5):
        page = pages.get(url.removeprefix("https://shop.example") or "/", 404)
        if isinstance(page, int):
            raise FetchError(f"HTTP {page}")
        kind = "text/plain" if url.endswith("robots.txt") else "text/html"
        return url, kind, "utf-8", page if isinstance(page, bytes) else page.encode()
    monkeypatch.setattr(site_catalog_service, "fetch", fetch)
    monkeypatch.setattr(site_reader, "fetch", fetch)
    monkeypatch.setattr(site_catalog_service.time, "sleep", lambda seconds: None)
    return pages


# ---------- one page ----------

def test_product_page():
    page = ld({}, {"@type": "BreadcrumbList", "itemListElement": [
        {"position": 1, "name": "Home"}, {"position": 2, "item": {"name": "Mixers"}}, {"position": 3, "name": "Mixer 5L"}]},
        product("Mixer 5L", "1,299.00", image=["/1.jpg", {"url": "//cdn.example/2.jpg"}], brand={"name": "Kenwood"},
                description="Strong &amp; quiet", aggregateRating={"ratingValue": 9, "bestRating": 10, "reviewCount": "12"}))
    found, currency = product_of_page("https://shop.example/mixer", page)
    p = clean_product(found)
    assert (p["title"], float(p["price"]), currency) == ("Mixer 5L", 1299.0, "ILS")
    assert p["category"] == "Mixers" and p["description"] == "Strong & quiet (Kenwood)"
    assert p["images"] == ["https://shop.example/1.jpg", "https://cdn.example/2.jpg"]
    assert (p["rating"], p["rating_count"], p["in_stock"]) == (4.5, 12, True)


def test_offers_of_every_shape():
    def read(offers):
        found, currency = product_of_page("https://shop.example/x", ld(product("X") | {"offers": offers}))
        return found["price"], found["compare_price"], found["in_stock"], currency
    assert read({"@type": "AggregateOffer", "lowPrice": "79,90", "priceCurrency": "eur"}) == (79.9, None, True, "EUR")
    assert read([{"price": 50, "availability": "https://schema.org/OutOfStock"},
                 {"price": 40, "priceCurrency": "NIS", "availability": "InStock"}]) == (40, None, True, "ILS")
    assert read({"availability": "http://schema.org/SoldOut", "priceSpecification": [
        {"price": 80, "priceCurrency": "ILS"}, {"price": 120, "priceType": "https://schema.org/ListPrice"}]}) \
        == (80, 120, False, "ILS")
    assert read({"price": 0, "priceCurrency": "ILS"})[0] is None  # "ask for the price"


def test_graph_groups_and_open_graph():
    group = {"@type": "ProductGroup", "name": "Shirt", "hasVariant": [product("Shirt S", 60), product("Shirt M", 55)]}
    found, _ = product_of_page("https://shop.example/shirt", ld({"@graph": [{"@type": "WebPage"}, group]}))
    assert (found["title"], found["price"]) == ("Shirt", 55)
    meta = ('<meta property="og:title" content="Lamp"><meta property="product:price:amount" content="45.5">'
            '<meta property="product:price:currency" content="USD"><meta property="og:image" content="https://s.example/l.jpg">')
    found, currency = product_of_page("https://shop.example/lamp", meta)
    assert (found["title"], found["price"], currency) == ("Lamp", 45.5, "USD")


def test_a_list_of_products_is_not_a_product():
    assert product_of_page("https://shop.example/all", ld(product("A"), product("B"))) is None
    assert product_of_page("https://shop.example/about", "<p>About us, from 100 ILS</p>") is None
    assert product_of_page("https://shop.example/x", '<script type="application/ld+json">{broken</script>') is None
    # ... but a product with "you may also like" is
    found, _ = product_of_page("https://shop.example/a", ld(product("A", url="/a"), product("B", url="/b")))
    assert found["title"] == "A"


def test_the_model_from_the_breadcrumbs():
    crumbs = {"@type": "BreadcrumbList", "itemListElement": [
        {"position": 1, "name": "Home"}, {"position": 2, "name": "Printers"}, {"position": 3, "name": "Printer K2 Pro"}]}
    found, _ = product_of_page("https://shop.example/k2", ld(crumbs, product("Printer")))
    assert (found["title"], found["category"]) == ("Printer K2 Pro", "Printers")


def test_canonical_address():
    def address(url, canonical):
        page = f'<link rel="canonical" href="{canonical}">' + ld(product("X"))
        return product_of_page(url, page)[0]["url"]
    assert address("https://shop.example/a/x?from=menu", "/x") == "https://shop.example/x"
    assert address("https://shop.example/x", "https://shop.example/") == "https://shop.example/x"
    assert address("https://shop.example/item.php?id=5", "/item.php") == "https://shop.example/item.php?id=5"


# ---------- the whole store ----------

def test_store_through_its_sitemap(store):
    store["/robots.txt"] = "User-agent: *\nDisallow: /products/secret\nSitemap: https://shop.example/map.xml"
    store["/map.xml"] = ("<sitemapindex><loc>https://shop.example/pages.xml</loc>"
                         "<loc>https://shop.example/goods.xml.gz</loc></sitemapindex>")
    store["/pages.xml"] = sitemap("/", "/returns", "/cart")
    names = [f"/products/p{i}" for i in range(30)]
    store["/goods.xml.gz"] = gzip.compress(
        sitemap(*names, "/products/secret", "/products/dollars", "/products/כד").encode())
    store.update({n: ld(product(f"Product {n}", 10 + i)) for i, n in enumerate(names)})
    store["/products/secret"] = ld(product("Secret"))
    store["/products/dollars"] = ld(product("Dollars") | {"offers": {"price": 9, "priceCurrency": "USD"}})
    store["/products/%D7%9B%D7%93"] = ld(product("כד"))
    store["/products/p7"] = 404
    store["/products/p8"] = 500
    catalog = read_catalog("shop.example")
    found = {p["title"]: p for p in catalog["products"]}
    assert len(found) == 30 and "Secret" not in found and "כד" in found
    assert catalog["currency"] == "ILS" and found["Dollars"]["price"] is None
    assert len(catalog["unread"]) == 1 and not catalog["stopped"]  # p8 only: p7 is gone for good


def test_store_through_category_pages(store):
    menu = links("/terms", "/about-shop", "/shoes", "/bags", "/promo-watch")
    store["/"] = store["/terms"] = store["/about-shop"] = menu
    store["/shoes"] = menu + links("/nike", "/adidas?utm_source=x", "/shoes?page=2")
    store["/shoes?page=2"] = menu + links("/puma", "/shoes?page=1", "/promo-watch")
    store["/bags"] = menu + links("/backpack")
    for name in ("nike", "adidas", "puma", "backpack", "promo-watch"):
        store[f"/{name}"] = ld(product(name))
    assert {p["title"] for p in read_catalog("shop.example/shoes")["products"]} == {"nike", "adidas", "puma", "promo-watch"}
    assert {p["title"] for p in read_catalog("shop.example/bags")["products"]} == {"backpack"}


def test_errors_for_the_owner(store, monkeypatch):
    with pytest.raises(StoreError, match="category page"):
        read_catalog("shop.example")  # no sitemap
    store["/sitemap.xml"] = sitemap("/returns")
    store["/returns"] = "<p>Returns</p>"
    with pytest.raises(StoreError, match="could not find products"):
        read_catalog("shop.example")
    store["/sitemap.xml"] = sitemap("/a/1", "/a/2", "/a/3")
    store.update({f"/a/{i}": ld(product(f"P{i}")) for i in (1, 2, 3)})
    monkeypatch.setattr(site_catalog_service, "MAX_PAGES", 2)
    with pytest.raises(StoreError, match="about 3 product pages"):
        read_catalog("shop.example")
    for bad in ("", "shop", "a.example/x b.example/y"):
        with pytest.raises(StoreError):
            parse_addresses(bad)


# ---------- the background job ----------

def start(dal, business, monkeypatch, catalog):
    """Runs the job at once, with `catalog` (a dict, or an error) instead of reading a store."""
    def read(url, progress):
        progress(1, 2, 1)
        if isinstance(catalog, Exception):
            raise catalog
        return catalog
    monkeypatch.setattr(store_import_logic, "read_catalog", read)
    monkeypatch.setattr(store_import_logic, "embed_in_background", lambda business_id: None)
    monkeypatch.setattr(store_import_logic._executor, "submit", lambda run, *args: run(*args))
    return StoreImportLogic(dal).start(business["id"], "shop.example")


def catalog_of(*ids, unread=()):
    return {"products": [{"external_id": i, "title": f"Product {i}", "price": 5} for i in ids],
            "currency": "USD", "unread": set(unread), "stopped": False}


def test_import_job(dal, business, monkeypatch):
    job = start(dal, business, monkeypatch, catalog_of("a", "b", "c"))
    assert job["status"] == "done" and job["result"]["imported"] == 3
    saved = dal.get_scalar("SELECT shop_url, shop_platform, currency FROM businesses WHERE id = %s", (business["id"],))
    assert saved == {"shop_url": "https://shop.example", "shop_platform": "site", "currency": "USD"}
    # "b" did not open this time and stays; "c" is gone from the store
    job = start(dal, business, monkeypatch, catalog_of("a", unread={"b"}))
    assert job["result"]["imported"] == 1 and job["result"]["unread"] == 1
    assert {p["title"] for p in ProductLogic(dal).list(business["id"])["items"]} == {"Product a", "Product b"}


def test_failed_import_keeps_the_products(dal, business, monkeypatch):
    start(dal, business, monkeypatch, catalog_of("a"))
    job = start(dal, business, monkeypatch, StoreError("The store did not answer."))
    assert (job["status"], job["error"]) == ("failed", "The store did not answer.")
    assert ProductLogic(dal).count(business["id"]) == 1


def test_one_import_at_a_time_and_stop(dal, business, monkeypatch):
    waiting = []
    monkeypatch.setattr(store_import_logic._executor, "submit", lambda run, *args: waiting.append((run, args)))
    monkeypatch.setattr(store_import_logic, "read_catalog", lambda url, progress: pytest.fail("stopped before"))
    logic = StoreImportLogic(dal)
    assert logic.start(business["id"], "shop.example")["status"] == "running"
    with pytest.raises(StoreImportBusyError):
        logic.start(business["id"], "shop.example")
    logic.cancel(business["id"])
    run, args = waiting[0]
    run(*args)
    assert logic.latest(business["id"])["status"] == "cancelled"
    # A server restart in the middle: the job reports nothing any more
    logic.start(business["id"], "shop.example")
    dal.execute("UPDATE store_imports SET updated_at = NOW() - INTERVAL 10 MINUTE WHERE business_id = %s", (business["id"],))
    assert logic.latest(business["id"])["status"] == "failed"
