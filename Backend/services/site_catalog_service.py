"""The catalog of any online store, read page by page: the product pages are found through the store's sitemap,
or through the category pages the owner entered (product_page.py then reads each one)."""
import html
import re
import time
import urllib.parse
import zlib
from collections import Counter, defaultdict
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from services.product_page import page_key, product_of_page, quote_url
from services.site_reader import SKIP_EXTENSIONS, _meta_charset, _PageParser, _robots, _site
from services.store_service import CURRENCIES, StoreError
from utils.net_safety import USER_AGENT, FetchError, UnsafeAddressError, fetch

MAX_PAGES = 5000              # product pages read in one import (the same as the most products of a business)
MAX_PAGE_BYTES = 4 * 1024 * 1024
MAX_SITEMAP_BYTES = 30 * 1024 * 1024
MAX_SITEMAPS = 60
MAX_LISTING_PAGES = 150       # pages of the entered categories (?page=2, /page/3 ...)
MAX_ADDRESSES = 5
PARALLEL = 4                  # polite: the store serves its customers at the same time
TIME_BUDGET_SECONDS = 45 * 60
FAILURES_IN_A_ROW = 25        # the store stopped answering (or blocks us): stop, keep what was read
SAMPLES_PER_GROUP = 8
MAX_GROUPS = 25

SKIP_SEGMENTS = {"cart", "checkout", "login", "signin", "register", "account", "my-account", "wishlist", "compare",
                 "compare-products", "wp-admin", "feed", "blog", "contact", "about", "about-us", "support", "jobs",
                 "branches", "search", "tag", "author"}
LANGUAGES = {"he", "iw", "en", "ru", "ar", "fr", "es", "de", "it", "pt"}
PAGE_PARAMS = {"page", "p", "pg", "paged", "pagenum", "pageno", "pagenumber", "pageindex", "offset", "start"}
TRACKING = re.compile(r"^(utm_|promo_|gclid|fbclid|srsltid|ref=|_pos|_sid|_ss)", re.I)

CATEGORY_OR_CSV = ("Enter the address of a category page with products, e.g. myshop.co.il/shoes, "
                   "or upload a CSV file instead.")
NO_PRODUCTS = "Nova could not find products on this site's pages. " + CATEGORY_OR_CSV
NO_SITEMAP = "This store does not publish a list of its pages. " + CATEGORY_OR_CSV
BLOCKED = "The store does not let outside services read its pages. Upload a CSV file instead."
BAD_ADDRESS = "Enter the store's address, e.g. myshop.co.il"


# ---------- addresses ----------

def clean_link(url):
    """The address without advertising parameters (?utm_source=...): the same page has one address."""
    parts = urllib.parse.urlsplit(quote_url(url))
    query = "&".join(q for q in parts.query.split("&") if q and not TRACKING.match(q))
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def _segments(url):
    return [s for s in urllib.parse.unquote(urllib.parse.urlsplit(url).path).lower().split("/") if s]


def _is_home(url):
    return not _segments(url) and not urllib.parse.urlsplit(url).query


def _host(url):
    return _site(urllib.parse.urlsplit(url).hostname)


def _usable(url, site, robots):
    try:
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ("http", "https") or _site(parts.hostname) != site or _is_home(url):
            return False
    except ValueError:
        return False
    return (not SKIP_SEGMENTS.intersection(_segments(url))
            and not parts.path.lower().endswith(SKIP_EXTENSIONS + (".pdf", ".xml"))
            and (not robots or robots.can_fetch(USER_AGENT, url)))


def parse_addresses(text):
    """'myshop.co.il/shoes myshop.co.il/bags' -> full addresses. Raises StoreError."""
    addresses = []
    for word in (text or "").split():
        try:
            url = clean_link(word if re.match(r"^https?://", word, re.I) else "https://" + word)
            host = urllib.parse.urlsplit(url).hostname
        except ValueError:
            raise StoreError(BAD_ADDRESS)
        if not host or "." not in host:
            raise StoreError(BAD_ADDRESS)
        if url not in addresses:
            addresses.append(url)
    if not addresses:
        raise StoreError(BAD_ADDRESS)
    if len({_host(u) for u in addresses}) > 1:
        raise StoreError("All the addresses must be of one store")
    if len(addresses) > MAX_ADDRESSES:
        raise StoreError(f"At most {MAX_ADDRESSES} categories")
    return addresses


# ---------- the sitemap ----------

def _sitemap_text(body):
    if body[:2] == b"\x1f\x8b":  # sitemap.xml.gz; unpacked up to the limit only
        try:
            body = zlib.decompressobj(31).decompress(body, MAX_SITEMAP_BYTES)
        except zlib.error:
            return ""
    return body.decode("utf-8", errors="replace")


def sitemap_links(home, robots, site, beat=lambda: None):
    """Every usable page address in the store's sitemaps, as {address: the sitemap it came from}."""
    base = urllib.parse.urljoin(home, "/")
    queue = list((robots.site_maps() if robots else None) or
                 [base + "sitemap.xml", base + "sitemap_index.xml", base + "wp-sitemap.xml"])
    seen, links, read = set(queue), {}, 0
    while queue and read < MAX_SITEMAPS:
        queue.sort(key=lambda u: not re.search("product|item|מוצר", u, re.I))  # sitemaps of products first
        address = queue.pop(0)
        read += 1
        beat()
        try:
            text = _sitemap_text(fetch(quote_url(address), MAX_SITEMAP_BYTES, timeout=40)[3])
        except Exception:
            continue  # one broken sitemap does not stop the import
        found = [html.unescape(re.sub(r"^<!\[CDATA\[|\]\]>$", "", u.strip())).strip()
                 for u in re.findall(r"<loc>(.*?)</loc>", text, re.S | re.I)]
        if re.search(r"<sitemapindex\b", text[:5000], re.I):
            new = [u for u in dict.fromkeys(found) if u not in seen]
            seen.update(new)
            queue += new
            continue
        for u in found:
            try:
                u = clean_link(u)
            except ValueError:
                continue
            if u not in links and _usable(u, site, robots):
                links[u] = address
    return links


def group_links(links):
    """Pages of one kind have addresses of one shape. {(sitemap, depth, first folder, language): [addresses]}"""
    folders = Counter((sitemap, len(_segments(u)), "".join(_segments(u)[:1])) for u, sitemap in links.items())
    groups = defaultdict(list)
    for u, sitemap in links.items():
        depth, first = len(_segments(u)), "".join(_segments(u)[:1])
        language = first if first in LANGUAGES else ""
        # A folder with few pages (/shoes/nike-1) is not a kind of its own: those go together
        own = depth > 1 and (language or folders[(sitemap, depth, first)] >= 50)
        groups[(sitemap, min(depth, 4), first if own else "*", language)].append(u)
    return groups


def _spread(items, n):
    """n items from the whole length of the list (neighbours in a sitemap are often alike)."""
    return list(items) if len(items) <= n else [items[i * len(items) // n] for i in range(n)]


def _product_pages(reader, links):
    """The addresses of the kinds of pages that hold products: a few pages of each kind are tried first."""
    groups = group_links(links)
    order = sorted(groups, key=lambda g: (not re.search("product|item|מוצר", f"{g[0]} {g[2]}", re.I), -len(groups[g])))
    good = [g for g in order[:MAX_GROUPS] if reader.read(_spread(groups[g], SAMPLES_PER_GROUP))]
    # The same store in several languages: one of them (the one without a language folder, or Hebrew)
    languages = {g[3] for g in good}
    if len(languages) > 1:
        keep = min(languages, key=lambda x: (x != "", x not in ("he", "iw"), x))
        good = [g for g in good if g[3] == keep]
    return [u for g in good for u in groups[g]]


# ---------- category pages ----------

def _links_of(page_url, body, charset, site, robots):
    """The usable links of a page: {address: how many times it is there}."""
    parser = _PageParser()
    parser.feed(_decode(charset, body))
    links = []
    for href in parser.links:
        try:
            link = clean_link(urllib.parse.urljoin(page_url, href.strip()))
        except ValueError:
            continue
        if _usable(link, site, robots):
            links.append(link)
    return Counter(links)


def _is_next_page(url, section):
    """?page=2 or /page/2 of the same category."""
    a, b = urllib.parse.urlsplit(url), urllib.parse.urlsplit(section)
    path, base = (urllib.parse.unquote(p.path).rstrip("/").lower() for p in (a, b))
    extra = set(urllib.parse.parse_qsl(a.query)) - set(urllib.parse.parse_qsl(b.query))
    if path == base:
        return bool(extra) and all(k.lower() in PAGE_PARAMS and v.isdigit() for k, v in extra)
    return not extra and bool(re.fullmatch(re.escape(base) + r"/page[/-]?\d+", path))


def _menu(home_links, sections, site, robots):
    """The links every page of the store has (its menu and footer, often with a few promoted products):
    {address: times}. Seen by comparing the home page with two other pages."""
    others = [u for u in home_links if u not in sections and len(_segments(u)) == 1]
    menu, compared = home_links, 0
    for url in others[::-1][:6]:  # the footer's pages: terms, accessibility ...
        try:
            final, content_type, charset, body = fetch(url, MAX_PAGE_BYTES, timeout=20)
        except Exception:
            continue
        links = _links_of(final, body, charset, site, robots) if content_type == "text/html" else {}
        if links and not _is_home(final):
            menu &= links  # the smaller count of the two
            compared += 1
        if compared == 2:
            break
    return menu if compared else Counter()


def category_links(sections, home_links, site, robots, beat):
    """The addresses on the entered category pages and on their next pages, without the store's menu."""
    menu = _menu(home_links, sections, site, robots)
    links, listing = {}, set()
    queue = [(s, s) for s in sections]
    while queue and len(listing) < MAX_LISTING_PAGES:
        url, section = queue.pop(0)
        if url in listing:
            continue
        listing.add(url)
        beat()
        try:
            final, content_type, charset, body = fetch(url, MAX_PAGE_BYTES, timeout=20)
        except Exception as err:
            if url == section:
                raise StoreError(f"Could not open {urllib.parse.unquote(url)[:200]} ({err})")
            continue
        if content_type != "text/html":
            continue
        for link, times in _links_of(final, body, charset, site, robots).items():
            if _is_next_page(link, section):
                queue.append((link, section))
            elif times > menu[link]:  # a menu product that is also in the category is there once more
                links.setdefault(link)
    return [u for u in links if u not in listing]


# ---------- reading the pages ----------

def _decode(charset, body):
    charset = charset or _meta_charset(body) or "utf-8"
    try:
        return body.decode(charset, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


class _Reader:
    """Reads product pages, a few at a time, and remembers what it found."""

    def __init__(self, site, on_progress):
        self.site, self.on_progress = site, on_progress
        self.products, self.currencies = {}, {}  # by address
        self.seen, self.unread = set(), set()    # addresses tried / not read this time
        self.failures = 0
        self.stopped = False
        self.deadline = time.monotonic() + TIME_BUDGET_SECONDS

    def _page(self, url):
        """(was the page read, its product or None)"""
        for attempt in (1, 2):
            try:
                final, content_type, charset, body = fetch(url, MAX_PAGE_BYTES, timeout=20)
            except FetchError as err:
                if str(err) in ("HTTP 404", "HTTP 410"):
                    return True, None  # the product is gone
                if attempt == 1 and str(err) in ("HTTP 429", "HTTP 503"):
                    time.sleep(5)  # "too many requests": slower
                    continue
                return False, None
            except Exception:
                continue
            if content_type != "text/html" or _host(final) != self.site or _is_home(final):
                return True, None
            return True, product_of_page(url, _decode(charset, body))
        return False, None

    def read(self, urls, total=0):
        """Reads the pages; returns those of them that hold a product."""
        todo = [u for u in urls if u not in self.seen]
        running = {}
        with ThreadPoolExecutor(max_workers=PARALLEL) as pool:
            while todo or running:
                if time.monotonic() > self.deadline or self.failures >= FAILURES_IN_A_ROW:
                    self.stopped = self.stopped or bool(todo)
                    self.unread.update(todo)
                    todo = []
                while todo and len(running) < PARALLEL:
                    url = todo.pop(0)
                    self.seen.add(url)
                    running[pool.submit(self._page, url)] = url
                if not running:
                    break
                for done in wait(running, return_when=FIRST_COMPLETED).done:
                    url = running.pop(done)
                    read, found = done.result()
                    self.failures = 0 if read else self.failures + 1
                    if not read:
                        self.unread.add(url)
                    elif found:
                        self.products[url], self.currencies[url] = found
                self.on_progress(len(self.seen), max(total, len(self.seen)), len(self.products))
        return [u for u in urls if u in self.products]


def _check_size(pages):
    if len(pages) > MAX_PAGES:
        raise StoreError(f"This store has about {len(pages):,} product pages, and Nova keeps up to {MAX_PAGES:,} products. "
                         f"Enter the addresses of the categories you want in the chat (up to {MAX_ADDRESSES}, separated "
                         "by spaces), e.g. myshop.co.il/shoes myshop.co.il/bags")


def read_catalog(text, on_progress=lambda done, total, found: None):
    """The store's products from its pages: {"products", "currency", "unread", "stopped"}.
    `unread`: ids of the pages that did not open this time (their products from the last import should stay).
    `on_progress(done, total, found)` may raise to stop the import. Raises StoreError."""
    addresses = parse_addresses(text)
    try:
        home, _, charset, body = fetch(urllib.parse.urljoin(addresses[0], "/"), MAX_PAGE_BYTES, timeout=20)
    except UnsafeAddressError as err:
        raise StoreError(str(err))
    except FetchError:
        raise StoreError(BLOCKED)
    except Exception:
        raise StoreError("The store did not answer. Check the address and try again.")
    site = _host(home)
    robots = _robots(home)
    reader = _Reader(site, on_progress)

    def beat():
        on_progress(0, 0, 0)

    sections = [u for u in addresses if not _is_home(u)]
    if sections:
        if robots and not all(robots.can_fetch(USER_AGENT, u) for u in sections):
            raise StoreError(BLOCKED)
        pages = category_links(sections, _links_of(home, body, charset, site, robots), site, robots, beat)
    else:
        links = sitemap_links(home, robots, site, beat)
        if not links:
            raise StoreError(NO_SITEMAP)
        pages = _product_pages(reader, links)
    _check_size(pages)
    reader.read(pages, len(reader.seen.union(pages)))

    products = {u: reader.products[u] for u in pages if u in reader.products}
    if not products:
        raise StoreError(BLOCKED if len(reader.unread) * 2 > len(reader.seen) else NO_PRODUCTS)
    currency = Counter(c for c in (reader.currencies[u] for u in products) if c).most_common(1)
    currency = currency[0][0] if currency else None
    for u, p in products.items():  # a price in another currency would be shown as if it were in the store's
        if reader.currencies[u] not in (None, currency):
            p["price"] = p["compare_price"] = None
    titles = Counter(p["title"] for p in products.values())
    for p in products.values():  # several products with one name: the page's title tells them apart
        if titles[p["title"]] > 1:
            p["title"] = p.get("long_title") or p["title"]
    return {
        "products": list({p["external_id"]: p for p in products.values()}.values()),
        "currency": currency if currency in CURRENCIES else None,
        # Also without its parameters: that is how a product page with a canonical address is saved
        "unread": {page_key(a) for u in reader.unread.intersection(pages) for a in (u, u.split("?")[0])},
        "stopped": reader.stopped,
    }
