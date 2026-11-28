"""Capture the Perxona chick for the home page: transparent cut-outs and short video loops.

    # 1. A server of its own on 8210, paid side services off (the Perxona keys stay on, from the .env files):
    ELEVENLABS_API_KEY= OKAERI_GUARD_URL= OKAERI_GUARD_KEEPWARM= OKAERI_LLM=mock OKAERI_PASSCODE= \\
        .venv/bin/uvicorn --factory okaeri.app:create --host 127.0.0.1 --port 8210 &
    # 2. One avatar load, 17 presenter lines (Perxona credits), about 10 minutes under swiftshader:
    .venv/bin/python scripts/capture_chick.py
    # Re-pick frames or re-encode later from the saved raw frames, with no avatar and no credits:
    .venv/bin/python scripts/capture_chick.py --process-only --raw /tmp/chick-raw --picks picks.json
    # Redo a few shots into an earlier run's raw dir (one avatar load), then process everything found there:
    .venv/bin/python scripts/capture_chick.py --raw /tmp/chick-raw --only stills --shots chick-cheer,chick-caring

Writes
    web/img/chick/chick-{wave,caring,cheer,sing,listen,think,lookdown,bye}.webp
    web/img/chick/chick-emotion-{13 emotions}.webp      (one shared crop box, so they line up in a grid)
    web/video/chick-hero.{mp4,webm,jpg}, web/video/chick-caring.{mp4,webm}, web/video/chick-sing.{mp4,webm}

How (all learned on the legacy presenter the chick uses, 2026-11-28):
- The presenter renders in a transparent iframe, so with the page background transparent and Chrome's default
  background overridden to alpha 0, frames keep a real alpha channel: no chroma key.
- Element screenshots take 2-5 s each under swiftshader, so frames come from a CDP screencast (PNG keeps alpha),
  each tagged with its capture time; frames are picked by that time, not by when they arrive (they can lag seconds).
- Stills render at DPR 1 on an enlarged 880x1000 stage (the camera's default half-body shot fills its height):
  the same pixels as a 2x render of a smaller stage, at roughly half the cost.
- present() needs a real user gesture first (resumeAudioPlayback inside a trusted click), or it answers
  {success: false, code: "200", "Audio context is not available"}.
- Emotions barely change this chick's face, even at "high"; what reads is the body. So each line is paired with a
  gesture from the motion catalogue (played at PERFORMANCE_START, visible ~1.5 s later), chosen by its intent tag.
- setExpressionWeight (lookDown/lookUp/happy...) has no visible effect on this presenter; "look down" is the
  middle of a bow (Talking Gen 72), "think" a hand-on-chin listening motion.
- app.js's idle-life timer is paused by un-hiding #drill (kept invisible by CSS), so no fidget lands mid-capture.

Picks: by default each cut-out is the frame that differs most from the rest pose (alpha-mask XOR) inside the
gesture window, or, for bows, the first frame reaching a fraction of that peak. A JSON file of
{"chick-wave": "f012", ...} overrides any of them; <raw>/review/*.png shows the candidates with their names.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageMath

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "web" / "img" / "chick"
VID = ROOT / "web" / "video"
ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
        "--autoplay-policy=no-user-gesture-required"]
FFMPEG = shutil.which("ffmpeg") or "/usr/bin/ffmpeg"

STILL = {"w": 880, "h": 1000}   # CSS px at DPR 1; the half-body shot fills the height (character ~975 px)
VIDEO = {"w": 720, "h": 450}    # the genkan's own 16:10, rendered at the output size
PAD = 20

# Motion catalogue names (looked up in /api/motions at run time) with fallback ids and lengths (ms).
MOTIONS = {
    "Talking Gen 70": ("01M27F1EW52NM7VTZ22QMRNCK5", 2466),  # greeting: one-hand wave
    "Talking Gen 69": ("01M27F1CY2EEBY28CXNQV10J2H", 2933),  # greeting: two-hand wave
    "Talking Gen 63": ("01M27EZMEFPJXHQVJ64G1643CQ", 2599),  # cheering: arms up, leaning in
    "Talking Gen 25": ("01M27EJSKQ0WVP05EWAZNA6JX4", 4630),  # celebration: arms raised wide
    "Talking Gen 66": ("01M27F0EFA2AGJYG02RHS7EFKW", 4300),  # celebration: clapping
    "Talking Gen 68": ("01M27F16XVJ857XCXF33V6T7NY", 3633),  # celebration: arms out, fists
    "Talking Gen 62": ("01M27F60C512ZFDF9HAF6VDDHV", 6266),  # approval: arms open wide
    "Talking Gen 09": ("01KZAH66X1N82QPW2FXQJQ25NW", 6600),  # apology: a bow
    "Talking Gen 72": ("01M27F20QNP4PAVW7Z2J5DF9XR", 6566),  # apology: a deeper bow, head down
    "Talking Gen 79": ("01M27F3MFR5HCWNG7SZ5Q5RTCS", 5183),  # hesitation: hands clasped, eyes closed
    "Talking Gen 78": ("01M27F3JNPHYPR2NMMMNCFRC91", 4666),  # magnitude: leaning, one arm out
    "Talking Gen 58": ("01M27EYP0NWBYYPNVJN917BF7T", 5599),  # a secret: hand to the mouth
    "Talking Gen 29": ("01M27EGB25W524RCS0JXATH069", 7330),  # insight: hand raised at the side
    "Talking Gen 40": ("01M27EE9V51FC2MR9VEJHQ35YE", 8630),  # a secret: hand to the face, arm out
    "Talking Gen 64": ("01M27EZXZRPC0T6Z7YC6TEJXSR", 3583),  # insight: a finger up
    "Talking Gen 46": ("01M27ERVX1VT6CAZ6BKZQWZ3JH", 4830),  # options: a shrug, palms up
    "Listening 01": ("01M4WSRF2VEVWDZ7X12HS4CZX1", 7000),    # hand to the ear
    "Listening 02": ("01M4WSRY7BVM273XSWZ5JHFH0F", 7500),    # hand on the chin
    "Listening 03": ("01KWV787R5FE3G9B595Q58V3K3", 7500),    # leaning in towards you
}

# Pick rules, seconds after the gesture is asked for (the line's PERFORMANCE_START): "peak[:a-b]" = the frame most
# unlike the rest pose; "rise:f" / "fall:f" = the first frame reaching f of that peak on the way in / back out
# (a bow: on the way down the head is low but the eyes look up; on the way back the eyes look down).
# While a line is spoken, Perxona's Motion Director gestures to the words and often replaces the motion asked for
# (seen for claps, arms-wide, bows and the lean-in), so those are captured silent; the face barely differs anyway.
# name, line (None = silent), emotion, intensity, motion, pre-call, pick rule
POSES = [
    ("chick-wave", "おかえり！きょうは どうだった？", "joy", "high", "Talking Gen 70", None, "peak"),
    ("chick-caring", None, None, None, "Listening 03", None, "peak"),
    ("chick-cheer", None, None, None, "Talking Gen 63", None, "peak"),
    ("chick-sing", "♪ おかえり おかえり きょうも たのしいね ♪", "joy", "high", "Talking Gen 25", None, "peak:1.8-2.0"),
    ("chick-listen", None, None, None, "Listening 01", "setListening", "peak"),
    ("chick-think", None, None, None, "Listening 02", "setThinking", "peak:6.3-7.6"),
    ("chick-lookdown", None, None, None, "Talking Gen 72", None, "fall:0.4"),
    ("chick-bye", "またあしたね！ばいばい！", "joy", "high", "Talking Gen 69", None, "peak:1.9-2.2"),
]
# Neutral intensity looked the same as idle on this chick (so did high, for the face); high moves the body more.
# emotion, line (None = silent), motion, pick rule
EMOTIONS = [
    ("joy", None, "Talking Gen 68", "peak"),
    ("excitement", "やったね！ すごいよ！", "Talking Gen 68", "peak"),       # the Motion Director claps
    ("admiration", None, "Talking Gen 62", "peak"),
    ("caring", "だいじょうぶだよ", "Listening 03", "peak"),                  # the Motion Director's OK hand
    ("gratitude", None, "Talking Gen 09", "peak"),                        # a deep bow
    ("sadness", "そっか…かなしかったね", "Talking Gen 79", "peak"),
    ("disappointment", None, "Talking Gen 72", "fall:0.8"),              # coming up: eyes shut, a sigh
    ("annoyance", "もう！ちゃんと きいてよ", "Talking Gen 78", "peak"),
    ("embarrassment", "えへへ、はずかしいな", "Talking Gen 58", "peak"),
    ("curiosity", "なになに？ おしえて！", "Talking Gen 29", "peak"),
    ("surprise", "えっ、ほんとに！？", "Talking Gen 40", "peak:1.8-3.8"),
    ("realization", "あっ、わかった！", "Talking Gen 64", "peak"),
    ("confusion", "うーん、どうしてかな？", "Talking Gen 46", "peak"),
]
# Video clips: lines spoken back to back with the backdrop on; (line, emotion, intensity, motion or None)
CLIPS = {
    "chick-hero": ([("おかえり！きょうは どうだった？", "joy", "high", "Talking Gen 70"),
                    ("そっか、がんばったね", "caring", "neutral", None),
                    ("すごい！やったね！", "excitement", "high", "Talking Gen 68")], (5.0, 8.0)),
    "chick-caring": ([("だいじょうぶ？ ここに いるよ", "caring", "neutral", "Listening 03")], (4.0, 7.0)),
    "chick-sing": ([("♪ おかえり おかえり きょうも たのしいね ♪", "joy", "high", "Talking Gen 25")], (4.0, 7.0)),
}

HIDE = "header.bar,#controls,#start,#banner,#face,#lyrics,#coach-wrap,#move,#hw-panel,.log-wrap,.login"
CSS_BASE = f"""{HIDE}{{display:none!important}} #drill{{display:none!important}}
.stage{{max-width:none!important;margin:0!important;padding:{PAD}px!important}}
#avatar-wrap{{border-radius:0!important}}"""
CSS_CLEAR = """html,body,.stage,#avatar-wrap,.tablet #avatar-wrap{background:transparent!important;
background-image:none!important;box-shadow:none!important}"""

# Speak a line (or not), play a gesture when the performance starts, and report when things happened (epoch ms).
PERFORM = """async ([text, opts, motionId, pre, holdMs]) => {
  const p = document.querySelector('#presenter');
  const out = {t0: Date.now()};
  if (pre) { try { p[pre]?.(true); } catch (e) { out.preError = String(e); } }
  if (text) {
    const started = new Promise(r => p.addEventListener('PERFORMANCE_START', () => r(Date.now()), {once: true}));
    const finished = new Promise(r => p.addEventListener('ALL_PERFORMANCE_FINISHED', () => r(Date.now()), {once: true}));
    out.present = await p.present(text, opts);
    if (!out.present?.success) return out;
    out.tStart = await Promise.race([started, new Promise(r => setTimeout(() => r(null), 20000))]);
    if (motionId) { out.tMotion = Date.now(); out.motion = await p.playMotion(motionId); }
    out.tEnd = await Promise.race([finished, new Promise(r => setTimeout(() => r(null), 20000))]);
  } else {
    out.tStart = Date.now();
    if (motionId) { out.tMotion = Date.now(); out.motion = await p.playMotion(motionId); }
    await new Promise(r => setTimeout(r, holdMs));
    out.tEnd = Date.now();
  }
  if (pre) { try { p[pre]?.(false); } catch {} }
  return out;
}"""


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ── capture ──────────────────────────────────────────────────────────────────
class Screencast:
    """CDP screencast frames with their capture times (seconds since the epoch, the page clock)."""

    def __init__(self, cdp):
        self.cdp, self.frames, self.on = cdp, [], False
        cdp.on("Page.screencastFrame", self._frame)

    def _frame(self, ev):
        if self.on:
            self.frames.append((ev["metadata"].get("timestamp") or time.time(), ev["data"]))
        asyncio.ensure_future(self.cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]}))

    async def start(self, fmt: str):
        self.frames, self.on = [], True
        params = {"format": fmt, "everyNthFrame": 1, **({"quality": 92} if fmt == "jpeg" else {})}
        await self.cdp.send("Page.startScreencast", params)
        for _ in range(40):  # the first frame can take a couple of seconds under load
            if self.frames:
                break
            await asyncio.sleep(0.1)

    async def stop(self, until: float, drain: float = 20.0):
        """Wait until a frame captured at or after `until` arrives (frames lag under load), then stop."""
        end = time.time() + drain
        while time.time() < end and not (self.frames and self.frames[-1][0] >= until):
            await asyncio.sleep(0.2)
        self.on = False
        await self.cdp.send("Page.stopScreencast")
        return list(self.frames)


def save_frames(frames, out: Path, t_ref: float, t_from: float, t_to: float, ext: str) -> int:
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("f*.*"):  # a shot taken again replaces its earlier frames
        old.unlink()
    n = 0
    for ts, data in frames:
        if t_from <= ts <= t_to:
            (out / f"f{n:03d}_{ts - t_ref:+06.2f}.{ext}").write_bytes(base64.b64decode(data))
            n += 1
    return n


async def wait_ready(page):
    await page.wait_for_function("document.querySelector('#status')?.textContent.includes('Ready to start')",
                                 timeout=30000)
    await page.click("#start")
    for _ in range(90):
        await page.wait_for_timeout(1000)
        if "avatar ready" in ((await page.text_content("#status")) or "").lower():
            return
    raise SystemExit("the avatar never reached Ready")


async def set_mode(page, cdp, mode: str):
    """'still': transparent page, big stage. 'video': the genkan backdrop on, a 720x450 stage."""
    size = STILL if mode == "still" else VIDEO
    await page.set_viewport_size({"width": size["w"] + 2 * PAD, "height": size["h"] + 2 * PAD})
    css = CSS_BASE + f"#avatar-wrap{{width:{size['w']}px!important;height:{size['h']}px!important}}"
    if mode == "still":
        css += CSS_CLEAR
    await page.evaluate("""(css) => { let s = document.querySelector('#capture-css');
        if (!s) { s = document.createElement('style'); s.id = 'capture-css'; document.head.append(s); }
        s.textContent = css; }""", css)
    if mode == "still":
        await cdp.send("Emulation.setDefaultBackgroundColorOverride", {"color": {"r": 0, "g": 0, "b": 0, "a": 0}})
    else:
        await cdp.send("Emulation.setDefaultBackgroundColorOverride", {})
    await page.wait_for_timeout(2500)  # the presenter resizes its canvas


async def perform(page, cast, motions, out: Path, line, emotion, intensity, motion, pre, fmt="png", tail=2.5):
    """One line (or silent gesture) with frames before, during and after; returns the timings."""
    mid, dur = motions.get(motion, (None, 0)) if motion else (None, 0)
    await cast.start(fmt)
    await asyncio.sleep(0.8)
    opts = {"emotion": emotion, "intensity": intensity} if line else None
    r = await page.evaluate(PERFORM, [line, opts, mid, pre, dur + 2500])
    t_ref = (r.get("tMotion") or r.get("tStart") or r["t0"]) / 1000
    t_end = max((r.get("tEnd") or r["t0"]) / 1000, t_ref + dur / 1000 + 1.6) + tail
    while time.time() < t_end:
        await asyncio.sleep(0.2)
    frames = await cast.stop(t_end)
    n = save_frames(frames, out, t_ref, r["t0"] / 1000 - 0.6, t_end, "png" if fmt == "png" else "jpg")
    meta = {"line": line, "emotion": emotion, "intensity": intensity, "motion": motion, "motion_ms": dur,
            "pre": pre, "result": r, "t_ref": t_ref, "frames": n}
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    res = r.get("present") or {"success": True, "code": "silent"}
    log(f"  {out.name}: present={res} motion={r.get('motion')} frames={n}")
    return meta


async def capture(url: str, raw: Path, only: set[str], shots: set[str] | None = None):
    from playwright.async_api import async_playwright

    def wanted(name: str) -> bool:
        return not shots or name in shots

    try:
        names = {m["name"]: m["id"] for m in json.load(urllib.request.urlopen(f"{url}/api/motions"))["motions"]}
    except Exception:
        names = {}
    motions = {k: (names.get(k, mid), dur) for k, (mid, dur) in MOTIONS.items()}
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=ARGS)
        ctx = await browser.new_context(viewport={"width": 920, "height": 1040}, device_scale_factor=1,
                                        color_scheme="light")
        page = await ctx.new_page()
        await page.goto(f"{url}/tablet")
        await wait_ready(page)  # the one avatar load
        log("avatar ready")
        # pause app.js's idle-life timer (it skips while #drill is shown; CSS keeps it invisible)
        await page.evaluate("document.querySelector('#drill').hidden = false")
        # present() needs audio unlocked inside a trusted gesture
        await page.evaluate("""() => document.addEventListener('click', () => {
            window.__unlocked = document.querySelector('#presenter').resumeAudioPlayback().then(() => 'ok', (e) => String(e));
          }, {once: true, capture: true})""")
        await page.mouse.click(5, 5)
        log("audio:", await page.evaluate("window.__unlocked"))
        cdp = await ctx.new_cdp_session(page)
        cast = Screencast(cdp)

        if only & {"stills", "poses", "emotions"}:
            await set_mode(page, cdp, "still")
            if only & {"stills", "poses"}:
                for name, line, emo, inten, motion, pre, _ in POSES:
                    if wanted(name):
                        await perform(page, cast, motions, raw / name, line, emo, inten, motion, pre)
                        await asyncio.sleep(1.0)
            if only & {"stills", "emotions"}:
                for emo, line, motion, _ in EMOTIONS:
                    name = f"chick-emotion-{emo}"
                    if wanted(name):
                        await perform(page, cast, motions, raw / name, line, emo if line else None,
                                      "high" if line else None, motion, None)
                        await asyncio.sleep(1.0)

        if only & {"video"} and any(wanted(c) for c in CLIPS):
            await set_mode(page, cdp, "video")
            box = await page.evaluate("(() => { const r = document.querySelector('#avatar-wrap').getBoundingClientRect();"
                                      " return [r.x, r.y, r.width, r.height].map(Math.round); })()")
            for clip, (lines, _) in CLIPS.items():
                if not wanted(clip):
                    continue
                out = raw / "video" / clip
                await cast.start("jpeg")
                await asyncio.sleep(1.5)
                t0, timings = time.time(), []
                for line, emo, inten, motion in lines:
                    mid = motions[motion][0] if motion else None
                    r = await page.evaluate(PERFORM, [line, {"emotion": emo, "intensity": inten}, mid, None, 0])
                    timings.append(r)
                    log(f"  {clip}: {line} present={r.get('present')} motion={r.get('motion')}")
                    await asyncio.sleep(1.2)
                await asyncio.sleep(2.0)
                frames = await cast.stop(time.time() - 0.5)
                n = save_frames(frames, out, t0, t0 - 1.5, time.time(), "jpg")
                (out / "meta.json").write_text(json.dumps({"t0": t0, "box": box, "lines": lines, "timings": timings,
                                                           "frames": n}, ensure_ascii=False, indent=1))
                log(f"  {clip}: {n} frames over {frames[-1][0] - frames[0][0]:.1f} s" if frames else f"  {clip}: none")
                await asyncio.sleep(1.0)
        await browser.close()


# ── stills ───────────────────────────────────────────────────────────────────
def frame_time(f: Path) -> float:
    return float(f.stem.split("_")[1])


def alpha_small(f: Path):
    a = Image.open(f).getchannel("A").point(lambda v: 255 if v > 24 else 0)
    return a.resize((a.width // 8, a.height // 8))


def clipped(f: Path) -> bool:
    """Alpha touching the stage's left, right or top edge: a hand or the comb is cut off."""
    box = alpha_bbox(Image.open(f))
    x0, y0, x1, _ = (PAD, PAD, PAD + STILL["w"], PAD + STILL["h"])
    return not box or box[0] <= x0 or box[2] >= x1 or box[1] <= y0


def pick_frame(shot: Path, rule: str, override: str | None) -> Path | None:
    files = sorted(shot.glob("f*.png"))
    if not files:
        return None
    if override:
        return next(f for f in files if f.stem.startswith(override))
    meta = json.loads((shot / "meta.json").read_text())
    dur = meta["motion_ms"] / 1000
    kind, _, arg = rule.partition(":")
    lo, hi = 0.9, dur + 1.6
    if kind == "peak" and arg:
        lo, hi = (float(v) for v in arg.split("-"))
    rest = min(files, key=lambda f: abs(frame_time(f) - 0.3))           # the pose as the gesture is asked for
    window = [f for f in files if lo <= frame_time(f) <= hi] or files
    window = [f for f in window if not clipped(f)] or window
    ref = alpha_small(rest)
    score = {f: sum(ImageChops.difference(ref, alpha_small(f)).histogram()[128:]) for f in window}
    best = max(window, key=score.get)
    if kind == "rise":
        return next(f for f in window if score[f] >= float(arg) * score[best])
    if kind == "fall":
        after = window[window.index(best):]
        return next((f for f in after if score[f] < float(arg) * score[best]), after[-1])
    return best


def alpha_bbox(im: Image.Image):
    return im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()


def padded(box, size, pad):
    x0, y0, x1, y1 = box
    return (max(0, x0 - pad), max(0, y0 - pad), min(size[0], x1 + pad),
            y1 if y1 >= PAD + STILL["h"] - 1 else min(size[1], y1 + pad))  # the half-body cut stays flush


def unfringe(im: Image.Image) -> Image.Image:
    """The engine's antialiased edges come out darkened (colour x alpha^2), a grey line on a light page. Give every
    semi-transparent pixel the average colour of the opaque pixels around it (normalised 5x5 box)."""
    r, g, b, a = im.split()
    solid = a.point(lambda v: 255 if v == 255 else 0)
    weight = solid.filter(ImageFilter.BoxBlur(2))
    use = ImageChops.multiply(a.point(lambda v: 255 if 0 < v < 255 else 0), weight.point(lambda v: 255 if v else 0))
    out = []
    for c in (r, g, b):
        total = ImageChops.multiply(c, solid).filter(ImageFilter.BoxBlur(2))
        avg = ImageMath.lambda_eval(lambda d: d["convert"](d["min"](
            d["float"](d["t"]) * 255.0 / d["max"](d["float"](d["w"]), 1.0), 255.0), "L"), t=total, w=weight)
        out.append(Image.composite(avg, c, use))
    return Image.merge("RGBA", [*out, a])


def save_webp(im: Image.Image, path: Path, height: int = 900) -> str:
    if im.height > height:
        im = im.resize((round(im.width * height / im.height), height), Image.LANCZOS)
    path.parent.mkdir(parents=True, exist_ok=True)
    for q in (88, 84, 80):
        im.save(path, "WEBP", quality=q, method=6)
        if path.stat().st_size <= 150_000:
            break
    return f"{path.name} {im.width}x{im.height} {path.stat().st_size // 1024} KB"


def edge_warnings(box, size) -> list[str]:
    """Sides where the character touches the stage edge (the bottom is the half-body shot's own cut)."""
    x0, y0, x1, _ = box
    return [side for side, hit in (("top", y0 <= PAD), ("left", x0 <= PAD), ("right", x1 >= PAD + STILL["w"])) if hit]


def review_sheet(shot: Path, chosen: Path, out: Path):
    files = sorted(shot.glob("f*.png"))
    tiles = []
    for f in files:
        im = Image.open(f).convert("RGBA")
        bg = Image.new("RGBA", im.size, (150, 160, 170, 255))
        bg.alpha_composite(im)
        im = bg.convert("RGB")
        im.thumbnail((150, 170))
        t = Image.new("RGB", (im.width, im.height + 14), "red" if f == chosen else "white")
        t.paste(im, (0, 14))
        ImageDraw.Draw(t).text((2, 1), f.stem, fill="black")
        tiles.append(t)
    cols = 10
    w, h = tiles[0].size
    sheet = Image.new("RGB", (w * cols, h * ((len(tiles) + cols - 1) // cols)), "white")
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * w, (i // cols) * h))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)


def process_stills(raw: Path, picks: dict, only: set[str]):
    if only & {"stills", "poses"}:
        for name, *_, rule in POSES:
            f = pick_frame(raw / name, rule, picks.get(name))
            if not f:
                log(f"{name}: no frames")
                continue
            review_sheet(raw / name, f, raw / "review" / f"{name}.png")
            im = unfringe(Image.open(f).convert("RGBA"))
            box = alpha_bbox(im)
            warn = edge_warnings(box, im.size)
            pad = round(0.02 * (box[3] - box[1]))
            log(save_webp(im.crop(padded(box, im.size, pad)), IMG / f"{name}.webp"), f"<- {f.name}",
                f"CLIPPED {warn}" if warn else "")
    if only & {"stills", "emotions"}:
        chosen = {}
        for emo, _, _, rule in EMOTIONS:
            name = f"chick-emotion-{emo}"
            f = pick_frame(raw / name, rule, picks.get(name))
            if f:
                chosen[name] = f
                review_sheet(raw / name, f, raw / "review" / f"{name}.png")
        boxes = {n: alpha_bbox(Image.open(f).convert("RGBA")) for n, f in chosen.items()}
        if not boxes:
            return
        size = Image.open(next(iter(chosen.values()))).size
        union = (min(b[0] for b in boxes.values()), min(b[1] for b in boxes.values()),
                 max(b[2] for b in boxes.values()), max(b[3] for b in boxes.values()))
        crop = padded(union, size, round(0.02 * (union[3] - union[1])))
        log("emotion crop box (shared):", crop)
        for name, f in chosen.items():
            warn = edge_warnings(boxes[name], size)
            log(save_webp(unfringe(Image.open(f).convert("RGBA")).crop(crop), IMG / f"{name}.webp"), f"<- {f.name}",
                f"CLIPPED {warn}" if warn else "")


# ── video ────────────────────────────────────────────────────────────────────
def small_gray(f: Path):
    return Image.open(f).convert("L").resize((90, 56))


def pick_loop(files, times, lo: float, hi: float, must_from: float | None):
    """The 5-8 s stretch whose first and last frames look most alike, so the loop's seam is quiet."""
    smalls = [small_gray(f) for f in files]
    best = None
    for i, ti in enumerate(times):
        if must_from is not None and not (must_from - 2.5 <= ti <= must_from + 0.3):
            continue
        for j in range(i + 1, len(times)):
            if not lo <= times[j] - ti <= hi:
                continue
            d = sum(k * v for k, v in enumerate(ImageChops.difference(smalls[i], smalls[j]).histogram()))
            d += 4000 * abs((times[j] - ti) - (lo + hi) / 2)   # mild preference for the middle of the range
            if best is None or d < best[0]:
                best = (d, i, j)
    return best


def encode_clip(raw: Path, clip: str, lo: float, hi: float, override: str | None):
    d = raw / "video" / clip
    meta = json.loads((d / "meta.json").read_text())
    files = sorted(d.glob("f*.jpg"))
    if len(files) < 10:
        log(f"{clip}: too few frames")
        return
    times = [frame_time(f) for f in files]
    first = meta["timings"][0]
    must = ((first.get("tMotion") or first.get("tStart") or first["t0"]) / 1000 - meta["t0"]) if meta["timings"] else None
    if override:
        i, j = (next(k for k, f in enumerate(files) if f.stem.startswith(s)) for s in override.split("-"))
    else:
        best = pick_loop(files, times, lo, hi, must)
        if not best:
            best = pick_loop(files, times, lo, hi, None)
        _, i, j = best
    seg = files[i:j + 1]
    tseg = times[i:j + 1]
    fps_in = (len(seg) - 1) / (tseg[-1] - tseg[0])
    lst = d / "concat.txt"
    with lst.open("w") as fh:
        for k, f in enumerate(seg[:-1]):
            fh.write(f"file '{f.name}'\nduration {tseg[k + 1] - tseg[k]:.4f}\n")
        fh.write(f"file '{seg[-2].name}'\n")  # the concat demuxer drops the last duration; the end frame = the start
    x, y, w, h = meta["box"]
    vf = f"crop={w}:{h}:{x}:{y},scale=720:-2:flags=lanczos,fps=25,format=yuv420p"
    VID.mkdir(parents=True, exist_ok=True)
    base = ["-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-vf", vf, "-an"]
    subprocess.run([FFMPEG, *base, "-c:v", "libx264", "-crf", "28", "-preset", "slow", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(VID / f"{clip}.mp4")], check=True)
    subprocess.run([FFMPEG, *base, "-c:v", "libvpx-vp9", "-crf", "38", "-b:v", "0", "-row-mt", "1",
                    str(VID / f"{clip}.webm")], check=True)
    if clip == "chick-hero":
        Image.open(seg[0]).crop((x, y, x + w, y + h)).resize((720, round(720 * h / w)), Image.LANCZOS) \
            .save(VID / f"{clip}.jpg", "JPEG", quality=80, optimize=True, progressive=True)
    log(f"{clip}: {seg[0].stem} -> {seg[-1].stem}, {tseg[-1] - tseg[0]:.2f} s, captured at {fps_in:.1f} fps;",
        ", ".join(f"{p.name} {p.stat().st_size // 1024} KB" for p in sorted(VID.glob(f"{clip}.*"))))


# ── main ─────────────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8210")
    ap.add_argument("--raw", type=Path, help="where raw frames go (kept); default: a new temp dir")
    ap.add_argument("--only", default="stills,video", help="any of: stills, poses, emotions, video")
    ap.add_argument("--shots", help="capture only these (comma-separated names, e.g. chick-cheer,chick-hero); "
                                    "the processing step still uses every shot found in --raw")
    ap.add_argument("--process-only", action="store_true", help="skip the browser; re-pick and re-encode from --raw")
    ap.add_argument("--picks", type=Path, help='JSON {"chick-wave": "f012", "chick-hero": "f010-f150", ...}')
    a = ap.parse_args()
    only = set(a.only.split(","))
    raw = a.raw or Path(tempfile.mkdtemp(prefix="chick-raw-"))
    picks = json.loads(a.picks.read_text()) if a.picks else {}
    log("raw frames:", raw)
    if not a.process_only:
        asyncio.run(capture(a.url, raw, only, set(a.shots.split(",")) if a.shots else None))
    process_stills(raw, picks, only)
    if "video" in only:
        for clip, (_, (lo, hi)) in CLIPS.items():
            if (raw / "video" / clip / "meta.json").exists():
                encode_clip(raw, clip, lo, hi, picks.get(clip))


if __name__ == "__main__":
    sys.exit(main())
