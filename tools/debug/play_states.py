"""play_states.py: one savestate per chapter of the built discs, taken as its crawl and movies start, for playtesters.

    python -X utf8 tools/debug/play_states.py [--jobs 6] [--frames 3800]

Every stage-shaped scene regen.py knows (warp.lua with NOSKIP=1): work/playtest/states/<scene>.state, with the shot
taken there and the list in work/playtest/states.tsv (disc, scene, state). Exit 1 on any miss."""
import argparse
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

OUT = ROOT / "work/playtest/states"
CHAPTER = re.compile(r"(stage|lost[012]|star|ex|r64|usa)_\d_\d$|ex_pilot[23]_1_1$")
EXTRA = {1: ["star_1_1", "star_2_1", "star_3_1", "star_4_1"], 2: ["star_5_1", "star_6_1"],
         3: ["star_7_1"], 4: ["star_8_1"]}


def scenes():
    """[(disc, scene)] from the debug tool's scene lists, plus the branch chapters the tour played."""
    found = []
    for disc in (1, 2, 3, 4):
        names = [line.split("\t")[0] for line in
                 (ROOT / f"tools/debug/scenes_d{disc}.tsv").read_text(encoding="utf-8").splitlines()]
        names = [n for n in names if CHAPTER.match(n)]
        branch = [f"lost{p}_{c}_1" for c in {2: (5, 6), 3: (7,), 4: (8,)}.get(disc, ()) for p in (0, 1, 2)]
        found += [(disc, n) for n in dict.fromkeys(names + EXTRA[disc] + branch)]
    return found


def make(job, frames):
    disc, name = job
    out, state = OUT / name, OUT / f"{name}.state"
    cmd = [sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/emu.py"),
           str(ROOT / f"build/geppyx_en_disc{disc}.cue"), "--out", str(out), "--script",
           str(ROOT / "tools/debug/warp.lua"), "--var", f"SCENE='{name}'", "--var", "NOSKIP=1",
           "--frames", str(frames), "--state-out", str(state)]
    r = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return disc, name, r.returncode == 0 and state.is_file(), (r.stdout + r.stderr)[-800:]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--frames", type=int, default=3800)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(a.jobs) as pool:
        results = list(pool.map(lambda j: make(j, a.frames), scenes()))
    rows = [f"{d}\t{n}\twork/playtest/states/{n}.state" for d, n, ok, _ in results if ok]
    (OUT.parent / "states.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    bad = [(n, out) for _, n, ok, out in results if not ok]
    print(f"{len(rows)} states, {len(bad)} failed")
    for n, out in bad[:5]:
        print(n, out)
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
