import re
import time
import urllib.parse
import urllib.robotparser
from collections import Counter
from html.parser import HTMLParser
from utils.net_safety import USER_AGENT, UnsafeAddressError, fetch
from utils.text_tools import extract_text

MAX_PAGES = 15
MAX_PDFS = 3
MAX_PAGE_BYTES = 1_500_000
MAX_PDF_BYTES = 5_000_000
TIME_BUDGET_SECONDS = 45

# Pages that usually hold what the assistant needs come first (words in the address, in he / en / ru)
USEFUL_WORDS = [
    "price", "pricing", "service", "treatment", "menu", "about", "contact", "faq", "question", "hour", "book",
    "appointment", "policy", "team", "location",
    "מחיר", "שירות", "טיפול", "אודות", "צור-קשר", "צרו-קשר", "קשר", "שאלות", "שעות", "תור", "מדיניות", "מחירון",
    "цен", "услуг", "о-нас", "контакт", "вопрос", "запис",
]
SKIP_EXTENSIONS = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".css", ".js", ".ico", ".mp4", ".mp3",
                   ".zip", ".doc", ".docx", ".xls", ".xlsx", ".woff", ".woff2")
SKIP_WORDS = ("cart", "checkout", "login", "signin", "account", "wp-admin", "feed", "privacy", "terms",
              "accessibility", "נגישות", "תקנון")


class SiteReadError(Exception):
    pass


class _PageParser(HTMLParser):
    """Visible text (one block per line), the title, the meta description and the links of one HTML page."""

    SKIP = {"script", "style", "noscript", "svg", "template", "iframe", "canvas"}
    BLOCKS = {"p", "div", "li", "br", "tr", "section", "article", "header", "footer", "td", "th", "table",
              "ul", "ol", "address", "h1", "h2", "h3", "h4", "h5", "h6", "dt", "dd", "form", "main", "nav"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.links = [], []
        self.title, self.description = "", ""
        self._skip, self._in_title = 0, False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in self.SKIP:
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])
        elif tag == "meta" and (attrs.get("name") or "").lower() == "description":
            self.description = (attrs.get("content") or "").strip()
        # A new line between blocks, a space between inline tags ("<a>Home</a><a>Prices</a>")
        self.parts.append("\n" if tag in self.BLOCKS else " ")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False
        self.parts.append("\n" if tag in self.BLOCKS else " ")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.parts.append(data)

    def text(self):
        lines = (re.sub(r"\s+", " ", line).strip() for line in "".join(self.parts).split("\n"))
        return "\n".join(line for line in lines if line)


def normalize_url(url):
    """'bella.co.il' -> 'https://bella.co.il/'. Raises SiteReadError for something that is not a web address."""
    url = (url or "").strip()
    if not url:
        raise SiteReadError("Enter your website address")
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    parts = urllib.parse.urlsplit(url)
    if not parts.hostname or "." not in parts.hostname or len(url) > 500:
        raise SiteReadError("This does not look like a website address, e.g. bella.co.il")
    return urllib.parse.urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path or "/", parts.query, ""))


def _site(host):
    return (host or "").lower().removeprefix("www.")


def _score(url):
    path = urllib.parse.unquote(urllib.parse.urlsplit(url).path).lower()
    return sum(word in path for word in USEFUL_WORDS) * 10 - path.count("/")


def read_site(url, on_progress=None, max_pages=MAX_PAGES, time_budget=TIME_BUDGET_SECONDS, max_pdfs=MAX_PDFS):
    """Reads the business's site. Returns {"url", "host", "pages": [{"url", "title", "text"}]}.
    `on_progress(pages_read)` is called after every page. Raises SiteReadError with a message for the owner.
    A quick look (the sign-up preview) reads fewer pages in less time and no PDFs."""
    url = normalize_url(url)
    started = time.monotonic()
    try:
        final_url, content_type, charset, body = fetch(url, MAX_PAGE_BYTES)
    except UnsafeAddressError as err:
        raise SiteReadError(str(err))
    except Exception as err:
        raise SiteReadError(f"Could not open {url}: {getattr(err, 'reason', None) or getattr(err, 'code', None) or err}")
    if content_type != "text/html":
        raise SiteReadError("This address is not a web page")

    site = _site(urllib.parse.urlsplit(final_url).hostname)
    robots = _robots(final_url)
    pages, queue, seen, pdfs = [], [], {final_url.split("#")[0]}, []

    read = set()  # final addresses after redirects: "/about" and "/about/" are one page

    def add_page(page_url, raw, charset):
        if page_url in read:
            return
        read.add(page_url)
        seen.add(page_url)
        parser = _PageParser()
        parser.feed(raw.decode(charset or _meta_charset(raw) or "utf-8", errors="replace"))
        text = "\n".join(t for t in [parser.description, parser.text()] if t)
        if text:
            pages.append({"url": page_url, "title": re.sub(r"\s+", " ", parser.title).strip(), "text": text})
        for href in parser.links:
            # Hebrew / Russian addresses (/מחירון) must be percent-encoded, or the request fails
            link = urllib.parse.quote(urllib.parse.urljoin(page_url, href.strip()).split("#")[0],
                                      safe=":/?&=%+@!$'()*,;~")
            parts = urllib.parse.urlsplit(link)
            path = urllib.parse.unquote(parts.path).lower()
            if (parts.scheme not in ("http", "https") or _site(parts.hostname) != site or link in seen
                    or any(w in path for w in SKIP_WORDS)):
                continue
            seen.add(link)
            if path.endswith(".pdf"):
                pdfs.append(link)
            elif not path.endswith(SKIP_EXTENSIONS):
                queue.append(link)
        if on_progress:
            on_progress(len(pages))

    add_page(final_url, body, charset)
    while queue and len(pages) < max_pages and time.monotonic() - started < time_budget:
        queue.sort(key=_score, reverse=True)
        link = queue.pop(0)
        if robots and not robots.can_fetch(USER_AGENT, link):
            continue
        try:
            page_url, content_type, charset, body = fetch(link, MAX_PAGE_BYTES)
        except Exception:
            continue  # one broken page does not stop the import
        if content_type == "text/html" and _site(urllib.parse.urlsplit(page_url).hostname) == site:
            add_page(page_url, body, charset)

    for link in sorted(pdfs, key=_score, reverse=True)[:max_pdfs]:
        if time.monotonic() - started > time_budget or (robots and not robots.can_fetch(USER_AGENT, link)):
            break
        try:
            _, _, _, body = fetch(link, MAX_PDF_BYTES)
            text = extract_text("file.pdf", body).strip()
        except Exception:
            continue
        if text:
            pages.append({"url": link, "title": urllib.parse.unquote(link.rsplit("/", 1)[-1]), "text": text})

    _remove_repeated_lines(pages)
    if sum(len(p["text"]) for p in pages) < 200:
        raise SiteReadError("Almost no text was found on the site (it may be built only with scripts or images). "
                            "Fill in the details by hand or upload your price list.")
    return {"url": final_url, "host": site, "pages": pages}


def _remove_repeated_lines(pages):
    """The menu and the footer are on every page: keep them only on the first one."""
    if len(pages) < 3:
        return
    counts = Counter(line for p in pages for line in set(p["text"].split("\n")))
    repeated = {line for line, n in counts.items() if n >= max(3, len(pages) // 2)}
    for page in pages[1:]:
        page["text"] = "\n".join(line for line in page["text"].split("\n") if line not in repeated)
    pages[:] = [pages[0]] + [p for p in pages[1:] if p["text"].strip()]


def _meta_charset(raw):
    match = re.search(rb'<meta[^>]+charset=["\']?([\w-]+)', raw[:4000], re.I)
    return match.group(1).decode() if match else None


def _robots(site_url):
    """The site's robots.txt rules, or None (no file / not readable = allowed)."""
    parts = urllib.parse.urlsplit(site_url)
    try:
        _, content_type, charset, body = fetch(f"{parts.scheme}://{parts.netloc}/robots.txt", 200_000, timeout=5)
    except Exception:
        return None
    if content_type != "text/plain":
        return None
    parser = urllib.robotparser.RobotFileParser()
    parser.parse(body.decode(charset or "utf-8", errors="replace").splitlines())
    return parser
