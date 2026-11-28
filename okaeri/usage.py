"""The usage ledger: one JSON line per paid call (rule A6).

Every adapter that calls a paid service records what it used here: model calls, characters spoken, seconds
heard. The guards read the ledger to enforce daily caps, and /api/health shows the totals. Nothing personal
is written: no text, no audio, only counts.
"""

from __future__ import annotations

import json
import threading
from datetime import date, datetime
from pathlib import Path

# Rough list prices (USD) for the health page. Estimates, not invoices.
PRICES = {
    ("foundry", "llm_call"): 0.002,         # a gpt-5-mini turn, ~1.5k tokens in / 200 out
    ("gemini", "llm_call"): 0.002,
    ("meta", "llm_call"): 0.002,           # estimate; check Meta's price list
    ("elevenlabs", "tts_chars"): 0.00008,   # $0.08 per 1k characters (v4)
    ("elevenlabs", "stt_seconds"): 0.22 / 3600,
}


class Ledger:
    def __init__(self, path: Path | None):
        self.path = path
        self._lock = threading.Lock()
        self._today: dict[tuple[str, str], float] = {}
        self._day = date.today().isoformat()
        if path and path.is_file():  # rebuild today's totals after a restart
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if row.get("ts", "")[:10] == self._day:
                    key = (row["provider"], row["kind"])
                    self._today[key] = self._today.get(key, 0) + row.get("units", 0)

    def record(self, provider: str, kind: str, units: float = 1, **meta) -> None:
        row = {"ts": datetime.now().isoformat(timespec="seconds"), "provider": provider, "kind": kind, "units": units, **meta}
        with self._lock:
            self._roll()
            key = (provider, kind)
            self._today[key] = self._today.get(key, 0) + units
            if self.path:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    def today(self, provider: str, kind: str) -> float:
        with self._lock:
            self._roll()
            return self._today.get((provider, kind), 0)

    def summary(self) -> dict:
        with self._lock:
            self._roll()
            rows = [
                {"provider": p, "kind": k, "units": round(u, 1), "usd": round(u * PRICES.get((p, k), 0), 4)}
                for (p, k), u in sorted(self._today.items())
            ]
        return {"day": self._day, "rows": rows, "usd_total": round(sum(r["usd"] for r in rows), 4)}

    def _roll(self) -> None:
        today = date.today().isoformat()
        if today != self._day:
            self._day, self._today = today, {}
