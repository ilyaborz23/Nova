import html
import json
import re
import http.client
import urllib.parse
from utils.net_safety import FetchError, UnsafeAddressError, fetch

MAX_PAGES = 20          # 250 products a page: up to 5000
MAX_PAGE_BYTES = 20 * 1024 * 1024
CURRENCIES = {"ILS", "USD", "EUR", "GBP"}  # the ones a business can choose in Settings


class StoreError(Exception):
    pass


class NoCatalogError(StoreError):
    """Not Shopify / WooCommerce, or it shares no catalog: its product pages can still be read one by one."""


NO_PRODUCTS = ("Nova found a {platform} site, but it shares no products. If the business offers services, not "
               "products, add them under Business settings (services and prices) or in the Knowledge base: "
               "the bot then answers about them and books appointments.")


def store_address(url):
    """'myshop.co.il/collections/x' -> 'https://myshop.co.il'. Raises StoreError."""
    text = (url or "").strip()
    if not re.match(r"^https?://", text, re.I):
        text = "https://" + text
    parts = urllib.parse.urlsplit(text)
    if not parts.hostname or "." not in parts.hostname:
        raise StoreError("Enter the store's address, e.g. myshop.co.il")
    return f"https://{parts.hostname.lower()}"


def _plain(body_html):
    text = re.sub(r"<(br|/p|/div|/li)\b[^>]*>", "\n", body_html or "", flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", text)).strip()


def shopify_product(store, p):
    """One product of Shopify's public /products.json as Nova's product dict."""
    variants = []
    for v in p.get("variants") or []:
        title = v.get("title") or ""
        variants.append({
            "id": v.get("id"),
            "title": "" if title == "Default Title" else title,  # Shopify's name for "no options"
            "price": v.get("price"),
            "compare_price": v.get("compare_at_price"),
            "available": v.get("available", True),
        })
    priced = [v for v in variants if v["price"] not in (None, "")] or [{}]
    cheapest = min(priced, key=lambda v: float(v.get("price") or 0))
    return {
        "external_id": p.get("id"),
        "title": p.get("title"),
        "description": _plain(p.get("body_html")),
        "category": p.get("product_type") or None,
        "price": cheapest.get("price"),
        "compare_price": cheapest.get("compare_price"),
        "url": f"{store}/products/{p['handle']}" if p.get("handle") else None,
        "images": [i.get("src") for i in p.get("images") or [] if i.get("src")],
        # A single "Default Title" variant is no choice: keep its id (for the cart) without a name
        "variants": variants,
        "in_stock": any(v["available"] for v in variants) if variants else True,
    }


def woocommerce_product(p):
    """One product of WooCommerce's public Store API (/wp-json/wc/store/v1/products) as Nova's product dict.
    Prices come in minor units ("95990" with currency_minor_unit 2 = 959.90)."""
    prices = p.get("prices") or {}
    unit = 10 ** int(prices.get("currency_minor_unit") or 0)

    def money(value):
        try:
            return round(int(value) / unit, 2) if value not in (None, "") else None
        except (TypeError, ValueError):
            return None
    price, regular = money(prices.get("price")), money(prices.get("regular_price"))
    in_stock = bool(p.get("is_in_stock", True)) and bool(p.get("is_purchasable", True))
    # A simple product goes into the cart by its own id; one with sizes/colors is chosen on its page
    simple = p.get("type", "simple") == "simple"
    return {
        "external_id": p.get("id"),
        "title": html.unescape(p.get("name") or ""),
        "description": _plain(p.get("short_description") or p.get("description")),
        "category": html.unescape((p.get("categories") or [{}])[0].get("name") or "") or None,
        "price": price,
        "compare_price": regular if p.get("on_sale") else None,
        "url": p.get("permalink"),
        "images": [i.get("src") for i in p.get("images") or [] if i.get("src")],
        "variants": [{"id": p.get("id"), "title": "", "price": price, "available": in_stock}] if simple else [],
        "in_stock": in_stock,
        "rating": p.get("average_rating") or None,
        "rating_count": p.get("review_count") or None,
    }


def _get_json(url):
    """The JSON at `url`, or None if the store does not answer there with JSON."""
    try:
        _, _, _, body = fetch(url, MAX_PAGE_BYTES, timeout=20)
    except UnsafeAddressError as err:
        raise StoreError(str(err))
    except FetchError:
        return None  # the store answered, but not with an OK status here
    except (TimeoutError, OSError, http.client.HTTPException):
        raise StoreError("The store did not answer. Check the address and try again.")
    try:
        return json.loads(body)
    except ValueError:
        return None


def _shopify(store):
    products = []
    for page in range(1, MAX_PAGES + 1):
        data = _get_json(f"{store}/products.json?limit=250&page={page}")
        items = data.get("products") if isinstance(data, dict) else None
        if not isinstance(items, list):
            return None if page == 1 else products
        products.extend(shopify_product(store, p) for p in items if isinstance(p, dict))
        if len(items) < 250:
            break
    return products


def _woocommerce(store):
    products = []
    for page in range(1, MAX_PAGES * 2 + 1):  # 100 a page
        data = _get_json(f"{store}/wp-json/wc/store/v1/products?per_page=100&page={page}")
        if not isinstance(data, list):
            return None if page == 1 else products
        products.extend(woocommerce_product(p) for p in data if isinstance(p, dict))
        if len(data) < 100:
            break
    return products


def _shopify_currency(store):
    data = _get_json(f"{store}/meta.json")
    return data.get("currency") if isinstance(data, dict) else None


def _woocommerce_currency(store):
    data = _get_json(f"{store}/wp-json/wc/store/v1/products?per_page=1")
    if isinstance(data, list) and data and isinstance(data[0], dict):
        return (data[0].get("prices") or {}).get("currency_code")
    return None


def store_currency(store, platform):
    """The store's currency ("USD"), or None when unknown or not one Nova shows."""
    try:
        code = (_shopify_currency if platform == "shopify" else _woocommerce_currency)(store)
    except StoreError:
        return None
    code = str(code or "").upper()
    return code if code in CURRENCIES else None


def fetch_catalog(url):
    """(store address, platform, products, currency or None) from the store's public catalog:
    Shopify or WooCommerce. Raises NoCatalogError for any other site, StoreError."""
    store = store_address(url)
    for platform, read in (("shopify", _shopify), ("woocommerce", _woocommerce)):
        products = read(store)
        if products is not None:
            if not products:
                raise StoreError(NO_PRODUCTS.format(platform="Shopify" if platform == "shopify" else "WooCommerce"))
            return store, platform, products, store_currency(store, platform)
    # A WordPress site whose store shares no catalog (or a site with no store at all, like a clinic's)
    if isinstance(_get_json(f"{store}/wp-json/"), dict):
        raise NoCatalogError(NO_PRODUCTS.format(platform="WordPress"))
    raise NoCatalogError("Nova could not read this store's catalog automatically (it works with Shopify and "
                     "WooCommerce stores that share it). Upload a CSV file instead.")
