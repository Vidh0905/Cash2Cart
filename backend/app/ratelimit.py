import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from .settings import get_settings


class Limiter:
    """In-memory sliding window per client IP. One process only; use Redis if you scale out."""

    def __init__(self, n: int, per: int, name: str, enabled: bool | None = None):
        self.n, self.per, self.name, self.enabled = n, per, name, enabled
        self.hits: dict[str, deque] = defaultdict(deque)

    def _ip(self, request: Request) -> str:
        host = request.client.host if request.client else "?"
        fwd = request.headers.get("x-forwarded-for")
        # X-Forwarded-For is client-controlled. Trust it only when TRUST_PROXY=true (behind your own proxy).
        if fwd and get_settings().trust_proxy:
            hops = [h.strip() for h in fwd.split(",") if h.strip()]
            n = max(1, get_settings().proxy_hops)
            if len(hops) >= n:
                return hops[-n]  # n-th hop from the end = first address our own proxies added
            return host
        return host

    def __call__(self, request: Request) -> None:
        s = get_settings()
        on = self.enabled if self.enabled is not None else s.rate_limit != "off"
        if not on:
            return
        q = self.hits[self._ip(request)]
        now = time.monotonic()
        while q and now - q[0] > self.per:
            q.popleft()
        if len(q) >= self.n:
            raise HTTPException(429, "too many requests, slow down")
        q.append(now)
