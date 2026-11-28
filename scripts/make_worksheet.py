"""Draw the synthetic demo worksheet (rule S13: only synthetic data in the repo).

    .venv/bin/python scripts/make_worksheet.py --hand /path/to/KleeOne-SemiBold.ttf

The printed text uses Noto Sans JP and the child's answers a handwriting face (Klee One, SIL OFL, from Google Fonts).
Hana's answers include two mistakes and one blank, so the demo shows every outcome.
"""
import argparse
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PRINT_FONT = Path.home() / ".local/share/fonts/NotoSansJP.ttf"

# (printed problem, what Hana wrote)
PROBLEMS = [
    ("7 + 8 =", "15"),
    ("23 − 9 =", "16"),       # wrong: 14
    ("6 × 7 =", "42"),
    ("9 × 6 =", "56"),        # wrong: 54
    ("38 + 25 =", "63"),
    ("50 − 17 =", "33"),
    ("8 × 4 =", "32"),
    ("17 ÷ 5 =", "3 あまり 2"),
    ("46 + 37 =", ""),        # left blank
]


def font(path: Path, size: int, weight: int | None = None) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(path), size)
    if weight:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hand", required=True, help="a handwriting .ttf (e.g. Klee One SemiBold)")
    ap.add_argument("--out", default=str(ROOT / "web/img/sample-worksheet.jpg"))
    args = ap.parse_args()
    rnd = random.Random(7)

    W, H = 1200, 1560
    paper = Image.new("RGB", (W, H), (252, 250, 244))
    d = ImageDraw.Draw(paper)
    title, body, small = font(PRINT_FONT, 60, 700), font(PRINT_FONT, 64, 500), font(PRINT_FONT, 34, 400)
    hand = font(Path(args.hand), 70)

    d.text((80, 70), "けいさん れんしゅう ③", font=title, fill=(40, 40, 48))
    d.text((80, 160), "2年  1くみ", font=small, fill=(70, 70, 80))
    d.text((700, 160), "なまえ", font=small, fill=(70, 70, 80))
    d.line((820, 200, 1120, 200), fill=(150, 150, 160), width=2)
    d.text((850, 130), "ハナ", font=hand, fill=(70, 70, 82))
    d.line((80, 240, W - 80, 240), fill=(120, 150, 200), width=3)

    y = 300
    for i, (problem, answer) in enumerate(PROBLEMS, 1):
        d.text((80, y), f"({i})", font=small, fill=(90, 90, 100))
        d.text((170, y - 14), problem, font=body, fill=(30, 30, 38))
        d.rounded_rectangle((640, y - 22, 1080, y + 82), radius=10, outline=(160, 175, 205), width=3)
        if answer:
            layer = Image.new("RGBA", (440, 110), (0, 0, 0, 0))
            ImageDraw.Draw(layer).text((20 + rnd.randint(-6, 10), 6 + rnd.randint(-4, 4)), answer, font=hand, fill=(72, 72, 86, 235))
            layer = layer.rotate(rnd.uniform(-4, 4), resample=Image.BICUBIC)
            paper.paste(layer, (640, y - 22), layer)
        y += 135

    # a photo of a sheet on a table: slight turn, soft edge, a little blur
    paper = paper.filter(ImageFilter.GaussianBlur(0.6))
    table = Image.new("RGB", (W + 120, H + 120), (196, 170, 136))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 90)).filter(ImageFilter.GaussianBlur(8))
    table.paste(shadow, (72, 76), shadow)
    table.paste(paper, (60, 60))
    table = table.rotate(-1.4, resample=Image.BICUBIC, fillcolor=(196, 170, 136))
    table.convert("RGB").save(args.out, quality=86)
    print("wrote", args.out)


if __name__ == "__main__":
    main()
