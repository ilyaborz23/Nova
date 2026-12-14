import json
import threading
import time
import urllib.request

# Exchange rates of the European Central Bank through Frankfurter (free, no key), refreshed twice a day.
RATES_URL = "https://api.frankfurter.dev/v1/latest?base={base}"
REFRESH_SECONDS = 12 * 60 * 60
RETRY_SECONDS = 10 * 60  # after a failed download, try again only later: a chat never waits on it twice in a row

_cache = {}  # base -> (fetched_at, {code: rate} or None)
_lock = threading.Lock()


def _download(base):
    request = urllib.request.Request(RATES_URL.format(base=base), headers={"User-Agent": "Nova"})
    with urllib.request.urlopen(request, timeout=5) as response:
        rates = json.loads(response.read(200_000)).get("rates")
    return {code: float(rate) for code, rate in rates.items()} if isinstance(rates, dict) else None


def get_rate(base, target):
    """How many `target` one `base` is worth, e.g. get_rate("USD", "ILS") = 3.32. None when unknown."""
    if not base or not target:
        return None
    if base == target:
        return 1.0
    now = time.time()
    with _lock:
        fetched_at, rates = _cache.get(base, (0, None))
        fresh = now - fetched_at < (REFRESH_SECONDS if rates else RETRY_SECONDS)
    if not fresh:
        try:
            rates = _download(base) or rates
        except Exception:
            pass  # keep yesterday's rates if there are any
        with _lock:
            _cache[base] = (now, rates)
    return (rates or {}).get(target)


def price_display(business):
    """How the chat shows the catalog's prices: {"currency": "ILS", "rate": 3.32} to show them converted
    (about), or None to show them as they are in the store."""
    store = business.get("currency") or "ILS"
    shown = business.get("display_currency")
    if not shown or shown == store:
        return None
    rate = get_rate(store, shown)
    return {"currency": shown, "rate": rate} if rate else None
