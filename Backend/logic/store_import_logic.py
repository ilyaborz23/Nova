import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from logic.product_logic import ProductImportError, ProductLogic, clean_product, embed_in_background
from services.site_catalog_service import NO_PRODUCTS, parse_addresses, read_catalog
from services.store_service import StoreError
from utils.dal import DAL

logger = logging.getLogger("nova.store_import")

# Reading a store page by page takes minutes (mostly waiting for the store): it runs here while the browser
# polls the status
_executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="store-import")

STALE_MINUTES = 5  # a running import that reported nothing for this long was cut by a server restart
REPORT_SECONDS = 2


class StoreImportBusyError(Exception):
    pass


class ImportCancelled(Exception):
    pass


class StoreImportLogic:
    """Products of a store that shares no catalog, read from its product pages in the background."""

    def __init__(self, dal):
        self.dal = dal

    def latest(self, business_id):
        job = self.dal.get_scalar(
            "SELECT id, url, status, pages_done, pages_total, found, result, error, created_at, finished_at, "
            "TIMESTAMPDIFF(MINUTE, updated_at, NOW()) AS quiet_minutes "
            "FROM store_imports WHERE business_id = %s ORDER BY id DESC LIMIT 1",
            (business_id,),
        )
        if not job:
            return None
        if job["status"] == "running" and job["quiet_minutes"] >= STALE_MINUTES:
            self._finish(job["id"], "failed", error="The import was interrupted. Please try again.")
            return self.latest(business_id)
        job["result"] = json.loads(job["result"]) if job["result"] else None
        del job["quiet_minutes"]
        return job

    def check_free(self, business_id):
        current = self.latest(business_id)
        if current and current["status"] == "running":
            raise StoreImportBusyError()

    def start(self, business_id, url, no_products=None):
        """Queues an import and returns it. `no_products`: what to say if the pages hold no products either.
        Raises StoreError (bad address) or StoreImportBusyError."""
        self.check_free(business_id)
        url = " ".join(parse_addresses(url))
        if len(url) > 1000:
            raise StoreError("The addresses are too long. Enter fewer categories.")
        job_id = self.dal.execute("INSERT INTO store_imports (business_id, url) VALUES (%s, %s)", (business_id, url))
        _executor.submit(_run, job_id, business_id, url, no_products)
        return self.latest(business_id)

    def cancel(self, business_id):
        self.dal.execute("UPDATE store_imports SET status = 'cancelled', finished_at = NOW() "
                         "WHERE business_id = %s AND status = 'running'", (business_id,))

    # ---------- used by the background job ----------

    def _finish(self, job_id, status, result=None, error=None):
        self.dal.execute(
            "UPDATE store_imports SET status = %s, result = %s, error = %s, finished_at = NOW() "
            "WHERE id = %s AND status = 'running'",
            (status, json.dumps(result) if result else None, (error or "")[:500] or None, job_id),
        )

    def _check_running(self, job_id):
        job = self.dal.get_scalar("SELECT status FROM store_imports WHERE id = %s", (job_id,))
        if not job or job["status"] != "running":  # stopped by the owner, or the business was deleted
            raise ImportCancelled()

    def run(self, job_id, business_id, url):
        reported = None

        def progress(done, total, found):
            nonlocal reported
            if reported is not None and time.monotonic() - reported < REPORT_SECONDS:
                return
            reported = time.monotonic()
            self._check_running(job_id)
            self.dal.execute(
                "UPDATE store_imports SET pages_done = %s, pages_total = %s, found = %s, updated_at = NOW() "
                "WHERE id = %s", (done, total, found, job_id),
            )

        catalog = read_catalog(url, progress)
        products = [p for p in map(clean_product, catalog["products"]) if p]
        self._check_running(job_id)
        imported = ProductLogic(self.dal).save_store(
            business_id, url, "site", products, catalog["currency"], keep=catalog["unread"])
        return {"imported": imported, "unread": len(catalog["unread"]), "stopped": catalog["stopped"],
                "currency": catalog["currency"]}


def _run(job_id, business_id, url, no_products=None):
    dal = None
    try:
        dal = DAL(pooled=False)  # minutes of work: do not hold a pooled connection
        logic = StoreImportLogic(dal)
        try:
            logic._check_running(job_id)
            logic._finish(job_id, "done", result=logic.run(job_id, business_id, url))
            embed_in_background(business_id)
        except ImportCancelled:
            logger.info("Store import %s was stopped", job_id)
        except (StoreError, ProductImportError) as err:
            error = str(err)
            logic._finish(job_id, "failed", error=no_products if no_products and error == NO_PRODUCTS else error)
        except Exception:
            logger.exception("Store import %s failed", job_id)
            logic._finish(job_id, "failed", error="Something went wrong while reading the store. Please try again.")
    except Exception:
        logger.exception("Store import %s could not run", job_id)
    finally:
        if dal:
            dal.close()
