"""subfont.py: the proportional subtitle font, made from the game's own 8x15 half-width font in SLPS_019.95.

    python -X utf8 tools/subfont.py [TEXT] [--out PNG]     # preview a line with its outline

The ROM font holds ASCII 0x21-0x7E in order (15 bytes a glyph). Each glyph is trimmed to its ink and drawn one pixel
bolder, so it reads over moving pictures. Used by tools/engine.py (glyph data) and tools/subs.py (line widths)."""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "work/ex/d1/SLPS_019.95"
FONT_OFF = 0x4E19C      # RAM 0x8005D99C
ROM_ROWS = 15
TOP = 1                 # ROM row 0 holds only the tips of quotes and brackets
ROWS = 14               # glyph rows stored
PITCH = 15              # line pitch: leaves the outline a pixel between lines
SPACE = 4               # advance of a space
FIRST, LAST = 0x20, 0x7E
# The ROM font follows JIS X 0201: 0x5C is a yen sign and 0x7E an overline, so English text must not use them.
BANNED = {"\\", "~"}


def load(exe=None):
    """[(rows, advance)] for 0x20..0x7E; a row is 16 bits, bit 15 = leftmost pixel."""
    data = exe if exe is not None else EXE.read_bytes()
    glyphs = [([0] * ROWS, SPACE)]
    raw = [data[FONT_OFF + ROM_ROWS * i:FONT_OFF + ROM_ROWS * (i + 1)] for i in range(LAST - FIRST)]
    for glyph in raw:
        rows = list(glyph[TOP:TOP + ROWS])
        ink = 0
        for row in rows:
            ink |= row
        if not ink:     # the overline (0x7E), banned in text: its only ink is in the dropped row
            glyphs.append(([0] * ROWS, SPACE))
            continue
        left = next(b for b in range(8) if ink & (0x80 >> b))
        right = next(b for b in range(7, -1, -1) if ink & (0x80 >> b))
        out = []
        for row in rows:
            word = ((row << 8) << left) & 0xFFFF
            out.append(word | word >> 1)
        glyphs.append((out, right - left + 1 + 1 + 1))    # ink + bold pixel + gap
    return glyphs


def width(text, glyphs):
    """Pixels one line takes: the last glyph's gap doesn't show."""
    total = sum(glyphs[ord(c) - FIRST][1] for c in text)
    return total - 1 if total else 0


def preview(text, path, glyphs, zoom=3):
    from PIL import Image
    lines = text.split("\n")
    w = max(width(t, glyphs) for t in lines) + 4
    im = Image.new("RGB", (w, len(lines) * PITCH + 4), (90, 110, 140))
    dots = set()
    for n, line in enumerate(lines):
        x = 2 + (w - 4 - width(line, glyphs)) // 2
        for c in line:
            rows, adv = glyphs[ord(c) - FIRST]
            dots |= {(x + b, 2 + n * PITCH + r) for r in range(ROWS) for b in range(16) if rows[r] & (0x8000 >> b)}
            x += adv
    for x, y in dots:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if 0 <= x + dx < im.width and 0 <= y + dy < im.height:
                    im.putpixel((x + dx, y + dy), (0, 0, 0))
    for x, y in dots:
        im.putpixel((x, y), (255, 255, 255))
    im.resize((im.width * zoom, im.height * zoom), 0).save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("text", nargs="?", default="The quick brown fox jumps over the lazy dog, Geppy-X!")
    ap.add_argument("--out", default=str(ROOT / "work/qa/subfont.png"))
    a = ap.parse_args()
    glyphs = load()
    text = a.text.replace("|", "\n")
    preview(text, a.out, glyphs)
    print([width(t, glyphs) for t in text.split("\n")], "px ->", a.out)


if __name__ == "__main__":
    main()
