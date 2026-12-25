"""voices.py: run stages on a built disc and collect the voice cues they show (tools/debug/voicelog.lua).

    python -X utf8 tools/debug/voices.py stage_1_1 ex_2_1 ... [--dir build/marker] [--frames 16000] [--mash N]

The disc comes from tools/debug/scenes_d<N>.tsv. One line per scene: tracks heard, cues drawn, exit code.
Shots: work/qa/voices/<scene>/v*.png, movie cues m*.png (--var NOSKIP=1 lets the movies play)."""
import argparse
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from skill import SKILL  # noqa: E402


def disc_of(scene):
    for disc in (1, 2, 3, 4):
        text = (ROOT / f"tools/debug/scenes_d{disc}.tsv").read_text(encoding="utf-8")
        if re.search(rf"^{re.escape(scene)}\t", text, re.M):
            return disc
    sys.exit(f"no scene {scene}")


def one(scene, a):
    out = ROOT / "work/qa/voices" / (scene + a.tag)
    for old in out.glob("[mv]*.png"):
        old.unlink()
    cmd = [sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/emu.py"),
           str(ROOT / a.dir / f"geppyx_en_disc{disc_of(scene)}.cue"), "--out", str(out), "--frames", str(a.frames),
           "--script", str(ROOT / "tools/debug/warp.lua"), "--script", str(ROOT / "tools/debug/voicelog.lua"),
           "--var", f"SCENE='{scene}'"]
    eng = ROOT / f"work/en/asm/d{disc_of(scene)}/eng.bin"
    cmd += ["--var", f"ENG='{eng.as_posix()}'", "--var", f"ENG_SIZE={eng.stat().st_size}"]
    if a.mash:
        cmd += ["--mash", str(a.mash), "--mash-key", "square"]
    for var in a.var:
        cmd += ["--var", var]
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    log = (out / "log.txt").read_text(encoding="utf-8", errors="replace") if (out / "log.txt").is_file() else ""
    heard = sorted({int(t) for t in re.findall(r"VOICE f=\d+ track=(\d+)", log)} - {0})
    hits = re.findall(r"^(?:ENGINE|GUARD HIT).*", log, re.M)
    guarded = "GUARD SET" in log
    line = (f"{scene}: exit {r.returncode}, tracks {heard}, {len(re.findall('^CUE', log, re.M))} cues, "
            f"{len(re.findall('^MOVIE', log, re.M))} movie cues")
    return line + ("" if guarded else ", ENGINE NEVER LOADED") + "".join(f"\n    {h}" for h in hits), \
        r.returncode or hits or not guarded


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenes", nargs="*", help="default: every stage")
    ap.add_argument("--jobs", type=int, default=12)
    ap.add_argument("--dir", default="build/marker")
    ap.add_argument("--frames", type=int, default=16000)
    ap.add_argument("--mash", type=int, default=0)
    ap.add_argument("--var", action="append", default=[])
    ap.add_argument("--tag", default="", help="suffix for the output folder")
    a = ap.parse_args()
    scenes = a.scenes or [s for d in (1, 2, 3, 4) for s in re.findall(
        r"^((?:stage|ex|r64|usa|ex_pilot\d)_\d_\d)\t",
        (ROOT / f"tools/debug/scenes_d{d}.tsv").read_text(encoding="utf-8"), re.M)]
    with ThreadPoolExecutor(a.jobs) as pool:
        results = list(pool.map(lambda s: one(s, a), scenes))
    boxes = ROOT / "work/qa/boxes"              # the shots docs/boxes.tsv names
    boxes.mkdir(parents=True, exist_ok=True)
    for kind, name in (("v", "voice"), ("m", "movie")):
        shots = [p for s in scenes for p in sorted((ROOT / "work/qa/voices" / (s + a.tag)).glob(f"{kind}*.png"))]
        if shots:
            shutil.copy(shots[0], boxes / f"{name}.png")
    print("\n".join(line for line, _ in results))
    sys.exit(1 if any(code for _, code in results) else 0)


if __name__ == "__main__":
    main()
