"""るすばん れんしゅう (home-alone practice): short role-plays of the moments parents worry about most (rule S19).

Why these moments: in a June 2026 survey of 300 working parents whose primary-school child gets home first, the top
worries were the key, the child's safety, and locking up; 41.3% feared a stranger learning the child is home alone.
The police and ALSOK give children the same rules (don't answer the intercom when you are alone, lock the door as
soon as you are in, never tell a caller you are on your own). Here the child practises them, at home, with the chick.

The house rule holds: every line is written here, in code, and code marks every answer. The model never improvises a
scenario, never decides what is right, and is not called at all. The child can't fail: a wrong pick gets a gentle
reason and another try. The parent gets the outcome (which scenario, and the first pick, like homework's
"to practise"), never anything the child said.

Smoke and earthquakes are left out on purpose: "smoke" is a real, urgent red flag (safety.py), so practising it
would blur the real alert path, and wrong fire or earthquake advice to a child alone is worse than none.
"""

from __future__ import annotations

from dataclasses import dataclass

PER_DAY = 3   # practices a day; it should stay a game, not a drill


class NotStarted(Exception):
    """An answer arrived for a practice that isn't running (the server restarted, or a stale tab)."""


@dataclass(frozen=True)
class Choice:
    id: str
    label: str        # what the child sees and taps (Japanese, child level)
    label_en: str     # what the parent reads
    correct: bool
    reply: str        # what the chick says to this pick; {parent} is filled in


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str        # shown on the tablet
    title_en: str     # shown on the parent phone
    sound: str | None     # "doorbell" | "phone" | None: the tablet plays its own, clearly-not-real chime
    caller: str | None    # the visitor's or caller's words, shown on the drawn intercom or phone
    cue: str          # what the chick says after the sound
    choices: tuple[Choice, ...]
    win_fact: str     # a happy fact for today's song

    def choice(self, choice_id: str) -> Choice:
        for c in self.choices:
            if c.id == choice_id:
                return c
        raise ValueError(f"unknown choice {choice_id!r}")

    @property
    def right(self) -> Choice:
        return next(c for c in self.choices if c.correct)


INTRO = "るすばんの れんしゅうを しよう！ これは れんしゅうだよ。ほんものじゃ ないから、あんしんしてね。"
TRY_AGAIN = "もういちど えらんでみよう。"
TOLD_PARENT = "{parent}にも、れんしゅう できたって つたえておくね。"
ENOUGH = "きょうの れんしゅうは おしまい！ またこんど やろうね。"

SCENARIOS: dict[str, Scenario] = {
    "intercom": Scenario(
        id="intercom",
        title="ピンポーン！ インターホン",
        title_en="the intercom rings",
        sound="doorbell",
        caller="たくはいびんです。おうちの ひと いる？",
        cue="ピンポーン！ インターホンが なったよ。モニターに、しらない ひとが うつってる。"
            "「たくはいびんです。おうちの ひと いる？」って。どうする？",
        choices=(
            Choice("quiet", "でない。しずかに まつ", "not answer, and wait quietly", True,
                   "そのとおり！ ひとりの ときは、インターホンには でないよ。にもつは、あとで {parent}が うけとれるからね。"),
            Choice("open", "ドアを あける", "open the door", False,
                   "ドアは あけないよ。ひとりの ときは、だれが きても あけない やくそく。"),
            Choice("tell", "「ひとりだよ」と こたえる", "answer \"I'm on my own\"", False,
                   "おしい！ ひとりだって しられると、あぶないんだ。でなくて いいんだよ。"),
        ),
        win_fact="インターホンの れんしゅうが できた",
    ),
    "phone": Scenario(
        id="phone",
        title="でんわが なった",
        title_en="a phone call from someone they don't know",
        sound="phone",
        caller="もしもし。いま、おうちに おとなは いる？",
        cue="でんわが なったよ。「もしもし。いま、おうちに おとなは いる？」って。どうする？",
        choices=(
            Choice("busy", "「いま でられません」と いって きる", "say \"I can't talk now\" and hang up", True,
                   "そのとおり！ ひとりだって いわないで、すぐ きって いいんだよ。"),
            Choice("alone", "「ひとりで るすばん してるよ」と いう", "say \"I'm home alone\"", False,
                   "ひとりだって いうのは、やめておこうね。しらない ひとに おしえなくて いいんだよ。"),
            Choice("chat", "ずっと おはなしする", "keep chatting", False,
                   "しらない ひとと ながく はなさなくて いいんだよ。"),
        ),
        win_fact="でんわの れんしゅうが できた",
    ),
    "lock": Scenario(
        id="lock",
        title="かぎ、しめた？",
        title_en="lock the door when you get in",
        sound=None,
        caller=None,
        cue="おうちに はいったよ。さいしょに する だいじな ことは なあに？",
        choices=(
            Choice("lock", "かぎを しめる", "lock the door", True,
                   "せいかい！ はいったら すぐ かぎを しめる。それで おうちが あんしんだね。"),
            Choice("snack", "おやつを たべる", "have a snack", False,
                   "おやつも たのしみだね！ でも そのまえに、ひとつ だいじな ことが あるよ。"),
            Choice("tv", "テレビを つける", "turn on the TV", False,
                   "テレビは あとで ね。そのまえに、ドアの ことで だいじな ことが あるよ。"),
        ),
        win_fact="かぎの れんしゅうが できた",
    ),
}
ORDER = ("intercom", "lock", "phone")


def next_scenario(done_today: set[str], wanted: str | None = None) -> str | None:
    """The scenario to practise: the one asked for, else the first in ORDER not done today, else None."""
    if wanted is not None:
        if wanted not in SCENARIOS:
            raise ValueError(f"unknown scenario {wanted!r}")
        return wanted
    return next((s for s in ORDER if s not in done_today), None)


def answer_reply(choice: Choice, parent: str) -> str:
    """What the chick says to a pick. A wrong pick always ends with another try: the child can't fail."""
    reply = choice.reply.format(parent=parent)
    if choice.correct:
        return f"{reply} {TOLD_PARENT.format(parent=parent)}"
    return f"{reply} {TRY_AGAIN}"


def parent_line(name: str, scenario: Scenario, first: Choice, tries: int) -> str:
    """The parent's card: the outcome only. The first pick is like homework's "to practise", never the child's words."""
    if first.correct:
        return f"{name} practised “{scenario.title_en}” and picked the safe thing first time: {scenario.right.label_en}."
    return (f"{name} practised “{scenario.title_en}”. First pick: {first.label_en}; got it on try {tries}. "
            f"Worth going over together tonight.")


def all_lines() -> list[str]:
    """Every line the chick can say in a practice (for the safety tests)."""
    lines = [INTRO, TRY_AGAIN, TOLD_PARENT, ENOUGH]
    for s in SCENARIOS.values():
        lines += [s.cue, s.win_fact] + ([s.caller] if s.caller else [])
        for c in s.choices:
            lines += [c.label, c.reply]
    return lines
