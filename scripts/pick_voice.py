"""Pick Okaeri's ElevenLabs voice by measurement, not by ear alone.

Each candidate voice says the same Japanese line (eleven_v4); ElevenLabs Scribe transcribes it back; code
counts how many key words survive and records the duration. Samples are saved to data/voice_samples/ so a
person can listen and make the final call.

    .venv/bin/python scripts/pick_voice.py [--design]

--design also asks Voice Design for a custom "older sister" voice (uses a few hundred characters).
Keys come from okaeri/.env then ~/ideas/.env; nothing is printed except results.
"""

from __future__ import annotations

import base64
import re
import sys
import unicodedata
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from okaeri.config import load  # noqa: E402
from okaeri.voice import wav  # noqa: E402

LINE = "おかえり、ハナちゃん！ママから伝言だよ。プリン、たべていいよって。けんたくんと、なかなおりできた？"
KEYWORDS = [r"おかえり|お帰り", r"ハナ|はな", r"ママ", r"伝言|でんごん", r"プリン", r"食べ|たべ", r"けんた|ケンタ|健太", r"仲直り|なかなおり"]
CANDIDATES = {
    "Jessica (playful, bright, warm)": "cgSgspJ2msm6clMCkdW9",
    "Laura (enthusiastic, quirky)": "FGY2WhTYpPnrIDTdsKH5",
    "Alice (clear educator)": "Xb7hH8MSUJpSbSDYk0k2",
    "Sarah (reassuring)": "EXAVITQu4vr4xnSDxMaL",
}
DESIGN_PROMPT = (
    "A warm, gentle young Japanese woman in her early twenties who speaks natural, native Japanese. "
    "She sounds like a kind, playful older sister talking to an eight-year-old after school: soft, bright, "
    "unhurried and clear, smiling as she speaks."
)
DESIGN_TEXT = (
    "おかえり！きょうもがっこう、おつかれさま。ママから伝言があるよ。プリン、たべていいって。"
    "それからね、けんたくんとのこと、きのうきにしてたでしょう？もしよかったら、おしえてね。"
    "しゅくだいがおわったら、いっしょにえをかこうか。カエルのえ、すごくじょうずだったもんね。"
)
OUT = Path(__file__).resolve().parents[1] / "data" / "voice_samples"


def score(text: str) -> int:
    norm = unicodedata.normalize("NFKC", text)
    return sum(1 for k in KEYWORDS if re.search(k, norm))


def main() -> None:
    s = load()
    xi = httpx.Client(timeout=60, headers={"xi-api-key": s.eleven_api_key})
    OUT.mkdir(parents=True, exist_ok=True)

    def say(voice_id: str) -> bytes:
        r = xi.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}", params={"output_format": "pcm_22050"},
                    json={"text": LINE, "model_id": "eleven_v4", "seed": 8})
        r.raise_for_status()
        return wav(r.content)

    def hear(audio: bytes, name: str) -> str:
        for model in ("scribe_v3", "scribe_v2", "scribe_v1"):
            r = xi.post("https://api.elevenlabs.io/v1/speech-to-text", data={"model_id": model, "language_code": "ja"},
                        files={"file": (f"{name}.wav", audio, "audio/wav")})
            if r.status_code == 200:
                return r.json().get("text", "")
            if r.status_code not in (400, 422):
                r.raise_for_status()
        raise RuntimeError(f"no Scribe model accepted the request: {r.status_code} {r.text[:120]}")

    candidates = dict(CANDIDATES)
    if "--design" in sys.argv:
        r = xi.post("https://api.elevenlabs.io/v1/text-to-voice/design",
                    json={"voice_description": DESIGN_PROMPT, "model_id": "eleven_ttv_v3", "text": DESIGN_TEXT})
        if r.status_code == 200:
            for k, p in enumerate(r.json().get("previews", [])[:3], 1):
                (OUT / f"designed_{k}.mp3").write_bytes(base64.b64decode(p["audio_base_64"]))
                candidates[f"Designed #{k} (preview id {p['generated_voice_id'][:8]}…)"] = ("preview", p["generated_voice_id"])
            print(f"Voice Design: {len(r.json().get('previews', []))} previews saved to {OUT.name}/designed_*.mp3")
        else:
            print("Voice Design not available:", r.status_code, r.text[:160])

    print(f"\nTest line: {LINE}\n")
    print(f"{'voice':<44} {'keywords':>9} {'seconds':>8}  transcript")
    for name, vid in candidates.items():
        if isinstance(vid, tuple):  # a design preview is judged by ear; it is only a voice once saved
            print(f"{name:<44} {'(listen)':>9}")
            continue
        audio = say(vid)
        seconds = (len(audio) - 44) / (22050 * 2)
        slug = name.split()[0].lower()
        (OUT / f"{slug}.wav").write_bytes(audio)
        text = hear(audio, slug)
        print(f"{name:<44} {score(text):>4}/{len(KEYWORDS):<4} {seconds:>8.1f}  {text}")
    usage = xi.get("https://api.elevenlabs.io/v1/user/subscription").json()
    print(f"\nSamples: {OUT}\nElevenLabs characters used this month: {usage.get('character_count')}/{usage.get('character_limit')}")


if __name__ == "__main__":
    main()
