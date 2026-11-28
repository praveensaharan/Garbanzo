"""The tablet's "Try it" demo script, rehearsed in advance (layer 2).

With the rule-based mock brain, every reply on the demo script is fixed: the same seeded family and the same child
lines give the same words and the same audio tag every time. So at startup app.py plays the script once on a scratch
copy (an in-memory database, no parent notices, no guard, no network) and voices each reply ahead of time, the way it
already voices the door greeting and the practice. On stage the chick then answers at once instead of waiting
1.5 to 3.5 s for ElevenLabs.

The child lines mirror RAIL in web/app.js (tests/test_rail.py keeps the two in step). Steps whose lines are already
voiced at startup (the door greeting and the practice) or that can't be known ahead (the pickup summary names the
time it is read, and the song is made on the day) aren't rehearsed here.
"""

from __future__ import annotations

from datetime import datetime
from typing import Callable

from .companion import Companion
from .memory import Memory
from .seed import seed_demo

# The child's words on the demo script, as web/app.js sends them (RAIL.tadaima, RAIL.frog, RAIL.pushed).
TADAIMA = "ただいま！"
FROG = "きょう ずこうで カエルの えを かいたよ！"
PUSHED = "きょう やすみじかんに けんたくんに おされた"


def rehearse(brain, *, clock: Callable[[], datetime], worksheet: bytes | None = None, child_id: str = "hana",
             **companion_kwargs) -> list[tuple[str, str]]:
    """The (reply, audio tag) the tablet will ask the voice for at each rehearsable step, in demo order.

    Only meaningful for a deterministic brain (the mock); the caller decides when to use it. Nothing here touches the
    real database, the parent phone or the network."""
    scratch = Memory(":memory:")
    seed_demo(scratch, clock())
    companion = Companion(scratch, brain, clock=clock, notify=lambda msg: None, guard=None, **companion_kwargs)
    steps = [
        lambda: companion.arrive(child_id, "door"),      # step 1: the door (a plain おかえり, already voiced)
        lambda: companion.arrive(child_id, "voice"),     # step 2: ただいま → the personal greeting
        lambda: companion.turn(child_id, FROG),          # step 3
    ]
    if worksheet:
        steps.append(lambda: companion.homework(child_id, worksheet, "image/jpeg"))   # step 4: the sample sheet
    steps.append(lambda: companion.turn(child_id, PUSHED))                         # step 6: a worry
    lines: list[tuple[str, str]] = []
    for step in steps:
        result = step()
        if result is not None and result.reply and (result.reply, result.audio_tag) not in lines:
            lines.append((result.reply, result.audio_tag))
    return lines
