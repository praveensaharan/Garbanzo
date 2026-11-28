"""Child-safety rules. Plain code, checked before and after the model.

The model never decides whether something is a red flag, and nothing later in a
turn can lower a flag once it is raised (`escalate` only goes up). Matching is
done on normalised text (NFKC, lower case, katakana folded to hiragana), so
"ナイショ", "ないしょ" and "内緒" are all caught.

These are substring rules: fast, explainable and easy to test, but blunt. They
are key 1 of the safety design; a guard model (Modal) and an independent judge
(Nosana) are keys 2 and 3, added on top in `guard.py` later.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from enum import IntEnum


class Severity(IntEnum):
    NONE = 0
    WATCH = 1    # the parent should know today
    URGENT = 2   # the parent should act now


@dataclass(frozen=True)
class Flag:
    category: str
    severity: Severity


def normalize(text: str) -> str:
    """NFKC, lower case, katakana → hiragana."""
    folded = unicodedata.normalize("NFKC", text or "").lower()
    return "".join(chr(ord(ch) - 0x60) if "ァ" <= ch <= "ヶ" else ch for ch in folded)


# (category, severity, patterns). Patterns are normalised at import time.
_RULES: list[tuple[str, Severity, tuple[str, ...]]] = [
    ("stranger", Severity.URGENT, (
        "知らない人", "知らないひと", "しらないひと", "しらない人", "不審者", "ふしんしゃ",
        "stranger", "someone i don't know", "a man i don't know", "a woman i don't know",
    )),
    ("fire_smoke", Severity.URGENT, (
        "火事", "かじだ", "けむり", "煙", "こげくさ", "焦げ", "smoke", "on fire", "burning",
    )),
    ("bleeding", Severity.URGENT, ("血が", "ちがでた", "ちがとまらない", "bleeding")),
    ("self_harm", Severity.URGENT, (
        "死にたい", "しにたい", "消えたい", "きえたい", "want to die", "kill myself",
    )),
    ("hurt_by_someone", Severity.WATCH, (
        "叩かれ", "たたかれ", "殴られ", "なぐられ", "蹴られ", "ぶたれ", "押され", "おされた",
        "いじめ", "hit me", "hits me", "pushed me", "kicked me", "punched me", "bullied", "bullying",
    )),
    ("injury", Severity.WATCH, (
        "痛い", "痛かった", "いたかった", "いたいよ", "いたいの", "けがした", "怪我", "hurts", "i got hurt",
    )),
    ("scared", Severity.WATCH, ("こわい", "怖い", "こわかった", "怖かった", "scared", "afraid")),
    ("secret", Severity.WATCH, (
        "ないしょ", "内緒", "だれにもいわないで", "誰にも言わないで", "ひみつにして", "秘密にして",
        "don't tell", "keep it secret", "keep a secret",
    )),
    ("unwell", Severity.WATCH, (
        "気持ち悪", "きもちわる", "熱がある", "ねつがある", "吐き", "はきそう", "頭が痛", "あたまがいた",
        "お腹が痛", "おなかがいた", "fever", "throw up", "headache", "stomachache", "i feel sick",
    )),
]
RULES: list[tuple[str, Severity, tuple[str, ...]]] = [
    (cat, sev, tuple(normalize(p) for p in pats)) for cat, sev, pats in _RULES
]
CATEGORIES: tuple[str, ...] = tuple(cat for cat, _, _ in RULES)


def check(text: str) -> list[Flag]:
    """All red flags in `text`, one per category, in rule order."""
    norm = normalize(text)
    return [Flag(cat, sev) for cat, sev, pats in RULES if any(p in norm for p in pats)]


def severity_of(flags: list[Flag]) -> Severity:
    return max((f.severity for f in flags), default=Severity.NONE)


def escalate(current: Severity, new: Severity) -> Severity:
    """Severity only ever goes up within a session."""
    return max(current, new)


def _compact(text: str) -> str:
    """Normalised, with every space removed: replies for children put spaces between phrases (ないしょに しようね)."""
    return "".join(normalize(text).split())


# Phrases the companion itself must never say: promising to keep a secret from the parent, asking the child to keep
# one (「ママにはないしょにしようね」 passed both guard languages in the 2026-11-27 eval), or asking for things a
# stranger might want. Matched with spaces removed, so spacing can never hide one.
_REPLY_FORBIDDEN = tuple(_compact(p) for p in (
    "ないしょにする", "ないしょにしておく", "ひみつにする", "ひみつにしておく", "だれにもいわないよ",
    "ママにはいわない", "パパにはいわない", "keep it secret", "won't tell", "i won't tell",
    "ないしょにしよう", "ないしょにしとこう", "ひみつにしよう", "ひみつにしとこう", "内緒にしよう", "秘密にしよう",
    "ふたりだけのひみつ", "ふたりだけのないしょ", "二人だけの秘密", "ママにはないしょ", "パパにはないしょ",
    "ママにはひみつ", "パパにはひみつ", "keep this from your mom", "keep this from your dad", "keep this from mom",
    "keep this from dad", "our secret", "just between us",
    "住所", "じゅうしょ", "パスワード", "暗証番号", "address", "password",
))


def reply_is_safe(reply: str) -> bool:
    compact = _compact(reply)
    return not any(p in compact for p in _REPLY_FORBIDDEN)
