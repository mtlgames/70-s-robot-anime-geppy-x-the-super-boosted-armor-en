"""pictures.py: find every redrawn picture in the tour's screenshots, and make the contact sheets of them.

    python -X utf8 tools/pictures.py [--only GROUP|ID ...] [--jobs 6]      # after tools/tour.py stages screens
    python -X utf8 tools/pictures.py --original                            # the same pictures on the dumps' shots

A picture counts as seen when its lettering (one of the two largest text boxes of its entry in script/gfx) is found in a shot by masked
correlation, at a quarter of the size first and then at full size, with a score of SEEN or more. Fades, moving
backgrounds and scrolling leave the score high; another picture's does not reach it.
Lettering that shines through bright art stays under it: docs/pictures-shown.tsv names the frame, found by eye, and that
frame goes on the sheet for the reviewer like the others.
Output: work/qa/pictures.tsv (id, score, shot, x, y), sheets work/qa/tour/pictures/<group>_NN.png with the best shot of
each picture. Library cards and pages are left out: tour.py library shows them by number. Exit 1 while a picture has
no shot and no reason in docs/pictures-unseen.tsv."""
import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import gfx  # noqa: E402
import tour  # noqa: E402

QA = ROOT / "work/qa"
UNSEEN = ROOT / "docs/pictures-unseen.tsv"      # id, why no player can see it
SHOWN = ROOT / "docs/pictures-shown.tsv"        # id, run/frame.png, why the search can't find it there
LIBRARY = {"libcards1", "libcards2", "libpages1", "libpages2", "movietitles"}
SEEN, COARSE, FULL = 0.80, 4, (240, 320)    # no padding: only places where the whole template fits are read
KEEP = 6                # coarse candidates looked at in full


def entries(only):
    """[(group, entry)] of the pictures drawn in English that the library does not show."""
    out = []
    for path in sorted((ROOT / "script/gfx").glob("*.json")):
        if path.stem in LIBRARY:
            continue
        for e in json.loads(path.read_text(encoding="utf-8"))["entries"]:
            library = e["id"].startswith("BG_B_") and 600 < int(e["id"][5:8]) < 1000
            if e["en"] != "-" and not library and (not only or path.stem in only or e["id"] in only):
                out.append((path.stem, e))
    return out


def table_of(path):
    """Rows of one of the two lists in docs/; a row without its reason does not count."""
    rows = [r.split("\t") for r in path.read_text(encoding="utf-8").splitlines()] if path.is_file() else []
    return [r for r in rows if len(r) == (2 if path == UNSEEN else 3) and r[-1].strip()]


def grey(image):
    return np.asarray(image.convert("L"), dtype=np.float32)


def templates_of(entry, original):
    """[(lettering, mask)] of the two largest text boxes: on a sheet of parts a screen may use only some of them."""
    im = Image.open(ROOT / f"work/gfx/{'jp' if original else 'out'}/{entry['id']}.png").convert("RGBA")
    boxes = []
    for x, y, w, h in [t["box"] for t in entry.get("text", []) if t.get("box")] or [[0, 0, *im.size]]:
        boxes.append((max(0, x), max(0, y), w if w > 0 else im.width + w, h if h > 0 else im.height + h))  # as in gfx.py
    return [template(im, b) for b in sorted(set(boxes), key=lambda b: -b[2] * b[3])[:2]]


def template(im, box):
    """(lettering, mask) of one box, cut to what fits on a screen."""
    x, y, w, h = box
    im = im.crop((x, y, min(im.width, x + w), min(im.height, y + h)))
    ink = Image.composite(im, Image.new("RGBA", im.size), im.getchannel("A")).convert("RGB").getbbox() or (0, 0, *im.size)
    im = im.crop((ink[0], ink[1], min(ink[2], ink[0] + 300), min(ink[3], ink[1] + 110)))     # an empty edge may be off screen
    alpha = np.asarray(im.getchannel("A"), dtype=np.float32) / 255
    light = grey(Image.alpha_composite(Image.new("RGBA", im.size, (0, 0, 0, 255)), im))
    alpha *= np.asarray(im.convert("RGB")).any(2)       # colour 0 (pure black) is not drawn on the PlayStation
    if (alpha < 0.5).mean() > 0.02:         # see-through: judge only the letters and the pixels round them
        near = (alpha > 0).astype(np.float32)
        pad = np.pad(near, 1)
        mask = np.max([pad[1 + dy:pad.shape[0] - 1 + dy, 1 + dx:pad.shape[1] - 1 + dx]
                       for dy in (-1, 0, 1) for dx in (-1, 0, 1)], axis=0)
    else:
        mask = np.ones_like(light)
    return light, mask


def shrink(a, n):
    h, w = a.shape[0] // n * n, a.shape[1] // n * n
    return a[:h, :w].reshape(h // n, n, w // n, n).mean((1, 3))


def score_maps(spectra, energies, light, mask, size, shape):
    """Masked normalised correlation of one template with many pictures given as spectra (and spectra of squares)."""
    total = mask.sum()
    t0 = (light - (light * mask).sum() / total) * mask
    norm = np.sqrt((t0 * t0 / np.maximum(mask, 1e-6)).sum()) + 1e-6
    ft, fm = np.conj(np.fft.rfft2(t0, size)), np.conj(np.fft.rfft2(mask, size))
    hh, ww = shape[0] - light.shape[0] + 1, shape[1] - light.shape[1] + 1
    cross = np.fft.irfft2(spectra * ft, size)[..., :hh, :ww]
    mean = np.fft.irfft2(spectra * fm, size)[..., :hh, :ww]
    square = np.fft.irfft2(energies * fm, size)[..., :hh, :ww]
    spread = np.sqrt(np.maximum(square - mean * mean / total, 0))
    # flat ground under the letters would divide by nothing
    return np.where(spread > 2.0 * np.sqrt(total), cross / (norm * np.maximum(spread, 1e-3)), 0)


def load(paths):
    """Spectra of the shots at 1/COARSE of their size, and which shots they are."""
    small = []
    for p in paths:
        im = Image.open(p)
        small.append(shrink(grey(im if im.size == (320, 240) else im.resize((320, 240))), COARSE))
    keep = [i for i, s in enumerate(small) if not i or np.abs(s - small[i - 1]).max() > 6]     # not the same still again
    a = np.stack([small[i] for i in keep])
    return np.fft.rfft2(a).astype(np.complex64), np.fft.rfft2(a * a).astype(np.complex64), [paths[i] for i in keep]


def search(job):
    """Best coarse hits of every template in one block of shots: [(picture index, score, path)]."""
    paths, templates = job
    spectra, energies, paths = load(paths)
    size = (240 // COARSE, 320 // COARSE)
    out = []
    for n, (light, mask) in enumerate(templates):
        sl, sm = shrink(light * mask, COARSE), shrink(mask, COARSE)
        sl = np.where(sm > 0.01, sl / np.maximum(sm, 0.01), 0)
        if min(sl.shape) < 2:
            sl, sm = np.pad(sl, ((0, 2), (0, 2))), np.pad(sm, ((0, 2), (0, 2)))
        best = score_maps(spectra, energies, sl, sm, size, size).max((1, 2))
        for i in np.argsort(-best)[:3]:
            out.append((n, float(best[i]), paths[i]))
    return out


def places(ids):
    """{picture id: beginnings of the names of the runs that load it}, by the disc and mode folder of its archives."""
    members = gfx.members()
    keys, out = gfx.ids(members), {}
    for pid in ids:
        out[pid] = tuple({f"stages_d{disc}_" + {"EX1": "ex", "EX2": "r64", "EX3": "usa"}.get(str(rel).split("/")[0], "")
                          for disc, rel in members[keys[pid]][1]})
    return out


def exhaust(job):
    """{picture index: best full-size hit} of a few templates in every shot of a block."""
    paths, templates = job
    best, before = {}, None
    for p in paths:
        im = Image.open(p)
        a = grey(im if im.size == (320, 240) else im.resize((320, 240)))
        if before is not None and np.abs(a - before).max() < 16:
            continue
        before, spectra, energies = a, np.fft.rfft2(a), np.fft.rfft2(a * a)
        for n, (light, mask) in templates:
            m = score_maps(spectra, energies, light, mask, FULL, FULL)
            y, x = np.unravel_index(np.argmax(m), m.shape)
            best[n] = max(best.get(n, (0.0, "", 0, 0)), (float(m[y, x]), p, int(x), int(y)))
    return best


def refine(job):
    """Full-size score of one template in its candidate shots."""
    (light, mask), paths = job
    best = (0.0, "", 0, 0)
    for p in paths:
        im = Image.open(p)
        a = grey(im if im.size == (320, 240) else im.resize((320, 240)))
        m = score_maps(np.fft.rfft2(a, FULL), np.fft.rfft2(a * a, FULL), light, mask, FULL, (240, 320))
        y, x = np.unravel_index(np.argmax(m), m.shape)
        if m[y, x] > best[0]:
            best = (float(m[y, x]), p, int(x), int(y))
    return best


def shots(original):
    base = QA / ("cover_jp" if original else "cover")
    return [str(p) for d in sorted([*base.glob("stages_*"), *base.glob("screens_*")]) for p in sorted(d.glob("*.png"))
            if p.name != "final.png"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--original", action="store_true")
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    wanted = entries(a.only)
    paths = shots(a.original)
    table = QA / ("pictures_jp.tsv" if a.original else "pictures.tsv")
    rows = {} if not table.is_file() else {r.split("\t")[0]: r for r in table.read_text(encoding="utf-8").splitlines()}
    reasons = {r[0] for r in table_of(UNSEEN)}
    shown = {r[0]: QA / "cover" / r[1] for r in table_of(SHOWN) if (QA / "cover" / r[1]).is_file()} if not a.original else {}
    pieces = [(n, t) for n, (_, e) in enumerate(wanted) if e["id"] not in shown and e["id"] not in reasons
              for t in templates_of(e, a.original)]
    results = [(0.0, "", 0, 0)] * len(wanted)

    def settle(some, scored):
        for (n, _), hit in zip(some, scored):
            results[n] = max(results[n], hit)

    with ProcessPoolExecutor(a.jobs) as pool:
        # where it was seen last time, if it is still there; only the others are looked for in every shot
        last = [(rows.get(wanted[n][1]["id"], "") + "\t\t\t").split("\t")[2] for n, _ in pieces]
        known = [(piece, str(QA / p)) for piece, p in zip(pieces, last) if p not in ("", "-") and (QA / p).is_file()]
        settle([k for k, _ in known], pool.map(refine, [(t, [p]) for (_, t), p in known], chunksize=8))
        left = [(n, t) for n, t in pieces if results[n][0] < SEEN]
        found = [[] for _ in left]
        for hits in pool.map(search, [(part, [t for _, t in left]) for part in tour.chunks(paths, 400)] if left else []):
            for n, score, path in hits:
                found[n].append((score, path))
        settle(left, pool.map(refine, [(t, [p for _, p in sorted(f, reverse=True)[:KEEP]])
                                       for (_, t), f in zip(left, found)], chunksize=4))
        # thin captions are lost at that size: every shot of the chapters that load the picture, at full size
        left = [(n, t) for n, t in pieces if results[n][0] < SEEN]
        homes = places([wanted[n][1]["id"] for n, _ in left]) if left else {}
        runs = {}
        for p in paths:
            runs.setdefault(Path(p).parent.name, []).append(p)
        jobs = []
        for run, shots_ in runs.items():
            here = [(n, t) for n, t in left if run.startswith(homes[wanted[n][1]["id"]])]
            jobs += [(part, here) for part in tour.chunks(shots_, 60)] if here else []
        for hits in pool.map(exhaust, jobs):
            for n, hit in hits.items():
                results[n] = max(results[n], hit)
    groups, missing = {}, []
    for (group, e), (score, path, x, y) in zip(wanted, results):
        if e["id"] in shown:
            score, path = 1, str(shown[e["id"]])
        rows[e["id"]] = f"{e['id']}\t{score:.2f}\t{Path(path).relative_to(QA).as_posix() if path else '-'}\t{x}\t{y}"
        if score >= SEEN:
            groups.setdefault(group, []).append(path)
        elif e["id"] not in reasons:
            missing.append(f"{e['id']}\t{score:.2f}\t{path and Path(path).relative_to(QA).as_posix()}")
    table.write_text("\n".join(rows[k] for k in sorted(rows)) + "\n", encoding="utf-8")
    if not a.only:
        for group, best in groups.items():
            tour.sheet(f"pictures/{group}", list(dict.fromkeys(best)), a.original, 3, 3)
    print(f"{len(paths)} shots, {len(wanted)} pictures, {len(wanted) - len(missing)} seen or explained")
    print("\n".join(missing))
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
