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

    def check(self, key):
        now = time.monotonic()
        with self.lock:
            calls = self.calls[key]
            while calls and now - calls[0] > self.window:
                calls.popleft()
            if len(calls) >= self.limit:
                raise HTTPException(status_code=429, detail="Too many messages. Please wait a minute.")
            calls.append(now)


chat_limiter = RateLimiter(AppConfig.chat_rate_limit)


def limit_chat(request: Request):
    """FastAPI dependency for the public chat endpoints."""
    chat_limiter.check(request.client.host if request.client else "unknown")
