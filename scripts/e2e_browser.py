"""End-to-end check in a real (headless) browser, against a running server.

    ./run.sh &                                   # the server, with your keys
    .venv/bin/python scripts/e2e_browser.py      # → data/e2e/*.png and a pass/fail report

What it proves: the Perxona avatar loads and reaches Ready; the door watcher (Chrome's fake camera) sees
movement and Okaeri greets first, from the brain; the reply is voiced (ElevenLabs WAV → presentWithAudio) and the
avatar goes Talking → finished with no warnings; the parent phone receives the alert for a red-flag turn; the
homework check marks the sample sheet and the parent phone gets the counts. Uses the server's real keys, so it
spends a few hundred ElevenLabs characters and a handful of model calls.
Needs: pip install playwright && python -m playwright install chromium-headless-shell
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8200"
OUT = Path(__file__).resolve().parents[1] / "data" / "e2e"
# Records what the presenter reports, e.g. "PERFORMANCE_STATE:Talking", "ALL_PERFORMANCE_FINISHED".
RECORD_EVENTS = """
window.__events = [];
addEventListener('DOMContentLoaded', () => {
  const p = document.querySelector('sv-presenter');
  if (!p) return;
  for (const name of ['PRESENTER_STATUS', 'ALL_PERFORMANCE_FINISHED', 'CONNECT_KEY_REJECTED', 'PERFORMANCE_STATE']) {
    p.addEventListener(name, (e) => {
      const d = e.detail || {};
      window.__events.push(name + (d.state ? ':' + d.state : d.status ? ':' + d.status : ''));
    });
  }
});
"""


async def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=[
            "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
            "--autoplay-policy=no-user-gesture-required",
            "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",  # a moving test picture as the camera
        ])
        context = await browser.new_context(permissions=["camera"])
        parent = await context.new_page()
        await parent.goto(f"{URL}/parent")
        tablet = await context.new_page()
        await tablet.set_viewport_size({"width": 1100, "height": 900})
        warnings: list[str] = []
        tablet.on("console", lambda m: m.type in ("warning", "error") and "Canvas2D" not in m.text and warnings.append(m.text[:200]))
        tablet.on("pageerror", lambda e: warnings.append(f"pageerror: {e}"))
        await tablet.add_init_script(RECORD_EVENTS)
        await tablet.goto(f"{URL}/tablet?door=0.04")  # the fake camera moves less than a person walking in
        await tablet.click("#start")
        ready = False
        for _ in range(60):
            await tablet.wait_for_timeout(1000)
            if "avatar ready" in ((await tablet.text_content("#status")) or "").lower():
                ready = True
                break
        print("1. avatar ready:", ready)
        if not ready:
            problems.append("avatar never reached Ready (check keys, avatar/scene IDs, presenter URL)")
        else:
            await tablet.locator("#more").evaluate("d => d.open = true")  # the manual controls are folded away
            await tablet.click("#door")  # speaks first: the door watcher, not the ただいま button
            await tablet.wait_for_timeout(12000)
            try:
                await tablet.locator("#avatar-wrap").screenshot(path=str(OUT / "arrival.png"), timeout=90000, animations="disabled")
                print("   screenshot:", OUT / "arrival.png")
            except Exception as exc:
                print("   screenshot skipped:", type(exc).__name__)
            await tablet.wait_for_timeout(5000)
            log = await tablet.eval_on_selector_all("#log li", "els => els.map(e => e.textContent.replace(/\\s+/g, ' ').trim())")
            print("2. greeting (door watcher):", log[0] if log else "(none)")
            events = await tablet.evaluate("window.__events")
            talked = any("Talking" in e for e in events) and "ALL_PERFORMANCE_FINISHED" in events
            print("3. avatar talked and finished:", talked)
            if not log and "greeted a moment ago" in ((await tablet.text_content("#status")) or "").lower():
                problems.append("the door arrival was skipped: the child arrived in the last 30 minutes (use a fresh database)")
            elif not log:
                problems.append("no greeting came back from /api/arrive")
            if not talked:
                problems.append(f"avatar did not talk/finish (events: {events})")
            await tablet.fill("#text", "きょう、やすみじかんに おされた")
            await tablet.press("#text", "Enter")
            await tablet.wait_for_timeout(6000)
            cards = await parent.eval_on_selector_all("#feed li", "els => els.map(e => e.innerText.replace(/\\n/g, ' | '))")
            alert = next((c for c in cards if "Check in" in c or "Call now" in c), None)
            print("4. parent alert:", alert or "(none)")
            if not alert:
                problems.append("the parent phone got no alert for a red-flag turn")
            await tablet.click("#hw")
            await tablet.wait_for_timeout(1000)
            await tablet.click("#hw-sample")
            for _ in range(40):
                await tablet.wait_for_timeout(500)
                if await tablet.locator("#hw-marks li").count():
                    break
            marks = await tablet.eval_on_selector_all("#hw-marks li", "els => els.map(e => e.className)")
            await tablet.wait_for_timeout(2000)
            cards = await parent.eval_on_selector_all("#feed li", "els => els.map(e => e.innerText.replace(/\\n/g, ' | '))")
            homework = next((c for c in cards if c.startswith("Homework")), None)
            print("5. homework marks:", marks, "| parent:", homework or "(none)")
            if marks.count("right") != 6 or marks.count("wrong") != 2 or marks.count("blank") != 1:
                problems.append(f"homework marks for the sample sheet are off: {marks}")
            if not homework or "6 of 9" not in homework:
                problems.append("the parent phone got no homework card")
        if warnings:
            problems.append(f"browser warnings: {warnings[:3]}")
        await browser.close()
    print("\nPASS" if not problems else "\nFAIL:\n  " + "\n  ".join(problems))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
