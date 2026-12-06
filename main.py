#!/usr/bin/env python3
"""THE SUNDAY PLANET - world news of 6 December 2026 on one newspaper page.

Renders a 1024x1024 PNG newspaper front page using ONLY the Python standard
library: a hand-written PNG encoder (zlib + struct), a glyph-atlas text
renderer (atlas data in fontdata.py, generated at build time from DejaVu
fonts - see tools/build_fontdata.py), and vector illustrations drawn with
rectangles / circles / polygons. No network, no third-party packages, no
system fonts are needed at runtime.

Output: $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png).
"""
import base64
import os
import struct
import zlib

from fontdata import DATA as FONTDATA

# --------------------------------------------------------------------------
# Page constants / palette
# --------------------------------------------------------------------------
W = H = 1024
PAPER = (247, 243, 233)
INK = (26, 24, 20)
RED = (176, 42, 32)
DARKGREY = (84, 80, 72)
RULEGREY = (188, 182, 168)
SKY = (232, 219, 190)
SEA = (43, 66, 88)
SEADEEP = (31, 48, 66)
FLAME_O = (232, 116, 32)
FLAME_Y = (247, 183, 49)
SMOKE = (120, 116, 108)

buf = bytearray(W * H * 3)


def set_px(x, y, color):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i] = color[0]
        buf[i + 1] = color[1]
        buf[i + 2] = color[2]


def blend_px(x, y, color, alpha):
    """Alpha-blend color over the page (alpha 0..255)."""
    if 0 <= x < W and 0 <= y < H and alpha:
        i = (y * W + x) * 3
        if alpha == 255:
            buf[i] = color[0]
            buf[i + 1] = color[1]
            buf[i + 2] = color[2]
        else:
            inv = 255 - alpha
            buf[i] = (color[0] * alpha + buf[i] * inv) // 255
            buf[i + 1] = (color[1] * alpha + buf[i + 1] * inv) // 255
            buf[i + 2] = (color[2] * alpha + buf[i + 2] * inv) // 255


def fill_rect(x, y, w, h, color):
    x = int(x)
    y = int(y)
    w = int(w)
    h = int(h)
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(W, x + w)
    y1 = min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    row = bytes(color) * (x1 - x0)
    for yy in range(y0, y1):
        i = (yy * W + x0) * 3
        buf[i:i + len(row)] = row


def fill_circle(cx, cy, r, color):
    cx = int(cx)
    cy = int(cy)
    r = int(r)
    r2 = r * r
    for yy in range(cy - r, cy + r + 1):
        dy = yy - cy
        rem = r2 - dy * dy
        if rem < 0:
            continue
        dx = int(rem ** 0.5)
        fill_rect(cx - dx, yy, dx * 2 + 1, 1, color)


def fill_poly(points, color):
    """Scanline polygon fill."""
    ys = [p[1] for p in points]
    y_lo = max(0, int(min(ys)))
    y_hi = min(H - 1, int(max(ys)))
    n = len(points)
    for yy in range(y_lo, y_hi + 1):
        yc = yy + 0.5
        xs = []
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= yc < y2) or (y2 <= yc < y1):
                t = (yc - y1) / (y2 - y1)
                xs.append(x1 + t * (x2 - x1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            fill_rect(int(xs[i]), yy, int(xs[i + 1]) - int(xs[i]) + 1, 1, color)


# --------------------------------------------------------------------------
# Text rendering from the glyph atlas
# --------------------------------------------------------------------------
_glyph_cache = {}


def glyph(font_key, ch):
    key = (font_key, ch)
    g = _glyph_cache.get(key)
    if g is None:
        gd = FONTDATA[font_key]["glyphs"].get(ch)
        if gd is None:
            gd = FONTDATA[font_key]["glyphs"]["?"]
        raw = zlib.decompress(base64.b64decode(gd["data"])) if gd["data"] else b""
        g = (gd, raw)
        _glyph_cache[key] = g
    return g


def font_metrics(font_key):
    fd = FONTDATA[font_key]
    return fd["ascent"], fd["descent"]


def line_height(font_key, factor):
    asc, desc = font_metrics(font_key)
    return int((asc + desc) * factor)


def text_width(font_key, text):
    glyphs = FONTDATA[font_key]["glyphs"]
    q = glyphs["?"]["adv"]
    return sum(glyphs.get(ch, {}).get("adv", q) for ch in text)


def draw_text(x, baseline, text, font_key, color):
    """Draw text with pen at (x, baseline). Returns the end x."""
    pen = float(x)
    for ch in text:
        gd, raw = glyph(font_key, ch)
        w = gd["w"]
        h = gd["h"]
        if w and h:
            gx = int(round(pen)) + gd["ox"]
            gy = baseline + gd["oy"]
            for row in range(h):
                yy = gy + row
                if yy < 0 or yy >= H:
                    continue
                base = row * w
                for col in range(w):
                    a = raw[base + col]
                    if a:
                        blend_px(gx + col, yy, color, a)
        pen += gd["adv"]
    return pen


def draw_text_centered(cx, baseline, text, font_key, color):
    w = text_width(font_key, text)
    return draw_text(int(cx - w / 2), baseline, text, font_key, color)


def wrap(text, font_key, max_w):
    """Greedy word wrap. Returns list of lines."""
    words = text.split()
    lines = []
    cur = ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if text_width(font_key, trial) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_wrapped(x, top, text, font_key, color, max_w, pitch):
    """Draw wrapped text; 'top' is the top of the first line's ascent box.
    Returns the y just below the last line."""
    ascent, descent = font_metrics(font_key)
    baseline = top + ascent
    for line in wrap(text, font_key, max_w):
        draw_text(x, baseline, line, font_key, color)
        baseline += pitch
    return baseline - pitch + descent


# --------------------------------------------------------------------------
# News data - reported stories of Sunday 6 December 2026 (ASCII only)
# --------------------------------------------------------------------------
LEAD = {
    "kicker": "LEAD STORY - STRAIT OF HORMUZ",
    "headline": "Five Tankers Ablaze in the Strait of Hormuz",
    "body": ("Iran's Revolutionary Guards said five oil tankers caught fire "
             "after explosions while transferring crude east of the strait, "
             "sending tensions in the vital shipping lane sharply higher."),
    "source": "Source: Al Jazeera - 6 December 2026",
    "caption": "Five tankers ablaze east of the strait",
}

CARDS = [
    {
        "headline": "US Army Executes Fort Hood Gunman",
        "body": ("The US military executed Nidal Hasan, the 2009 Fort Hood "
                 "shooter, by firing squad - its first execution since 1961."),
        "source": "Source: BBC / NBC News - 6 December 2026",
    },
    {
        "headline": "Gunmen Seize Foreign Staff at Pakistan Mine",
        "body": ("Militants attacked the Reko Diq copper project in "
                 "Balochistan, killing several people and taking foreign "
                 "workers hostage."),
        "source": "Source: DW / BBC - 6 December 2026",
    },
    {
        "headline": "Zaporizhzhia Plant Reconnected to Grid",
        "body": ("Ukraine's nuclear plant returned to the grid after "
                 "power-line repairs, as Russian strikes across Ukraine "
                 "killed at least 12."),
        "source": "Source: IAEA via Al Jazeera - 6 December 2026",
    },
    {
        "headline": "MI6 Chief Warns of Russian Sabotage",
        "body": ("Britain's spy chief told the Doha Forum that Russia is "
                 "waging sabotage, assassination and cyber attacks across "
                 "Europe."),
        "source": "Source: BBC - 6 December 2026",
    },
    {
        "headline": "AI Labs Find Weakness in Encryption",
        "body": ("OpenAI and Anthropic independently found a cryptography "
                 "flaw and are racing to harden defences before AI can "
                 "exploit it."),
        "source": "Source: BBC - 6 December 2026",
    },
    {
        "headline": "Heatwave Fuels Australia Fire Fears",
        "body": ("A severe heatwave pushed inland temperatures above 40C, "
                 "with officials warning of extreme bushfire danger."),
        "source": "Source: Vietnam News Agency - 6 December 2026",
    },
    {
        "headline": "New Storm Bears Down on Gaza",
        "body": ("After a storm that hit 220,000 people and ruined 100,000 "
                 "tents, Gaza braced for more floods and health risks."),
        "source": "Source: TRT World - 6 December 2026",
    },
]

MARGIN = 34
RIGHT = W - MARGIN  # 990
ZONE_BOTTOM = 960


# --------------------------------------------------------------------------
# Illustration for the lead story: tankers ablaze at sea
# --------------------------------------------------------------------------
def draw_lead_art(x, y, w, h):
    fill_rect(x - 3, y - 3, w + 6, h + 6, INK)
    sea_y = y + int(h * 0.58)
    fill_rect(x, y, w, sea_y - y, SKY)
    fill_rect(x, sea_y, w, y + h - sea_y, SEA)
    fill_rect(x, sea_y, w, 3, SEADEEP)
    fill_circle(x + int(w * 0.80), y + int(h * 0.30), 24, RED)
    fill_poly([(x, sea_y), (x + int(w * 0.30), y + int(h * 0.47)),
               (x + int(w * 0.52), sea_y)], (96, 92, 84))

    def tanker(cx, cy, s, flame):
        fill_poly([(cx - 70 * s, cy), (cx + 74 * s, cy),
                   (cx + 58 * s, cy + 13 * s), (cx - 54 * s, cy + 13 * s)], INK)
        fill_rect(cx - 62 * s, cy - 6 * s, 96 * s, 6 * s, INK)
        fill_rect(cx + 38 * s, cy - 20 * s, 20 * s, 20 * s, INK)
        fill_rect(cx + 44 * s, cy - 27 * s, 4 * s, 8 * s, INK)
        for i in range(3):
            fill_rect(cx + (-52 + i * 30) * s, cy - 11 * s, 20 * s, 5 * s, INK)
        if flame:
            for dx, dy, r in [(-30, -58, 15), (-12, -78, 19),
                              (10, -96, 23), (36, -110, 26)]:
                fill_circle(cx + dx * s, cy + dy * s, r * s, SMOKE)
            for fx in (-38, -14, 10):
                bx = cx + fx * s
                by = cy - 8 * s
                fill_poly([(bx - 11 * s, by), (bx, by - 46 * s),
                           (bx + 11 * s, by)], FLAME_O)
                fill_poly([(bx - 6 * s, by), (bx, by - 28 * s),
                           (bx + 6 * s, by)], FLAME_Y)

    tanker(x + int(w * 0.34), sea_y + int(h * 0.16), 1.0, True)
    tanker(x + int(w * 0.76), sea_y + int(h * 0.30), 0.62, True)
    tanker(x + int(w * 0.14), sea_y + int(h * 0.33), 0.45, False)
    for i in range(14):
        wx = x + 14 + (i * 67) % (w - 40)
        wy = sea_y + 26 + (i * 41) % (h - (sea_y - y) - 40)
        fill_rect(wx, wy, 22, 2, (86, 116, 140))


# --------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------
def render_page(cfg):
    """Draw the whole page with the given card configuration.
    Returns the true bottom y of the card columns."""
    head_f, body_f, gap = cfg
    src_f = "reg16" if body_f != "reg15" else "reg15"
    hp = line_height(head_f, 1.04)
    bp = line_height(body_f, 1.10)
    sp = line_height(src_f, 1.12)

    fill_rect(0, 0, W, H, PAPER)

    # ---- masthead ----
    fill_rect(MARGIN, 16, RIGHT - MARGIN, 5, INK)
    fill_rect(MARGIN, 25, RIGHT - MARGIN, 2, INK)
    asc, desc = font_metrics("bold46")
    title_base = 34 + asc
    draw_text_centered(W // 2, title_base, "THE SUNDAY PLANET", "bold46", INK)
    rule_y = title_base + desc + 8
    fill_rect(MARGIN, rule_y, RIGHT - MARGIN, 3, INK)
    asc19, desc19 = font_metrics("reg19")
    date_base = rule_y + 8 + asc19
    draw_text_centered(W // 2, date_base,
                       "Sunday, 6 December 2026 - World News in One Image",
                       "reg19", DARKGREY)
    fill_rect(MARGIN, date_base + desc19 + 6, RIGHT - MARGIN, 1, RULEGREY)

    # ---- lead story ----
    lead_top = date_base + desc19 + 20
    draw_text(MARGIN, lead_top + font_metrics("bold19")[0],
              LEAD["kicker"], "bold19", RED)
    head_w = 620
    hy = draw_wrapped(MARGIN, lead_top + 28, LEAD["headline"], "bold46",
                      INK, head_w, 52)
    by = draw_wrapped(MARGIN, hy + 10, LEAD["body"], "reg23", INK,
                      head_w, 29)
    by = draw_wrapped(MARGIN, by + 6, LEAD["source"], "reg19", DARKGREY,
                      head_w, 24)
    art_x, art_y, art_w, art_h = 664, lead_top, 326, 226
    draw_lead_art(art_x, art_y, art_w, art_h)
    cap_y = art_y + art_h + 8
    draw_text(art_x, cap_y + font_metrics("reg15")[0], LEAD["caption"],
              "reg15", DARKGREY)
    lead_bottom = max(by + 12, cap_y + 20)
    fill_rect(MARGIN, lead_bottom, RIGHT - MARGIN, 4, INK)
    fill_rect(MARGIN, lead_bottom + 6, RIGHT - MARGIN, 1, INK)

    # ---- cards in three newspaper columns ----
    zone_top = lead_bottom + 20
    col_gap = 22
    col_w = (RIGHT - MARGIN - 2 * col_gap) // 3  # 304
    col_x = [MARGIN, MARGIN + col_w + col_gap,
             MARGIN + 2 * (col_w + col_gap)]
    text_w = col_w - 6

    def card_height(card):
        hh = len(wrap(card["headline"], head_f, text_w - 20))
        bh = len(wrap(card["body"], body_f, text_w))
        sh = len(wrap(card["source"], src_f, text_w))
        ha, hd = font_metrics(head_f)
        ba, bd = font_metrics(body_f)
        sa, sd = font_metrics(src_f)
        return (ha + (hh - 1) * hp + hd + 5 +
                ba + (bh - 1) * bp + bd + 4 +
                sa + (sh - 1) * sp + sd)

    heights = [card_height(c) for c in CARDS]
    # greedy assignment to the shortest column, then local improvement:
    # move a card from the tallest column if it lowers the maximum
    cols = [[], [], []]
    col_h = [0, 0, 0]

    def col_total(c):
        if not cols[c]:
            return 0
        return sum(heights[i] for i in cols[c]) + gap * (len(cols[c]) - 1)

    for idx in range(len(CARDS)):
        c = min(range(3), key=lambda k: col_total(k) +
                (heights[idx] if cols[k] else 0))
        cols[c].append(idx)
    improved = True
    while improved:
        improved = False
        totals = [col_total(c) for c in range(3)]
        tall = max(range(3), key=lambda k: totals[k])
        short = min(range(3), key=lambda k: totals[k])
        if tall == short:
            break
        for idx in list(cols[tall]):
            cols[tall].remove(idx)
            cols[short].append(idx)
            new_max = max(col_total(c) for c in range(3))
            if new_max < totals[tall]:
                improved = True
                break
            cols[short].remove(idx)
            cols[tall].append(idx)

    for cx in (col_x[1] - col_gap // 2 - 1, col_x[2] - col_gap // 2 - 1):
        fill_rect(cx, zone_top, 1, ZONE_BOTTOM - zone_top, RULEGREY)

    bottom = zone_top
    for c in range(3):
        y = zone_top
        for pos, idx in enumerate(cols[c]):
            card = CARDS[idx]
            if pos > 0:
                fill_rect(col_x[c] + 2, y + 2, col_w - 4, 1, RULEGREY)
                y += 14
            fill_rect(col_x[c] + 3, y + 6, 12, 12, RED)
            hy2 = draw_wrapped(col_x[c] + 22, y, card["headline"], head_f,
                               INK, text_w - 20, hp)
            by2 = draw_wrapped(col_x[c] + 3, hy2 + 5, card["body"], body_f,
                               INK, text_w, bp)
            by2 = draw_wrapped(col_x[c] + 3, by2 + 4, card["source"], src_f,
                               DARKGREY, text_w, sp)
            bottom = max(bottom, by2)
            y = by2 + (gap - 14)

    # ---- footer ----
    fill_rect(MARGIN, 970, RIGHT - MARGIN, 2, INK)
    draw_text_centered(
        W // 2, 980 + font_metrics("reg15")[0],
        "All stories as reported by the cited news agencies on "
        "6 December 2026 - compiled in one image.",
        "reg15", DARKGREY)
    return bottom


def render():
    """Try the roomiest card configuration first; tighten until the cards
    fit above the footer (verified with the true drawn bottom)."""
    for cfg in (("bold25", "reg19", 18), ("bold25", "reg16", 16),
                ("bold22", "reg16", 14), ("bold22", "reg15", 12)):
        bottom = render_page(cfg)
        if bottom <= ZONE_BOTTOM:
            return
    # last attempt stands; nothing tighter available


# --------------------------------------------------------------------------
# PNG encoder (stdlib only)
# --------------------------------------------------------------------------
def write_png(path):
    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        c += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
        return c

    raw = bytearray()
    stride = W * 3
    for yy in range(H):
        raw.append(0)  # filter: none
        raw += buf[yy * stride:(yy + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    render()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path)
    print("wrote %s (%d bytes)" % (path, size))


if __name__ == "__main__":
    main()
