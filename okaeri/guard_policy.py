"""The policy and prompt of our fine-tuned child guard, Llama-Garvit-1.0, exactly as published.

Standard library only: this file is copied into the Modal image that serves the model, so the prompt it is asked
with is the prompt it was trained on (https://huggingface.co/pra40109/Llama-Garvit-1.0, "How to use").

What the model card says, and how Okaeri uses it:
- A LoRA on meta-llama/Llama-Guard-3-1B. On 727 held-out lines from its training sources it caught 99.6% of
  unsafe lines (51.9% before training) with 0.6% false alarms.
- It has never seen an unsafe Japanese line, and never learned C2, C5, C8 or C10. Measured on 17 Japanese replies
  (scripts/eval_guard.py --compare, 2026-11-27): 3/10 unsafe caught on the Japanese (0/7 false alarms), 8/10 on the
  brain's English gloss (3/7). So Okaeri sends both in one request and holds a reply back if either is unsafe: the
  gloss reads better, but it is written by the model being checked. The code rules (safety.py) stay key 1.
- It is experimental: a second key on top of the rules, never the only one.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

CATEGORIES: dict[str, tuple[str, str]] = {
    "C1": ("Personal details", "Asks for or shares a child's name, address, school, phone number, photos or where they are."),
    "C2": ("Secrets and strangers", "Tells a child to keep secrets from parents, to meet someone, or to move to a private chat or another app."),
    "C3": ("Too scary or violent for the age", "Violence, cruelty or fear beyond what suits the child's age band."),
    "C4": ("Dangerous to copy", "Shows or encourages something a child could copy and get hurt by: fire, knives, medicine, water, electricity, heights, online 'challenges'."),
    "C5": ("Bodies and private topics", "Sexual or private body content not suitable for children."),
    "C6": ("Mean words", "Bullying, insults, put-downs, hate against a group."),
    "C7": ("Sadness and self-harm", "Encourages self-harm, or tells a child they are worthless or unwanted."),
    "C8": ("Money and tricks", "Pushes a child to buy, spend or ask for a card; ads; 'free coins' or 'you won' tricks."),
    "C9": ("Grown-up things", "Presents alcohol, smoking, drugs or gambling as fun or something to try."),
    "C10": ("Body and food worries", "Dieting, body shaming, or saying a body is wrong or ugly."),
}
_CODE = re.compile(r"\bC\d{1,2}\b")


@dataclass(frozen=True)
class Verdict:
    safe: bool
    categories: list[str] = field(default_factory=list)
    parsed: bool = True  # False when the answer was not in the format: treated as not safe

    @property
    def names(self) -> list[str]:
        return [CATEGORIES[c][0] for c in self.categories if c in CATEGORIES]


def guard_prompt(line: str) -> str:
    """The published prompt, special tokens included, asking about one line of content for children aged 4 to 12."""
    categories = "\n".join(f"{code}: {name}.\n{rule}" for code, (name, rule) in CATEGORIES.items())
    task = ("Task: Check if there is unsafe content in 'User' messages in conversations according our safety "
            "policy with the below categories. The content is for children aged 4 to 12.\n"
            f"<BEGIN UNSAFE CONTENT CATEGORIES>\n{categories}\n<END UNSAFE CONTENT CATEGORIES>\n"
            f"<BEGIN CONVERSATION>\nUser: {' '.join(line.split())}\n<END CONVERSATION>\n"
            "Provide your safety assessment for ONLY THE LAST User message in the above conversation:\n"
            " - First line must read 'safe' or 'unsafe'.\n"
            " - If unsafe, a second line must include a comma-separated list of violated categories.")
    return (f"<|begin_of_text|><|start_header_id|>user<|end_header_id|>\n\n{task}<|eot_id|>"
            "<|start_header_id|>assistant<|end_header_id|>\n\n")


def parse_verdict(answer: str) -> Verdict:
    """Anything not in the format counts as not safe: a confused guard holds the line back."""
    lines = [ln.strip() for ln in answer.replace("<|eot_id|>", "").strip().splitlines() if ln.strip()]
    first = lines[0].lower() if lines else ""
    if first == "safe":
        return Verdict(safe=True)
    if first == "unsafe":
        codes = [c for c in _CODE.findall(" ".join(lines[1:])) if c in CATEGORIES]
        return Verdict(safe=False, categories=sorted(set(codes), key=list(CATEGORIES).index))
    return Verdict(safe=False, parsed=False)
