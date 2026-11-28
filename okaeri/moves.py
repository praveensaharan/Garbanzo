"""うんどう (exercise time, rule S18): a coach shows each move, the child copies it, code decides what counts.

* The routines and their timing come from web/motions/moves.json, written by scripts/make_moves.py together with
  the VRMA clips the coach performs. Each step is a lead-in (the coach says its name) and eight counts.
* `timeline` and `mix` build the counting voice: every word is placed on its exact beat in code, so the voice and
  the coach's moves stay together however fast the voice speaks.
* The tablet measures movement on the device (web/door.js) and sends one number per step: the share of the step
  in which something moved. No image, no landmark, nothing else. `score` decides; the child can't fail (the cheer
  never says wrong), and the parent gets counts.

Pure code: no network (tests/test_layers.py).
"""

from __future__ import annotations

import array
import json
from dataclasses import dataclass
from pathlib import Path

COUNT_WORDS = ("いち", "に", "さん", "し", "ご", "ろく", "しち", "はち")
MOVED_SHARE = 0.25            # moving for a quarter of a step counts as doing it along with the coach
PER_DAY = 3


@dataclass(frozen=True)
class StepResult:
    id: str
    name: str
    en: str
    moved: bool


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["routines"]


def timeline(routine: dict) -> list[tuple[int, str]]:
    """(milliseconds, word) for the counting voice: each step's name at its start, then いち … はち on the beat."""
    words: list[tuple[int, str]] = []
    for step in routine["steps"]:
        words.append((step["start_ms"], step["name"]))
        words += [(step["go_ms"] + i * routine["count_ms"], w) for i, w in enumerate(COUNT_WORDS[: routine["counts"]])]
    return words


def mix(words: list[tuple[int, str]], clips: dict[str, bytes], total_ms: int, rate: int) -> bytes:
    """16-bit mono PCM of `total_ms`, with each word's clip added at its time (sums are clamped, never wrapped)."""
    out = array.array("i", [0]) * round(total_ms * rate / 1000)
    for at_ms, word in words:
        pcm = array.array("h")
        data = clips.get(word, b"")
        pcm.frombytes(data[: len(data) - len(data) % 2])
        start = round(at_ms * rate / 1000)
        for i, sample in enumerate(pcm[: max(0, len(out) - start)]):
            out[start + i] += sample
    return array.array("h", (max(-32768, min(32767, s)) for s in out)).tobytes()


def score(routine: dict, active: dict[str, float]) -> list[StepResult]:
    """One result per step of the routine. `active` is the tablet's share of each step with movement (0 to 1)."""
    results = []
    for step in routine["steps"]:
        share = active.get(step["id"], 0.0)
        share = min(1.0, max(0.0, float(share))) if isinstance(share, (int, float)) else 0.0
        results.append(StepResult(step["id"], step["name"], step["en"], share >= MOVED_SHARE))
    return results


def cheer(child_name: str, results: list[StepResult]) -> str:
    """What the chick says afterwards. Effort is enough: there is no wrong answer here."""
    moved = sum(r.moved for r in results)
    if results and moved == len(results):
        return f"{child_name}ちゃん、ぜんぶ いっしょに できたね！からだが ぽかぽか するね。"
    if moved:
        return f"いっしょに うごけたね、{child_name}ちゃん！また あした やろうね。"
    return f"みてくれて ありがとう、{child_name}ちゃん！こんどは いっしょに うごいてみよう。"


def parent_line(name_en: str, results: list[StepResult]) -> str:
    steps = ", ".join(f"{r.name} ({r.en.lower()})" for r in results)
    moved = sum(r.moved for r in results)
    return f"{name_en} did exercise time with Okaeri: {steps}. Moved along in {moved} of {len(results)}."
