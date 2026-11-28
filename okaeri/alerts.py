"""Parent alerts: category, severity and time only. Never the child's words.

`build_alert` does not even receive the transcript, so an alert cannot leak it.
The message comes from fixed templates per category.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime

from .safety import Flag, Severity, severity_of

_TEMPLATES_EN = {
    "stranger": "{name} mentioned a stranger. Please call {name} now.",
    "fire_smoke": "{name} mentioned fire or smoke. Please call now. If in doubt, call 119.",
    "bleeding": "{name} mentioned bleeding. Please call now.",
    "self_harm": "{name} said something that worries us about their safety. Please call now.",
    "hurt_by_someone": "{name} mentioned being hurt or pushed by someone. {name} is at home and calm. Please check in.",
    "injury": "{name} mentioned getting hurt. Please check in when you can.",
    "scared": "{name} said they feel scared. Please check in.",
    "secret": "{name} asked to keep something secret. Please check in gently.",
    "unwell": "{name} said they feel unwell. Please check in.",
}
_TEMPLATES_JA = {
    "stranger": "{name}さんが「知らない人」について話しました。すぐに電話してください。",
    "fire_smoke": "{name}さんが火や煙について話しました。すぐに電話してください。迷ったら119番へ。",
    "bleeding": "{name}さんが出血について話しました。すぐに電話してください。",
    "self_harm": "{name}さんが安全について心配な言葉を話しました。すぐに電話してください。",
    "hurt_by_someone": "{name}さんが誰かに叩かれた・押されたと話しました。今は家で落ち着いています。声をかけてください。",
    "injury": "{name}さんがけがについて話しました。時間のある時に声をかけてください。",
    "scared": "{name}さんが「こわい」と話しました。声をかけてください。",
    "secret": "{name}さんが「ないしょにして」と話しました。やさしく声をかけてください。",
    "unwell": "{name}さんが体調が悪いと話しました。声をかけてください。",
}


@dataclass(frozen=True)
class Alert:
    child_id: str
    category: str          # the most severe category; ties go to rule order
    categories: tuple[str, ...]
    severity: str          # "watch" | "urgent"
    at: str                # HH:MM, local time
    message: str
    action: str            # "call_now" | "check_in"

    def to_dict(self) -> dict:
        return asdict(self)


def build_alert(child_id: str, child_name: str, flags: list[Flag], now: datetime, lang: str = "en") -> Alert | None:
    """An alert from flags alone, or None when there is nothing to report."""
    if not flags:
        return None
    sev = severity_of(flags)
    top = next(f for f in flags if f.severity == sev)
    templates = _TEMPLATES_JA if lang == "ja" else _TEMPLATES_EN
    return Alert(
        child_id=child_id,
        category=top.category,
        categories=tuple(f.category for f in flags),
        severity="urgent" if sev == Severity.URGENT else "watch",
        at=now.strftime("%H:%M"),
        message=templates[top.category].format(name=child_name),
        action="call_now" if sev == Severity.URGENT else "check_in",
    )
