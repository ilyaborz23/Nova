import csv
import io
import json
import logging
import time
import re
import threading
from decimal import Decimal, InvalidOperation
import numpy as np
from services.ai_usage import track_usage
from services.llm_service import LLMService
from utils.dal import DAL

logger = logging.getLogger("nova.products")

# Gemini's free tier embeds 100 texts a minute: an imported catalog takes half, the chats keep the rest
EMBED_BATCH = 50
EMBED_PAUSE = 60

MAX_PRODUCTS = 5000
MAX_IMAGES = 8

# CSV columns: the first name is the one in the template; the others are accepted too
CSV_COLUMNS = {
    "id": ("id", "sku", "מק\"ט", "מקט"),
    "title": ("title", "name", "product", "שם", "שם מוצר"),
    "price": ("price", "מחיר"),
    "compare_price": ("old_price", "compare_price", "compare_at_price", "מחיר קודם", "מחיר לפני הנחה"),
    "category": ("category", "type", "קטגוריה"),
    "description": ("description", "תיאור"),
    "url": ("url", "link", "קישור"),
    "cart_url": ("cart_url", "add_to_cart_url", "קישור לעגלה"),
    "images": ("images", "image", "image_url", "תמונה", "תמונות"),
    "in_stock": ("in_stock", "stock", "available", "במלאי"),
    "rating": ("rating", "דירוג"),
    "rating_count": ("rating_count", "reviews", "ביקורות"),
}
CSV_TEMPLATE = ("id,title,price,old_price,category,description,url,cart_url,images,in_stock,rating,rating_count\n"
                "SKU-1,Down jacket,959.90,1599.90,Jackets,Warm down jacket for strong cold,"
                "https://shop.example.com/products/down-jacket,https://shop.example.com/cart/add?id=1,"
                "https://shop.example.com/img/1.jpg | https://shop.example.com/img/2.jpg,yes,4.9,71\n")


class ProductImportError(Exception):
    pass


def _money(value):
    text = re.sub(r"[^\d.,]", "", str(value or "")).replace(",", "")
    if not text:
        return None
    try:
        amount = Decimal(text)
    except InvalidOperation:
        return None
    return amount if 0 <= amount < Decimal("100000000") else None


def _https_list(value):
    """'a.jpg | b.jpg' or a list -> only https addresses (a picture must never be javascript: or http:)."""
    items = value if isinstance(value, list) else re.split(r"[|\s]+", str(value or ""))
    return [u.strip() for u in items if re.fullmatch(r"https://\S{4,995}", u.strip())][:MAX_IMAGES]


def _yes(value):
    return str(value).strip().lower() not in ("0", "no", "false", "לא", "нет", "out", "sold out")


def clean_product(p):
    """A product dict from any source, checked and cut to the column sizes. None if it has no title."""
    title = re.sub(r"\s+", " ", str(p.get("title") or "")).strip()[:255]
    if not title:
        return None
    url = str(p.get("url") or "").strip()
    cart_url = str(p.get("cart_url") or "").strip()
    variants = [
        {"id": str(v["id"])[:40], "title": str(v.get("title") or "")[:60],
         "price": float(_money(v.get("price")) or 0) or None, "available": bool(v.get("available", True))}
        for v in (p.get("variants") or []) if re.fullmatch(r"\d{1,30}", str(v.get("id") or ""))
    ][:100]
    try:
        rating = float(p["rating"]) if p.get("rating") not in (None, "") else None
        rating = rating if rating is not None and 0 <= rating <= 5 else None
    except (TypeError, ValueError):
        rating = None
    try:
        rating_count = int(float(p["rating_count"])) if p.get("rating_count") not in (None, "") else None
    except (TypeError, ValueError):
        rating_count = None
    price = _money(p.get("price"))
    compare = _money(p.get("compare_price"))
    return {
        "external_id": str(p.get("external_id") or "").strip()[:64] or None,
        "title": title,
        "description": re.sub(r"\s+", " ", str(p.get("description") or "")).strip()[:5000] or None,
        "category": re.sub(r"\s+", " ", str(p.get("category") or "")).strip()[:150] or None,
        "price": price,
        "compare_price": compare if compare and price is not None and compare > price else None,
        "url": url[:1000] if re.fullmatch(r"https?://\S+", url) else None,
        "cart_url": cart_url[:1000] if re.fullmatch(r"https?://\S+", cart_url) else None,
        "images": _https_list(p.get("images")),
        "variants": variants,
        "in_stock": bool(p.get("in_stock", True)),
        "rating": rating,
        "rating_count": rating_count,
    }


def parse_csv(data):
    """The products of an uploaded CSV file (UTF-8; Excel's "CSV UTF-8"). Raises ProductImportError."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ProductImportError('Save the file as "CSV UTF-8" (Excel: File > Save as > CSV UTF-8)')
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    headers = {h.strip().lower(): h for h in (reader.fieldnames or []) if h}
    columns = {key: next((headers[n.lower()] for n in names if n.lower() in headers), None)
               for key, names in CSV_COLUMNS.items()}
    if not columns["title"]:
        raise ProductImportError('The file needs a "title" column (see the template)')
    products = []
    for row in reader:
        value = {key: (row.get(col) or "").strip() if col else "" for key, col in columns.items()}
        product = clean_product({
            **value, "external_id": value["id"], "in_stock": _yes(value["in_stock"]) if value["in_stock"] else True,
        })
        if product:
            products.append(product)
        if len(products) > MAX_PRODUCTS:
            raise ProductImportError(f"At most {MAX_PRODUCTS} products")
    if not products:
        raise ProductImportError("No products found in the file")
    return products


def _product_text(p):
    """What a product's embedding is made of."""
    parts = [p["title"], p.get("category") or "", (p.get("description") or "")[:600]]
    sizes = [v["title"] for v in p.get("variants") or [] if v.get("title")]
    if sizes:
        parts.append("Options: " + ", ".join(sizes[:20]))
    return ". ".join(x for x in parts if x)


class ProductLogic:
    """The business's product catalog."""

    def __init__(self, dal, llm=None):
        self.dal = dal
        self._llm = llm

    @property
    def llm(self):
        if self._llm is None:
            self._llm = LLMService()
        return self._llm

    # ---------- owner ----------

    def summary(self, business_id):
        """{"count": 120, "categories": ["Jackets", ...]} for the bot's instructions."""
        rows = self.dal.get_table(
            "SELECT category, COUNT(*) AS n FROM products WHERE business_id = %s GROUP BY category ORDER BY n DESC",
            (business_id,),
        )
        return {"count": sum(r["n"] for r in rows), "categories": [r["category"] for r in rows if r["category"]][:15]}

    def count(self, business_id):
        return self.dal.get_scalar("SELECT COUNT(*) AS n FROM products WHERE business_id = %s", (business_id,))["n"]

    def list(self, business_id, offset=0, limit=50):
        rows = self.dal.get_table(
            f"SELECT {PUBLIC_COLUMNS}, source FROM products WHERE business_id = %s ORDER BY title, id LIMIT %s OFFSET %s",
            (business_id, limit, offset),
        )
        return {"items": [self.public(r) | {"source": r["source"]} for r in rows], "total": self.count(business_id)}

    def save_store(self, business_id, store, platform, products, currency, keep=()):
        """Saves the catalog read from the business's store and remembers the store. Returns how many were saved."""
        # A store moved to another platform: its old products go
        self.dal.execute("DELETE FROM products WHERE business_id = %s AND source NOT IN ('csv', %s)",
                         (business_id, platform))
        imported = self.replace(business_id, products, platform, keep)
        self.dal.execute("UPDATE businesses SET shop_url = %s, shop_platform = %s, currency = COALESCE(%s, currency) "
                         "WHERE id = %s", (store, platform, currency, business_id))
        return imported

    def replace(self, business_id, products, source, keep_ids=()):
        """Saves the catalog from `source` (csv / shopify / woocommerce / site): products with the same id are
        updated, the source's products that are gone are deleted, except those whose `external_id` is in
        `keep_ids`. Products from the other source stay. Returns how many were saved."""
        if self.dal.get_scalar(
            "SELECT COUNT(*) AS n FROM products WHERE business_id = %s AND source != %s", (business_id, source)
        )["n"] + len(products) > MAX_PRODUCTS:
            raise ProductImportError(f"At most {MAX_PRODUCTS} products")
        with self.dal.transaction():
            keep = []
            for p in products:
                values = (p["title"], p["description"], p["category"], p["price"], p["compare_price"], p["url"],
                          p["cart_url"], json.dumps(p["images"]), json.dumps(p["variants"]), p["in_stock"], p["rating"],
                          p["rating_count"])
                existing = p["external_id"] and self.dal.get_scalar(
                    "SELECT id, title, description, category FROM products "
                    "WHERE business_id = %s AND external_id = %s AND source = %s",
                    (business_id, p["external_id"], source),
                )
                if existing:
                    # The embedding is made again only if the words changed
                    same_text = (existing["title"], existing["description"], existing["category"]) == \
                        (p["title"], p["description"], p["category"])
                    self.dal.execute(
                        "UPDATE products SET title = %s, description = %s, category = %s, price = %s, "
                        "compare_price = %s, url = %s, cart_url = %s, images = %s, variants = %s, in_stock = %s, rating = %s, "
                        f"rating_count = %s{'' if same_text else ', embedding = NULL'} WHERE id = %s",
                        values + (existing["id"],),
                    )
                    keep.append(existing["id"])
                else:
                    keep.append(self.dal.execute(
                        "INSERT INTO products (title, description, category, price, compare_price, url, cart_url, "
                        "images, variants, in_stock, rating, rating_count, business_id, source, external_id) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                        values + (business_id, source, p["external_id"]),
                    ))
            saved = len(keep)
            if keep_ids:
                keep += [r["id"] for r in self.dal.get_table(
                    "SELECT id, external_id FROM products WHERE business_id = %s AND source = %s", (business_id, source)
                ) if r["external_id"] in keep_ids and r["id"] not in keep]
            gone = f" AND id NOT IN ({', '.join(['%s'] * len(keep))})" if keep else ""
            self.dal.execute(
                f"DELETE FROM products WHERE business_id = %s AND source = %s{gone}", (business_id, source, *keep)
            )
        return saved

    def delete(self, business_id, product_id=None):
        """One product, or the whole catalog. The number deleted."""
        if product_id is None:
            return self.dal.execute("DELETE FROM products WHERE business_id = %s", (business_id,))
        return self.dal.execute("DELETE FROM products WHERE id = %s AND business_id = %s", (product_id, business_id))

    def embed_missing(self, business_id, batch=EMBED_BATCH, pause=EMBED_PAUSE):
        """Makes the embeddings the catalog lacks (after an import). Products are found by words until then.
        Slowly: `batch` products a minute, so the chats keep part of Gemini's per-minute limit."""
        with track_usage(self.dal, business_id, "catalog"):
            first = True
            while True:
                rows = self.dal.get_table(
                    "SELECT id, title, description, category, variants FROM products "
                    "WHERE business_id = %s AND embedding IS NULL LIMIT %s",
                    (business_id, batch),
                )
                if not rows:
                    return
                if not first:
                    time.sleep(pause)
                first = False
                for r in rows:
                    r["variants"] = json.loads(r["variants"] or "[]")
                vectors = self.llm.embed([_product_text(r) for r in rows], "RETRIEVAL_DOCUMENT", retry_wait=20)
                self.dal.execute_many(
                    "UPDATE products SET embedding = %s WHERE id = %s",
                    [(vectors[i].tobytes(), r["id"]) for i, r in enumerate(rows)],
                )

    # ---------- the bot and the chat ----------

    def search(self, business_id, query, max_price=None, category=None, limit=8):
        """The products closest to `query` (in stock first). By meaning when the catalog has embeddings,
        otherwise by the words of the query."""
        with track_usage(self.dal, business_id, "product_search"):
            rows = self.dal.get_table(
                "SELECT id, title, description, category, price, in_stock, embedding FROM products WHERE business_id = %s",
                (business_id,),
            )
            if max_price is not None:
                rows = [r for r in rows if r["price"] is None or float(r["price"]) <= float(max_price)]
            if category:
                same = [r for r in rows if (r["category"] or "").strip().lower() == category.strip().lower()]
                rows = same or rows
            if not rows:
                return []
            query = (query or "").strip()
            with_vectors = [r for r in rows if r["embedding"]]
            if query and with_vectors:
                matrix = np.vstack([np.frombuffer(r["embedding"], dtype=np.float32) for r in with_vectors])
                try:
                    scores = matrix @ self.llm.embed([query], "RETRIEVAL_QUERY")[0]
                except Exception:
                    logger.warning("Product search by words: the embedding call failed", exc_info=True)
                    scores = None
            else:
                scores = None
            if scores is not None:
                ranked = [with_vectors[i] for i in np.argsort(scores)[::-1]]
                ranked += [r for r in rows if not r["embedding"]]
            else:
                words = [w for w in re.findall(r"\w+", query.lower()) if len(w) > 1]

                def score(r):
                    text = f"{r['title']} {r['category'] or ''} {r['description'] or ''}".lower()
                    return sum(text.count(w) * (3 if w in r["title"].lower() else 1) for w in words)
                ranked = sorted(rows, key=score, reverse=True)
            ranked = [r for r in ranked if r["in_stock"]] + [r for r in ranked if not r["in_stock"]]
            return self.get_many(business_id, [r["id"] for r in ranked[:limit]])

    def get_many(self, business_id, ids):
        """Products of this business by id, in the order of `ids` (unknown ids are skipped)."""
        ids = [int(i) for i in ids if str(i).isdigit()][:20]
        if not ids:
            return []
        placeholders = ", ".join(["%s"] * len(ids))
        rows = self.dal.get_table(
            f"SELECT {PUBLIC_COLUMNS} FROM products WHERE business_id = %s AND id IN ({placeholders})",
            (business_id, *ids),
        )
        by_id = {r["id"]: self.public(r) for r in rows}
        return [by_id[i] for i in dict.fromkeys(ids) if i in by_id]

    def similar(self, business_id, product_id, limit=4):
        """Products like this one: closest in meaning, the same category first."""
        rows = self.dal.get_table(
            "SELECT id, category, in_stock, embedding FROM products WHERE business_id = %s", (business_id,)
        )
        this = next((r for r in rows if r["id"] == product_id), None)
        if not this:
            return None
        others = [r for r in rows if r["id"] != product_id and r["in_stock"]]
        if this["embedding"]:
            vector = np.frombuffer(this["embedding"], dtype=np.float32)
            score = {r["id"]: float(np.frombuffer(r["embedding"], dtype=np.float32) @ vector)
                     for r in others if r["embedding"]}
        else:
            score = {}
        others.sort(key=lambda r: (r["category"] == this["category"], score.get(r["id"], 0)), reverse=True)
        return self.get_many(business_id, [r["id"] for r in others[:limit]])

    @staticmethod
    def public(r):
        """A product as the chat shows it."""
        def number(value):
            return float(value) if value is not None else None
        return {
            "id": r["id"],
            "title": r["title"],
            "description": (r["description"] or "")[:400] or None,
            "category": r["category"],
            "price": number(r["price"]),
            "compare_price": number(r["compare_price"]),
            "url": r["url"],
            "cart_url": r["cart_url"],
            "images": json.loads(r["images"] or "[]"),
            "variants": json.loads(r["variants"] or "[]"),
            "in_stock": bool(r["in_stock"]),
            "rating": number(r["rating"]),
            "rating_count": r["rating_count"],
        }


PUBLIC_COLUMNS = ("id, title, description, category, price, compare_price, url, cart_url, images, variants, in_stock, "
                  "rating, rating_count")


def embed_in_background(business_id):
    """Embeddings take a Gemini call per 100 products: made after the import answered."""
    def run():
        dal = DAL(pooled=False)
        try:
            ProductLogic(dal).embed_missing(business_id)
        except Exception:
            logger.exception("Could not embed the products of business %s", business_id)
        finally:
            dal.close()
    threading.Thread(target=run, daemon=True, name=f"embed-products-{business_id}").start()
