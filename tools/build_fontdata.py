#!/usr/bin/env python3
"""Build-time tool (NOT used at runtime): renders a glyph atlas from DejaVu
fonts with PIL and writes fontdata.py containing zlib-compressed, base64
encoded per-glyph alpha bitmaps plus metrics. main.py loads that file using
only the Python standard library, so the contest sandbox needs no PIL and
no system fonts.

Run locally:  python3 tools/build_fontdata.py
"""
import base64
import io
import json
import os
import zlib

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
FONT_DIR = "/usr/share/fonts/truetype/dejavu"

# (key, ttf file, pixel size)
FONTS = [
    ("bold54", "DejaVuSans-Bold.ttf", 54),
    ("bold46", "DejaVuSans-Bold.ttf", 46),
    ("bold30", "DejaVuSans-Bold.ttf", 30),
    ("bold25", "DejaVuSans-Bold.ttf", 25),
    ("bold22", "DejaVuSans-Bold.ttf", 22),
    ("bold19", "DejaVuSans-Bold.ttf", 19),
    ("reg23", "DejaVuSans.ttf", 23),
    ("reg19", "DejaVuSans.ttf", 19),
    ("reg17", "DejaVuSans.ttf", 17),
    ("reg16", "DejaVuSans.ttf", 16),
    ("reg15", "DejaVuSans.ttf", 15),
]

CHARS = [chr(c) for c in range(32, 127)]  # printable ASCII


def build_font(ttf, size):
    font = ImageFont.truetype(os.path.join(FONT_DIR, ttf), size)
    ascent, descent = font.getmetrics()
    glyphs = {}
    for ch in CHARS:
        advance = font.getlength(ch)
        if ch == " ":
            glyphs[ch] = {"adv": advance, "w": 0, "h": 0, "ox": 0, "oy": 0,
                          "data": ""}
            continue
        # Render big enough, using anchor "ls" (left-baseline) so we can
        # record the offset of the bitmap relative to the pen/baseline.
        pad = size
        img = Image.new("L", (size * 3, size * 3), 0)
        d = ImageDraw.Draw(img)
        d.text((pad, pad), ch, font=font, fill=255, anchor="ls")
        bbox = img.getbbox()
        if bbox is None:
            glyphs[ch] = {"adv": advance, "w": 0, "h": 0, "ox": 0, "oy": 0,
                          "data": ""}
            continue
        crop = img.crop(bbox)
        raw = crop.tobytes()
        comp = base64.b64encode(zlib.compress(raw, 9)).decode("ascii")
        glyphs[ch] = {
            "adv": round(advance, 2),
            "w": crop.size[0],
            "h": crop.size[1],
            # offset of bitmap top-left relative to pen x / baseline y
            "ox": bbox[0] - pad,
            "oy": bbox[1] - pad,
            "data": comp,
        }
    return {"ascent": ascent, "descent": descent, "glyphs": glyphs}


def main():
    out = {}
    for key, ttf, size in FONTS:
        out[key] = build_font(ttf, size)
        print("built", key)
    path = os.path.join(REPO, "fontdata.py")
    with io.open(path, "w", encoding="utf-8") as f:
        f.write('"""Generated glyph atlas (see tools/build_fontdata.py).\n')
        f.write("Per-glyph alpha bitmaps, zlib-compressed + base64; metrics in px.\n")
        f.write('ox/oy: bitmap top-left offset from pen position on the baseline.\n')
        f.write('"""\nimport json\n\nDATA = json.loads(')
        f.write(repr(json.dumps(out)))
        f.write(")\n")
    print("wrote", path, os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main()
