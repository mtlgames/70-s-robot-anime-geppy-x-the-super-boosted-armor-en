"""cuesheets.py: one contact sheet per movie, the frame in the middle of each subtitle cue, labelled with the cue number.

    python -X utf8 tools/cuesheets.py [MOVIE ...]      # work/tl/frames/<MOVIE>.png (default: every movie with cues)

For naming the speaker of a line and seeing the scene. Needs ffmpeg on the PATH and the movies in work/str."""
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import str2352  # noqa: E402

OUT = ROOT / "work/tl/frames"
FPS, W, H, COLS = 5, 160, 120, 8


def cues():
    """{movie: [(number, middle in seconds)]}"""
    out = {}
    for line in (ROOT / "script/movies.tsv").read_text(encoding="utf-8").splitlines():
        cell = line.split("\t")
        if len(cell) > 3 and ":" in cell[0]:
            movie, n = cell[0].rsplit(":", 1)
            out.setdefault(movie, []).append((n, (float(cell[1]) + float(cell[2])) / 2))
    return out


def sheet(movie, rows):
    data = (ROOT / "work/str" / movie).read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "m.str"
        path.write_bytes(data if data[:12] == str2352.SYNC else str2352.convert(data))
        r = subprocess.run(["ffmpeg", "-v", "error", "-f", "psxstr", "-i", str(path), "-an", "-vf",
                            f"fps={FPS},scale={W}:{H}", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True)
    frames = np.frombuffer(r.stdout, np.uint8)
    frames = frames[:len(frames) // (W * H * 3) * (W * H * 3)].reshape(-1, H, W, 3)
    if not len(frames):
        return f"{movie}: no frames {r.stderr[-200:]!r}"
    out = Image.new("RGB", (COLS * (W + 4), -(-len(rows) // COLS) * (H + 16)), (60, 0, 60))
    pen = ImageDraw.Draw(out)
    for i, (n, middle) in enumerate(rows):
        x, y = i % COLS * (W + 4), i // COLS * (H + 16)
        pen.text((x + 2, y + 1), f":{n}  {middle:.1f}s", fill=(255, 255, 0))
        out.paste(Image.fromarray(frames[min(len(frames) - 1, int(middle * FPS))]), (x, y + 14))
    out.save(OUT / f"{movie}.png")
    return None


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    todo = {m: r for m, r in cues().items() if not sys.argv[1:] or m in sys.argv[1:]}
    with ThreadPoolExecutor(6) as pool:
        bad = [e for e in pool.map(lambda kv: sheet(*kv), todo.items()) if e]
    print(f"{len(todo) - len(bad)} sheets in {OUT}", *bad, sep="\n")
    sys.exit(1 if bad else 0)
