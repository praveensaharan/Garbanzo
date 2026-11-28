import json

import httpx

from okaeri.brain import FoundryBrain, MetaBrain, TurnOut


def fake(reply: dict, seen: list):
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(reply)}, "finish_reason": "stop"}]})
    return httpx.MockTransport(handler)


def test_turn_sends_strict_schema_and_parses_reply():
    seen = []
    out = {"reply": "おかえり！", "emotion": "joy", "intensity": "high",
           "memory_writes": [{"kind": "win", "text": "カエルの絵"}],
           "thread_updates": [{"thread_id": 1, "topic": None, "action": "ask"}], "ask_about": None}
    brain = FoundryBrain("https://example.openai.azure.com/", "k", "gpt5mini", transport=fake(out, seen))
    result = brain.turn("system", {"child": {"name": "ハナ"}}, "ただいま")

    assert isinstance(result, TurnOut) and result.reply == "おかえり！" and result.thread_updates[0].thread_id == 1
    req = seen[0]
    assert str(req.url) == "https://example.openai.azure.com/openai/v1/chat/completions"
    assert req.headers["api-key"] == "k"
    body = json.loads(req.content)
    assert body["model"] == "gpt5mini" and body["reasoning_effort"] == "minimal"
    schema = body["response_format"]["json_schema"]
    assert schema["strict"] is True
    # Strict structured outputs: every property required, no extras, at every level.
    def check(node):
        if node.get("type") == "object":
            assert node["additionalProperties"] is False
            assert set(node["required"]) == set(node["properties"])
            for child in node["properties"].values():
                check(child)
        for alt in node.get("anyOf", []):
            check(alt)
        if node.get("type") == "array":
            check(node["items"])
    check(schema["schema"])


def test_empty_reply_raises_so_the_companion_falls_back():
    def handler(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": ""}, "finish_reason": "length"}]})
    brain = FoundryBrain("https://x", "k", "d", transport=httpx.MockTransport(handler))
    try:
        brain.turn("s", {}, "hi")
    except RuntimeError as exc:
        assert "length" in str(exc)
    else:
        raise AssertionError("expected RuntimeError")


def test_meta_sends_responses_format_and_parses_output():
    seen = []
    out = {"reply": "おかえり！", "reply_en": "Welcome home!", "emotion": "joy", "intensity": "high",
           "memory_writes": [], "thread_updates": [], "ask_about": None}

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"status": "completed", "usage": {"input_tokens": 10, "output_tokens": 5},
                                         "output": [{"type": "reasoning"},
                                                    {"type": "message", "content": [{"type": "output_text",
                                                                                     "text": json.dumps(out)}]}]})
    brain = MetaBrain("mk", "muse-spark-1.3", transport=httpx.MockTransport(handler))
    assert brain.turn("system", {}, "ただいま").reply == "おかえり！"
    req = seen[0]
    assert str(req.url) == "https://api.meta.ai/v1/responses" and req.headers["authorization"] == "Bearer mk"
    body = json.loads(req.content)
    assert body["model"] == "muse-spark-1.3" and body["reasoning"] == {"effort": "minimal"}
    assert body["input"][0] == {"role": "system", "content": "system"}
    assert body["text"]["format"]["type"] == "json_schema" and body["text"]["format"]["strict"] is True

    try:  # only the request matters here: the fake answers with a turn, not a worksheet
        brain.read_worksheet("s", b"img", "image/jpeg")  # the worksheet photo goes as input_image
    except ValueError:
        pass
    parts = json.loads(seen[1].content)["input"][1]["content"]
    assert parts[0]["type"] == "input_text" and parts[1]["type"] == "input_image"
    assert parts[1]["image_url"].startswith("data:image/jpeg;base64,")
    try:  # the recap asks for 600 tokens, but Meta's reasoning needs more room (measured 2026-11-28)
        brain.recap("system", {"child": "Hana"})
    except Exception:
        pass
    assert json.loads(seen[-1].content)["max_output_tokens"] >= MetaBrain.MIN_OUTPUT_TOKENS


def test_meta_refuses_contributor_models_and_incomplete_replies():
    try:
        MetaBrain("k", "muse-spark-1.3-contributor")
    except ValueError:
        pass
    else:
        raise AssertionError("a contributor model must be refused")
    brain = MetaBrain("k", "muse-spark-1.3", transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}})))
    try:
        brain.turn("s", {}, "hi")
    except RuntimeError as exc:
        assert "max_output_tokens" in str(exc)
    else:
        raise AssertionError("expected RuntimeError")
