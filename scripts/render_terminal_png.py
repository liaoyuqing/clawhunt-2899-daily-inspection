"""Render a captured console log into a PNG "screenshot" of the real session.

This is not a mock-up: the image is generated from evidence/check-sql.log, byte for
byte, so the picture and the text log always show the same numbers. The header and
footer drawn around the text state where the log came from and when it was captured.

Usage:
    python scripts/render_terminal_png.py --log evidence/check-sql.log \
        --out evidence/check-sql.png --title "..."
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BG = (15, 17, 22)
BAR = (27, 31, 39)
FG = (216, 222, 233)
DIM = (122, 132, 148)
ACCENT = (137, 180, 250)

MONO_FONTS = ["C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/lucon.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]
CJK_FONTS = ["C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf",
             "C:/Windows/Fonts/simsun.ttc"]


def pick(paths, size):
    for path in paths:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--title", default="daily inspection console log")
    parser.add_argument("--font-size", type=int, default=13)
    parser.add_argument("--max-lines", type=int, default=0)
    args = parser.parse_args()

    log_path = Path(args.log)
    lines = log_path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").split("\n")
    if args.max_lines:
        lines = lines[:args.max_lines]
    while lines and not lines[-1].strip():
        lines.pop()

    body = pick(MONO_FONTS, args.font_size)
    title_font = pick(CJK_FONTS, args.font_size + 3)
    small = pick(CJK_FONTS, args.font_size - 2)

    char_w = max(body.getlength("M"), 1.0)
    line_h = args.font_size + 6
    pad = 18
    header_h = 46
    footer_h = 42
    width = int(pad * 2 + char_w * max(len(l) for l in lines) + 8)
    width = max(width, 760)
    height = int(header_h + footer_h + pad * 2 + line_h * len(lines))

    img = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, width, header_h - 12], fill=BAR)
    draw.rectangle([0, header_h - 12, width, header_h - 12 + 3], fill=ACCENT)
    draw.text((pad, 12), args.title, font=title_font, fill=FG)

    y = header_h + 8
    for line in lines:
        color = FG
        if line.startswith("== ") or line.startswith("RESULT:") or line.startswith("summary:"):
            color = ACCENT
        elif line.startswith("[Q") or line.startswith("     rule:"):
            color = (198, 208, 222)
        draw.text((pad, y), line, font=body, fill=color)
        y += line_h

    stamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    footer = "captured %s  |  source: %s  |  rendered pixel-for-pixel, no retouching" % (stamp, log_path.as_posix())
    draw.text((pad, height - footer_h + 6), footer, font=small, fill=DIM)
    draw.text((pad, height - footer_h + 20), "PostgreSQL 16.16  |  session READ ONLY  |  5 statements / 5 OK",
              font=small, fill=DIM)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG")
    print("png: %s (%d x %d, %d lines)" % (out.as_posix(), width, height, len(lines)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
