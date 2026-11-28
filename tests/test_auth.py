"""Who may use the API (rule A10). With a family passcode set, every /api route except the shallow health check and
the login needs a cookie: tablet access (talk, homework, recap, song) or parent access (everything, including the
memory book, notes and the live feed). With no passcode, the server answers only this computer."""

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from okaeri import auth
from okaeri import config as cfg
from okaeri.app import build

PASS = "frog-pudding-42"
LOCAL = ("127.0.0.1", 50000)
REMOTE = ("203.0.113.7", 50000)


@pytest.fixture
def make(tmp_path, monkeypatch):
    for key in ("GEMINI_API_KEY", "ELEVENLABS_API_KEY", "PERXONA_CONNECT_PUBLISHABLE_KEY", "OKAERI_LLM", "OKAERI_PASSCODE"):
        monkeypatch.delenv(key, raising=False)

    def open_with(passcode="", client=REMOTE):
        settings = replace(cfg.load(tmp_path / "none.env"), llm_provider="mock", db_path=tmp_path / "t.db",
                           audio_dir=tmp_path / "audio", ledger_path=tmp_path / "usage.jsonl", eleven_api_key="",
                           perxona_publishable="", guard_url="", passcode=passcode)
        return TestClient(build(settings), client=client)
    return open_with


def login(c, role, passcode=PASS):
    return c.post("/api/login", json={"passcode": passcode, "role": role})


def test_tokens_are_per_role_and_per_passcode():
    assert auth.token(PASS, "tablet") != auth.token(PASS, "parent")
    assert auth.token(PASS, "parent") != auth.token("another-passcode", "parent")
    assert auth.valid(PASS, "parent", auth.token(PASS, "parent"))
    assert not auth.valid(PASS, "parent", auth.token(PASS, "tablet"))
    assert not auth.valid(PASS, "parent", "") and not auth.valid(PASS, "parent", None)
    assert not auth.valid("", "parent", auth.token("", "parent"))   # no passcode: no cookie is ever valid


def test_without_a_cookie_nothing_private_is_reachable(make):
    with make(PASS) as c:
        assert c.get("/api/parent/memory/hana").status_code == 401
        assert c.post("/api/parent/text-note", json={"child_id": "hana", "text": "ドアをあけて"}).status_code == 401
        assert c.post("/api/arrive", json={"child_id": "hana"}).status_code == 401      # would leak Mom's note
        assert c.post("/api/turn", json={"child_id": "hana", "text": "知らない人がいる"}).status_code == 401  # a fake alert
        assert c.get("/api/config").status_code == 401
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect("/ws/parent") as ws:
                ws.receive_json()


def test_pages_and_the_shallow_health_check_stay_open(make):
    with make(PASS) as c:
        assert c.get("/tablet").status_code == 200 and c.get("/parent").status_code == 200
        assert c.get("/static/app.js").status_code == 200
        assert c.get("/api/health").status_code == 200
        assert c.get("/api/health?deep=1").status_code == 401      # usage and credit: parents only


def test_a_wrong_passcode_is_refused_and_guessing_is_rate_limited(make):
    with make(PASS) as c:
        assert login(c, "parent", "wrong").status_code == 401
        codes = [login(c, "parent", f"guess-{i}").status_code for i in range(6)]
        assert codes[-1] == 429
        assert login(c, "parent").status_code == 429                # even the right one waits out the minute


def test_tablet_access_can_talk_but_cannot_read_the_memory_book(make):
    with make(PASS) as c:
        r = login(c, "tablet")
        assert r.status_code == 200
        cookie = r.headers["set-cookie"].lower()
        assert "okaeri_tablet=" in cookie and "httponly" in cookie and "samesite=strict" in cookie
        assert c.post("/api/arrive", json={"child_id": "hana"}).status_code == 200
        assert c.post("/api/turn", json={"child_id": "hana", "text": "カエルの絵をかいたよ"}).status_code == 200
        assert c.post("/api/parent/arrive", json={"child_id": "hana"}).status_code == 200   # the recap is said at the door
        assert c.post("/api/song", json={"child_id": "hana"}).status_code == 200
        assert c.get("/api/parent/memory/hana").status_code == 401
        assert c.post("/api/parent/text-note", json={"child_id": "hana", "text": "x"}).status_code == 401
        assert c.get("/api/whoami?role=tablet").status_code == 200
        assert c.get("/api/whoami?role=parent").status_code == 401


def test_parent_access_reaches_everything_including_the_live_feed(make):
    with make(PASS) as c:
        assert login(c, "parent").status_code == 200
        assert c.get("/api/parent/memory/hana").status_code == 200
        assert c.post("/api/parent/text-note", json={"child_id": "hana", "text": "プリンたべていいよ"}).status_code == 200
        with c.websocket_connect("/ws/parent") as ws:
            c.post("/api/arrive", json={"child_id": "hana"})
            assert ws.receive_json()["type"] == "arrived"
        assert c.get("/api/health?deep=1").status_code == 200


def test_with_no_passcode_only_this_computer_is_answered(make):
    with make("", client=LOCAL) as c:
        assert c.get("/api/parent/memory/hana").status_code == 200
        # a tunnel or proxy on this computer forwards other people's requests: those are not local
        assert c.get("/api/parent/memory/hana", headers={"X-Forwarded-For": "198.51.100.4"}).status_code == 401
    with make("", client=REMOTE) as c:
        r = c.get("/api/parent/memory/hana")
        assert r.status_code == 401 and "OKAERI_PASSCODE" in r.json()["detail"]
        assert login(c, "parent", "anything").status_code == 401


def test_with_a_passcode_set_even_this_computer_must_log_in(make):
    with make(PASS, client=LOCAL) as c:
        assert c.get("/api/parent/memory/hana").status_code == 401


def test_a_public_demo_opens_the_judge_view_and_shows_the_passcode(tmp_path, monkeypatch):
    for key in ("GEMINI_API_KEY", "ELEVENLABS_API_KEY", "PERXONA_CONNECT_PUBLISHABLE_KEY", "OKAERI_LLM"):
        monkeypatch.delenv(key, raising=False)
    settings = replace(cfg.load(tmp_path / "none.env"), llm_provider="mock", db_path=tmp_path / "t.db",
                       audio_dir=tmp_path / "audio", ledger_path=tmp_path / "usage.jsonl", eleven_api_key="",
                       perxona_publishable="", guard_url="", passcode=PASS, demo_open=True)
    with TestClient(build(settings), client=REMOTE) as c:
        refused = c.get("/api/whoami?role=tablet")
        assert refused.status_code == 401 and refused.json()["demo_passcode"] == PASS   # shown on the login card
        c.get("/demo")                                    # the judge view carries parent access: no typing
        assert c.get("/api/whoami?role=parent").status_code == 200
        assert c.post("/api/arrive", json={"child_id": "hana"}).status_code == 200


def test_a_family_install_never_shows_the_passcode_or_opens_by_itself(make):
    with make(PASS) as c:
        refused = c.get("/api/whoami?role=tablet")
        assert refused.status_code == 401 and "demo_passcode" not in refused.json()
        c.get("/demo")
        assert c.get("/api/whoami?role=parent").status_code == 401
