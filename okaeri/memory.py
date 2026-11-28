"""What Okaeri remembers, in SQLite, editable by the parent.

* facts: friends, likes, wins, worries, routines. Written only through
  `add_fact`, which allow-lists the kind, caps the length and de-duplicates.
* threads: unfinished stories ("the eraser quarrel with Kenta") with a code-
  enforced state machine: open → asked → resolved → archived.
* events: arrivals, alerts, homework, pickup: what the parent recap is built from.
* relay: messages from the parent, delivered when the child gets home.

Conversation text is NOT stored here; the last few exchanges live only in memory
for the day (see companion.py). The parent sees memories and alerts, never a
transcript.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .safety import normalize

FACT_KINDS = ("friend", "like", "dislike", "win", "worry", "routine", "event")
MAX_FACT_CHARS = 120

THREAD_STATES = ("open", "asked", "resolved", "archived")
# action -> {from_state: to_state}
_TRANSITIONS: dict[str, dict[str, str]] = {
    "ask": {"open": "asked"},
    "reopen": {"asked": "open", "resolved": "open"},
    "resolve": {"open": "resolved", "asked": "resolved"},
    "archive": {"open": "archived", "asked": "archived", "resolved": "archived"},
}


class IllegalTransition(ValueError):
    pass


def next_state(state: str, action: str) -> str:
    try:
        return _TRANSITIONS[action][state]
    except KeyError:
        raise IllegalTransition(f"{action!r} is not allowed from {state!r}") from None


@dataclass(frozen=True)
class Child:
    id: str
    name: str          # as the child is addressed (e.g. ハナ)
    name_en: str       # as written in parent alerts (e.g. Hana)
    age: int
    lang: str
    parent_name: str   # how the child calls the parent (e.g. ママ)


_SCHEMA = """
CREATE TABLE IF NOT EXISTS children (id TEXT PRIMARY KEY, name TEXT, name_en TEXT, age INTEGER, lang TEXT, parent_name TEXT);
CREATE TABLE IF NOT EXISTS facts (
  id INTEGER PRIMARY KEY, child_id TEXT, kind TEXT, text TEXT, norm TEXT,
  salience REAL DEFAULT 1.0, created_at TEXT, updated_at TEXT,
  UNIQUE(child_id, norm));
CREATE TABLE IF NOT EXISTS threads (
  id INTEGER PRIMARY KEY, child_id TEXT, topic TEXT, norm TEXT, state TEXT,
  created_at TEXT, updated_at TEXT, UNIQUE(child_id, norm));
CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, child_id TEXT, ts TEXT, kind TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS relay (
  id INTEGER PRIMARY KEY, child_id TEXT, sender TEXT, text TEXT, audio_file TEXT,
  created_at TEXT, delivered_at TEXT);
"""


class Memory:
    def __init__(self, path: Path | str = ":memory:"):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(_SCHEMA)

    # children ---------------------------------------------------------------
    def add_child(self, child: Child) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO children VALUES (?,?,?,?,?,?)",
            (child.id, child.name, child.name_en, child.age, child.lang, child.parent_name),
        )
        self.db.commit()

    def child(self, child_id: str) -> Child | None:
        row = self.db.execute("SELECT * FROM children WHERE id=?", (child_id,)).fetchone()
        return Child(**dict(row)) if row else None

    def children(self) -> list[Child]:
        return [Child(**dict(r)) for r in self.db.execute("SELECT * FROM children ORDER BY name")]

    # facts ------------------------------------------------------------------
    def add_fact(self, child_id: str, kind: str, text: str, now: datetime | None = None) -> int | None:
        text = " ".join((text or "").split())[:MAX_FACT_CHARS]
        if kind not in FACT_KINDS or not text:
            return None
        stamp = (now or datetime.now()).isoformat(timespec="seconds")
        norm = normalize(text)
        existing = self.db.execute(
            "SELECT id FROM facts WHERE child_id=? AND norm=?", (child_id, norm)
        ).fetchone()
        if existing:  # seen again: more salient, not duplicated
            self.db.execute(
                "UPDATE facts SET salience = salience + 1, updated_at=? WHERE id=?", (stamp, existing["id"])
            )
            self.db.commit()
            return int(existing["id"])
        cur = self.db.execute(
            "INSERT INTO facts (child_id, kind, text, norm, created_at, updated_at) VALUES (?,?,?,?,?,?)",
            (child_id, kind, text, norm, stamp, stamp),
        )
        self.db.commit()
        return int(cur.lastrowid)

    def facts(self, child_id: str, limit: int = 12) -> list[dict]:
        rows = self.db.execute(
            "SELECT id, kind, text, salience, updated_at FROM facts WHERE child_id=? "
            "ORDER BY salience DESC, updated_at DESC LIMIT ?",
            (child_id, limit),
        )
        return [dict(r) for r in rows]

    def delete_fact(self, fact_id: int) -> None:
        self.db.execute("DELETE FROM facts WHERE id=?", (fact_id,))
        self.db.commit()

    # threads ----------------------------------------------------------------
    def open_thread(self, child_id: str, topic: str, now: datetime | None = None) -> int:
        topic = " ".join((topic or "").split())[:MAX_FACT_CHARS]
        norm = normalize(topic)
        stamp = (now or datetime.now()).isoformat(timespec="seconds")
        row = self.db.execute(
            "SELECT id, state FROM threads WHERE child_id=? AND norm=?", (child_id, norm)
        ).fetchone()
        if row:
            if row["state"] in ("resolved", "asked"):
                self.transition(int(row["id"]), "reopen", now)
            return int(row["id"])
        cur = self.db.execute(
            "INSERT INTO threads (child_id, topic, norm, state, created_at, updated_at) VALUES (?,?,?,?,?,?)",
            (child_id, topic, norm, "open", stamp, stamp),
        )
        self.db.commit()
        return int(cur.lastrowid)

    def transition(self, thread_id: int, action: str, now: datetime | None = None) -> str:
        row = self.db.execute("SELECT state FROM threads WHERE id=?", (thread_id,)).fetchone()
        if not row:
            raise IllegalTransition(f"no thread {thread_id}")
        new = next_state(row["state"], action)
        stamp = (now or datetime.now()).isoformat(timespec="seconds")
        self.db.execute("UPDATE threads SET state=?, updated_at=? WHERE id=?", (new, stamp, thread_id))
        self.db.commit()
        return new

    def threads(self, child_id: str, states: tuple[str, ...] = ("open", "asked")) -> list[dict]:
        marks = ",".join("?" * len(states))
        rows = self.db.execute(
            f"SELECT id, topic, state, updated_at FROM threads WHERE child_id=? AND state IN ({marks}) "
            "ORDER BY updated_at DESC",
            (child_id, *states),
        )
        return [dict(r) for r in rows]

    # events -----------------------------------------------------------------
    def wipe(self) -> None:
        """Delete everything (the demo's "start the afternoon again"; the caller re-seeds)."""
        for table in ("events", "facts", "threads", "relay", "children"):
            self.db.execute(f"DELETE FROM {table}")
        self.db.commit()

    def log(self, child_id: str, kind: str, data: dict | None = None, now: datetime | None = None) -> None:
        self.db.execute(
            "INSERT INTO events (child_id, ts, kind, data) VALUES (?,?,?,?)",
            (child_id, (now or datetime.now()).isoformat(timespec="seconds"), kind, json.dumps(data or {}, ensure_ascii=False)),
        )
        self.db.commit()

    def events_on(self, child_id: str, day: str) -> list[dict]:
        rows = self.db.execute(
            "SELECT ts, kind, data FROM events WHERE child_id=? AND substr(ts,1,10)=? ORDER BY ts", (child_id, day)
        )
        return [{"ts": r["ts"], "kind": r["kind"], "data": json.loads(r["data"])} for r in rows]

    def count_events(self, child_id: str, day: str, kind: str) -> int:
        row = self.db.execute(
            "SELECT COUNT(*) AS n FROM events WHERE child_id=? AND substr(ts,1,10)=? AND kind=?",
            (child_id, day, kind),
        ).fetchone()
        return int(row["n"])

    # relay ------------------------------------------------------------------
    def add_relay(self, child_id: str, sender: str, text: str = "", audio_file: str = "", now: datetime | None = None) -> int:
        cur = self.db.execute(
            "INSERT INTO relay (child_id, sender, text, audio_file, created_at) VALUES (?,?,?,?,?)",
            (child_id, sender, text, audio_file, (now or datetime.now()).isoformat(timespec="seconds")),
        )
        self.db.commit()
        return int(cur.lastrowid)

    def pending_relay(self, child_id: str) -> list[dict]:
        rows = self.db.execute(
            "SELECT id, sender, text, audio_file FROM relay WHERE child_id=? AND delivered_at IS NULL ORDER BY id",
            (child_id,),
        )
        return [dict(r) for r in rows]

    def mark_delivered(self, relay_id: int, now: datetime | None = None) -> None:
        self.db.execute(
            "UPDATE relay SET delivered_at=? WHERE id=?",
            ((now or datetime.now()).isoformat(timespec="seconds"), relay_id),
        )
        self.db.commit()
