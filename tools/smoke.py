"""smoke.py: boot every disc headless, in parallel, and fail on any black screen, hang or Lua error.

    python -X utf8 tools/smoke.py [--original | --dir build/marker] [--disc N]...

Boots build/geppyx_en_disc<N>.cue (rom/ dumps with --original) through emu.py --smoke on tools/routes/boot.txt.
The BIOS and first load take ~1300 frames on this game, so emu.py's default 900 frames ends on black.
Shots and logs: work/qa/smoke/disc<N>/. Exit 1 when any disc fails."""
import argparse
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from check_rom import listed
from skill import SKILL

ROOT = Path(__file__).resolve().parents[1]


def cue(disc, original, folder="build"):
    if original:
        return ROOT / Path(listed()[disc - 1][1]).with_suffix(".cue")
    return ROOT / folder / f"geppyx_en_disc{disc}.cue"


def boot(disc, original, folder="build"):
    image = cue(disc, original, folder)
    if not image.is_file():
        return disc, 1, f"missing {image}"
    cmd = [sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/emu.py"), str(image),
           "--out", str(ROOT / f"work/qa/smoke/disc{disc}"), "--route", str(ROOT / "tools/routes/boot.txt"), "--smoke"]
    # DEVNULL: an unattended harness may hand us an invalid stdin handle, and inheriting it raises WinError 6
    r = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return disc, r.returncode, (r.stdout + r.stderr).strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--original", action="store_true", help="boot the untouched dumps in rom/")
    ap.add_argument("--disc", type=int, action="append", choices=(1, 2, 3, 4), help="only this disc (repeatable)")
    ap.add_argument("--dir", default="build", help="folder of the built discs (build/marker for the marker build)")
    a = ap.parse_args()
    discs = a.disc or [1, 2, 3, 4]
    with ThreadPoolExecutor(len(discs)) as pool:
        results = list(pool.map(lambda d: boot(d, a.original, a.dir), discs))
    for disc, code, out in results:
        print(f"disc {disc}: {'ok' if code == 0 else f'FAIL (exit {code})'}")
        if code:
            print(out)
    sys.exit(any(code for _, code, _ in results))


if __name__ == "__main__":
    main()
