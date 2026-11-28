"""The emotion and motion director: the model suggests, code decides.

Perxona takes one of 13 emotions plus an intensity. ElevenLabs v3/v4 read audio
tags such as [warmly]. Both are chosen here, so a red flag can never get a
giggle, and an emotion name the model invents never reaches the avatar.
"""

from __future__ import annotations

from dataclasses import dataclass

from .safety import Severity

EMOTIONS: tuple[str, ...] = (
    "joy", "excitement", "admiration", "caring", "gratitude", "sadness", "disappointment",
    "annoyance", "embarrassment", "curiosity", "surprise", "realization", "confusion",
)
INTENSITIES: tuple[str, ...] = ("low", "neutral", "high")

# Audio tags per emotion (the mapping the organiser's Maker demo uses on eleven_v3).
AUDIO_TAG = {
    "joy": "[happy]", "excitement": "[excited]", "admiration": "[impressed]", "caring": "[warmly]",
    "gratitude": "[happy]", "curiosity": "[curious]", "surprise": "[surprised]", "realization": "[excited]",
    "embarrassment": "[sheepishly]", "confusion": "[confused]", "sadness": "[sad]",
    "disappointment": "[sighs]", "annoyance": "[playfully]",
}
BIG = {"joy", "excitement", "admiration", "gratitude", "surprise", "realization"}


@dataclass(frozen=True)
class Direction:
    emotion: str
    intensity: str
    audio_tag: str
    motion: str        # a Perxona motion *category*: talking | emotion | listening | idle
    lean_in: bool      # move the camera closer (concern)


def decide(
    suggested_emotion: str | None,
    suggested_intensity: str | None,
    severity: Severity,
    soft_signals: dict | None = None,
) -> Direction:
    soft = soft_signals or {}
    if severity >= Severity.WATCH:
        # Concern overrides everything the model suggested.
        return Direction(
            emotion="caring",
            intensity="high" if severity == Severity.URGENT else "neutral",
            audio_tag="[warmly]",
            motion="talking",
            lean_in=True,
        )
    emotion = suggested_emotion if suggested_emotion in EMOTIONS else "joy"
    intensity = suggested_intensity if suggested_intensity in INTENSITIES else "neutral"
    # Soft signals (a frown, a tired voice) may only soften the delivery.
    if soft.get("face") == "frown" or soft.get("voice") in {"tired", "sad"}:
        intensity = "low"
        if emotion in BIG:
            emotion = "caring"
    return Direction(
        emotion=emotion,
        intensity=intensity,
        audio_tag=AUDIO_TAG.get(emotion, ""),
        motion="emotion" if emotion in BIG and intensity != "low" else "talking",
        lean_in=emotion in {"caring", "sadness"},
    )
