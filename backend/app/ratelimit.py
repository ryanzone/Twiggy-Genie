"""How often one caller may use the open or costly routes.

Counts live in memory, which is enough for one server; a restart forgets them.
"""

import time
from collections import deque

from fastapi import Depends, HTTPException, Request

# Calls allowed in one minute.
SIGN_UPS = 60  # per address; generous, because test runs make many users quickly
LOGINS = 10  # per address: slows down password guessing
CHATS = 20  # per user: every message costs AI quota
SPEECH = 10  # per user: each recording costs Whisper quota
WINDOW = 60  # seconds


class RateLimiter:
    def __init__(self):
        self.calls: dict[tuple, deque] = {}

    def check(self, key: tuple, limit: int) -> None:
        """Count one call, or refuse it with 429 if the last minute is full."""
        now = time.monotonic()
        recent = self.calls.setdefault(key, deque())
        while recent and now - recent[0] >= WINDOW:
            recent.popleft()
        if len(recent) >= limit:
            wait = int(WINDOW - (now - recent[0])) + 1
            raise HTTPException(429, f"too many requests; try again in {wait} seconds",
                                headers={"Retry-After": str(wait)})
        recent.append(now)


# Use on a route: dependencies=[per_address("login", LOGINS)]
def per_address(name: str, limit: int):
    def check(request: Request) -> None:
        address = request.client.host if request.client else "unknown"
        request.app.state.limiter.check((name, address), limit)

    return Depends(check)
