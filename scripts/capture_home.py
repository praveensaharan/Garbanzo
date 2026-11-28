"""Capture real screenshots of the running product for the home page (web/img/*.webp).

    ./run.sh &   then   .venv/bin/python scripts/capture_home.py

Puts the demo in the states the home page tells (arrival, a worrying moment, pickup, the memory book) and
captures them at 2x. The demo family is synthetic, so nothing personal is on screen. One Perxona avatar load.
"""

from __future__ import annotations

import asyncio
import io
import sys
from pathlib import Path

from PIL import Image
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8200"
OUT = Path(__file__).resolve().parents[1] / "web" / "img"
ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--autoplay-policy=no-user-gesture-required"]


CROP = """([top, bottom, pad]) => {
  const a = document.querySelector(top).getBoundingClientRect(), b = document.querySelector(bottom).getBoundingClientRect();
  const y = Math.max(0, a.top + scrollY - pad);
  // a small foot so the next card's edge stays out of frame
  return {x: 0, y, width: document.documentElement.clientWidth, height: b.bottom + scrollY + Math.min(pad, 3) - y};
}"""


async def crop(page, top: str, bottom: str, pad: int = 16) -> bytes:
    """A full-width strip of the page from one element's top to another's bottom: the part that answers."""
    box = await page.evaluate(CROP, [top, bottom, pad])
    return await page.screenshot(clip=box, full_page=True, timeout=60000)


def save(png: bytes, name: str, width: int) -> None:
    img = Image.open(io.BytesIO(png)).convert("RGB")
    if img.width > width:
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    img.save(OUT / f"{name}.webp", "WEBP", quality=86, method=6)
    print(f"{name}.webp {img.width}x{img.height}")


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=ARGS)
        phone = await browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        await phone.goto(f"{URL}/parent")
        tablet = await browser.new_page(viewport={"width": 1280, "height": 860}, device_scale_factor=2)
        await tablet.goto(f"{URL}/tablet")
        await tablet.click("#start")
        for _ in range(60):
            await tablet.wait_for_timeout(1000)
            if "avatar ready" in ((await tablet.text_content("#status")) or "").lower():
                break
        else:
            raise SystemExit("the avatar never reached Ready")
        await tablet.wait_for_timeout(2500)

        # 1. arrival: the greeting, with the conversation panel open
        await tablet.click("#home")
        await tablet.wait_for_timeout(8000)
        await tablet.evaluate("document.querySelector('.log-wrap')?.setAttribute('open', '')")
        save(await tablet.locator("#avatar-wrap").screenshot(timeout=90000, animations="disabled"), "tablet-arrival", 1600)
        save(await tablet.locator(".stage").screenshot(timeout=90000, animations="disabled"), "tablet-full", 1600)

        # 2. a worrying moment: the child's words stay on the tablet, the phone gets an alert
        await tablet.fill("#text", "きょう、やすみじかんに おされた")
        await tablet.press("#text", "Enter")
        await tablet.wait_for_timeout(9000)
        save(await crop(phone, "body > section h2", "#feed li.alert"), "phone-alert-card", 780)

        # 3. pickup: something nice to ask about, then the parent comes home
        await tablet.fill("#text", "あとね、図工でカエルの絵をかいたの")
        await tablet.press("#text", "Enter")
        for _ in range(4):  # the tablet ignores a click while the avatar is still talking; retry until the recap lands
            await tablet.wait_for_timeout(12000)
            await tablet.click("#parent-home")
            await tablet.wait_for_timeout(9000)
            if await phone.locator("#feed li.recap").count():
                break
        else:
            raise SystemExit("the pickup summary never reached the parent phone")
        save(await crop(phone, "body > section h2", "#feed li.recap"), "phone-recap-card", 780)

        # 4. the memory book the parent can edit
        save(await crop(phone, "section:has(#facts) h2", "#threads", 24), "phone-memory-book", 780)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
