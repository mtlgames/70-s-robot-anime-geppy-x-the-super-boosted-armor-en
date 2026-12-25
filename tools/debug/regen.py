"""regen.py: the debug tool's one command: every scene reached from a cold boot, with a state and a proof shot.

    python -X utf8 tools/debug/regen.py [--disc N]... [--original | --dir build/marker] [--jobs 4] [--resume]

Runs the skill's scene_states.py on all discs at once (--jobs emulators each) over tools/debug/scenes_d<N>.tsv, on build/geppyx_en_disc<N>.cue
(rom/ dumps with --original, or while nothing is built). States and shots: work/states/disc<N>/. Exit 1 on any miss."""
import argparse
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from check_rom import listed  # noqa: E402
from skill import SKILL  # noqa: E402

# Start x2, GAME START, DATA LOAD, slot 1, Yes, "start the game now?" Yes
LOAD_ROUTE = ("2000 -;6 start;294 -;6 start;294 -;6 circle;294 -;6 down;44 -;6 circle;544 -;6 circle;294 -;"
              "6 left;94 -;6 circle;1194 -;6 circle;594 -;6 left;94 -;6 circle;900 -")


def load_written_save(cmd, image, states):
    """Boot the save that scene card_write made the game write, load it, and reach stage 2-1 (module id 2)."""
    saves = ROOT / "work/saves"
    saves.mkdir(parents=True, exist_ok=True)
    shutil.copy(states / "disc1/_run/card_write/memcard1.mcd", saves / "written.mcd")
    none = saves / "no_scenes.tsv"
    none.write_text("# only --sav-cases\n", encoding="utf-8")
    load = [*cmd[:cmd.index("regen") + 1], str(none), "--rom", str(image), "--warp", str(ROOT / "tools/debug/warp.lua"),
            "--out", str(states / "saves"), "--frames", "8000", "--sav-cases", str(saves / "written.mcd"),
            "--sav-route", LOAD_ROUTE, "--sav-flag", "0x80078788=0x02"]
    return subprocess.run(load, cwd=ROOT, stdin=subprocess.DEVNULL).returncode == 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--disc", type=int, action="append", choices=(1, 2, 3, 4))
    ap.add_argument("--original", action="store_true")
    ap.add_argument("--jobs", default="4")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--dir", default="build", help="folder of the built discs (build/marker: states go to work/states_marker)")
    a = ap.parse_args()
    states = ROOT / ("work/states" if a.dir == "build" else f"work/states_{Path(a.dir).name}")

    def one(disc):
        image = ROOT / a.dir / f"geppyx_en_disc{disc}.cue"
        if a.original or (a.dir == "build" and not image.is_file()):
            image = ROOT / Path(listed()[disc - 1][1]).with_suffix(".cue")
        cmd = [sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/scene_states.py"), "regen",
               str(ROOT / f"tools/debug/scenes_d{disc}.tsv"), "--rom", str(image), "--warp",
               str(ROOT / "tools/debug/warp.lua"), "--out", str(states / f"disc{disc}"), "--jobs", a.jobs]
        if a.resume:
            cmd.append("--resume")
        # DEVNULL: an unattended harness may hand us an invalid stdin handle (WinError 6)
        r = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                           errors="replace")
        print(f"== disc {disc}\n{r.stdout}{r.stderr}", flush=True)
        if r.returncode:
            return disc
        return None if disc != 1 or load_written_save(cmd, image, states) else "1 (saved game)"

    with ThreadPoolExecutor(4) as pool:
        failed = [f for f in pool.map(one, a.disc or [1, 2, 3, 4]) if f]
    if failed:
        sys.exit(f"missed scenes on disc(s) {failed}")


if __name__ == "__main__":
    main()
