"""Build the offline copies of the Okaeri pitch deck from source/.

    python docs/pitch-deck/build.py          # okaeri-pitch-deck.html + notes.md
    python docs/pitch-deck/build.py --pdf    # also okaeri-pitch-deck.pdf and png/ (needs Playwright)

The live, editable deck is the Slides artifact https://claude.ai/artifact/SeZEW8S4ApHpmeHbvsdgu2.
source/ is a copy of its files; edit there or here, then rebuild.
"""
import html
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE / "source"

# uploaded asset ids in the artifact -> the same screenshots in img/
BLOBS = {
    "5cda76ac2974977fd18ad12f00e7701d": "img/tablet-arrival.webp",
    "6e4568d9c907ea858d48040ce4615eea": "img/tablet-full.webp",
    "2f99acfae20b66e667cc78392ed37bc7": "img/phone-alert-card.webp",
    "7c5ac1f7036c82d9ddc16eb960420a53": "img/phone-recap-card.webp",
    "b89c4cf9a6548feb83def8785903eaf1": "img/tablet-homework.webp",
}

FRAME_CSS = """
* { margin: 0 }
html, body { background: #1E1A16; }
body { font: 32px/1.2 sans-serif; --z: 1; }
.slide { width: calc(1920px * var(--z)); height: calc(1080px * var(--z)); margin: 0 auto 24px; overflow: hidden; }
.slide > section { width: 1920px; height: 1080px; overflow: hidden; position: relative; isolation: isolate;
  transform: scale(var(--z)); transform-origin: 0 0; }
aside { display: none; }
body.notes aside { display: block; position: absolute; left: 0; right: 0; bottom: 0; padding: 24px 128px;
  background: #000C; color: #fff; font: 24px/1.4 sans-serif; }
p, li, h1, h2, h3, td, th { overflow-wrap: break-word; text-wrap: pretty }
x-shape { display: block }
x-shape[kind="arrow-right"] { clip-path: polygon(0 32%, 58% 32%, 58% 0, 100% 50%, 58% 100%, 58% 68%, 0 68%); }
.help { position: fixed; right: 12px; bottom: 8px; color: #C9BFB2; font: 14px sans-serif; }
@page { size: 1920px 1080px; margin: 0 }
@media print {
  body { --z: 1 !important; background: none; }
  .slide { margin: 0; break-after: page; }
  .help, aside { display: none !important; }
  .in { animation: none !important; }
}
"""

FRAME_JS = """
const fit = () => document.body.style.setProperty('--z', Math.min(1, (innerWidth - 32) / 1920));
addEventListener('resize', fit); fit();
const slides = [...document.querySelectorAll('.slide')];
const current = () => slides.findIndex(s => s.getBoundingClientRect().bottom > innerHeight / 2);
addEventListener('keydown', e => {
  if (e.key === 'n' || e.key === 'N') { document.body.classList.toggle('notes'); return; }
  const step = ['ArrowRight', 'ArrowDown', 'PageDown', ' '].includes(e.key) ? 1
             : ['ArrowLeft', 'ArrowUp', 'PageUp'].includes(e.key) ? -1 : 0;
  if (!step) return;
  e.preventDefault();
  const i = Math.max(0, Math.min(slides.length - 1, current() + step));
  slides[i].scrollIntoView({ block: 'center' });
});
"""


def load():
    index = json.loads((SRC / "deck.json").read_text(encoding="utf-8"))
    css = (SRC / "deck.css").read_text(encoding="utf-8")
    slides = [(sid, (SRC / "slides" / f"{sid}.html").read_text(encoding="utf-8")) for sid in index["order"]]
    return index, css, slides


def local_images(markup):
    return re.sub(r"/_blob/([0-9a-f]{32})", lambda m: BLOBS.get(m.group(1), m.group(0)), markup)


def build_html(index, css, slides):
    fonts = sorted({f["href"] for f in index["faces"].values() if "href" in f})
    links = "".join(f'<link rel="stylesheet" href="{html.escape(h)}">' for h in fonts)
    body = "".join(f'<div class="slide">{local_images(s)}</div>\n' for _, s in slides)
    page = (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        f"<title>{html.escape(index['title'])}</title>"
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        f"{links}<style>{FRAME_CSS}</style><style>{css}</style></head><body>\n"
        f"{body}<p class=\"help\">arrows: next or previous slide, N: speaker notes</p>"
        f"<script>{FRAME_JS}</script></body></html>\n"
    )
    out = HERE / "okaeri-pitch-deck.html"
    out.write_text(page, encoding="utf-8")
    return out


def text_of(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def build_notes(index, slides):
    lines = [f"# {index['title']}: speaker notes", ""]
    for n, (sid, markup) in enumerate(slides, 1):
        title = re.search(r"<h[12][^>]*>(.*?)</h[12]>", markup, re.S)
        note = re.search(r"<aside>(.*?)</aside>", markup, re.S)
        lines += [f"## {n}. {text_of(title.group(1)) if title else sid}", "",
                  text_of(note.group(1)) if note else "(no notes)", ""]
    out = HERE / "notes.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def build_pdf(page_path, count):
    from playwright.sync_api import sync_playwright
    png = HERE / "png"
    png.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1952, "height": 1080})
        page.goto(page_path.as_uri(), wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        page.evaluate("document.body.style.setProperty('--z', 1)")
        page.add_style_tag(content=".help { display: none !important }")
        for i, el in enumerate(page.locator(".slide > section").all(), 1):
            el.screenshot(path=str(png / f"{i:02d}.png"), animations="disabled")
        page.emulate_media(media="print")
        page.pdf(path=str(HERE / "okaeri-pitch-deck.pdf"), width="1920px", height="1080px",
                 print_background=True, prefer_css_page_size=True)
        browser.close()
    return count


if __name__ == "__main__":
    index, css, slides = load()
    page = build_html(index, css, slides)
    notes = build_notes(index, slides)
    print("wrote", page.name, "and", notes.name)
    if "--pdf" in sys.argv:
        build_pdf(page, len(slides))
        print("wrote okaeri-pitch-deck.pdf and png/01..%02d.png" % len(slides))
