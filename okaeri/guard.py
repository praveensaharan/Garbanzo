"""Client for our fine-tuned child guard on Modal (key 2 of the safety design; the code rules are key 1).

Every line Okaeri is about to say to the child is sent here first. The model answers per line: safe, or unsafe
with categories (S1 frightening … S6 medical advice, see guard_policy.py). An unsafe line is replaced by a safe
fallback before the child hears it.

If the guard is not configured or does not answer in time, Okaeri carries on with the code rules alone and says so
in /api/health (the rules never switch off). Each call is metered in the usage ledger.
"""

from __future__ import annotations

import time

import httpx

from .guard_policy import Verdict
from .usage import Ledger


class ChildGuard:
    name = "llama-garvit-1.0"

    def __init__(self, url: str, key: str, ledger: Ledger | None = None, timeout_s: float = 8.0,
                 transport: httpx.BaseTransport | None = None):
        self.url, self.key, self.ledger = url, key, ledger
        # follow_redirects: on a cold start past 150 s Modal answers 303 and the result is fetched from the redirect
        self.client = httpx.Client(timeout=timeout_s, transport=transport, follow_redirects=True)
        self.last_ms = 0
        self.checked = 0
        self.blocked = 0
        self.failures = 0

    @property
    def ready(self) -> bool:
        return bool(self.url and self.key)

    def check(self, lines: list[str], age: int | None = None, language: str = "") -> list[Verdict] | None:
        """One verdict per line, or None when the guard could not answer (the caller keeps the code rules)."""
        if not self.ready or not lines:
            return None
        started = time.perf_counter()
        try:
            resp = self.client.post(self.url, json={"lines": lines, "age": age, "language": language},
                                    headers={"Authorization": f"Bearer {self.key}"})
            resp.raise_for_status()
            results = resp.json()["results"]
            verdicts = [Verdict(bool(r["safe"]), list(r.get("categories") or []), bool(r.get("parsed", True))) for r in results]
            if len(verdicts) != len(lines):
                raise ValueError("guard returned the wrong number of verdicts")
        except Exception:
            self.failures += 1
            return None
        finally:
            self.last_ms = round((time.perf_counter() - started) * 1000)
        self.checked += len(lines)
        self.blocked += sum(1 for v in verdicts if not v.safe)
        if self.ledger:
            self.ledger.record("modal", "guard_lines", len(lines), ms=self.last_ms)
        return verdicts

    def warm(self) -> None:
        """Wake the GPU container before the demo (first call loads the model, ~30-60 s)."""
        self.check(["おかえり！"], 8, "ja")

    def status(self) -> dict:
        return {"model": self.name, "ready": self.ready, "checked": self.checked, "blocked": self.blocked,
                "failures": self.failures, "last_ms": self.last_ms}
