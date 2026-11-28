# Okaeri pitch deck (offline copy)

The editable deck is the Slides artifact https://claude.ai/artifact/SeZEW8S4ApHpmeHbvsdgu2. This folder is a copy of it, saved 2026-11-22 (version 7: speaks first and the homework check).

| File | What it is |
|---|---|
| `okaeri-pitch-deck.pdf` | 12 slides at 1920×1080, for submitting or a backup laptop |
| `okaeri-pitch-deck.html` | Open in a browser. Arrow keys move between slides; N shows the speaker notes |
| `notes.md` | The speaker notes, including the demo script, for rehearsing |
| `png/01.png` to `png/12.png` | Each slide as an image |
| `source/` | The artifact's own files (deck.json, deck.css, slides/*.html) |
| `img/` | The app screenshots the slides use |
| `build.py` | Rebuilds the HTML and notes from `source/`; `--pdf` also rebuilds the PDF and PNGs |

To rebuild: `.venv/bin/python docs/pitch-deck/build.py --pdf`, run from the repo root. The fonts come from Google Fonts, so build while online.
