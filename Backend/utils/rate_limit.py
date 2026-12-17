import ipaddress
import time
from collections import defaultdict, deque
from threading import Lock
from fastapi import HTTPException, Request
from utils.app_config import AppConfig


class RateLimiter:
    """Allows `limit` calls per `window` seconds per key (in memory, one server process).

    The public chat is open to anyone, and every message costs a Gemini call,
    so one visitor must not be able to flood it.
    """

    def __init__(self, limit, window=60):
        self.limit = limit
        self.window = window
        self.calls = defaultdict(deque)
        self.lock = Lock()

    def check(self, key, message="Too many messages. Please wait a minute.", count=True):
        """429 if `key` used up its calls; else counts this call (unless count=False: see record)."""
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
        with self.lock:
            self.calls[key].append(time.monotonic())


chat_limiter = RateLimiter(AppConfig.chat_rate_limit)
# Login: password tries per visitor (IP), and wrong two-factor codes per owner
login_limiter = RateLimiter(10, window=60)
code_limiter = RateLimiter(5, window=300)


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
