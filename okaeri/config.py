"""Settings, read once from the environment (and a local .env file if present).

Every integration is optional: with no keys at all the app runs end to end on a
rule-based brain, the browser's own voice and a drawn face, so it can be built
and tested before any service key is set.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_dotenv(path: Path) -> None:
    """Minimal .env reader: KEY=VALUE lines, no interpolation. Real env wins."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _env(key: str, default: str = "") -> str:
    return os.getenv(key, default).strip()


@dataclass(frozen=True)
class Settings:
    llm_provider: str          # "foundry", "meta", "gemini" or "mock"
    meta_api_key: str          # Meta developer API (Responses format)
    meta_model: str            # never a *-contributor model (Meta trains on what is sent to those)
    meta_url: str
    meta_effort: str
    gemini_api_key: str
    gemini_model: str
    azure_endpoint: str        # Microsoft Foundry (Azure OpenAI)
    azure_api_key: str
    azure_deployment: str
    azure_effort: str
    eleven_api_key: str
    eleven_voice_id: str
    eleven_model: str
    music_model: str           # Eleven Music; always sent, because the API's default is the deprecated music_v1
    perxona_secret: str
    perxona_publishable: str
    perxona_api_base: str
    presenter_url: str
    avatar_id: str
    scene_id: str
    voice_id: str
    db_path: Path
    audio_dir: Path
    daily_turns: int           # code-enforced daily cap on child turns
    parent_lang: str           # language of alerts and the pickup recap
    timezone: str              # the family's local time (alerts, recap)
    demo_time: str             # "HH:MM": demo only, shifts the clock so a rehearsal at night reads as the afternoon
    guard_url: str             # our fine-tuned child guard on Modal (key 2); empty = code rules only
    guard_key: str
    guard_keepwarm: bool       # ping the guard every 4 minutes (for live demos; the GPU costs while warm)
    ledger_path: Path          # usage ledger (rule A6)
    cap_llm_calls: int         # daily caps on paid usage (rule A7); 0 = no cap
    cap_tts_chars: int
    cap_stt_seconds: int
    cap_songs: int             # new songs a day across the server (each child gets one a day by code)
    rate_talk: int             # requests per minute, per kind of route
    rate_voice: int
    rate_parent: int
    passcode: str              # the family passcode (rule A10); empty = only this computer may use the API
    demo_open: bool = False    # OKAERI_DEMO_OPEN=1: a public demo. /demo opens without typing; login shows the passcode
    home_lat: float = 35.68    # the home's rough location, for the weather only (city level; Tokyo by default)
    home_lon: float = 139.76

    @property
    def perxona_ready(self) -> bool:
        return bool(self.perxona_publishable and self.avatar_id and self.scene_id)

    @property
    def legacy_presenter(self) -> bool:
        """Legacy presenter URLs (…/prod/latest/…) need X-Legacy-Presenter: 1 on server calls; its avatar IDs differ."""
        return "/prod/latest/" in self.presenter_url and "/connect/" not in self.presenter_url

    @property
    def tts_ready(self) -> bool:
        return bool(self.eleven_api_key and self.eleven_voice_id)


def _first(*keys: str, default: str = "") -> str:
    """The first of several variable names that is set (lets us read the Connect Kit sample's names too)."""
    return next((v for k in keys if (v := _env(k))), default)


# ElevenLabs premade "Sarah" (female, reassuring): a stand-in until a Voice Design voice is made.
FALLBACK_ELEVEN_VOICE = "EXAVITQu4vr4xnSDxMaL"


def load(env_file: Path | None = None) -> Settings:
    if env_file:
        _load_dotenv(env_file)
    else:
        # This repo's .env first, then the shared ~/ideas/.env where the service keys live.
        # OKAERI_ENV_FILE can point somewhere else. Real environment variables always win.
        _load_dotenv(ROOT / ".env")
        _load_dotenv(Path(os.getenv("OKAERI_ENV_FILE", str(Path.home() / "ideas" / ".env"))))
    gemini_key = _env("GEMINI_API_KEY")
    foundry_ready = bool(_env("AZURE_AI_ENDPOINT") and _env("AZURE_AI_API_KEY") and _env("MODEL_DEPLOYMENT"))
    meta_key = _env("META_API_KEY")
    default_provider = "foundry" if foundry_ready else "gemini" if gemini_key else "meta" if meta_key else "mock"
    provider = _env("OKAERI_LLM", default_provider)
    data = Path(_env("OKAERI_DATA_DIR", str(ROOT / "data")))
    return Settings(
        llm_provider=provider if provider in {"foundry", "meta", "gemini", "mock"} else "mock",
        meta_api_key=meta_key,
        meta_model=_env("META_MODEL", "muse-spark-1.1"),
        meta_url=_env("META_RESPONSES_URL", "https://api.meta.ai/v1/responses"),
        meta_effort=_env("OKAERI_META_EFFORT", "minimal"),
        gemini_api_key=gemini_key,
        gemini_model=_env("GEMINI_MODEL", "gemini-3.8-flash"),
        azure_endpoint=_env("AZURE_AI_ENDPOINT").rstrip("/"),
        azure_api_key=_env("AZURE_AI_API_KEY"),
        azure_deployment=_env("MODEL_DEPLOYMENT"),
        azure_effort=_env("OKAERI_REASONING_EFFORT", "minimal"),
        eleven_api_key=_env("ELEVENLABS_API_KEY"),
        eleven_voice_id=_env("ELEVENLABS_VOICE_ID", FALLBACK_ELEVEN_VOICE if _env("ELEVENLABS_API_KEY") else ""),
        eleven_model=_env("ELEVENLABS_MODEL", "eleven_v4"),
        music_model=_env("OKAERI_MUSIC_MODEL", "music_v2_5"),
        perxona_secret=_env("PERXONA_CONNECT_SECRET_KEY"),
        perxona_publishable=_env("PERXONA_CONNECT_PUBLISHABLE_KEY"),
        perxona_api_base=_env("PERXONA_API_BASE_URL", "https://console.perxona.ai/asia").rstrip("/"),
        presenter_url=_env(
            "PRESENTER_URL", "https://cdn.perxona.ai/asia/prod/connect/latest/widget/entry/presenter.js"
        ),
        avatar_id=_first("PERXONA_AVATAR_ID", "DEFAULT_AVATAR_ID"),
        scene_id=_first("PERXONA_SCENE_ID", "DEFAULT_SCENE_ID"),
        # "none" = no Perxona voice: ElevenLabs audio via presentWithAudio() only.
        voice_id="" if _env("PERXONA_VOICE_ID").lower() == "none" else _first("PERXONA_VOICE_ID", "DEFAULT_VOICE_ID"),
        db_path=data / "okaeri.db",
        audio_dir=data / "audio",
        daily_turns=int(_env("OKAERI_DAILY_TURNS", "30") or 30),
        parent_lang=_env("OKAERI_PARENT_LANG", "en"),
        timezone=_env("OKAERI_TZ", "Asia/Tokyo"),
        demo_time=_env("OKAERI_DEMO_TIME"),
        guard_url=_env("OKAERI_GUARD_URL"),
        guard_key=_env("OKAERI_GUARD_KEY"),
        guard_keepwarm=_env("OKAERI_GUARD_KEEPWARM") == "1",
        ledger_path=data / "usage.jsonl",
        cap_llm_calls=int(_env("OKAERI_CAP_LLM_CALLS", "600") or 0),
        # The free ElevenLabs tier is 10,000 characters a month: keep a day's demo well inside it.
        cap_tts_chars=int(_env("OKAERI_CAP_TTS_CHARS", "3000") or 0),
        cap_stt_seconds=int(_env("OKAERI_CAP_STT_SECONDS", "900") or 0),
        cap_songs=int(_env("OKAERI_CAP_SONGS", "5") or 0),
        rate_talk=int(_env("OKAERI_RATE_TALK", "30") or 30),
        rate_voice=int(_env("OKAERI_RATE_VOICE", "40") or 40),
        rate_parent=int(_env("OKAERI_RATE_PARENT", "30") or 30),
        passcode=_env("OKAERI_PASSCODE"),
        demo_open=_env("OKAERI_DEMO_OPEN") == "1",
        home_lat=float(_env("OKAERI_HOME_LAT", "35.68") or 35.68),
        home_lon=float(_env("OKAERI_HOME_LON", "139.76") or 139.76),
    )
