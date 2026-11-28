"""Guards for a demo that anyone with the URL can reach (rule A7).

* `RateLimit`: requests per minute for one kind of route (talk, voice, ears, parent).
* `DailyCap`: a ceiling on today's paid usage, read from the usage ledger (LLM calls, characters spoken,
  seconds heard). The free ElevenLabs tier is 10,000 characters a month, so the default voice cap is small.

Both raise HTTP 429 with a sentence a person can act on. A refused request costs nothing.
"""

from __future__ import annotations

import contextlib
import threading
import time
from collections import deque

from fastapi import HTTPException

from .usage import Ledger


class RateLimit:
    def __init__(self, per_minute: int, what: str):
        self.per_minute, self.what = per_minute, what
        self._stamps: deque[float] = deque()
        self._lock = threading.Lock()

    def take(self) -> float:
        now = time.monotonic()
        with self._lock:
            while self._stamps and now - self._stamps[0] > 60:
                self._stamps.popleft()
            if len(self._stamps) >= self.per_minute:
                raise HTTPException(429, f"Too many {self.what} in the last minute. Wait a moment and try again.")
            self._stamps.append(now)
        return now

    def give_back(self, stamp: float) -> None:
        with self._lock, contextlib.suppress(ValueError):
            self._stamps.remove(stamp)


class DailyCap:
    def __init__(self, ledger: Ledger, provider: str, kind: str, limit: float, what: str):
        self.ledger, self.provider, self.kind, self.limit, self.what = ledger, provider, kind, limit, what

    def check(self, extra: float = 0) -> None:
        if self.limit and self.ledger.today(self.provider, self.kind) + extra > self.limit:
            raise HTTPException(429, f"Today's {self.what} budget for the demo is used up. It resets at midnight.")

    def status(self) -> dict:
        used = self.ledger.today(self.provider, self.kind)
        return {"used": round(used, 1), "limit": self.limit, "left": max(0, round(self.limit - used, 1))}
