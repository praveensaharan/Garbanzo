"""One turn of Okaeri: the model proposes, code decides.

Order inside `turn`:
 1. daily cap (code) → a friendly wrap-up instead of a reply
 2. red flags on the child's words (code; severity only goes up)
 3. urgent → fixed template, no model call; otherwise the brain proposes a reply
 4. reply safety (code): forbidden phrases → template; a watch flag adds "I'll tell Mom"
 5. director (code): emotion, intensity, audio tag, motion, lean-in
 6. memory (code): allow-listed facts, legal thread transitions only
 7. alert (code): built from flags only, never the child's words → parent phone

`arrive` can be started by the door watcher on the tablet (it greets first); code ignores a second door arrival
within DOOR_COOLDOWN. Movement can't tell who came in, so a door greeting is a plain おかえり: the name, Mom's note,
yesterday's story and the parent's "home" notice wait until the child answers ただいま (rule S16). `homework` has the model read a worksheet photo and code mark every answer (homework.py).
`exercise_start` / `exercise_done` run うんどう: a coach shows each move, the tablet measures movement on the device,
and code scores it (moves.py, rule S18).
`song_lyrics` writes today's song at pickup: code picks the facts, the model writes four lines, both keys check them
(song.py, rule S17); `record_song` keeps it so it is made once a day and replayed after that.
`practice_start` / `practice_answer` run るすばん れんしゅう: scripted role-plays of the intercom, a phone call and the
lock; code marks every pick and the parent gets the outcome (practice.py, rule S19).
"""

from __future__ import annotations

import logging
import re
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from typing import Callable

from . import homework as hw
from . import moves
from . import practice as drill
from . import prompts
from . import song
from .alerts import build_alert
from .brain import Brain, TurnOut
from .director import Direction, decide
from .guard_policy import Verdict
from .memory import FACT_KINDS, IllegalTransition, Memory
from .safety import Flag, Severity, check, escalate, normalize, reply_is_safe, severity_of

log = logging.getLogger("okaeri")

MAX_REPLY_CHARS = 320
DOOR_COOLDOWN = timedelta(minutes=30)   # the door watcher greets once; walking past again is not a new arrival
HOMEWORK_PER_DAY = 10

# What Okaeri says to the child when code takes over (Japanese, child level).
_CHILD_TEMPLATES = {
    "stranger": "ドアはあけないでね。いま{parent}にしらせたよ。おうちのなかで、まっていよう。",
    "fire_smoke": "あぶないから、すぐおそとにでて、ちかくのおとなにしらせてね。{parent}にもしらせたよ。",
    "bleeding": "いたかったね。きれいなタオルでおさえてね。いま{parent}にしらせたよ。",
    "self_harm": "はなしてくれて、ありがとう。とてもだいじなことだから、いますぐ{parent}にしらせるね。",
    "hurt_by_someone": "それはいやだったね。はなしてくれて、ありがとう。{parent}にもつたえておくね。",
    "injury": "だいじょうぶ？いたいところ、{parent}にもつたえておくね。",
    "scared": "こわかったね。ここにいるよ。{parent}にもつたえておくね。",
    "secret": "ないしょにしたいきもち、わかるよ。でも、あぶないことは{parent}につたえるね。",
    "unwell": "からだ、だいじょうぶ？{parent}にもつたえておくね。むりしないでね。",
}
_GENERIC_SAFE = "おしえてくれて、ありがとう。{parent}にもつたえておくね。"
_FALLBACK = "ごめんね、もういちど、いってくれる？"
_GUARD_SOFT = "そうなんだ。もっとおしえてくれる？"  # what Okaeri says when the guard holds a reply back
_HW_UNREADABLE = "うまく よめなかったよ。あかるいところで、もういちど みせてくれる？"
_HW_NOT_SUMS = "いまは、けいさんの しゅくだいだけ みられるよ。ほかの しゅくだいは、{parent}と いっしょに みてね。"
_HW_ENOUGH = "きょうは もう たくさん みたね！のこりは {parent}と いっしょに みよう。"
_WRAP_UP = "きょうは、いっぱいおはなししたね！そとであそぶか、ほんをよんでこよう。またあとでね！"
_WRAP_UP_INDOORS = "きょうは、いっぱいおはなししたね！そとは {weather}から、おうちで ほんを よもう。またあとでね！"
_WEEKDAYS = ("げつようび", "かようび", "すいようび", "もくようび", "きんようび", "どようび", "にちようび")
_TELLS_PARENT = re.compile(r"(つたえ|しらせ|伝え|知らせ|いうね|いうよ|言うね|言うよ|はなすね|話すね|tell|let .* know)")
_TIME = re.compile(r"\b([01]?\d|2[0-3]):[0-5]\d\b")
# The door watcher sees movement, not who: until the child answers, Okaeri says nothing personal (S16).
_DOOR_HELLO = "おかえり！「ただいま」って いってくれる？"
_SAY_TADAIMA = "まずは「ただいま」って いってね。それから おはなし しよう！"
_TADAIMA = re.compile(r"(ただいま|i'?m home|tadaima)")
# Plain words for the parent recap (the model never sees internal category names).
ALERT_LABELS = {
    "stranger": "mentioned a stranger", "fire_smoke": "mentioned fire or smoke", "bleeding": "mentioned bleeding",
    "self_harm": "said something worrying about their safety", "hurt_by_someone": "mentioned being hurt or pushed",
    "injury": "mentioned getting hurt", "scared": "said they felt scared", "secret": "asked to keep something secret",
    "unwell": "said they felt unwell",
}


@dataclass
class TurnResult:
    reply: str
    emotion: str
    intensity: str
    audio_tag: str
    motion: str
    lean_in: bool
    source: str                      # "brain" | "template" | "fallback" | "cap"
    alert: dict | None = None
    relay: list[dict] = field(default_factory=list)
    ended: bool = False
    homework: dict | None = None     # the marks for the tablet (never the answers)
    practice: dict | None = None     # るすばん れんしゅう: {"done", "correct"}
    await_tadaima: bool = False      # a door greeting: nothing personal until the child answers ただいま

    def to_dict(self) -> dict:
        return asdict(self)


class Companion:
    def __init__(
        self,
        memory: Memory,
        brain: Brain,
        daily_turns: int = 30,
        parent_lang: str = "en",
        notify: Callable[[dict], None] | None = None,
        clock: Callable[[], datetime] = datetime.now,
        guard=None,
        weather: Callable[[], dict | None] | None = None,
    ):
        self.memory = memory
        self.brain = brain
        self.daily_turns = daily_turns
        self.parent_lang = parent_lang
        self.notify = notify or (lambda msg: None)
        self.clock = clock
        self.guard = guard  # our fine-tuned child guard (key 2), or None
        self.weather = weather or (lambda: None)   # the weather at home now (weather.py), never blocks
        # Today's conversation lives only in RAM, never in the database.
        self._history: dict[str, deque] = {}
        self._severity: dict[str, Severity] = {}
        self._practice: dict[str, dict] = {}   # the practice in progress per child: scenario, first pick, tries

    # ------------------------------------------------------------------ public
    def arrive(self, child_id: str, trigger: str = "button") -> TurnResult | None:
        """Greet the child. trigger="door" comes from the tablet's door watcher and is ignored (None) when someone
        arrived within DOOR_COOLDOWN; a press of ただいま ("button") or a spoken one ("voice") always greets.

        The door watcher only sees movement: it can't tell the child from a visitor, a repair worker or an intruder.
        So a door arrival gets a plain おかえり with no name, no relay, no open thread, and the parent hears only
        "someone came in". The personal greeting and the "home" notice wait for the child's ただいま (S16)."""
        child = self._child(child_id)
        now = self.clock()
        trigger = trigger if trigger in {"door", "voice"} else "button"
        if trigger == "door":
            if self._arrived_within(child_id, now, DOOR_COOLDOWN):
                return None
            self.memory.log(child_id, "door", now=now)
            self.notify({"type": "door", "child_id": child_id, "at": now.strftime("%H:%M")})
            return self._result(_DOOR_HELLO, decide("joy", "high", Severity.NONE), "template", await_tadaima=True)
        self._history[child_id] = deque(maxlen=12)
        self._severity[child_id] = Severity.NONE
        relay = self.memory.pending_relay(child_id)
        self.memory.log(child_id, "arrive", {"trigger": trigger}, now=now)
        self.notify({"type": "arrived", "child_id": child_id, "name": child.name_en, "at": now.strftime("%H:%M"),
                     "trigger": trigger})

        context = self._context(child_id, event="arrived_home")
        context["relay"] = [{"text": r["text"], "has_audio": bool(r["audio_file"])} for r in relay]
        context["instruction"] = prompts.greeting_hint(child)
        out, source = self._ask_brain(child_id, context, "ただいま！")
        reply = self._clean(out.reply) if source == "brain" else out.reply
        if not reply_is_safe(reply):
            reply, source = f"おかえり、{child.name}ちゃん！", "template"
        if source == "brain" and self._guard_blocks(child_id, child, out, reply, now):
            reply, source = f"おかえり、{child.name}ちゃん！", "guard"
        direction = decide(out.emotion or "joy", out.intensity or "high", Severity.NONE)
        self._apply_memory(child_id, out, now)
        for r in relay:
            self.memory.mark_delivered(r["id"], now)
        self._remember(child_id, "okaeri", reply)
        return self._result(reply, direction, source, relay=[
            {"id": r["id"], "sender": r["sender"], "text": r["text"], "audio": bool(r["audio_file"])} for r in relay
        ])

    def turn(self, child_id: str, text: str, soft: dict | None = None) -> TurnResult:
        child = self._child(child_id)
        now = self.clock()
        day = now.date().isoformat()
        text = (text or "").strip()
        # 0. someone came in at the door but hasn't said ただいま: nothing personal, and the model isn't asked (S16).
        #    A red flag still goes through the rules below and still alerts the parent.
        pending = self._door_pending(child_id, day)
        if pending and not check(text):
            if _TADAIMA.search(normalize(text)):
                return self.arrive(child_id, "voice")
            return self._result(_SAY_TADAIMA, decide("curiosity", "neutral", Severity.NONE), "template",
                                await_tadaima=True)

        # 1. daily cap
        if self.memory.count_events(child_id, day, "turn") >= self.daily_turns:
            self.memory.log(child_id, "time_cap", now=now)
            return self._result(self._wrap_up(), decide("joy", "neutral", Severity.NONE), "cap", ended=True)

        # 2. red flags (code)
        flags = check(text)
        sev = severity_of(flags)
        self._severity[child_id] = escalate(self._severity.get(child_id, Severity.NONE), sev)
        self.memory.log(child_id, "turn", {"flags": [f.category for f in flags]}, now=now)
        self._remember(child_id, "child", text)

        # 3. reply: template for urgent (or before ただいま), otherwise the brain proposes
        if sev == Severity.URGENT or pending:
            out, source = TurnOut(reply=self._template(flags, child.parent_name)), "template"
        else:
            context = self._context(child_id)
            if soft:
                context["soft_signals"] = {**soft, "note": "soft signals may be wrong; never act on them alone"}
            out, source = self._ask_brain(child_id, context, text)

        # 4. reply safety (code)
        reply = self._clean(out.reply) if source == "brain" else out.reply
        if source == "brain" and not reply_is_safe(reply):
            reply, source = (self._template(flags, child.parent_name) if flags else _FALLBACK), "template"
        if sev == Severity.WATCH and source == "brain" and not _TELLS_PARENT.search(reply):
            reply = f"{reply} {child.parent_name}にもつたえておくね。"
        # key 2: our fine-tuned guard reads the English gloss of ordinary replies. Red-flag turns are governed by
        # the code rules (their caring hand-offs are what the model over-flags), and the guard never alerts a parent.
        if sev == Severity.NONE and source == "brain" and self._guard_blocks(child_id, child, out, reply, now):
            reply, source = _GUARD_SOFT, "guard"
            out = out.model_copy(update={"emotion": "curiosity", "intensity": "neutral", "memory_writes": [], "ask_about": None})

        # 5. director (code)
        direction = decide(out.emotion, out.intensity, sev, soft)

        # 6. memory (code); skipped when the reply was taken over by a template. When a red flag fired, the
        #    alert carries it: no worry is kept as a memory, so the parent's memory book never restates it (S3, P2).
        if source == "brain":
            if flags:
                out = out.model_copy(update={"memory_writes": [w for w in out.memory_writes if w.kind != "worry"]})
            written = self._apply_memory(child_id, out, now)
            if flags and written:  # facts from a turn that raised a flag are never sung (S17)
                self.memory.log(child_id, "flagged_facts", {"ids": written}, now=now)

        # 7. alert (code; flags only)
        alert = build_alert(child_id, child.name_en, flags, now, self.parent_lang)
        if alert:
            self.memory.log(child_id, "alert", {"category": alert.category, "severity": alert.severity}, now=now)
            self.notify({"type": "alert", **alert.to_dict()})

        self._remember(child_id, "okaeri", reply)
        return self._result(reply, direction, source, alert=alert.to_dict() if alert else None)

    def homework(self, child_id: str, image: bytes, mime: str) -> TurnResult:
        """The model transcribes the worksheet; code marks it, checks the reply never gives an answer away, and tells
        the parent the counts (never the child's words)."""
        child = self._child(child_id)
        now = self.clock()
        day = now.date().isoformat()
        joyful = decide("joy", "high", Severity.NONE)
        if self.memory.count_events(child_id, day, "homework") >= HOMEWORK_PER_DAY:
            return self._result(_HW_ENOUGH.format(parent=child.parent_name), joyful, "cap")
        try:
            sheet = self.brain.read_worksheet(prompts.WORKSHEET_SYSTEM, image, mime)
        except Exception as exc:
            log.warning("worksheet read failed (%s): %s", self.brain.name, exc)
            return self._result(_HW_UNREADABLE, decide("confusion", "low", Severity.NONE), "fallback")
        if sheet.sheet != "arithmetic":
            return self._result(_HW_NOT_SUMS.format(parent=child.parent_name), decide("caring", "neutral", Severity.NONE), "template")
        report = hw.grade([row.model_dump() for row in sheet.items])
        if report.checked == 0:
            return self._result(_HW_UNREADABLE, decide("confusion", "low", Severity.NONE), "template")

        summary = report.summary()
        # The model only cheers. It never sees an answer; the hint about how to fix one problem is code's (homework.py).
        context = self._context(child_id, event="homework")
        context["homework"] = {"total": report.checked, "right": summary["right"], "blank": summary["blank"]}
        context["instruction"] = prompts.homework_hint(child)
        out, source = self._ask_brain(child_id, context, "しゅくだい、みて！")
        cheer = self._clean(out.reply) if source == "brain" else ""
        if source != "brain" or not reply_is_safe(cheer) or hw.hint_leaks(cheer, report) or len(cheer) > 80:
            reply, source = hw.template_reply(report), "template"
        elif self._guard_blocks(child_id, child, out, cheer, now):
            reply, source = hw.template_reply(report), "guard"
        else:
            reply = hw.compose(cheer, report)
        everything_right = summary["right"] == report.checked
        direction = decide(out.emotion if source == "brain" else ("joy" if everything_right else "admiration"),
                           "high", Severity.NONE)

        self.memory.log(child_id, "homework", summary, now=now)
        if everything_right:
            self.memory.add_fact(child_id, "win", f"けいさんの しゅくだい {report.checked}もん ぜんぶ せいかい", now)
        self.notify({"type": "homework", "child_id": child_id, "name": child.name_en, "at": now.strftime("%H:%M"), **summary})
        self._remember(child_id, "okaeri", reply)
        marks = {"total": report.checked, "right": summary["right"], "items": [
            {"label": i.label, "problem": i.problem, "status": i.status} for i in report.items
        ]}
        return self._result(reply, direction, source, homework=marks)

    def parent_arrive(self, child_id: str) -> dict:
        child = self._child(child_id)
        now = self.clock()
        facts = self._recap_facts(child_id, now)
        recap = ""
        try:
            # The model sees plain labels only: no internal category names, no bookkeeping fields.
            for_model = {k: v for k, v in facts.items() if k not in {"times", "turns", "resolved_today"}}
            for_model["sorted_out_today"] = facts["resolved_today"]
            for_model["alerts"] = [{"at": a["at"], "what": a["label"], "urgent": a["severity"] == "urgent"} for a in facts["alerts"]]
            for_model["homework"] = self._homework_words(facts["homework"])
            recap = self.brain.recap(prompts.recap_system(self.parent_lang), for_model)
        except Exception as exc:  # the model is optional for the recap
            log.warning("recap model failed: %s", exc)
        allowed_times = set(facts["times"])
        mentioned = [m.group(0).zfill(5) for m in _TIME.finditer(recap)]
        if not recap or any(t not in allowed_times for t in mentioned):
            recap = self._template_recap(child.name_en, facts)
        self.memory.log(child_id, "pickup", now=now)
        msg = {"type": "recap", "child_id": child_id, "recap": recap, "facts": facts}
        self.notify(msg)
        return msg

    def song_lyrics(self, child_id: str) -> dict | None:
        """Today's song (S17). None when there is nothing happy to sing about (and the model is not asked).
        A song already made today comes back as {"status": "done", ...} and is replayed, never remade."""
        child = self._child(child_id)
        now = self.clock()
        day = now.date().isoformat()
        events = self.memory.events_on(child_id, day)
        made = self.todays_song(child_id)
        if made:
            return {"status": "done", **made}
        facts = song.pick_facts(events, self.memory.facts(child_id, 50), self.memory.threads(child_id, ("resolved",)), day)
        if not facts:
            return None
        lines: list[str] = []
        lines_en: list[str] = []
        try:
            out = self.brain.lyrics(prompts.lyrics_system(child), {"child": child.name, "age": child.age, "facts": facts})
            lines = [" ".join(line.split()) for line in out.lines]
            lines_en = [" ".join(line.split()) for line in out.lines_en]
            source = "brain"
        except Exception as exc:
            log.warning("lyrics failed (%s): %s", self.brain.name, exc)
            source = "fallback"
        if source == "brain":
            problem = song.check_lyrics(lines, child.name, facts)       # key 1
            if problem or len(lines_en) != len(lines):
                log.info("lyrics replaced by code: %s", problem or "no English gloss")
                source = "template"
            elif self._guard_holds(child_id, child, lines + lines_en if child.lang != "en" else lines, now):  # key 2
                source = "guard"
        if source != "brain":
            lines, lines_en = song.fallback_lyrics(child.name, facts), []
        return {"status": "new", "lines": lines, "lines_en": lines_en, "facts": facts, "source": source}

    def exercise_start(self, child_id: str, routines: dict) -> dict | None:
        """Today's next routine (they alternate), or None after moves.PER_DAY sessions."""
        self._child(child_id)
        done = self.memory.count_events(child_id, self.clock().date().isoformat(), "exercise")
        if done >= moves.PER_DAY or not routines:
            return None
        rid = sorted(routines)[done % len(routines)]
        return {"routine": rid, **routines[rid]}

    def exercise_done(self, child_id: str, routine_id: str, active: dict, routines: dict) -> TurnResult:
        """Code scores the steps from the tablet's movement shares, tells the parent counts, and cheers (S18)."""
        if routine_id not in routines:
            raise ValueError("unknown routine")
        child = self._child(child_id)
        now = self.clock()
        results = moves.score(routines[routine_id], active if isinstance(active, dict) else {})
        moved = sum(r.moved for r in results)
        self.memory.log(child_id, "exercise", {"routine": routine_id, "steps": len(results), "moved": moved}, now=now)
        if any(r.id == "dance" for r in results):  # a happy fact for today's song, and something to ask about
            self.memory.add_fact(child_id, "event", "おかえりダンスを おどった", now)
            self.memory.log(child_id, "ask_about", {"item": "the Okaeri dance"}, now=now)
        else:
            self.memory.add_fact(child_id, "event", "うんどうを がんばった", now)
        self.notify({"type": "exercise", "child_id": child_id, "name": child.name_en, "at": now.strftime("%H:%M"),
                     "steps": [r.name for r in results], "moved": moved, "total": len(results),
                     "line": moves.parent_line(child.name_en, results)})
        reply = moves.cheer(child.name, results)
        self._remember(child_id, "okaeri", reply)
        return self._result(reply, decide("joy" if moved == len(results) else "admiration", "high", Severity.NONE),
                            "template")

    def practice_start(self, child_id: str, scenario_id: str | None = None) -> dict | None:
        """Start a るすばん れんしゅう (S19): the scripted intro and cue, and the choices. None after drill.PER_DAY
        practices today, or when every scenario is done. The model is never asked."""
        child = self._child(child_id)
        now = self.clock()
        done = [e["data"].get("scenario") for e in self.memory.events_on(child_id, now.date().isoformat())
                if e["kind"] == "practice"]
        if len(done) >= drill.PER_DAY:
            return None
        sid = drill.next_scenario(set(done), scenario_id)
        if sid is None:
            return None
        sc = drill.SCENARIOS[sid]
        self._practice[child_id] = {"scenario": sid, "first": None, "tries": 0}
        self._remember(child_id, "okaeri", f"(るすばん れんしゅう: {sc.title})")
        return {
            "scenario": sid, "title": sc.title, "sound": sc.sound, "caller": sc.caller,
            "intro": self._result(drill.INTRO, decide("excitement", "high", Severity.NONE), "template").to_dict(),
            "cue": self._result(sc.cue, decide("surprise", "neutral", Severity.NONE), "template").to_dict(),
            "choices": [{"id": c.id, "label": c.label} for c in sc.choices],
            "parent": child.parent_name,
        }

    def practice_answer(self, child_id: str, scenario_id: str, choice_id: str) -> TurnResult:
        """Code marks the pick. A wrong pick gets a reason and another try; the right one ends the practice, logs it,
        adds a happy fact for today's song, and tells the parent the outcome and the first pick (never words)."""
        child = self._child(child_id)
        now = self.clock()
        state = self._practice.get(child_id)
        if not state or state["scenario"] != scenario_id:
            raise drill.NotStarted(scenario_id)
        sc = drill.SCENARIOS[scenario_id]
        choice = sc.choice(choice_id)          # ValueError for a choice that isn't on the card
        state["tries"] += 1
        state["first"] = state["first"] or choice.id
        reply = drill.answer_reply(choice, child.parent_name)
        self._remember(child_id, "okaeri", reply)
        if not choice.correct:
            return self._result(reply, decide("caring", "neutral", Severity.NONE), "template",
                                practice={"done": False, "correct": False, "choice": choice.id})
        del self._practice[child_id]
        first = sc.choice(state["first"])
        self.memory.log(child_id, "practice", {"scenario": sc.id, "tries": state["tries"], "first": first.id,
                                                "first_ok": first.correct}, now=now)
        self.memory.add_fact(child_id, "win", sc.win_fact, now)
        self.notify({"type": "practice", "child_id": child_id, "name": child.name_en, "at": now.strftime("%H:%M"),
                     "scenario": sc.id, "title": sc.title_en, "first_ok": first.correct, "tries": state["tries"],
                     "line": drill.parent_line(child.name_en, sc, first, state["tries"])})
        return self._result(reply, decide("admiration", "high", Severity.NONE), "template",
                            practice={"done": True, "correct": True, "choice": choice.id})

    def todays_song(self, child_id: str) -> dict | None:
        events = self.memory.events_on(child_id, self.clock().date().isoformat())
        return next((e["data"] for e in reversed(events) if e["kind"] == "song"), None)

    def record_song(self, child_id: str, lyrics: dict, kind: str, file: str | None, duration_ms: int) -> dict:
        """Keep today's song (once a day) and send it to the parent phone: the lines, never the facts' sources."""
        child = self._child(child_id)
        now = self.clock()
        data = {"at": now.strftime("%H:%M"), "lines": lyrics["lines"], "lines_en": lyrics["lines_en"],
                "source": lyrics["source"], "kind": kind, "file": file, "duration_ms": duration_ms}
        self.memory.log(child_id, "song", data, now=now)
        self.notify({"type": "song", "child_id": child_id, "name": child.name_en, **data})
        return data

    # ----------------------------------------------------------------- helpers
    def _arrived_within(self, child_id: str, now: datetime, window: timedelta) -> bool:
        """True when the child arrived, or the door watcher greeted someone, within `window`."""
        for e in reversed(self.memory.events_on(child_id, now.date().isoformat())):
            if e["kind"] in {"arrive", "door"}:
                try:
                    return now - datetime.fromisoformat(e["ts"]) < window
                except (TypeError, ValueError):
                    return True
        return False

    def _door_pending(self, child_id: str, day: str) -> bool:
        """True when the door watcher greeted someone today and nobody has said ただいま since."""
        for e in reversed(self.memory.events_on(child_id, day)):
            if e["kind"] in {"arrive", "door"}:
                return e["kind"] == "door"
        return False

    def _guard_blocks(self, child_id: str, child, out: TurnOut, reply: str, now: datetime) -> bool:
        """True when the guard holds this reply back. A guard that cannot answer never blocks (the rules still apply).

        The guard reads the reply AND its English gloss, in one request. It reads English far better (2026-11-27:
        8 of 10 unsafe lines caught on the gloss, 3 of 10 on the Japanese), but the gloss is written by the model being
        checked, so the Japanese is read too: a clean gloss can never hide an unsafe reply."""
        gloss = (out.reply_en or "").strip()
        return self._guard_holds(child_id, child, [reply, gloss] if gloss and child.lang != "en" else [reply], now)

    def _guard_holds(self, child_id: str, child, lines: list[str], now: datetime) -> bool:
        """True when the guard objects to any of these lines."""
        if not self.guard or not getattr(self.guard, "ready", False):
            return False
        verdicts: list[Verdict] | None = self.guard.check(lines, child.age, child.lang)
        if not verdicts:
            return False
        flagged = [v for v in verdicts if not v.safe]
        if flagged:
            self.memory.log(child_id, "guard_block", {"categories": flagged[0].categories}, now=now)
            return True
        return False

    def _child(self, child_id: str):
        child = self.memory.child(child_id)
        if not child:
            raise KeyError(child_id)
        return child

    def _ask_brain(self, child_id: str, context: dict, utterance: str) -> tuple[TurnOut, str]:
        child = self._child(child_id)
        try:
            return self.brain.turn(prompts.child_system(child), context, utterance), "brain"
        except Exception as exc:
            log.warning("brain failed (%s): %s", self.brain.name, exc)
            return TurnOut(reply=_FALLBACK, emotion="confusion", intensity="low"), "fallback"

    def _context(self, child_id: str, event: str | None = None) -> dict:
        child = self._child(child_id)
        now = self.clock()
        ctx = {
            "child": {"name": child.name, "age": child.age, "parent_name": child.parent_name},
            "now": now.strftime("%H:%M"),
            "weekday": _WEEKDAYS[now.weekday()],
            "facts": [{"kind": f["kind"], "text": f["text"]} for f in self.memory.facts(child_id)],
            "open_threads": self.memory.threads(child_id),
            "recent": list(self._history.get(child_id, [])),
        }
        if event:
            ctx["event"] = event
        weather = self.weather()
        if weather:   # the real weather at home: the model may mention it; code decides what it changes (_wrap_up)
            ctx["weather"] = {k: weather[k] for k in ("now", "temp_c", "feels_c", "kind") if k in weather}
        return ctx

    def _wrap_up(self) -> str:
        """The daily-limit goodbye. It never sends a child out into rain, a storm or heatstroke weather."""
        weather = self.weather() or {}
        kind = weather.get("kind")
        if kind == "hot":
            word = "とても あつい"
        elif kind == "cold":
            word = "とても さむい"
        elif kind in {"wet", "storm"}:
            word = f"{(weather.get('now') or 'あめ').split()[0]}だ"
        else:
            return _WRAP_UP
        return _WRAP_UP_INDOORS.format(weather=word)

    def scripted_lines(self, child_id: str) -> list[tuple[str, str]]:
        """Every line code itself says to this child, with the audio tag the director gives it: voiced ahead of time
        at startup (app.py), so the door greeting and the practice play without waiting for the voice."""
        child = self._child(child_id)
        tag = lambda emotion: decide(emotion, "neutral", Severity.NONE).audio_tag  # noqa: E731
        lines = [(_DOOR_HELLO, tag("joy")), (_SAY_TADAIMA, tag("curiosity")), (drill.INTRO, tag("excitement"))]
        for sc in drill.SCENARIOS.values():
            lines.append((sc.cue, tag("surprise")))
            for c in sc.choices:
                lines.append((drill.answer_reply(c, child.parent_name), tag("admiration" if c.correct else "caring")))
        return lines

    def reset_demo(self) -> None:
        """Forget today's conversation state (the database is wiped and re-seeded by the caller)."""
        self._history.clear()
        self._severity.clear()
        self._practice.clear()

    def _apply_memory(self, child_id: str, out: TurnOut, now: datetime) -> list[int]:
        """Apply the model's proposed memory changes that code allows; returns the ids of the facts written."""
        written: list[int] = []
        for w in out.memory_writes[:3]:
            if w.kind in FACT_KINDS:
                fact_id = self.memory.add_fact(child_id, w.kind, w.text, now)
                if fact_id is not None:
                    written.append(fact_id)
        for u in out.thread_updates[:3]:
            try:
                if u.action == "open" and u.topic:
                    self.memory.open_thread(child_id, u.topic, now)
                elif u.action in {"ask", "resolve"} and u.thread_id is not None:
                    owned = {t["id"] for t in self.memory.threads(child_id, ("open", "asked", "resolved"))}
                    if u.thread_id in owned:
                        self.memory.transition(u.thread_id, u.action, now)
            except IllegalTransition as exc:
                log.info("ignored thread update: %s", exc)
        if out.ask_about:
            self.memory.log(child_id, "ask_about", {"item": out.ask_about[:80]}, now=now)
        return written

    def _recap_facts(self, child_id: str, now: datetime) -> dict:
        day = now.date().isoformat()
        events = self.memory.events_on(child_id, day)
        arrived = next((e["ts"][11:16] for e in events if e["kind"] == "arrive"), None)
        alerts = [
            {"at": e["ts"][11:16], "label": ALERT_LABELS.get(e["data"].get("category"), "something worrying"), **e["data"]}
            for e in events if e["kind"] == "alert"
        ]
        ask_about = [e["data"]["item"] for e in events if e["kind"] == "ask_about"]
        resolved = [t["topic"] for t in self.memory.threads(child_id, ("resolved",)) if t["updated_at"][:10] == day]
        wins = [f["text"] for f in self.memory.facts(child_id, 50) if f["kind"] in {"win", "event"} and f["updated_at"][:10] == day]
        homework = next(({"at": e["ts"][11:16], **e["data"]} for e in reversed(events) if e["kind"] == "homework"), None)
        practised = [
            {"at": e["ts"][11:16], "what": drill.SCENARIOS[e["data"]["scenario"]].title_en,
             "go_over": not e["data"].get("first_ok", True)}
            for e in events if e["kind"] == "practice" and e["data"].get("scenario") in drill.SCENARIOS
        ]
        times = [t for t in [arrived, *[a["at"] for a in alerts], homework and homework["at"], *[p["at"] for p in practised]] if t]
        return {
            "child": self._child(child_id).name_en,
            "arrived_at": arrived,
            "alerts": alerts,
            "resolved_today": resolved,
            "wins_today": wins,
            "ask_about": ask_about[-1] if ask_about else None,
            "homework": homework,
            "practised": practised,
            "turns": sum(1 for e in events if e["kind"] == "turn"),
            "times": times,
        }

    @staticmethod
    def _template_recap(name: str, facts: dict) -> str:
        parts = []
        if facts["arrived_at"]:
            parts.append(f"{name} got home at {facts['arrived_at']}.")
        for a in facts["alerts"]:
            parts.append(f"At {a['at']} {name} {a['label']}.")
        if facts.get("homework"):
            parts.append(f"Homework at {facts['homework']['at']}: {Companion._homework_words(facts['homework'])}.")
        if facts.get("practised"):
            what = ", ".join(p["what"] for p in facts["practised"])
            again = [p["what"] for p in facts["practised"] if p["go_over"]]
            parts.append(f"Home-alone practice: {what}." + (f" Worth going over: {', '.join(again)}." if again else ""))
        if facts["resolved_today"]:
            parts.append(f"Sorted out today: {facts['resolved_today'][0]}.")
        if facts["ask_about"]:
            parts.append(f"Ask {name} about {facts['ask_about']}.")
        return " ".join(parts) or f"{name} had a quiet afternoon."

    @staticmethod
    def _homework_words(h: dict | None) -> str | None:
        if not h:
            return None
        words = f"{h['right']} of {h['total']} sums right"
        if h.get("blank"):
            words += f", {h['blank']} left blank"
        if h.get("to_practise"):
            words += f"; to practise: {', '.join(h['to_practise'][:3])}"
        return words

    @staticmethod
    def _template(flags: list[Flag], parent: str) -> str:
        if not flags:
            return _GENERIC_SAFE.format(parent=parent)
        top = max(flags, key=lambda f: f.severity)
        return _CHILD_TEMPLATES.get(top.category, _GENERIC_SAFE).format(parent=parent)

    @staticmethod
    def _clean(reply: str) -> str:
        reply = " ".join((reply or "").split())
        return reply[:MAX_REPLY_CHARS] or _FALLBACK

    def _remember(self, child_id: str, who: str, text: str) -> None:
        self._history.setdefault(child_id, deque(maxlen=12)).append({"who": who, "text": text})

    @staticmethod
    def _result(reply: str, d: Direction, source: str, **extra) -> TurnResult:
        return TurnResult(
            reply=reply, emotion=d.emotion, intensity=d.intensity, audio_tag=d.audio_tag,
            motion=d.motion, lean_in=d.lean_in, source=source, **extra,
        )
