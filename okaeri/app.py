"""HTTP + WebSocket server: the genkan tablet (/), the parent phone (/parent) and the API.

Run:  ./run.sh            (or .venv/bin/uvicorn --factory okaeri.app:create --port 8200)

Every route that costs money sits behind a per-minute rate limit and a daily cap (rule A7), and every paid
call is written to the usage ledger (rule A6). /api/health shows what is configured and what was used today.

Every /api route and the parent feed need the family passcode's cookie (rule A10, auth.py): tablet access or parent
access. With no OKAERI_PASSCODE set, the server answers only the computer it runs on.
"""

from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.requests import HTTPConnection

from . import auth
from . import config as cfg
from . import moves
from . import practice as drill
from . import rail
from . import song
from .brain import FoundryBrain, GeminiBrain, MetaBrain, MockBrain
from .companion import Companion
from .ears import Ears
from .guard import ChildGuard
from .guards import DailyCap, RateLimit
from .memory import Memory
from .music import Music, MusicUnavailable
from .perxona import avatar_motions
from .seed import seed_demo
from .usage import Ledger
from .voice import RATE, Voice, wav, wav_ms
from .weather import Weather

log = logging.getLogger("okaeri")
WEB = cfg.ROOT / "web"
PHOTO_TYPES = {"image/jpeg", "image/png", "image/webp"}
LOOPBACK = {"127.0.0.1", "::1", "localhost"}
# A tunnel or proxy on this computer forwards other people's requests: those are never "local".
FORWARDED = ("x-forwarded-for", "forwarded", "x-real-ip", "cf-connecting-ip", "x-forwarded-host", "true-client-ip")
TRUTHY = {"1", "true", "yes", "on", "t", "y"}   # what FastAPI reads as True for ?deep=
MAX_PHOTO_BYTES = 4_000_000


class ArriveIn(BaseModel):
    child_id: str
    trigger: str = "button"   # "door" when the tablet's door watcher saw someone come in


class TurnIn(BaseModel):
    child_id: str
    text: str
    soft: dict | None = None


class TtsIn(BaseModel):
    text: str
    tag: str = ""


class LoginIn(BaseModel):
    passcode: str
    role: str = "parent"


class SongIn(BaseModel):
    child_id: str


class PracticeIn(BaseModel):
    child_id: str
    scenario: str | None = None


class PracticeAnswerIn(BaseModel):
    child_id: str
    scenario: str
    choice: str


class ExerciseIn(BaseModel):
    child_id: str


class ExerciseDoneIn(BaseModel):
    child_id: str
    routine: str
    active: dict[str, float] = {}   # per step: the share of it with movement, measured on the tablet (no images)


class NoteIn(BaseModel):
    child_id: str
    text: str


class Hub:
    """Parent phones connected over WebSocket. `send` is safe to call from worker threads."""

    def __init__(self):
        self.clients: set[WebSocket] = set()
        self.loop: asyncio.AbstractEventLoop | None = None
        self.recent: list[dict] = []

    async def broadcast(self, msg: dict) -> None:
        for ws in list(self.clients):
            try:
                await ws.send_json(msg)
            except Exception:
                self.clients.discard(ws)

    def send(self, msg: dict) -> None:
        self.recent = (self.recent + [msg])[-20:]
        if self.loop:
            asyncio.run_coroutine_threadsafe(self.broadcast(msg), self.loop)


def demo_offset(demo_time: str, tz: ZoneInfo) -> timedelta:
    """OKAERI_DEMO_TIME=15:40 makes "now" read as 15:40 today (rehearsals and screenshots at night). Demo only."""
    if not demo_time:
        return timedelta(0)
    hours, minutes = (int(x) for x in demo_time.split(":"))
    now = datetime.now(tz)
    return now.replace(hour=hours, minute=minutes, second=0, microsecond=0) - now


def make_brain(settings: cfg.Settings, ledger: Ledger):
    if settings.llm_provider == "foundry":
        return FoundryBrain(settings.azure_endpoint, settings.azure_api_key, settings.azure_deployment,
                            settings.azure_effort, ledger=ledger)
    if settings.llm_provider == "meta":
        return MetaBrain(settings.meta_api_key, settings.meta_model, settings.meta_url, settings.meta_effort,
                         ledger=ledger)
    if settings.llm_provider == "gemini":
        return GeminiBrain(settings.gemini_api_key, settings.gemini_model, ledger=ledger)
    return MockBrain()


def build(settings: cfg.Settings | None = None, music: Music | None = None) -> FastAPI:
    settings = settings or cfg.load()
    hub = Hub()
    ledger = Ledger(settings.ledger_path)
    memory = Memory(settings.db_path)
    seed_demo(memory)
    brain = make_brain(settings, ledger)
    voice = Voice(settings.eleven_api_key, settings.eleven_voice_id, settings.eleven_model, ledger=ledger)
    ears = Ears(settings.eleven_api_key, ledger=ledger)
    music = music or Music(settings.eleven_api_key, settings.music_model, ledger=ledger)
    guard = ChildGuard(settings.guard_url, settings.guard_key, ledger=ledger)
    weather = Weather(settings.home_lat, settings.home_lon, settings.timezone)
    tz = ZoneInfo(settings.timezone)
    offset = demo_offset(settings.demo_time, tz)
    companion = Companion(
        memory, brain, settings.daily_turns, settings.parent_lang, notify=hub.send,
        clock=lambda: datetime.now(tz) + offset, guard=guard, weather=weather.snapshot,
    )
    settings.audio_dir.mkdir(parents=True, exist_ok=True)

    # guards (rule A7)
    talk_rate = RateLimit(settings.rate_talk, "messages")
    voice_rate = RateLimit(settings.rate_voice, "voice requests")
    parent_rate = RateLimit(settings.rate_parent, "parent requests")
    llm_cap = DailyCap(ledger, brain.name, "llm_call", settings.cap_llm_calls, "conversation")
    tts_cap = DailyCap(ledger, "elevenlabs", "tts_chars", settings.cap_tts_chars, "voice")
    stt_cap = DailyCap(ledger, "elevenlabs", "stt_seconds", settings.cap_stt_seconds, "listening")
    song_cap = DailyCap(ledger, "elevenlabs", "music_songs", settings.cap_songs, "song")
    login_rate = RateLimit(5, "passcode attempts")
    song_lock = asyncio.Lock()       # one song at a time: two taps never pay for two songs
    exercise_lock = asyncio.Lock()   # the counting voice is built once per routine, then read from disk
    routines = moves.load(WEB / "motions" / "moves.json")
    eleven_start: dict = {}          # the account's credit count when the server started (see /api/health?deep=1)

    async def prewarm_lines():
        """Voice every line code itself says (the door greeting, the practice) once at startup, so those play at once
        instead of waiting 1.5 to 3.5 s for ElevenLabs; with the mock brain, the "Try it" script's replies too.
        A few thousand characters per server start."""
        if not voice.ready:
            return
        lines = [line for child in memory.children() for line in companion.scripted_lines(child.id)]
        if brain.name == "mock":
            # The mock's replies on the tablet's "Try it" script are fixed, so they are voiced ahead too: the script is
            # played once on a scratch copy of the demo family (rail.py) and each reply's (text, tag) is voiced.
            sheet = WEB / "img" / "sample-worksheet.jpg"
            try:
                lines += await run_in_threadpool(lambda: rail.rehearse(
                    brain, clock=companion.clock, worksheet=sheet.read_bytes() if sheet.exists() else None,
                    daily_turns=settings.daily_turns, parent_lang=settings.parent_lang, weather=companion.weather,
                ))
            except Exception as exc:   # a rehearsal that fails only means those replies are voiced when first said
                log.warning("prewarm: rehearsing the demo script: %s", exc)
        done = 0
        for text, tag in lines:
            if voice.cached(text, tag):
                continue
            try:
                await voice.speak(text, tag)
                done += 1
            except Exception as exc:
                log.warning("prewarm: %s", exc)
                return
        log.info("prewarmed %d lines%s", done, " (with the demo script's replies)" if brain.name == "mock" else "")

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        hub.loop = asyncio.get_running_loop()

        async def start_voice():
            if settings.eleven_api_key:  # read the credit count first, so the warm-up is counted too
                eleven_start.update((await _upstream(settings, perxona=False)).get("elevenlabs", {}))
            await voice.warm_up()
            await prewarm_lines()
        asyncio.create_task(start_voice())
        if brain.name != "mock":   # offline mode (the mock brain) makes no network calls at all
            async def keep_weather():
                while True:
                    try:
                        reading = await weather.refresh()
                        log.info("weather: %s", reading)
                    except Exception as exc:
                        log.warning("weather: %s", exc)
                    await asyncio.sleep(1200)
            asyncio.create_task(keep_weather())
        if guard.ready and settings.guard_keepwarm:
            # For live demos only: an L4 costs about $0.80 an hour while warm. Without this, the GPU starts on the first
            # reply (replies pass on the code rules alone until it is up) and scales to zero after 5 idle minutes.
            async def keep_guard_warm():
                while True:
                    await run_in_threadpool(guard.warm)
                    await asyncio.sleep(240)
            asyncio.create_task(keep_guard_warm())
        log.info(
            "okaeri ready · brain=%s · guard=%s · voice=%s · ears=%s · face=%s%s",
            brain.name, guard.name if guard.ready else "rules only", voice.model if voice.ready else "browser",
            "scribe" if ears.ready else "browser",
            "perxona" if settings.perxona_ready else "drawn", " (legacy presenter)" if settings.legacy_presenter else "",
        )
        yield

    app = FastAPI(title="Okaeri", lifespan=lifespan)
    app.state.companion, app.state.memory, app.state.voice, app.state.hub, app.state.ledger = (
        companion, memory, voice, hub, ledger
    )
    app.mount("/static", StaticFiles(directory=WEB), name="static")

    # access (rule A10) -----------------------------------------------------------
    def _local(conn: HTTPConnection) -> bool:
        host = conn.client.host if conn.client else ""
        return host in LOOPBACK and not any(h in conn.headers for h in FORWARDED)

    def _allowed(conn: HTTPConnection, need: str | None) -> bool:
        if need is None:
            return True
        if not settings.passcode:
            return _local(conn)
        return auth.granted(settings.passcode, need, conn.cookies)

    def _refusal() -> str:
        if settings.passcode:
            return "Enter the family passcode to use Okaeri on this device."
        return "This server only answers the computer it runs on. Set OKAERI_PASSCODE to use it from another device."

    @app.middleware("http")
    async def access(request: Request, call_next):
        deep = request.query_params.get("deep", "").lower() in TRUTHY
        if _allowed(request, auth.needs(request.url.path, deep)):
            return await call_next(request)
        return JSONResponse({"detail": _refusal()}, status_code=401)

    @app.post("/api/login")
    def login(body: LoginIn, request: Request):
        if body.role not in auth.ROLES:
            raise HTTPException(400, "role must be tablet or parent")
        if not settings.passcode:
            raise HTTPException(401, _refusal())
        login_rate.take()  # five tries a minute: a passcode can't be guessed by brute force
        if not auth.passcode_matches(settings.passcode, body.passcode):
            raise HTTPException(401, "That passcode isn't right. Try again.")
        https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
        resp = JSONResponse({"ok": True, "role": body.role})
        resp.set_cookie(auth.COOKIE[body.role], auth.token(settings.passcode, body.role), max_age=auth.MAX_AGE_S,
                        httponly=True, samesite="strict", secure=https, path="/")
        return resp

    @app.get("/api/whoami")
    def whoami(request: Request, role: str = "tablet"):
        if role not in auth.ROLES:
            raise HTTPException(400, "role must be tablet or parent")
        if not _allowed(request, role):
            body = {"detail": _refusal()}
            if settings.demo_open and settings.passcode:   # a public demo with a made-up family: say the passcode
                body["demo_passcode"] = settings.passcode
            return JSONResponse(body, status_code=401)
        return {"role": role, "passcode": bool(settings.passcode)}

    # pages ------------------------------------------------------------------
    @app.get("/")
    def home():
        return FileResponse(WEB / "home.html")

    @app.get("/tablet")
    def tablet():
        return FileResponse(WEB / "index.html")

    @app.get("/parent")
    def parent():
        return FileResponse(WEB / "parent.html")

    @app.get("/demo")
    def demo_view(request: Request):
        """The demo view: the tablet and Mom's phone side by side (one passcode covers both). In a public demo
        (OKAERI_DEMO_OPEN=1) it opens with no typing: the page itself carries parent access for this browser."""
        resp = FileResponse(WEB / "demo.html")
        if settings.demo_open and settings.passcode:
            https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
            resp.set_cookie(auth.COOKIE["parent"], auth.token(settings.passcode, "parent"), max_age=auth.MAX_AGE_S,
                            httponly=True, samesite="strict", secure=https, path="/")
        return resp

    # config and health --------------------------------------------------------
    @app.get("/api/config")
    def get_config():
        return {
            "brain": brain.name,
            "tts": voice.ready,
            "stt": ears.ready,
            "perxona": settings.perxona_ready,
            "legacyPresenter": settings.legacy_presenter,
            "voiceModel": voice.model if voice.ready else None,
            "presenterUrl": settings.presenter_url,
            "target": {"avatarId": settings.avatar_id, "sceneId": settings.scene_id, "voiceId": settings.voice_id or None},
            "children": [{"id": c.id, "name": c.name, "name_en": c.name_en, "lang": c.lang} for c in memory.children()],
        }

    @app.get("/api/health")
    async def health(deep: bool = False):
        report = {
            "ok": True,
            "integrations": {
                "brain": brain.name,
                "voice": voice.model if voice.ready else "browser",
                "ears": ears.model or ("scribe" if ears.ready else "browser"),
                "guard": guard.status() if guard.ready else "code rules only",
                "music": music.status(),
                "face": "perxona-legacy" if settings.perxona_ready and settings.legacy_presenter
                else "perxona" if settings.perxona_ready else "drawn",
            },
            "caps_today": {"llm_calls": llm_cap.status(), "tts_chars": tts_cap.status(), "stt_seconds": stt_cap.status(),
                           "songs": song_cap.status()},
            "usage_today": ledger.summary(),
        }
        if deep:  # live upstream checks; costs nothing but takes a second
            report["upstream"] = await _upstream(settings)
            el, start = report["upstream"].get("elevenlabs", {}), eleven_start.get("chars_used")
            if el.get("chars_used") is not None and start is not None:
                el["credits_since_start"] = el["chars_used"] - start
        return report

    @app.get("/api/connect-key")
    def connect_key():
        if not settings.perxona_publishable:
            raise HTTPException(404, "PERXONA_CONNECT_PUBLISHABLE_KEY is not set")
        return {"connect_key": settings.perxona_publishable}

    @app.get("/api/motions")
    async def motions():
        try:
            return {"motions": await avatar_motions(
                settings.perxona_api_base, settings.perxona_secret, settings.avatar_id, settings.legacy_presenter
            )}
        except Exception as exc:
            log.warning("motions: %s", exc)
            return {"motions": []}

    # child side ---------------------------------------------------------------
    def _speakable(result: dict) -> dict:
        voice.allow(result["reply"])
        return result

    def _talk_guard():
        stamp = talk_rate.take()
        try:
            if brain.name != "mock":
                llm_cap.check()
        except HTTPException:
            talk_rate.give_back(stamp)
            raise

    @app.post("/api/arrive")
    async def arrive(body: ArriveIn):
        _talk_guard()
        try:
            result = await run_in_threadpool(companion.arrive, body.child_id, body.trigger)
        except KeyError:
            raise HTTPException(404, "unknown child")
        if result is None:  # the door watcher saw someone, but the child was greeted a moment ago
            return {"skipped": True}
        return _speakable(result.to_dict())

    @app.post("/api/homework")
    async def homework(child_id: str = Form(...), photo: UploadFile = File(...)):
        mime = (photo.content_type or "").split(";")[0].strip().lower()
        if mime not in PHOTO_TYPES:
            raise HTTPException(415, "send a JPEG, PNG or WebP photo")
        data = await photo.read(MAX_PHOTO_BYTES + 1)
        if len(data) > MAX_PHOTO_BYTES:
            raise HTTPException(413, "photo too large (4 MB at most)")
        if not data:
            raise HTTPException(400, "empty photo")
        _talk_guard()
        try:  # the photo is read in memory and never saved (rule P6)
            result = await run_in_threadpool(companion.homework, child_id, data, mime)
        except KeyError:
            raise HTTPException(404, "unknown child")
        return _speakable(result.to_dict())

    @app.post("/api/turn")
    async def turn(body: TurnIn):
        if not body.text.strip():
            raise HTTPException(400, "empty text")
        _talk_guard()
        try:
            result = await run_in_threadpool(companion.turn, body.child_id, body.text[:500], body.soft)
        except KeyError:
            raise HTTPException(404, "unknown child")
        return _speakable(result.to_dict())

    @app.post("/api/tts")
    async def tts(body: TtsIn):
        if not voice.ready:
            return Response(status_code=204)
        if not voice.is_allowed(body.text):
            raise HTTPException(403, "only replies this server just produced can be voiced")
        stamp = voice_rate.take()
        if not voice.cached(body.text, body.tag):
            try:
                tts_cap.check(extra=len(body.text))
            except HTTPException:
                voice_rate.give_back(stamp)
                return Response(status_code=204)  # out of voice budget: the avatar falls back to Perxona's voice
        try:
            audio = await voice.speak(body.text, body.tag)
        except Exception as exc:
            log.warning("tts: %s", exc)
            raise HTTPException(502, "voice unavailable")
        return Response(content=audio, media_type="audio/wav")

    @app.post("/api/stt")
    async def stt(audio: UploadFile = File(...), lang: str = Form("ja")):
        if not ears.ready:
            raise HTTPException(503, "speech-to-text is not configured; the tablet uses the browser's instead")
        stamp = voice_rate.take()
        try:
            stt_cap.check()
        except HTTPException:
            voice_rate.give_back(stamp)
            raise
        data = await audio.read()
        try:
            return await run_in_threadpool(
                ears.transcribe, data, audio.filename or "turn.webm", audio.content_type or "audio/webm",
                lang if lang in {"ja", "en"} else None,
            )
        except ValueError as exc:
            raise HTTPException(413 if "long" in str(exc) else 400, str(exc))
        except Exception as exc:
            log.warning("stt: %s", exc)
            raise HTTPException(502, "listening is unavailable right now")

    @app.get("/api/relay/{relay_id}/audio")
    def relay_audio(relay_id: int):
        row = memory.db.execute("SELECT audio_file FROM relay WHERE id=?", (relay_id,)).fetchone()
        if not row or not row["audio_file"]:
            raise HTTPException(404)
        path = settings.audio_dir / row["audio_file"]
        if not path.is_file():
            raise HTTPException(404)
        return FileResponse(path)

    # うんどう: exercise time (rule S18) ---------------------------------------------
    async def _counting_voice(rid: str) -> bytes:
        """The routine's voice track: each step's name, then いち … はち, every word placed on its beat by code.
        Built once from the v4 voice and kept on disk (the words are the same for everyone); silent without a voice."""
        routine = routines[rid]
        path = settings.audio_dir / f"exercise-{rid}-{voice.model}-{(voice.voice_id or 'none')[:8]}.wav"
        if path.is_file():
            return path.read_bytes()
        words = moves.timeline(routine)
        clips: dict[str, bytes] = {}
        if voice.ready:
            try:
                for word in sorted({w for _, w in words}):
                    tts_cap.check(extra=len(word))
                    spoken = await voice.speak(word, "[excited]")
                    clips[word] = spoken[44:] if spoken else b""   # the PCM after the WAV header
            except HTTPException:
                log.info("exercise: the voice budget is used up; the routine plays without counting")
                clips = {}
            except Exception as exc:
                log.warning("exercise voice failed: %s", exc)
                clips = {}
        track = wav(moves.mix(words, clips, routine["duration_ms"], RATE), RATE)
        if clips:
            path.write_bytes(track)
        return track

    @app.post("/api/exercise")
    async def exercise(body: ExerciseIn):
        talk_rate.take()
        try:
            plan = await run_in_threadpool(companion.exercise_start, body.child_id, routines)
        except KeyError:
            raise HTTPException(404, "unknown child")
        if plan is None:
            return {"skipped": True}
        return {**plan, "audio": f"/api/exercise/audio/{plan['routine']}", "coach": "/static/avatars/coach.vrm"}

    @app.get("/api/exercise/audio/{rid}")
    async def exercise_audio(rid: str):
        if rid not in routines:
            raise HTTPException(404, "unknown routine")
        async with exercise_lock:
            return Response(content=await _counting_voice(rid), media_type="audio/wav")

    @app.post("/api/exercise/done")
    async def exercise_done(body: ExerciseDoneIn):
        talk_rate.take()
        try:
            result = await run_in_threadpool(companion.exercise_done, body.child_id, body.routine, body.active, routines)
        except KeyError:
            raise HTTPException(404, "unknown child")
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        return _speakable(result.to_dict())

    # るすばん れんしゅう (rule S19): scripted, marked by code, no model call --------------
    @app.post("/api/practice")
    async def practice_start(body: PracticeIn):
        talk_rate.take()
        try:
            plan = await run_in_threadpool(companion.practice_start, body.child_id, body.scenario)
        except KeyError:
            raise HTTPException(404, "unknown child")
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        if plan is None:
            return {"skipped": True, "reply": drill.ENOUGH}
        voice.allow(plan["intro"]["reply"])
        voice.allow(plan["cue"]["reply"])
        return plan

    @app.post("/api/practice/answer")
    async def practice_answer(body: PracticeAnswerIn):
        talk_rate.take()
        try:
            result = await run_in_threadpool(companion.practice_answer, body.child_id, body.scenario, body.choice)
        except drill.NotStarted:
            raise HTTPException(409, "no practice running: start it again")
        except KeyError:
            raise HTTPException(404, "unknown child or scenario")
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        return _speakable(result.to_dict())

    # today's song (rule S17) -------------------------------------------------------
    def _song_out(child_id: str, data: dict) -> dict:
        url = f"/api/song/{child_id}/audio?d={data['file'].rsplit('_', 1)[-1].split('.')[0]}" if data.get("file") else None
        return {k: data.get(k) for k in ("lines", "lines_en", "kind", "source", "duration_ms", "at")} | {"url": url}

    async def _sing(lines: list[str]) -> tuple[bytes | None, str, str]:
        """(audio, mime, kind): Eleven Music if this key has it, else the v4 voice singing, else text for the avatar."""
        if music.ready:
            try:
                song_cap.check()
                audio, mime = await run_in_threadpool(music.compose, song.composition_plan(lines))
                return audio, mime, "music"
            except (MusicUnavailable, HTTPException) as exc:
                log.info("song: no music (%s)", getattr(exc, "detail", exc))
            except Exception as exc:
                log.warning("song: music failed: %s", exc)
        if voice.ready:
            text = song.sung_text(lines)
            try:
                tts_cap.check(extra=len(text))
                audio = await voice.speak(text, "[sings]")
                if audio:
                    return audio, "audio/wav", "sung"
            except HTTPException:
                log.info("song: the voice budget is used up; the avatar reads the lines")
            except Exception as exc:
                log.warning("song: voice failed: %s", exc)
        return None, "", "text"

    @app.post("/api/song")
    async def make_song(body: SongIn):
        stamp = parent_rate.take()
        async with song_lock:
            try:
                lyrics = await run_in_threadpool(companion.song_lyrics, body.child_id)
            except KeyError:
                parent_rate.give_back(stamp)
                raise HTTPException(404, "unknown child")
            if lyrics is None:
                return {"skipped": True}       # nothing happy to sing about today: no song, no model call
            if lyrics["status"] == "done":
                return _song_out(body.child_id, lyrics)
            audio, mime, kind = await _sing(lyrics["lines"])
            file, duration = None, song.LENGTH_MS
            if audio:
                file = f"song_{body.child_id}_{companion.clock().date().isoformat()}.{'wav' if mime == 'audio/wav' else 'mp3'}"
                (settings.audio_dir / file).write_bytes(audio)
                duration = wav_ms(audio) if mime == "audio/wav" else duration
            data = await run_in_threadpool(companion.record_song, body.child_id, lyrics, kind, file, duration)
            return _song_out(body.child_id, data)

    @app.get("/api/song/{child_id}/audio")
    def song_audio(child_id: str):
        made = companion.todays_song(child_id) if memory.child(child_id) else None
        path = settings.audio_dir / made["file"] if made and made.get("file") else None
        if not path or not path.is_file():
            raise HTTPException(404, "no song today")
        return FileResponse(path, media_type="audio/wav" if path.suffix == ".wav" else "audio/mpeg")

    # demo: start the afternoon again ------------------------------------------------
    @app.post("/api/demo/reset")
    async def demo_reset():
        """Wipe the day and re-seed the demo family, so people trying it one after another each get a fresh
        afternoon (the door greeting, the practice limit and today's song are all per day)."""
        parent_rate.take()
        def reset():
            memory.wipe()
            seed_demo(memory, companion.clock())
            companion.reset_demo()
        await run_in_threadpool(reset)
        hub.recent = []   # a parent phone that reconnects shouldn't see the last demo's cards
        hub.send({"type": "reset", "at": companion.clock().strftime("%H:%M")})
        return {"ok": True}

    # parent side ----------------------------------------------------------------
    @app.post("/api/parent/arrive")
    async def parent_arrive(body: ArriveIn):
        parent_rate.take()
        try:
            msg = await run_in_threadpool(companion.parent_arrive, body.child_id)
        except KeyError:
            raise HTTPException(404, "unknown child")
        voice.allow(msg["recap"])
        return msg

    @app.post("/api/parent/voice-note")
    async def voice_note(child_id: str = Form(...), audio: UploadFile = File(...)):
        parent_rate.take()
        if not memory.child(child_id):
            raise HTTPException(404, "unknown child")
        data = await audio.read()
        if len(data) > 5_000_000:
            raise HTTPException(413, "voice note too long")
        name = f"note_{child_id}_{int(time.time())}.webm"
        (settings.audio_dir / name).write_bytes(data)
        relay_id = memory.add_relay(child_id, memory.child(child_id).parent_name, audio_file=name)
        return {"relay_id": relay_id}

    @app.post("/api/parent/text-note")
    def text_note(body: NoteIn):
        parent_rate.take()
        child = memory.child(body.child_id)
        if not child:
            raise HTTPException(404, "unknown child")
        return {"relay_id": memory.add_relay(body.child_id, child.parent_name, text=body.text[:120])}

    @app.get("/api/parent/memory/{child_id}")
    def memory_book(child_id: str):
        if not memory.child(child_id):
            raise HTTPException(404, "unknown child")
        return {
            "facts": memory.facts(child_id, 50),
            "threads": memory.threads(child_id, ("open", "asked", "resolved")),
            "recent": hub.recent,
        }

    @app.delete("/api/parent/fact/{fact_id}")
    def delete_fact(fact_id: int):
        memory.delete_fact(fact_id)
        return {"ok": True}

    @app.post("/api/parent/thread/{thread_id}/archive")
    def archive_thread(thread_id: int):
        try:
            return {"state": memory.transition(thread_id, "archive")}
        except ValueError as exc:
            raise HTTPException(409, str(exc))

    @app.websocket("/ws/parent")
    async def parent_ws(ws: WebSocket):
        if not _allowed(ws, "parent"):  # the live alert feed is for parents only (rule A10)
            await ws.close(code=1008)
            return
        await ws.accept()
        hub.clients.add(ws)
        try:
            for msg in hub.recent[-5:]:
                await ws.send_json(msg)
            while True:
                await ws.receive_text()  # keep-alive pings from the phone
        except WebSocketDisconnect:
            pass
        finally:
            hub.clients.discard(ws)

    @app.exception_handler(Exception)
    async def crash(_req: Request, exc: Exception):
        log.exception("unhandled: %s", exc)
        return JSONResponse({"error": "something went wrong"}, status_code=500)

    return app


async def _upstream(settings: cfg.Settings, perxona: bool = True) -> dict:
    """Live checks against the outside services: Perxona credit, ElevenLabs quota, the brain's endpoint."""
    out: dict = {}
    async with httpx.AsyncClient(timeout=10) as client:
        if perxona and settings.perxona_secret:
            try:
                r = await client.get(f"{settings.perxona_api_base}/api/v1/connect/credit",
                                     headers={"X-Connect-Key": settings.perxona_secret})
                body = r.json() if r.status_code == 200 else {}
                out["perxona"] = {"status": r.status_code, "credits_left": body.get("remaining_credit_points"),
                                  "credits_total": body.get("total_credit_points")}
            except Exception as exc:
                out["perxona"] = {"error": type(exc).__name__}
        if settings.eleven_api_key:
            try:
                r = await client.get("https://api.elevenlabs.io/v1/user/subscription",
                                     headers={"xi-api-key": settings.eleven_api_key})
                body = r.json() if r.status_code == 200 else {}
                out["elevenlabs"] = {"status": r.status_code, "tier": body.get("tier"),
                                     "chars_used": body.get("character_count"), "chars_limit": body.get("character_limit")}
            except Exception as exc:
                out["elevenlabs"] = {"error": type(exc).__name__}
    return out


def create() -> FastAPI:
    """Factory for uvicorn (--factory), so importing this module has no side effects."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    return build()
