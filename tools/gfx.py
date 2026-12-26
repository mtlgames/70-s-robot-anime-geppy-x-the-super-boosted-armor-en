"""gfx.py: redraw the game's text pictures in English, straight from the player's disc.

    python -X utf8 tools/gfx.py export                    # every picture as PNG: work/gfx/jp/<id>.png, work/gfx/meta.tsv
    python -X utf8 tools/gfx.py make [GROUP|ID ...]       # draw: work/gfx/out/<id>.png, exits 1 on any problem
    python -X utf8 tools/gfx.py sheet OUT.png ID ... [--zoom N] [--cols N] [--jp]   # Japanese | English pairs
    python -X utf8 tools/gfx.py strays [ID ... --seen WHY]   # drawings that may show old strokes or spill over their sign
        and were not looked at since they last changed; --seen records the named ones as looked at (docs/gfx-seen.tsv)

The English is in script/gfx/<group>.json: {"entries": [entry, ...]}. No picture is committed. An entry:
    id     picture id (meta.tsv)
    jp     what the picture says; `|` between separate labels
    en     the English; `|` between labels (label n fills text[n]), a real newline forces a line break
    kind   page | stage | card | crawl | sub | tag | place | (none)   the layout defaults, see KINDS
    clear  [[x, y, w, h], ...]    original text to remove: filled with the commonest colour on each rectangle's rim.
           [x, y, w, h, "paint"]  text over artwork: rebuilt from the pixels around the letters
           [x, y, w, h, "flat"]   the same for cel art: only whole flat colours, no blends; both take a sixth value,
                                  the colour of the lettering (default white)
           [x, y, w, h, "from", id, sx, sy]  copied from the picture `id`, whose rectangle starts at (sx, sy)
           [x, y, w, h, "#rrggbb"] filled with that colour;  [x, y, w, h, "clear"] made transparent
           ["poly", "#rrggbb", "x,y x,y x,y ..."]  the same for a tilted board: the polygon and its edges are filled;
                                  "@dx,dy" in place of the colour copies the picture's own art from that far away
           ["synth", [x, y, w, h, colour], ...]  textured art: the lettering of that colour (null = white, "all" = the
                                  whole rectangle) is refilled with patches copied from the untouched art nearby;
                                  colour "avoid" only keeps a rectangle from being copied (art that must not recur);
                                  "art" = as "all", but a cut-out's transparent pixels stay transparent
           ["radial", cx, cy, r, [[x, y, w, h], ...], [[x, y, w, h], ...]]  a lens flare round (cx, cy): the first
                                  rectangles' pixels within r are refilled from clean pixels at the same distance, never
                                  from the second rectangles
    text  [{"box": [x, y, w, h], "style": "...", ...any style key...}, ...]
    with   [id, ...]  pictures that continue this one below its bottom edge (a scrolling crawl in two files): draw as if
           the canvas were taller; several ids are copies of the same lower half
    twins  [id, ...]  pictures with the same art in other colours and white lettering elsewhere: "paint" takes the hidden
           pixels from them first
Style keys: font, size, min (smallest size allowed), squeeze (narrowest width factor, 1 = none), fill, stroke [px, colour],
shadow [dx, dy, colour], align l|c|r, valign t|m|b, lead (line height), track (letter spacing), mono (no smoothing),
wrap (break lines to the box), slant (degrees), turn (degrees anticlockwise). Font "tiny" is 5 pixels high, one size, only
the letters in TINY: for a sign too small for anything else.
Library cards (BG_B_601-764) are stored cut up (left 128 columns; under them the right part's upper half, 62 wide, and its
lower half, 66 wide); here they are always the 194 x 142 picture the screen shows, 190 wide in the upper half."""
import argparse
import functools
import hashlib
import json
import re
import os
import struct
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from PIL import Image, ImageDraw, ImageFont

sys.path.append(str(Path(__file__).resolve().parent))
import arc  # noqa: E402
import tim  # noqa: E402
from skill import SKILL  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
JOBS = int(os.environ.get("JOBS", 8))      # worker processes here and in build.py: JOBS=2 when memory is short
SEEN = ROOT / "docs/gfx-seen.tsv"
EX = ROOT / "work/ex"
SPECS = ROOT / "script/gfx"
WORK = ROOT / "work/gfx"
FONTS = {"pixel": "Jersey10-Regular.ttf", "impact": "Anton-Regular.ttf", "comic": "Bangers-Regular.ttf",
         "speed": "RacingSansOne-Regular.ttf", "narrow": "ArchivoNarrow-wght.ttf", "serif": "Gelasio-wght.ttf"}
PIXEL = 1400 / 75           # Jersey 10: one font pixel is one screen pixel at this size
TINY = {" ": ".. .. .. .. ..", "A": ".#. #.# ### #.# #.#", "B": "##. #.# ##. #.# ##.", "C": ".## #.. #.. #.. .##",
        "E": "### #.. ##. #.. ###", "L": "#.. #.. #.. #.. ###", "O": "### #.# #.# #.# ###", "P": "##. #.# ##. #.. #..",
        "R": "##. #.# ##. #.# #.#", "S": ".## #.. .#. ..# ##.", "T": "### .#. .#. .#. .#.", "Y": "#.# #.# .#. .#. .#."}
WHITE, BLACK = "#ffffff", "#000000"
STYLES = {
    "small": dict(font="narrow", weight=600, size=13, min=11, squeeze=0.85, fill=WHITE),
    "name": dict(font="impact", size=24, min=15, squeeze=0.7, fill=WHITE),
    "place": dict(font="narrow", weight=700, size=22, min=16, squeeze=0.8, fill=WHITE),
    "page": dict(font="narrow", weight=560, size=14, min=14, squeeze=0.97, fill=WHITE, align="l", valign="t", lead=15,
                 wrap=True),
    "prose": dict(font="serif", weight=500, size=15, min=13, squeeze=0.9, fill=WHITE, align="l", valign="t", lead=19,
                  wrap=True),
    "title": dict(font="comic", size=48, min=20, squeeze=0.8, fill=WHITE),
}
BASE = dict(size=16, min=10, squeeze=0.8, fill=WHITE, align="c", valign="m", weight=None, track=0, lead=None, mono=False,
            wrap=False, slant=0, turn=0, stroke=None, shadow=None)


# ---------------------------------------------------------------- pictures
def is_library(name):
    return name.upper().startswith("BG\\B_") and name[5:8].isdigit() and 601 <= int(name[5:8]) <= 764


def members():
    """{(name, md5 digest[:8]): (bytes, [(disc, path in the disc tree)])} for every TIM and TIZ."""
    found = {}
    for disc in range(1, 5):
        base = EX / f"d{disc}"
        for path in sorted(p for p in base.rglob("*") if p.suffix.upper() in (".BIN", ".TIZ")):
            blob = path.read_bytes()
            rel = path.relative_to(base).as_posix()
            listing = arc.entries(blob) or ([(path.name, 0, len(blob))] if path.suffix.upper() == ".TIZ" else [])
            for name, offset, size in listing:
                if name.upper().endswith((".TIM", ".TIZ")):
                    data = blob[offset:offset + size]
                    key = name.replace("..\\", ""), hashlib.md5(data).hexdigest()[:8]
                    found.setdefault(key, (data, []))[1].append((disc, rel))
    return found


def ids(found):
    """{picture id: key}: folder and file name, plus four digits of the digest when discs disagree."""
    names = Counter(n for n, _ in found)
    out = {}
    for name, digest in found:
        folder = name.split("\\")[0] if "\\" in name else "NOW"
        stem = Path(name.replace("\\", "/")).stem
        out[f"{folder}_{stem}" + (f"_{digest[:4]}" if names[name] > 1 else "")] = name, digest
    return out


class Picture:
    """An indexed picture: `px` (rows x columns of palette numbers), `raw` (the palette's 16-bit colours)."""

    def __init__(self, name, data):
        self.name, self.data = name, data
        self.mode, cluts, self.rect, body = tim.parse(data)
        if self.mode > 1:
            raise ValueError(f"{name}: only 4 and 8 bit pictures can be redrawn")
        _, _, w, h = self.rect
        flat = np.frombuffer(body[:w * h * 2], np.uint8)
        if self.mode == 0:
            flat = np.stack([flat & 15, flat >> 4], 1).reshape(-1)
        self.px = flat.reshape(h, -1).astype(np.int32)
        if is_library(name):
            low = self.px[142:]
            upper = np.pad(low[:, :62], ((0, 0), (0, 4)), mode="edge")      # the last 4 columns aren't stored
            self.px = np.hstack([self.px[:142], np.vstack([upper, low[:, 62:]])])
        # A 4-bit pixel reaches 16 colours; a longer row holds the game's other palettes (EYE_K_007: the lit line's).
        row = cluts[0][:16] if self.mode == 0 else cluts[0]
        self.raw = np.array(row, np.int32)
        self.rgb = np.array([tim.rgb(v) for v in row], np.int32)

    def image(self):
        return Image.fromarray(self.rgb[self.px].astype(np.uint8))

    def pack(self):
        """The file again with the new pixels: header, palettes and place in video memory unchanged."""
        px = self.px
        if is_library(self.name):
            px = np.vstack([px[:, :128], np.hstack([px[:71, 128:190], px[71:, 128:]])])
        if px.min() < 0 or px.max() >= (16 if self.mode == 0 else 256):     # would spill into the next pixel
            raise ValueError(f"palette number {px.max()} doesn't fit a {4 if self.mode == 0 else 8}-bit pixel")
        flat = px.reshape(-1).astype(np.uint8)
        body = (flat[0::2] | flat[1::2] << 4).tobytes() if self.mode == 0 else flat.tobytes()
        pos = 8
        if struct.unpack_from("<I", self.data, 4)[0] & 8:
            pos += struct.unpack_from("<I", self.data, 8)[0]
        head = self.data[:pos + 12]
        _, _, w, h = self.rect
        if self.name.upper().endswith(".TIZ"):
            return head + tim.pack(body)
        return head + body + self.data[pos + 12 + w * h * 2:]

    def nearest(self, colours):
        """Palette numbers for an (n, 3) array of colours; the transparent entry 0x0000 is never picked."""
        usable = np.flatnonzero(self.raw != 0)
        gap = ((colours[:, None, :] - self.rgb[usable][None]) ** 2 * [3, 6, 1]).sum(2)
        return usable[gap.argmin(1)]


# ---------------------------------------------------------------- removing the old text
def colour(value):
    return np.array([int(value[i:i + 2], 16) for i in (1, 3, 5)], np.float64)


def corners(rule):
    return [tuple(map(int, p.split(","))) for p in rule[2].split()]


def region(rule, shape):
    """Mask (rows x columns) of the pixels a clear rule may change."""
    if rule[0] == "poly":
        canvas = Image.new("L", (shape[1], shape[0]))
        ImageDraw.Draw(canvas).polygon(corners(rule), fill=1, outline=1)
        return np.asarray(canvas) > 0
    out = np.zeros(shape, bool)
    if rule[0] in ("synth", "radial"):
        for x, y, w, h, *_ in ([r for r in rule[1:] if r[4] != "avoid"] if rule[0] == "synth" else rule[4]):
            out[y:y + h, x:x + w] = True
        return out if rule[0] == "synth" else out & disc(shape, *rule[1:4])
    x, y, w, h = rule[:4]
    out[y:y + h, x:x + w] = True
    return out


def disc(shape, cx, cy, radius):
    y, x = np.indices(shape)
    return np.hypot(x - cx, y - cy) <= radius


def synth(pic, rects, reach=4, search=40):
    """Refill lettering over textured art: from the edge inwards, each hole takes the middle of the untouched patch
    that best matches what is already known round it (Efros and Leung), so the grain of the art carries on."""
    rgb = pic.rgb[pic.px].astype(np.float64)
    bad = np.zeros(pic.px.shape, bool)
    keep_out = np.zeros(pic.px.shape, bool)
    for x, y, w, h, ink in rects:
        if ink == "avoid":
            keep_out[y:y + h, x:x + w] = True
        else:
            if ink == "art":  # a cut-out: its transparent pixels stay transparent
                bad[y:y + h, x:x + w] |= pic.raw[pic.px[y:y + h, x:x + w]] != 0
                keep_out |= pic.raw[pic.px] == 0  # and are not art to copy
            else:
                bad[y:y + h, x:x + w] |= True if ink == "all" else lettering(rgb, ink)[y:y + h, x:x + w]
    height, width, size = *bad.shape, 2 * reach + 1
    img = np.pad(rgb.astype(np.float32), ((reach, reach), (reach, reach), (0, 0)), mode="reflect")
    known = np.pad(~bad, reach, mode="reflect")
    clean = sliding_window_view(~(bad | keep_out), (size, size)).all((2, 3))   # where a source patch may start
    patches = sliding_window_view(rgb.astype(np.float32), (size, size, 3))[:, :, 0]
    todo = bad.copy()
    while todo.any():
        near = sliding_window_view(np.pad(known[reach:-reach, reach:-reach], reach), (size, size)).sum((2, 3))
        ys, xs = np.nonzero(todo)
        order = np.argsort(-near[ys, xs], kind="stable")[:max(1, len(ys) // 8)]
        for y, x in zip(ys[order], xs[order]):
            if not todo[y, x]:
                continue
            y1, x1 = min(clean.shape[0], y - reach + search + 1), min(clean.shape[1], x - reach + search + 1)
            y0 = min(max(0, y - reach - search), max(0, y1 - 2 * search))
            x0 = min(max(0, x - reach - search), max(0, x1 - 2 * search))
            found = patches[y0:y1, x0:x1][clean[y0:y1, x0:x1]]
            if not len(found):
                found = patches[clean][::7]
            mask = known[y:y + size, x:x + size].astype(np.float32)
            best = found[int((((found - img[y:y + size, x:x + size]) ** 2).sum(3) * mask).sum((1, 2)).argmin())]
            for yy in range(max(0, y - 2), min(height, y + 3)):
                for xx in range(max(0, x - 2), min(width, x + 3)):
                    if todo[yy, xx]:
                        img[yy + reach, xx + reach] = best[reach + yy - y, reach + xx - x]
                        known[yy + reach, xx + reach], todo[yy, xx] = True, False
    pic.px[bad] = pic.nearest(img[reach:-reach, reach:-reach][bad])


def radial(pic, cx, cy, radius, redraw, avoid):
    """Refill part of a lens flare: each pixel takes the clean one at its distance from the centre whose angle is
    nearest its mirror image's."""
    shape = pic.px.shape
    dirty = region(["radial", cx, cy, radius, redraw], shape)
    spoilt = dirty.copy()
    for x, y, w, h in avoid:
        spoilt[y:y + h, x:x + w] |= disc(shape, cx, cy, radius)[y:y + h, x:x + w]
    source, turn = pic.px.copy(), np.linspace(0, 2 * np.pi, 360, endpoint=False)
    for y, x in zip(*np.nonzero(dirty)):
        r, start = np.hypot(x - cx, y - cy), np.arctan2(y - cy, cx - x)
        while True:         # the very middle may have no clean pixel at its own distance: take the next ring out
            sx = np.round(cx + r * np.cos(turn)).astype(int)
            sy = np.round(cy + r * np.sin(turn)).astype(int)
            ok = (sx >= 0) & (sx < shape[1]) & (sy >= 0) & (sy < shape[0])
            ok[ok] = ~spoilt[sy[ok], sx[ok]]
            if ok.any():
                break
            r += 1
        best = np.flatnonzero(ok)[np.abs(np.angle(np.exp(1j * (turn[ok] - start)))).argmin()]
        pic.px[y, x] = source[sy[best], sx[best]]


def wipe(pic, rule, twins=(), others=None):
    height, width = pic.px.shape
    if rule[0] == "synth":
        synth(pic, rule[1:])
        return
    if rule[0] == "radial":
        radial(pic, *rule[1:])
        return
    if rule[0] == "poly":
        if any(not (0 <= x < width and 0 <= y < height) for x, y in corners(rule)):
            raise ValueError(f"clear {rule[2]} is outside the {width} x {height} picture")
        mask = region(rule, pic.px.shape)
        if not rule[1].startswith("@"):
            pic.px[mask] = pic.nearest(colour(rule[1])[None])[0]
            return
        dx, dy = map(int, rule[1][1:].split(","))
        ys, xs = np.nonzero(mask)
        if not (0 <= xs.min() + dx and xs.max() + dx < width and 0 <= ys.min() + dy and ys.max() + dy < height):
            raise ValueError(f"clear {rule}: the source of the polygon is outside the picture")
        pic.px[ys, xs] = pic.px[ys + dy, xs + dx]
        return
    x, y, w, h = rule[:4]
    how = rule[4] if len(rule) > 4 else "rim"
    if x < 0 or y < 0 or x + w > width or y + h > height:
        raise ValueError(f"clear rectangle {rule[:4]} is outside the {width} x {height} picture")
    area = pic.px[y:y + h, x:x + w]
    if how == "rim":
        rim = np.concatenate([area[0], area[-1], area[:, 0], area[:, -1]])
        area[:] = Counter(rim.tolist()).most_common(1)[0][0]
    elif how == "clear":
        area[:] = np.flatnonzero(pic.raw == 0)[0]
    elif how == "from":
        other, sx, sy = others[rule[5]], rule[6], rule[7]
        if sx < 0 or sy < 0 or sx + w > other.px.shape[1] or sy + h > other.px.shape[0]:
            raise ValueError(f"clear {rule}: the source rectangle is outside {rule[5]}")
        area[:] = pic.nearest(other.rgb[other.px[sy:sy + h, sx:sx + w]].reshape(-1, 3)).reshape(h, w)
    elif how in ("paint", "flat"):
        repaint(pic, x, y, w, h, rule[5] if len(rule) > 5 else None, twins, how == "flat")
    else:
        area[:] = pic.nearest(colour(how)[None])[0]


def lettering(rgb, ink):
    """Mask of the pixels near the ink colour (default white) and of the letters' smoothed rim."""
    bad = np.abs(rgb - colour(ink or WHITE)).max(2) < 110
    for _ in range(2):
        grown = bad.copy()
        grown[1:] |= bad[:-1]
        grown[:-1] |= bad[1:]
        grown[:, 1:] |= bad[:, :-1]
        grown[:, :-1] |= bad[:, 1:]
        bad = grown
    return bad


def borrow(pic, bad, twin, ink):
    """Fill `bad` pixels from another picture of the same art in other colours, where no letter covers it there."""
    good = ~lettering(twin.rgb[twin.px].astype(np.float64), ink)
    both = good & ~bad
    pairs = np.zeros((256, 256), np.int32)
    np.add.at(pairs, (twin.px[both], pic.px[both]), 1)
    seen = pairs.sum(1) > 0
    take = bad & good & seen[twin.px]
    pic.px[take] = pairs.argmax(1)[twin.px[take]]
    return bad & ~take


def flood(px, bad):
    """Fill `bad` with whole flat colours: grow the common palette numbers inwards by majority vote, then smooth."""
    def votes(use, reach):
        best, most = np.zeros(px.shape, np.int32), np.full(px.shape, -1.0)
        for tone in tones:
            on = np.pad((use & (px == tone)).astype(np.float64), reach)
            total = np.zeros(px.shape)
            for dy in range(-reach, reach + 1):
                for dx in range(-reach, reach + 1):
                    if dy * dy + dx * dx <= reach * reach:
                        total += on[reach + dy:reach + dy + px.shape[0], reach + dx:reach + dx + px.shape[1]]
            better = total > most
            best[better], most[better] = tone, total[better]
        return best, most
    known = ~bad
    counts = Counter(px[known].tolist())
    tones = [t for t, n in counts.most_common(6) if n > known.sum() * 0.02]
    while (todo := ~known).any():
        best, most = votes(known, 3)
        ready = todo & (most > 0)
        if not ready.any():
            break
        px[ready] = best[ready]
        known |= ready
    for _ in range(6):
        best, _ = votes(np.ones(px.shape, bool), 4)
        px[bad] = best[bad]


def repaint(pic, x, y, w, h, ink, twins=(), flat=False):
    """Letters over artwork: drop pixels near the ink colour (default white), and grow the surroundings inwards."""
    if twins:
        bad = np.zeros(pic.px.shape, bool)
        bad[y:y + h, x:x + w] = lettering(pic.rgb[pic.px].astype(np.float64), ink)[y:y + h, x:x + w]
        for twin in twins:
            bad = borrow(pic, bad, twin, None)
    m = 6
    x0, y0 = max(0, x - m), max(0, y - m)
    part = pic.px[y0:y + h + m, x0:x + w + m]
    rgb = pic.rgb[part].astype(np.float64)
    if twins:
        bad = bad[y0:y + h + m, x0:x + w + m]
    else:
        inside = np.zeros(part.shape, bool)
        inside[y - y0:y - y0 + h, x - x0:x - x0 + w] = True
        bad = lettering(rgb, ink) & inside
    if flat:
        flood(part, bad)
        return
    todo, known = bad.copy(), ~bad
    value = np.where(known[..., None], rgb, 0)
    while todo.any():
        total, count = np.zeros_like(rgb), np.zeros(part.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            k = np.roll(known, (dy, dx), (0, 1))
            v = np.roll(value, (dy, dx), (0, 1))
            if dy:
                k[0 if dy > 0 else -1] = False
            if dx:
                k[:, 0 if dx > 0 else -1] = False
            total += np.where(k[..., None], v, 0)
            count += k
        ready = todo & (count > 0)
        if not ready.any():
            break
        value[ready] = total[ready] / count[ready][:, None]
        known |= ready
        todo &= ~ready
    if bad.any():
        part[bad] = pic.nearest(value[bad])
        night = Counter(part[known & ~bad].tolist()).most_common(1)[0][0]
        if pic.rgb[night].max() < 24:       # a black backdrop stays one flat black, without faint blotches
            dim = bad & (value.max(2) < 56)
            part[dim] = night


# ---------------------------------------------------------------- drawing
@functools.lru_cache(None)
def font(name, size, weight):
    f = ImageFont.truetype(str(ROOT / "fonts" / FONTS[name]), size)
    if weight:
        f.set_variation_by_axes([weight])
    return f


def wrap(text, f, width, track):
    """`width`: pixels, or a function of the line's number."""
    out = []
    for para in text.split("\n"):
        line = ""
        # mass-|produced, never Geppy-|X; 23 m stays together
        for word in re.split(r"(?<=[a-z]{3}-)(?=[a-z]{3})|(?<!\d) | (?!(?:k?m|t)\b)", para):
            trial = (line + word if re.search(r"[a-z]{3}-$", line) and word[:1].islower() else f"{line} {word}").strip()
            if line and length(trial, f, track) > (width(len(out)) if callable(width) else width):
                out.append(line)
                line = word
            else:
                line = trial
        out.append(line)
    return out


def length(text, f, track):
    return f.getlength(text) + track * max(0, len(text) - 1)


def tiny(lines, lead):
    """The coverage canvas of `mask` for the 5-pixel letters, each line centred."""
    rows = [["".join(TINY[c].split()[y] + "." for c in t)[:-1] for y in range(5)] for t in lines]
    wide = max(len(r[0]) for r in rows)
    canvas = np.zeros((lead * len(lines) + 5, wide), np.uint8)
    for n, line in enumerate(rows):
        left = (wide - len(line[0])) // 2
        for y, row in enumerate(line):
            canvas[n * lead + y, left:left + len(row)] = [255 * (c == "#") for c in row]
    return Image.fromarray(canvas)


def mask(lines, s, f, box):
    """Smoothed coverage (0-255) of the text in a box-sized canvas with room around it, at size `f`; and its ink size."""
    if f is None:
        return tiny(lines, s["lead"]), 1
    up = 1 if s["mono"] else 4
    big = font(s["font"], s["size"] * up, s["weight"])
    lead = (s["lead"] or round(sum(f.getmetrics()) * 0.92)) * up
    widths = [length(t, big, s["track"] * up) for t in lines]
    pad = 24 * up
    canvas = Image.new("L", (int(max(widths)) + 2 * pad, int(lead * len(lines)) + 2 * pad), 0)
    draw = ImageDraw.Draw(canvas)
    draw.fontmode = "1" if s["mono"] else "L"
    for i, (t, w) in enumerate(zip(lines, widths)):
        x = pad + {"l": 0, "c": (max(widths) - w) / 2, "r": max(widths) - w}[s["align"]]
        if s["mono"]:
            x = round(x)
        if s["track"]:
            for ch in t:
                draw.text((x, pad + i * lead), ch, 255, font=big)
                x += big.getlength(ch) + s["track"] * up
        else:
            draw.text((x, pad + i * lead), t, 255, font=big)
    if s["slant"]:
        k = np.tan(np.radians(s["slant"]))
        canvas = canvas.transform(canvas.size, Image.AFFINE, (1, k, -k * canvas.height / 2, 0, 1, 0), Image.BICUBIC)
    return canvas, up


def paint(pic, text, spec):
    """Draw one label into its box. Raises ValueError when it can't fit."""
    s = {**BASE, **STYLES.get(spec.get("style"), {}), **{k: v for k, v in spec.items() if k not in ("box", "style")}}
    x, y, w, h = spec["box"]
    edge = s["stroke"][0] if s["stroke"] else 0
    room_w, room_h = w - 2 * edge, h - 2 * edge
    size = s["size"]
    while True:
        if s["lead"] and size != s["size"]:
            s["lead"] = round(s["lead"] * size / s["size"])
        s["size"] = size
        f = None if s["font"] == "tiny" else font(s["font"], size, s["weight"])
        lines = wrap(text, f, room_w / (1 if s["mono"] else 1), s["track"]) if s["wrap"] else text.split("\n")
        canvas, up = mask(lines, s, f, spec["box"])
        ink = canvas.getbbox()
        if ink is None:
            raise ValueError("nothing to draw")
        iw, ih = (ink[2] - ink[0]) / up, (ink[3] - ink[1]) / up
        if s["wrap"] and s["lead"]:
            ih = max(ih, s["lead"] * (len(lines) - 1) + 1)
        factor = min(1, room_w / iw)
        if factor >= s["squeeze"] and ih <= room_h + 0.01:
            break
        if size - 1 < s["min"]:
            raise ValueError(f"{text!r} doesn't fit {w} x {h}: {iw:.0f} x {ih:.0f} at size {size:g}, squeeze {factor:.2f}"
                             f" (allowed {s['squeeze']})")
        size -= 1
    glyphs = canvas.crop(ink)
    if not s["mono"]:
        glyphs = glyphs.resize((max(1, round(iw * factor)), max(1, round(ih if not s["wrap"] else (ink[3] - ink[1]) / up))),
                               Image.LANCZOS)
    if s["turn"]:
        glyphs = glyphs.rotate(s["turn"], Image.BICUBIC, expand=True)
    gw, gh = glyphs.size
    gx = x + edge + {"l": 0, "c": (room_w - gw) // 2, "r": room_w - gw}[s["align"]]
    gy = y + edge + {"t": 0, "m": (room_h - gh) // 2, "b": room_h - gh}[s["valign"]]
    if s["wrap"] and s["valign"] == "t":     # keep the first line's height: a page's lines sit on one grid
        gy = y + edge + round(ink[1] / up) - 24
    full = np.zeros(pic.px.shape, np.float64)
    top, left = max(0, gy), max(0, gx)
    piece = np.asarray(glyphs, np.float64)[top - gy:, left - gx:]
    piece = piece[:pic.px.shape[0] - top, :pic.px.shape[1] - left]
    full[top:top + piece.shape[0], left:left + piece.shape[1]] = piece / 255
    layers = []
    if s["shadow"]:
        dx, dy, tint = s["shadow"]
        layers.append((np.roll(spread(full, edge), (dy, dx), (0, 1)), tint))
    if edge:
        layers.append((spread(full, edge), s["stroke"][1]))
    layers.append((full, s["fill"]))
    value = pic.rgb[pic.px].astype(np.float64)
    touched = np.zeros(pic.px.shape, bool)
    for cover, tint in layers:
        if isinstance(tint, list):          # [top colour, bottom colour]
            t = np.clip((np.arange(pic.px.shape[0]) - gy) / max(1, gh - 1), 0, 1)[:, None, None]
            ink_colour = colour(tint[0]) * (1 - t) + colour(tint[1]) * t
        else:
            ink_colour = colour(tint)
        value = value * (1 - cover[..., None]) + ink_colour * cover[..., None]
        touched |= cover > 0.12
    if touched.any():
        colours, back = np.unique(np.round(value[touched]).astype(np.int32), axis=0, return_inverse=True)
        pic.px[touched] = pic.nearest(colours)[back.reshape(-1)]


def spread(cover, r):
    """Grow a coverage map by r pixels, round."""
    out = cover.copy()
    for dy in range(-int(np.ceil(r)), int(np.ceil(r)) + 1):
        for dx in range(-int(np.ceil(r)), int(np.ceil(r)) + 1):
            if dx * dx + dy * dy <= r * r + 0.5:
                h, w = cover.shape
                part = cover[max(0, -dy):h - max(0, dy), max(0, -dx):w - max(0, dx)]
                spot = out[max(0, dy):h - max(0, -dy), max(0, dx):w - max(0, -dx)]
                np.maximum(spot, part, out=spot)
    return out


# ---------------------------------------------------------------- layouts
def page(pic, entry):
    """Library description: text columns 82 wide every 128 pixels, one per screen; the text flows from one to the next.
    The game's scroll arrows lie on the right end of the first line (page before) and of the ninth (page after)."""
    pages = (pic.px.shape[1] + 40) // 128
    s = STYLES["page"]
    f = font(s["font"], s["size"], s["weight"])
    room = (pic.px.shape[0] - 6) // s["lead"]
    # the fewest lines a page that hold the text; if none do, with lines that `grid` condenses by up to a tenth
    for tight, each in ((t, e) for t in (1, 1.05, 1.1) for e in range(6, room + 1)):
        def width(k):
            n, i = divmod(k, each)
            return 65 if n and not i or n < pages - 1 and i == 8 else 80
        lines = wrap(entry["en"], f, lambda k: width(k) * tight, 0)
        if len(lines) <= each * pages:
            break
    else:
        raise ValueError(f"{len(lines)} lines, {pages} pages hold {room * pages}")
    wide = [t for k, t in enumerate(lines) if length(t, f, 0) > width(k) * 1.14]
    if wide:
        raise ValueError(f"a word is wider than the column (80, 65 beside an arrow): {wide}")
    pic.px[:] = Counter(pic.px[0].tolist()).most_common(1)[0][0]
    for n in range(pages):
        if "".join(lines[n * each:(n + 1) * each]).strip():
            for i, line in enumerate(lines[n * each:(n + 1) * each]):
                if line.strip():        # one line at a time: a fixed grid whatever letters a line holds
                    grid(pic, line, 128 * n + 3, 4 + i * s["lead"], s, width(n * each + i) - 3)
        elif n:
            raise ValueError(f"page {n + 1} of {pages} is empty: write more, or keep the original's page breaks")


def grid(pic, line, x, y, s, most=81):
    """One line of text with its baseline on whole pixels: `y` is the top of the line. Condensed to `most` pixels."""
    f = font(s["font"], s["size"], s["weight"])
    tile = Image.new("L", (100, s["lead"] + 6), 0)
    w = 0
    for part in re.split(r"(?<=1)(?=[.,])", line):
        ImageDraw.Draw(tile).text((w, s["size"]), part, 255, font=f, anchor="ls")
        w += f.getlength(part) + 2      # a full stop right after a 1 would vanish in the foot of the 1
    w -= 2
    if w > most:
        tile = tile.resize((round(100 * most / w), tile.height), Image.LANCZOS)
    cover = np.asarray(tile, np.float64)[:, :pic.px.shape[1] - x] / 255
    cover = cover[:pic.px.shape[0] - y]
    area = pic.px[y:y + cover.shape[0], x:x + cover.shape[1]]
    lit = cover > 0.06
    value = pic.rgb[area][lit] * (1 - cover[lit][:, None]) + colour(s["fill"]) * cover[lit][:, None]
    area[lit] = pic.nearest(np.round(value).astype(np.int32))


def stage(pic, entry):
    """Place name or `kind|BOSS NAME` over the action, as on the game's own American cards.
    `halves`: the game shows the upper and the lower half one after the other, each with its own line."""
    parts = entry["en"].split("|")
    h, w = pic.px.shape
    pic.px[:] = Counter(pic.px[0].tolist()).most_common(1)[0][0]
    if entry.get("halves"):
        for i, text in enumerate(parts):
            paint(pic, text, {"box": [4, 4 + i * (h // 2), w - 8, h // 2 - 7], "style": "name", "size": 24})
    elif len(parts) == 1:
        paint(pic, parts[0], {"box": [4, 2, w - 8, h - 5], "style": "place" if h < 40 else "name"})
    else:
        paint(pic, parts[0], {"box": [4, 1, w - 8, 14], "style": "small"})
        paint(pic, parts[1], {"box": [4, 17, w - 8, h - 21], "style": "name", "size": 34})


def shadow(pic, light):
    """The dark copy drawn under a stage card: the card's own letters, grown by three pixels."""
    back = Counter(light.px[0].tolist()).most_common(1)[0][0]
    ink = spread((light.px != back).astype(np.float64), 3) > 0
    back, dark = pic.px[0, 0], Counter(pic.px[pic.px != pic.px[0, 0]].tolist()).most_common(1)[0][0]
    pic.px[:] = back
    pic.px[ink] = dark


KINDS = {
    "crawl": [{"box": [22, 20, -44, -40], "style": "prose"}],
    "sub": [{"box": [2, 2, -4, -4], "style": "small", "size": 14, "wrap": True, "align": "c", "lead": 17}],
    "tag": [{"box": [1, 1, -2, -2], "style": "small", "size": 16, "stroke": [1, BLACK]}],
    "place": [{"box": [1, 1, -2, -2], "style": "place", "size": 24, "stroke": [1, BLACK]}],
}


def shadow_of(pid):
    """TIM_P_2nn's shadow is TIM_P_3nn."""
    return f"TIM_P_3{pid[7:]}" if pid.startswith("TIM_P_2") else None


def draw(pic, entry, twins=(), others=None):
    kind = entry.get("kind")
    for rule in entry.get("clear", []):
        wipe(pic, rule, twins, others)
    if kind == "page":
        page(pic, entry)
    elif kind == "stage":
        stage(pic, entry)
    else:
        h, w = pic.px.shape
        labels = entry["en"].split("|")
        specs = entry.get("text") or KINDS.get(kind)
        if not specs:
            raise ValueError("no `text` boxes and no kind with a default layout")
        if kind in KINDS and not entry.get("clear"):
            pic.px[:] = Counter(np.concatenate([pic.px[0], pic.px[-1]]).tolist()).most_common(1)[0][0]
        if len(labels) != len(specs):
            raise ValueError(f"{len(labels)} labels in `en`, {len(specs)} boxes in `text`")
        for label, spec in zip(labels, specs):
            base = KINDS[kind][0] if kind in KINDS else {}
            box = spec["box"]
            box = [box[0], box[1], box[2] if box[2] > 0 else w + box[2], box[3] if box[3] > 0 else h + box[3]]
            paint(pic, label, {**base, **spec, "box": box})
    return pic


# ---------------------------------------------------------------- specs and results
def specs():
    """{picture id: entry} over every script/gfx/*.json, with the group's name in `group`."""
    out = {}
    for path in sorted(SPECS.glob("*.json")):
        for entry in json.loads(path.read_text(encoding="utf-8"))["entries"]:
            if entry["id"] in out:
                raise ValueError(f"{entry['id']} is in {path.stem} and in {out[entry['id']]['group']}")
            out[entry["id"]] = dict(entry, group=path.stem)
    return out


def make_one(job):
    """(id, {id: (name, packed bytes, picture)}, error) for one entry; a stage card also gives its shadow."""
    entry, name, data, dark, tails, twins, others = job
    try:
        pic = Picture(name, data)
        height = pic.px.shape[0]
        below = [(pid, Picture(*tail)) for pid, tail in tails]
        if below:       # one tall picture on screen, stored in two files
            pic.px = np.vstack([pic.px, np.full(below[0][1].px.shape, pic.px[0, 0], np.int32)])
        draw(pic, entry, [Picture(*t) for t in twins], {pid: Picture(*o) for pid, o in others})
        out = {}
        for pid, tail in below:
            shown = pic.rgb[pic.px[height:]]
            if tail.px.shape != shown.shape[:2]:
                raise ValueError(f"{pid} isn't the size of the first tail")
            empty = Counter(tail.px[-1].tolist()).most_common(1)[0][0]
            tail.px = np.where(pic.px[height:] == pic.px[0, 0], empty,
                               tail.nearest(shown.reshape(-1, 3)).reshape(tail.px.shape))
            out[pid] = tail.name, tail.pack(), tail.image()
        pic.px = pic.px[:height]
        out[entry["id"]] = name, pic.pack(), pic.image()
        if dark:
            under = Picture(*dark)
            shadow(under, pic)
            out[shadow_of(entry["id"])] = dark[0], under.pack(), under.image()
        return entry["id"], out, None
    except Exception as error:  # reported by the caller for every picture at once
        return entry["id"], {}, f"{type(error).__name__}: {error}"


def make(wanted=None, found=None):
    """({(name, digest): new bytes}, {id: picture}, [errors]) for the entries wanted (ids or groups; default all)."""
    found = found or members()
    names, jobs, errors = ids(found), [], []
    for pid, entry in specs().items():
        if wanted and pid not in wanted and entry["group"] not in wanted:
            continue
        if not entry.get("en") or entry["en"] == "-":     # `-`: read, and right as it is
            continue
        if pid not in names:
            errors.append(f"{pid}: no such picture")
            continue
        dark = names.get(shadow_of(pid)) if entry.get("kind") == "stage" else None
        tails = [(t, (names[t][0], found[names[t]][0])) for t in entry.get("with", [])]
        twins = [(names[t][0], found[names[t]][0]) for t in entry.get("twins", [])]
        others = [(r[5], (names[r[5]][0], found[names[r[5]]][0])) for r in entry.get("clear", []) if "from" in r[4:5]]
        jobs.append((entry, names[pid][0], found[names[pid]][0], dark and (dark[0], found[dark][0]), tails, twins,
                     others))
    new, images = {}, {}
    with ProcessPoolExecutor(JOBS) as pool:
        for pid, out, error in pool.map(make_one, jobs, chunksize=4):
            if error:
                errors.append(f"{pid}: {error}")
            for each, (_, data, img) in out.items():
                new[names[each]] = data
                images[each] = img
    return new, images, errors


# ---------------------------------------------------------------- left over, or drawn too wide
def stray(job):
    """(id, digest of the drawing, what a person must look at or "") for one entry with clear rules."""
    sys.path.append(str(Path(SKILL) / "scripts"))
    from rectcover import spill
    entry, before, after = job
    shape = before.shape[:2]
    cover = np.zeros(shape, bool)
    for rule in entry["clear"]:
        cover |= region(rule, shape)
    notes, px = [], [[tuple(v) for v in row] for row in before.tolist()]
    for rule in entry["clear"]:
        if rule[0] in ("poly", "synth", "radial") or rule[4:5] in (["paint"], ["flat"], ["from"]):
            continue
        x, y, w, h = rule[:4]
        left, right, top, bottom, art = spill(px, rule[:4], 4, 48)
        wide = np.zeros(shape, bool)
        wide[max(0, y - top):y + h + bottom, max(0, x - left):x + w + right] = True
        if (wide & ~cover).any():
            notes.append(f"strokes run out of {rule[:4]}" + " (or join the art)" * art)
    drawn = int(((np.abs(before - after).max(2) > 0) & ~cover).sum())
    if drawn and not any(rule[0] == "synth" or rule[4:5] in (["paint"], ["flat"]) for rule in entry["clear"]):
        notes.append(f"{drawn} pixels drawn outside the cleared part")
    return entry["id"], hashlib.md5(after.astype(np.uint8).tobytes()).hexdigest()[:8], "; ".join(notes[:3])


def strays(images, found):
    """{id: (digest, notes)} of the drawn pictures that may show old strokes or spill over their sign."""
    names, jobs = ids(found), []
    for pid, entry in specs().items():
        if entry.get("clear") and pid in images:
            before = Picture(names[pid][0], found[names[pid]][0])
            after = np.asarray(images[pid].convert("RGB")).astype(np.int32)
            jobs.append((entry, before.rgb[before.px], after))
    with ProcessPoolExecutor(JOBS) as pool:
        return {pid: (digest, notes) for pid, digest, notes in pool.map(stray, jobs, chunksize=4) if notes}


def seen():
    """{id: digest}: drawings with stray notes that were looked at and found right (docs/gfx-seen.tsv)."""
    return dict(line.split("\t")[:2] for line in SEEN.read_text(encoding="utf-8").splitlines()[1:]) if SEEN.exists() else {}


def replace(blob, new):
    """An archive with some members swapped ({name: bytes}); it may not outgrow its sectors on the disc."""
    packed = arc.pack([(name, new.get(name, data)) for name, data in arc.unpack(blob)])
    room = -(-len(blob) // 2048) * 2048
    if len(packed) > room:
        raise ValueError(f"{len(packed)} bytes, {room} on the disc")
    return packed


def stage_files(discs, target, draft=False):
    """Draw every picture and write the changed archives to target/d<N>/<path>. {disc: {path: staged file}}"""
    found = members()
    new, _, errors = make(found=found)
    where = {}
    for key, data in new.items():
        for disc, rel in found[key][1]:
            if disc in discs:
                where.setdefault((disc, rel), {})[key] = data
    out = {d: {} for d in discs}
    for (disc, rel), swaps in where.items():
        blob = (EX / f"d{disc}" / rel).read_bytes()
        if arc.entries(blob):
            try:
                fresh = replace(blob, {f"..\\{name}": data for (name, _), data in swaps.items()})
            except ValueError as error:
                errors.append(f"d{disc}/{rel}: {error}")
                continue
        else:
            fresh = next(iter(swaps.values()))
            if len(fresh) > -(-len(blob) // 2048) * 2048:
                errors.append(f"d{disc}/{rel}: {len(fresh)} bytes, {len(blob)} before")
        fresh = fresh.ljust(len(blob), b"\0")      # a shorter file would pull every later one forward on the disc
        path = Path(target) / f"d{disc}" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.is_file() or path.read_bytes() != fresh:
            path.write_bytes(fresh)
        out[disc][rel] = path
    if errors and not draft:
        raise RuntimeError("pictures:\n" + "\n".join(errors[:40]))
    if errors:
        print(f"note: {len(errors)} pictures left in Japanese (--draft), first: {errors[0]}")
    return out


def export():
    out = WORK / "jp"
    out.mkdir(parents=True, exist_ok=True)
    found = members()
    rows = []
    for pid, key in sorted(ids(found).items()):
        data, where = found[key]
        mode, cluts, rect, _ = tim.parse(data)
        img = Picture(key[0], data).image() if mode < 2 and cluts else tim.image(data)
        img.save(out / f"{pid}.png")
        rows.append([pid, key[0], key[1], f"{img.width}x{img.height}", mode, len(cluts), rect, len(where),
                     f"d{where[0][0]}/{where[0][1]}"])
    (WORK / "meta.tsv").write_text("\n".join("\t".join(map(str, r)) for r in rows) + "\n", encoding="utf-8")
    print(len(rows), "pictures")


def sheet(out, names, zoom, cols, jp_only):
    pairs = []
    for n in names:
        a = Image.open(WORK / "jp" / f"{n}.png").convert("RGB")
        en = WORK / "out" / f"{n}.png"
        pairs.append((n, [a] if jp_only else [a, Image.open(en).convert("RGB") if en.is_file() else a.point(lambda v: v // 3)]))
    cw = max(sum(i.width + 4 for i in p) for _, p in pairs) * zoom + 8
    ch = max(p[0].height for _, p in pairs) * zoom + 16
    rows = -(-len(pairs) // cols)
    page_ = Image.new("RGB", (cw * cols, ch * rows), (80, 0, 80))
    d = ImageDraw.Draw(page_)
    for k, (n, p) in enumerate(pairs):
        x, y = k % cols * cw, k // cols * ch
        d.text((x + 2, y + 1), n, fill=(255, 255, 0))
        for i in p:
            page_.paste(i.resize((i.width * zoom, i.height * zoom), 0), (x, y + 13))
            x += (i.width + 4) * zoom
    page_.save(out)
    print(out, page_.size)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("export", "make", "sheet", "strays"))
    ap.add_argument("--seen", metavar="WHY")
    ap.add_argument("names", nargs="*")
    ap.add_argument("--zoom", type=int, default=2)
    ap.add_argument("--cols", type=int, default=1)
    ap.add_argument("--jp", action="store_true")
    a = ap.parse_args()
    if a.cmd == "export":
        export()
    elif a.cmd == "sheet":
        sheet(a.names[0], a.names[1:], a.zoom, a.cols, a.jp)
    elif a.cmd == "strays":
        found = members()
        flagged = strays(make(set(a.names), found)[1], found)
        if a.seen:
            old = [line.split("\t") for line in SEEN.read_text(encoding="utf-8").splitlines()[1:]] if SEEN.exists() else []
            rows = {r[0]: r for r in old} | {pid: [pid, digest, a.seen] for pid, (digest, _) in flagged.items()}
            SEEN.write_text("".join("\t".join(r) + "\n" for r in [["id", "drawing", "why"], *sorted(rows.values())]),
                            encoding="utf-8", newline="\n")
        ok = seen()
        todo = {pid: notes for pid, (digest, notes) in flagged.items() if ok.get(pid) != digest}
        for pid, notes in todo.items():
            print(f"{pid}: {notes}")
        print(f"{len(flagged)} drawings to look at, {len(todo)} not looked at yet")
        sys.exit(1 if todo else 0)
    else:
        _, images, errors = make(set(a.names))
        (WORK / "out").mkdir(parents=True, exist_ok=True)
        for pid, img in images.items():
            img.save(WORK / "out" / f"{pid}.png")
        for e in errors:
            print("ERROR:", e)
        print(f"{len(images)} pictures drawn, {len(errors)} errors")
        sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
