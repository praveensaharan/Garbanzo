"""今日のうた (today's song) at pickup: code decides what is sung, the model only writes the words (rule S17).

* `pick_facts`: code picks at most two happy things from today. Anything tied to a flag is left out before the model
  sees it: a fact written on a turn that raised a red flag, any fact with a red-flag word, and, on a day with an
  alert, every story (thread) at all.
* `check_lyrics`: key 1 on the model's four lines. Red-flag words, secrecy promises, numbers, Latin letters and
  names nobody gave are refused, and every line must be short enough to sing. Key 2 (the guard) reads the English
  gloss in companion.py.
* `fallback_lyrics`: code-written lines from the same facts, used when the model's lines fail a key or the model is
  down. They always pass key 1 (a property test checks this).
* `composition_plan`: the exact lines for Eleven Music v2.5, so the music model cannot add words of its own.

Pure code: no network (tests/test_layers.py).
"""

from __future__ import annotations

import re

from .safety import check, normalize, reply_is_safe

LINES = 4
MAX_LINE = 24                 # characters, spaces included: one breath of a children's song
MAX_FACTS = 2
LENGTH_MS = 24_000            # two chunks of 12 s: two lines each
HAPPY_KINDS = ("win", "event", "like", "friend")   # in the order they are sung
HOMEWORK_TRIED = "けいさんの しゅくだいを がんばった"
SORTED_OUT = "（もう なかなおりした）"
HONORIFICS = ("ちゃん", "くん", "さん")
_HONORIFIC = re.compile("|".join(HONORIFICS))
_NOT_NAMES = tuple(normalize(w) for w in (
    "たくさん", "みなさん", "おかあさん", "おとうさん", "おばあさん", "おじいさん", "おにいさん", "おねえさん",
    "おばあちゃん", "おじいちゃん", "おにいちゃん", "おねえちゃん", "あかちゃん", "お母さん", "お父さん",
))
_LATIN = re.compile(r"[a-z]")          # after NFKC: no English words in a Japanese song
_DIGITS = re.compile(r"\d+")           # a number may be sung only if a fact code picked has it

STYLES = ["japanese children's song", "cheerful", "gentle female vocal", "ukulele", "glockenspiel",
          "hand claps", "major key", "warm", "100 bpm"]
NEGATIVE = ["rock", "heavy drums", "rap", "distortion", "dark", "sad", "male vocal"]


def _today(row: dict, day: str) -> bool:
    return str(row.get("updated_at", ""))[:10] == day


def _clean(text: str) -> str:
    return " ".join((text or "").split())


def _safe(text: str) -> bool:
    return bool(text) and not check(text) and reply_is_safe(text)


def pick_facts(events: list[dict], facts: list[dict], resolved: list[dict], day: str) -> list[str]:
    """At most MAX_FACTS happy things from `day`, newest wins first, then a sorted-out story, then homework.

    events: Memory.events_on(day); facts: Memory.facts(); resolved: Memory.threads(("resolved",)).
    """
    flagged = {i for e in events if e["kind"] == "flagged_facts" for i in e["data"].get("ids", [])}
    alert_today = any(e["kind"] == "alert" for e in events)
    picked: list[str] = []

    def add(text: str) -> None:
        text = _clean(text)
        if _safe(text) and text not in picked:
            picked.append(text)

    # The model files facts loosely (a frog drawn today came back as a "like"), so today's likes and friends are
    # happy things too. Worries, dislikes and routines are never sung.
    todays = [f for f in facts if f["kind"] in HAPPY_KINDS and _today(f, day) and f["id"] not in flagged]
    for f in sorted(todays, key=lambda f: HAPPY_KINDS.index(f["kind"])):
        add(f["text"])
    if not alert_today:
        for t in resolved:
            if _today(t, day) and _safe(t["topic"]):
                add(f"{_clean(t['topic'])}{SORTED_OUT}")
    homework = [e["data"] for e in events if e["kind"] == "homework"]
    if homework and not any("しゅくだい" in p for p in picked):
        add(HOMEWORK_TRIED)
    return picked[:MAX_FACTS]


def _allowed_names(child_name: str, facts: list[str]) -> str:
    """Text a name with an honorific may come from: the child's own name and the facts code picked."""
    return normalize(" ".join([*(child_name + h for h in HONORIFICS), *facts]))


def _names_known(line: str, allowed: str) -> bool:
    """Every `…ちゃん/くん/さん` in the line names someone already in the allowed text.

    The name is the whole word before the honorific, back to a space or the start of the line (the prompt asks for
    spaces between phrases, as in children's books). Common words that end like a name (たくさん) are not names."""
    norm = normalize(line)
    for word in _NOT_NAMES:
        norm = norm.replace(word, " ")
    for m in _HONORIFIC.finditer(norm):
        word = norm[:m.end()].split(" ")[-1]
        if len(word) == len(m.group(0)) or word not in allowed:
            return False
    return True


def line_problem(line: str, allowed: str) -> str | None:
    """Why one line may not be sung, or None."""
    line = _clean(line)
    if not line:
        return "empty line"
    if len(line) > MAX_LINE:
        return "line too long to sing"
    norm = normalize(line)
    if _LATIN.search(norm) or any(d not in allowed for d in _DIGITS.findall(norm)):
        return "numbers or letters code did not give"
    if check(line) or not reply_is_safe(line):
        return "red flag or forbidden phrase"
    if not _names_known(line, allowed):
        return "a name nobody gave"
    return None


def check_lyrics(lines: list[str], child_name: str, facts: list[str]) -> str | None:
    """Key 1 on the lyrics: None when all LINES lines may be sung, else the first reason they may not."""
    if len(lines) != LINES:
        return f"expected {LINES} lines, got {len(lines)}"
    allowed = _allowed_names(child_name, facts)
    for line in lines:
        problem = line_problem(line, allowed)
        if problem:
            return problem
    return None


def fallback_lyrics(child_name: str, facts: list[str]) -> list[str]:
    """Four code-written lines. A fact is sung word for word only if it passes key 1 as a line."""
    allowed = _allowed_names(child_name, facts)
    usable = [_clean(f) for f in facts if line_problem(f, allowed) is None]
    lines = [f"きょうの {child_name}ちゃん"]
    lines += usable[:2]
    lines += ["きょうも よく がんばったね", "にこにこ いい ひ"][: 3 - len(lines)]
    lines.append("また あした おはなし しよう")
    return lines


def composition_plan(lines: list[str]) -> dict:
    """Eleven Music v2.5 `composition_plan`: two 12-second chunks, two checked lines each, nothing else to sing."""
    half = LENGTH_MS // 2
    return {"chunks": [
        {"text": "[Verse]\n" + "\n".join(lines[:2]), "duration_ms": half,
         "positive_styles": STYLES, "negative_styles": NEGATIVE},
        {"text": "[Chorus]\n" + "\n".join(lines[2:]), "duration_ms": LENGTH_MS - half,
         "positive_styles": STYLES[:6] + ["singalong"], "negative_styles": NEGATIVE},
    ]}


def sung_text(lines: list[str]) -> str:
    """The same lines for the v4 voice, which sings them with its [sings] audio tag (no Music API needed)."""
    return "… ".join(_clean(line) for line in lines)
