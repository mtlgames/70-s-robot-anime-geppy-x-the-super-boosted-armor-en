"""Movie survey: every unique STR on the four discs -> 2352-byte sector copy, one frame strip and its length.

    python -X utf8 tools/movies.py      (after dumpsxiso into work/ex/d1..d4; needs ffmpeg)
    -> work/str/<NAME>.STR, work/str/strips_NN.png (8 movies each), work/str/movies.tsv
"""
import hashlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.append(str(Path(__file__).parent))
from skill import SKILL  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work/str"
FRAMES = 10


def run(args):
    return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, check=True)


def one(item):
    name, path, discs = item
    target = OUT / name
    if not target.exists():
        run([sys.executable, str(Path(SKILL) / "scripts/str2352.py"), str(path), str(target)])
    frames = OUT / "frames" / target.stem
    frames.mkdir(parents=True, exist_ok=True)
    if not any(frames.iterdir()):
        run(["ffmpeg", "-v", "error", "-y", "-i", str(target), "-vf", "scale=160:120", str(frames / "%05d.png")])
    shots = sorted(frames.glob("*.png"))
    strip = Image.new("RGB", (FRAMES * 160, 134))
    for i in range(FRAMES):
        strip.paste(Image.open(shots[int((i + 0.5) * len(shots) / FRAMES)]), (i * 160, 14))
    seconds = len(shots) / 15
    ImageDraw.Draw(strip).text((2, 1), f"{name} discs {discs} {seconds:.0f}s", fill=(255, 255, 0))
    return name, discs, seconds, strip


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    unique = {}
    for disc in range(1, 5):
        for path in sorted((ROOT / f"work/ex/d{disc}").rglob("*.STR")):
            digest = hashlib.md5(path.read_bytes()).hexdigest()
            entry = unique.setdefault((path.name, digest), [path, ""])
            entry[1] += str(disc)
    items = [(name, path, discs) for (name, _), (path, discs) in sorted(unique.items())]
    names = [name for name, _, _ in items]
    items = [(f"d{discs}_{name}" if names.count(name) > 1 else name, path, discs) for name, path, discs in items]
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(one, items))
    for page in range(0, len(results), 8):
        sheet = Image.new("RGB", (FRAMES * 160, 8 * 134), (64, 0, 64))
        for i, result in enumerate(results[page:page + 8]):
            sheet.paste(result[3], (0, i * 134))
        sheet.save(OUT / f"strips_{page // 8:02d}.png")
    rows = [f"{name}\t{discs}\t{seconds:.1f}" for name, discs, seconds, _ in results]
    (OUT / "movies.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(len(results), "movies,", round(sum(r[2] for r in results) / 60), "minutes")


if __name__ == "__main__":
    main()
