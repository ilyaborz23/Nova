import hashlib
import json
import random
import ipaddress
import time
from collections import defaultdict, deque
from threading import Lock
from fastapi import HTTPException, Request
from utils.app_config import AppConfig
from utils.dal import DAL


class RateLimiter:
    """Allows `limit` calls per `window` seconds per key (local or shared via MySQL).

    The public chat is open to anyone, and every message costs a Gemini call,
    so one visitor must not be able to flood it.
    """

    def __init__(self, limit, window=60, *, scope=None):
        self.scope = scope
        self.limit = limit
        self.window = window
        self.calls = defaultdict(deque)
        self.lock = Lock()

    def check(self, key, message="Too many messages. Please wait a minute.", count=True):
        """429 if `key` used up its calls; else counts this call (unless count=False: see record)."""
        if AppConfig.shared_rate_limits and self.scope:
            return self._shared(key, message, count)
        now = time.monotonic()
        with self.lock:
            calls = self.calls[key]
            while calls and now - calls[0] > self.window:
                calls.popleft()
            if len(calls) >= self.limit:
                raise HTTPException(status_code=429, detail=message)
            if count:
                calls.append(now)

    def record(self, key):
        """Counts one call, e.g. only the failed ones."""
        if AppConfig.shared_rate_limits and self.scope:
            return self._shared(key, None, True)
        with self.lock:
            self.calls[key].append(time.monotonic())

    def _shared(self, key, message, count):
        bucket = hashlib.sha256(json.dumps([self.scope, key]).encode()).digest()
        # Callers can already hold a pooled connection. Avoid waiting on that same pool.
        dal = DAL(pooled=False)
        try:
            with dal.transaction():
                dal.execute("INSERT INTO rate_limits VALUES (%s, JSON_ARRAY(), 0) "
                            "ON DUPLICATE KEY UPDATE hits = hits", (bucket,))
                row = dal.get_scalar("SELECT hits, UNIX_TIMESTAMP(NOW(6)) AS ts FROM rate_limits "
                                     "WHERE bucket = %s FOR UPDATE", (bucket,))
                now = float(row["ts"])
                hits = [t for t in json.loads(row["hits"]) if now - t <= self.window]
                if message is not None and len(hits) >= self.limit:
                    raise HTTPException(status_code=429, detail=message)
                if count:
                    hits.append(now)
                    dal.execute("UPDATE rate_limits SET hits = %s, expires_at = %s WHERE bucket = %s",
                                (json.dumps(hits[-self.limit:]), now + self.window, bucket))
            if random.randrange(100) == 0:
                dal.execute("DELETE FROM rate_limits WHERE expires_at < UNIX_TIMESTAMP(NOW(6)) LIMIT 200")
        finally:
            dal.close()


chat_limiter = RateLimiter(AppConfig.chat_rate_limit, scope="rate_limit.chat_limiter")
# Login: password tries per visitor (IP), and wrong two-factor codes per owner
login_limiter = RateLimiter(10, window=60, scope="rate_limit.login_limiter")
code_limiter = RateLimiter(5, window=300, scope="rate_limit.code_limiter")


def client_ip(request: Request):
    """The visitor's address, used as the rate-limit key. Behind trusted proxies (Railway's edge) the real
    visitor is TRUSTED_PROXY_COUNT entries from the end of X-Forwarded-For: each trusted proxy appends the
    address it saw, so the last entries are ours and cannot be faked, while anything the visitor put in
    front can. With the header missing or too short (the request did not come through the proxies), with an
    unparsable value, or with TRUSTED_PROXY_COUNT=0, the direct connection's address is used instead."""
    direct = request.client.host if request.client else "unknown"
    count = AppConfig.trusted_proxy_count
    if count:
        chain = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if len(chain) >= count:
            candidate = chain[-count]
            try:
                ipaddress.ip_address(candidate)  # ignore a malformed / spoofed non-IP value
                return candidate
            except ValueError:
                pass
    return direct


def limit_chat(request: Request):
    """FastAPI dependency for the public chat endpoints."""
    chat_limiter.check(client_ip(request))


def limit_login(request: Request):
    """FastAPI dependency for register and login: slows down password guessing."""
    login_limiter.check(client_ip(request), "Too many attempts. Please wait a minute.")
