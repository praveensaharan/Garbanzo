"""The language model behind Okaeri, behind one small interface.

* `FoundryBrain`: a GPT deployment on Microsoft Foundry with a strict JSON schema (the default when AZURE_AI_* is set).
* `GeminiBrain`: Gemini with a strict JSON schema.
* `MetaBrain`: Meta's developer API (Responses format), the same schemas as Foundry. Chosen with OKAERI_LLM=meta.
* `MockBrain`: deterministic rules, for tests, offline rehearsal and as a fallback.

Besides talking, the brain reads homework photos (`read_worksheet`): it transcribes, it never grades.

Whatever the brain returns is only a *proposal*: companion.py checks it (safety,
allow-lists, thread state machine) before anything is said or stored.
"""

from __future__ import annotations

import json
import re
from typing import Protocol

from pydantic import BaseModel, Field


class MemoryWrite(BaseModel):
    kind: str = Field(description="one of: friend, like, dislike, win, worry, routine, event")
    text: str = Field(description="one short fact, under 100 characters, in the child's language")


class ThreadUpdate(BaseModel):
    thread_id: int | None = Field(default=None, description="id of an existing thread from the context, if any")
    topic: str | None = Field(default=None, description="for action 'open': a short description of the new unfinished story")
    action: str = Field(description="one of: open, ask, resolve")


class TurnOut(BaseModel):
    reply: str = Field(description="what Okaeri says, 1-2 short sentences")
    reply_en: str = Field(default="", description="the same reply translated into plain English (for the safety check)")
    emotion: str | None = Field(default=None, description="one of the 13 allowed emotions")
    intensity: str | None = Field(default=None, description="low, neutral or high")
    memory_writes: list[MemoryWrite] = Field(default_factory=list)
    thread_updates: list[ThreadUpdate] = Field(default_factory=list)
    ask_about: str | None = Field(default=None, description="something nice the parent should ask about later, if any")


class WorksheetRow(BaseModel):
    label: str = Field(description="the problem's number as printed, e.g. (2)")
    expression: str = Field(description="the problem in ASCII: digits, + - * / ( ) and '.'")
    child_answer: str = Field(description="what the child wrote, exactly; '' if blank, '?' if unreadable")


class WorksheetOut(BaseModel):
    sheet: str = Field(description="arithmetic, other or not_homework")
    items: list[WorksheetRow] = Field(default_factory=list)


class LyricsOut(BaseModel):
    lines: list[str] = Field(description="exactly 4 short lines of a children's song, in Japanese")
    lines_en: list[str] = Field(default_factory=list, description="the same 4 lines in plain English (a safety model reads them)")


LYRICS_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "lines": {"type": "array", "items": {"type": "string"}},
        "lines_en": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["lines", "lines_en"],
}


class Brain(Protocol):
    name: str

    def turn(self, system: str, context: dict, utterance: str) -> TurnOut: ...

    def recap(self, system: str, facts: dict) -> str: ...

    def read_worksheet(self, system: str, image: bytes, mime: str) -> WorksheetOut: ...

    def lyrics(self, system: str, payload: dict) -> LyricsOut: ...


class GeminiBrain:
    name = "gemini"

    def __init__(self, api_key: str, model: str, ledger=None):
        from google import genai  # imported lazily so tests don't need the SDK configured

        self.ledger = ledger
        self._genai = genai
        self.client = genai.Client(api_key=api_key)
        self.model = model

    def turn(self, system: str, context: dict, utterance: str) -> TurnOut:
        from google.genai import types

        payload = json.dumps({"context": context, "child_said": utterance}, ensure_ascii=False)
        resp = self.client.models.generate_content(
            model=self.model,
            contents=payload,
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type="application/json",
                response_schema=TurnOut,
                temperature=0.8,
                max_output_tokens=800,
            ),
        )
        if self.ledger:
            self.ledger.record("gemini", "llm_call", 1, model=self.model)
        parsed = getattr(resp, "parsed", None)
        return parsed if isinstance(parsed, TurnOut) else TurnOut.model_validate_json(resp.text or "{}")

    def recap(self, system: str, facts: dict) -> str:
        from google.genai import types

        resp = self.client.models.generate_content(
            model=self.model,
            contents=json.dumps(facts, ensure_ascii=False),
            config=types.GenerateContentConfig(system_instruction=system, temperature=0.4, max_output_tokens=300),
        )
        return (resp.text or "").strip()

    def read_worksheet(self, system: str, image: bytes, mime: str) -> WorksheetOut:
        from google.genai import types

        resp = self.client.models.generate_content(
            model=self.model,
            contents=[types.Part.from_bytes(data=image, mime_type=mime), "Read this worksheet."],
            config=types.GenerateContentConfig(
                system_instruction=system, response_mime_type="application/json", response_schema=WorksheetOut,
                temperature=0, max_output_tokens=1500,
            ),
        )
        if self.ledger:
            self.ledger.record("gemini", "llm_call", 1, model=self.model)
        parsed = getattr(resp, "parsed", None)
        return parsed if isinstance(parsed, WorksheetOut) else WorksheetOut.model_validate_json(resp.text or "{}")

    def lyrics(self, system: str, payload: dict) -> LyricsOut:
        from google.genai import types

        resp = self.client.models.generate_content(
            model=self.model,
            contents=json.dumps(payload, ensure_ascii=False),
            config=types.GenerateContentConfig(
                system_instruction=system, response_mime_type="application/json", response_schema=LyricsOut,
                temperature=0.9, max_output_tokens=400,
            ),
        )
        if self.ledger:
            self.ledger.record("gemini", "llm_call", 1, model=self.model)
        parsed = getattr(resp, "parsed", None)
        return parsed if isinstance(parsed, LyricsOut) else LyricsOut.model_validate_json(resp.text or "{}")


WORKSHEET_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "sheet": {"type": "string", "enum": ["arithmetic", "other", "not_homework"]},
        "items": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "properties": {"label": {"type": "string"}, "expression": {"type": "string"}, "child_answer": {"type": "string"}},
            "required": ["label", "expression", "child_answer"],
        }},
    },
    "required": ["sheet", "items"],
}


def _turn_schema() -> dict:
    """TurnOut as a strict JSON schema (OpenAI structured outputs: every field required, nulls explicit)."""
    from .director import EMOTIONS, INTENSITIES
    from .memory import FACT_KINDS

    def nullable(schema: dict) -> dict:
        return {"anyOf": [schema, {"type": "null"}]}

    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "reply": {"type": "string"},
            "reply_en": {"type": "string"},
            "emotion": nullable({"type": "string", "enum": list(EMOTIONS)}),
            "intensity": nullable({"type": "string", "enum": list(INTENSITIES)}),
            "memory_writes": {"type": "array", "items": {
                "type": "object", "additionalProperties": False,
                "properties": {"kind": {"type": "string", "enum": list(FACT_KINDS)}, "text": {"type": "string"}},
                "required": ["kind", "text"],
            }},
            "thread_updates": {"type": "array", "items": {
                "type": "object", "additionalProperties": False,
                "properties": {
                    "thread_id": nullable({"type": "integer"}),
                    "topic": nullable({"type": "string"}),
                    "action": {"type": "string", "enum": ["open", "ask", "resolve"]},
                },
                "required": ["thread_id", "topic", "action"],
            }},
            "ask_about": nullable({"type": "string"}),
        },
        "required": ["reply", "reply_en", "emotion", "intensity", "memory_writes", "thread_updates", "ask_about"],
    }


class FoundryBrain:
    """A GPT deployment on Microsoft Foundry (Azure OpenAI), via the OpenAI-compatible v1 endpoint."""

    name = "foundry"

    def __init__(self, endpoint: str, api_key: str, deployment: str, effort: str = "minimal", transport=None,
                 ledger=None):
        import httpx

        self.ledger = ledger
        self.url = f"{endpoint.rstrip('/')}/openai/v1/chat/completions"
        self.deployment = deployment
        self.effort = effort  # gpt-5 family: minimal | low | medium | high (minimal = fastest)
        self.client = httpx.Client(timeout=30, headers={"api-key": api_key}, transport=transport)
        self.schema = _turn_schema()
        self.last_latency_ms = 0

    def _post(self, body: dict) -> str:
        import time

        started = time.perf_counter()
        resp = self.client.post(self.url, json={"model": self.deployment, "reasoning_effort": self.effort, **body})
        self.last_latency_ms = round((time.perf_counter() - started) * 1000)
        resp.raise_for_status()
        if self.ledger:
            usage = resp.json().get("usage") or {}
            self.ledger.record("foundry", "llm_call", 1, model=self.deployment, ms=self.last_latency_ms,
                               tokens_in=usage.get("prompt_tokens"), tokens_out=usage.get("completion_tokens"))
        choice = (resp.json().get("choices") or [{}])[0]
        content = (choice.get("message") or {}).get("content")
        if not content:
            raise RuntimeError(f"empty reply (finish_reason={choice.get('finish_reason')})")
        return content

    def turn(self, system: str, context: dict, utterance: str) -> TurnOut:
        content = self._post({
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps({"context": context, "child_said": utterance}, ensure_ascii=False)},
            ],
            "max_completion_tokens": 1200,
            "response_format": {"type": "json_schema", "json_schema": {"name": "okaeri_turn", "strict": True, "schema": self.schema}},
        })
        return TurnOut.model_validate_json(content)

    def recap(self, system: str, facts: dict) -> str:
        return self._post({
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(facts, ensure_ascii=False)},
            ],
            "max_completion_tokens": 600,
        }).strip()

    def read_worksheet(self, system: str, image: bytes, mime: str) -> WorksheetOut:
        import base64

        data_url = f"data:{mime};base64,{base64.b64encode(image).decode()}"
        content = self._post({
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": [
                    {"type": "text", "text": "Read this worksheet."},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ]},
            ],
            "max_completion_tokens": 1500,
            "response_format": {"type": "json_schema", "json_schema": {"name": "worksheet", "strict": True, "schema": WORKSHEET_SCHEMA}},
        })
        return WorksheetOut.model_validate_json(content)

    def lyrics(self, system: str, payload: dict) -> LyricsOut:
        content = self._post({
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            "max_completion_tokens": 800,
            "response_format": {"type": "json_schema", "json_schema": {"name": "lyrics", "strict": True, "schema": LYRICS_SCHEMA}},
        })
        return LyricsOut.model_validate_json(content)


META_URL = "https://api.meta.ai/v1/responses"


class MetaBrain(FoundryBrain):
    """Meta's developer API (Responses format). Same prompts, schemas and checks as Foundry; only the wire differs.

    Never a `*-contributor` model: Meta trains on what is sent to those, and this is a child's afternoon.
    """

    name = "meta"
    # Measured live on 2026-11-28: even at reasoning effort "minimal" the model's reasoning counts against
    # max_output_tokens, so the recap (600) and the lyrics (800) came back "incomplete" every time and code's
    # fallbacks were used. With 2000 both complete in about 3.5 s. A floor, so the turn's own budget still applies.
    MIN_OUTPUT_TOKENS = 2000

    def __init__(self, api_key: str, model: str, url: str = META_URL, effort: str = "minimal", transport=None,
                 ledger=None):
        import httpx

        if model.endswith("-contributor"):
            raise ValueError("Meta *-contributor models train on what is sent: never send them a child's words")
        self.ledger = ledger
        self.url = url
        self.deployment = model
        self.effort = effort
        self.client = httpx.Client(timeout=30, headers={"Authorization": f"Bearer {api_key}"}, transport=transport)
        self.schema = _turn_schema()
        self.last_latency_ms = 0

    @staticmethod
    def to_responses(body: dict) -> dict:
        """The Chat Completions body FoundryBrain builds → a Responses body."""
        items = []
        for m in body["messages"]:
            content = m["content"]
            if isinstance(content, list):
                content = [{"type": "input_text", "text": p["text"]} if p["type"] == "text"
                           else {"type": "input_image", "image_url": p["image_url"]["url"]} for p in content]
            items.append({"role": m["role"], "content": content})
        out = {"input": items,
               "max_output_tokens": max(body.get("max_completion_tokens", 1200), MetaBrain.MIN_OUTPUT_TOKENS)}
        fmt = (body.get("response_format") or {}).get("json_schema")
        if fmt:
            out["text"] = {"format": {"type": "json_schema", "name": fmt["name"], "strict": fmt["strict"],
                                      "schema": fmt["schema"]}}
        return out

    def _post(self, body: dict) -> str:
        import time

        started = time.perf_counter()
        resp = self.client.post(self.url, json={"model": self.deployment, "reasoning": {"effort": self.effort},
                                                **self.to_responses(body)})
        self.last_latency_ms = round((time.perf_counter() - started) * 1000)
        resp.raise_for_status()
        data = resp.json()
        if self.ledger:
            usage = data.get("usage") or {}
            self.ledger.record("meta", "llm_call", 1, model=self.deployment, ms=self.last_latency_ms,
                               tokens_in=usage.get("input_tokens"), tokens_out=usage.get("output_tokens"))
        if data.get("status") == "incomplete":
            raise RuntimeError(f"incomplete reply ({(data.get('incomplete_details') or {}).get('reason')})")
        text = "".join(c.get("text", "") for item in data.get("output", []) if item.get("type") == "message"
                       for c in item.get("content", []))
        if not text:
            raise RuntimeError("empty reply")
        return text


class MockBrain:
    """Rule-based stand-in. Good enough to rehearse the whole demo without keys."""

    name = "mock"

    def turn(self, system: str, context: dict, utterance: str) -> TurnOut:
        child = context.get("child", {})
        name = child.get("name", "")
        parent = child.get("parent_name", "ママ")
        if context.get("event") == "arrived_home":
            parts = [f"おかえり、{name}ちゃん！"]
            for msg in context.get("relay", []):
                if msg.get("text"):
                    parts.append(f"{parent}から伝言だよ。「{msg['text']}」")
                else:
                    parts.append(f"{parent}からボイスメッセージがあるよ。")
            updates = []
            threads = context.get("open_threads", [])
            if threads:
                parts.append(f"ねえ、{threads[0]['topic']}、どうなった？")
                updates.append(ThreadUpdate(thread_id=threads[0]["id"], action="ask"))
            return TurnOut(reply=" ".join(parts), emotion="joy", intensity="high", thread_updates=updates)

        if context.get("event") == "homework":
            hw = context.get("homework", {})
            return TurnOut(reply=f"{hw.get('right', 0)}もん せいかい！よくがんばったね。もういちど みてみよう。",
                           reply_en="Well done for trying. Let's look again.", emotion="admiration", intensity="high")

        text = utterance
        asked = [t for t in context.get("open_threads", []) if t.get("state") == "asked"]
        if asked and re.search(r"なかなおり|仲直り|made up|もう大丈夫|だいじょうぶ", text):
            return TurnOut(
                reply="よかった！なかなおりできて、えらいね。", emotion="joy", intensity="high",
                thread_updates=[ThreadUpdate(thread_id=asked[0]["id"], action="resolve")],
            )
        if re.search(r"絵|え[をが]かいた|かいた|drew|drawing", text):
            what = "カエルの絵" if re.search(r"カエル|かえる|frog", text) else "絵"
            return TurnOut(
                reply=f"すごい！{what}、こんどみせてね。", emotion="admiration", intensity="high",
                memory_writes=[MemoryWrite(kind="win", text=f"きょう{what}をかいた")],
                ask_about=f"the {'frog ' if 'カエル' in what else ''}drawing",
            )
        if re.search(r"おなかすいた|お腹すいた|hungry", text):
            return TurnOut(reply="おやつにしよう！れいぞうこ、みてみて。", emotion="excitement")
        if re.search(r"しゅくだい|宿題|homework", text):
            return TurnOut(reply="しゅくだい、いっしょにがんばろう！どれからやる？", emotion="curiosity")
        return TurnOut(reply="そっか、おしえてくれてありがとう。", emotion="curiosity", intensity="neutral")

    def recap(self, system: str, facts: dict) -> str:
        return ""  # companion.py falls back to the code-written recap

    def read_worksheet(self, system: str, image: bytes, mime: str) -> WorksheetOut:
        """Without a vision model, pretend every photo is the demo sheet (web/img/sample-worksheet.jpg)."""
        rows = [("(1)", "7+8", "15"), ("(2)", "23-9", "16"), ("(3)", "6*7", "42"), ("(4)", "9*6", "56"),
                ("(5)", "38+25", "63"), ("(6)", "50-17", "33"), ("(7)", "8*4", "32"), ("(8)", "17/5", "3 あまり 2"),
                ("(9)", "46+37", "")]
        return WorksheetOut(sheet="arithmetic", items=[WorksheetRow(label=a, expression=b, child_answer=c) for a, b, c in rows])

    def lyrics(self, system: str, payload: dict) -> LyricsOut:
        """Without a model, the code-written lines (song.py), with a plain gloss."""
        from .song import fallback_lyrics

        lines = fallback_lyrics(payload.get("child", ""), payload.get("facts", []))
        return LyricsOut(lines=lines, lines_en=["A happy song about today."] * len(lines))
