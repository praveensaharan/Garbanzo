"""Who may use the API (rule A10): a family passcode, turned into one cookie per device.

* Two kinds of access. `tablet`: everything the genkan tablet does (talk, homework, the recap said at the door,
  today's song, Mom's voice notes playing). `parent`: all of that plus the memory book, notes to the child, the live
  alert feed and the usage report. A tablet cookie can never open the memory book.
* The passcode itself is never stored in the browser. The server sets an HttpOnly, SameSite=Strict cookie holding
  HMAC(passcode, role). Changing the passcode signs every device out.
* With no passcode set, the server answers only requests from this computer (app.py decides what "local" means).

Pure code: no network, no web framework (tests/test_layers.py).
"""

from __future__ import annotations

import hashlib
import hmac

ROLES = ("tablet", "parent")
COOKIE = {role: f"okaeri_{role}" for role in ROLES}
MAX_AGE_S = 30 * 24 * 3600

# Paths only a parent may use. Everything else under /api needs tablet or parent access.
PARENT_ONLY = ("/api/parent/memory", "/api/parent/fact", "/api/parent/thread", "/api/parent/voice-note",
               "/api/parent/text-note", "/ws/parent")
OPEN = ("/api/login", "/api/whoami")


def token(passcode: str, role: str) -> str:
    key = hashlib.sha256(f"okaeri-family-passcode:{passcode}".encode()).digest()
    return hmac.new(key, f"role:{role}".encode(), hashlib.sha256).hexdigest()


def valid(passcode: str, role: str, cookie: str | None) -> bool:
    """True when `cookie` grants `role`. Never true without a passcode."""
    return bool(passcode and cookie) and hmac.compare_digest(cookie, token(passcode, role))


def passcode_matches(passcode: str, attempt: str) -> bool:
    return bool(passcode) and hmac.compare_digest(passcode.encode(), (attempt or "").encode())


def needs(path: str, deep_health: bool = False) -> str | None:
    """The access a path needs: None (open), "tablet" or "parent"."""
    if path in OPEN or (path == "/api/health" and not deep_health):
        return None
    if path == "/api/health" or path.startswith(PARENT_ONLY):
        return "parent"
    if path.startswith("/api/") or path.startswith("/ws/"):
        return "tablet"
    return None   # pages and /static hold no data


def granted(passcode: str, need: str, cookies: dict) -> bool:
    """Parent access covers tablet access; tablet access never covers a parent path."""
    if valid(passcode, "parent", cookies.get(COOKIE["parent"])):
        return True
    return need == "tablet" and valid(passcode, "tablet", cookies.get(COOKIE["tablet"]))
