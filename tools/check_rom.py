"""check_rom.py: refuse to build from a dump that isn't the one listed in rom.sha1.

A wrong revision or an already-patched copy otherwise builds fine and breaks at random offsets in game.
Call check() at the top of build.py; run it alone to check a fresh dump. Exit 1 on a missing or wrong file.
The four discs are hashed in parallel (hashlib releases the GIL)."""
import hashlib
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def problem(item):
    want, name = item
    path = ROOT / name
    if not path.is_file():
        return f"missing {name}: copy your dump there (see README)"
    with open(path, "rb") as f:
        got = hashlib.file_digest(f, "sha1").hexdigest()
    if got != want.lower():
        return f"{name}: SHA-1 {got}, expected {want}. Wrong revision, a header, or already patched?"
    return None


def listed(listing=ROOT / "rom.sha1"):
    items = []
    for line in listing.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            want, name = line.split(None, 1)
            items.append((want, name.strip().lstrip("*")))
    return items


def check(listing=ROOT / "rom.sha1"):
    items = listed(listing)
    if not items:
        sys.exit(f"{listing}: no dump listed")
    with ThreadPoolExecutor(len(items)) as pool:
        bad = [p for p in pool.map(problem, items) if p]
    if bad:
        sys.exit("\n".join(bad))


if __name__ == "__main__":
    check()
    print("rom ok")
