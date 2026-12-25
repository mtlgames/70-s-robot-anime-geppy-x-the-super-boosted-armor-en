"""cards.py: shoot every memory card message, every kind of save in the list, and read every title written to the card.

    python -X utf8 tools/debug/cards.py [--dir build/marker] [--only 19,ep,r64] [--jobs 10]

One cold boot of the build stops at the save prompt; every message (ids 0-25) and every kind of save (KINDS) branches
off that state (tools/debug/saverow.lua). Shots: work/qa/cards/<name>.png. Titles: work/qa/cards/titles.tsv."""
import argparse
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

OUT = ROOT / "work/qa/cards"
PROMPT_AT = 22900           # scene card_write presses Circle on the save prompt at 23000
KINDS = {                   # name: mode, episode from 0, second run, route, library percentage
    "ep": (0, 0, 0, 0, 0), "ep_again": (0, 7, 1, 0, 7), "xx_a": (0, 9, 0, 0, 42), "xx_b_again": (0, 14, 1, 1, 99),
    "xx_clear_a": (0, 15, 0, 0, 100), "xx_clear_c": (0, 15, 1, 2, 100),
    **{f"mode{m}": (m, 3, 0, 0, 55) for m in range(1, 6)}, "mode5_b": (5, 9, 0, 0, 55),
    **{f"mode{m}_clear": (m, 15, 0, 0, 100) for m in range(1, 6)}, "movie": (7, 15, 0, 0, 100),
}                           # the game has no mode 6
RAW = {2: 0x10, 3: 0x10, 4: 0x10, 5: 0x20}      # the game's episode number also carries the mode's group


def emu(out, args):
    cmd = [sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/emu.py"), *args, "--out", str(out)]
    return subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")


def title(card):
    """The title of the first file in use on a raw memory card image."""
    data = card.read_bytes()
    for n in range(1, 16):
        if data[0x80 * n] == 0x51 and data[0x2000 * n:0x2000 * n + 2] == b"SC":     # 0x51: first block of a file
            return data[0x2000 * n + 4:0x2000 * n + 68].split(b"\0")[0].decode("cp932", "replace")
    return None


def one(name, cue, state):
    out = OUT / f"run_{name}"
    shutil.rmtree(out, ignore_errors=True)
    args = [cue, "--state-in", str(state), "--script", str(ROOT / "tools/debug/saverow.lua")]
    if name.isdigit():
        args += ["--frames", "2100", "--var", f"STRING={int(name)}"]
    else:
        mode, ep, again, route, lib = KINDS[name]
        args += ["--frames", "4000", "--sav", str(OUT / "base.mcd")]
        for key, value in (("MODE", mode), ("EP", ep + RAW.get(mode, 0)), ("AGAIN", again), ("ROUTE", route), ("LIB", lib)):
            args += ["--var", f"ROW_{key}={value}"]
    r = emu(out, args)
    if r.returncode or not (out / "final.png").is_file():
        return name, f"exit {r.returncode}", None
    shutil.copy(out / ("final.png" if name.isdigit() else "row.png"), OUT / f"{name}.png")
    if name.isdigit():
        return name, None, None
    text = next(filter(None, map(title, out.glob("*.mcd"))), None)
    return name, None if text else "no save on the card", text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default="build/marker")
    ap.add_argument("--only", help="comma-separated message ids and kinds")
    ap.add_argument("--jobs", type=int, default=10)
    a = ap.parse_args()
    names = a.only.split(",") if a.only else [f"{n:02d}" for n in range(26)] + list(KINDS)
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.png"):
        old.unlink()
    cue, state = str(ROOT / a.dir / "geppyx_en_disc1.cue"), OUT / "prompt.sstate"
    state.unlink(missing_ok=True)
    r = emu(OUT / "boot", [cue, "--frames", str(PROMPT_AT), "--state-out", str(state), "--var", "SCENE='card_write'",
                           "--script", str(ROOT / "tools/debug/warp.lua")])
    if r.returncode or not state.is_file():
        sys.exit(f"boot: exit {r.returncode}\n{r.stdout[-400:]}{r.stderr[-400:]}")
    r = emu(OUT / "base", [cue, "--state-in", str(state), "--frames", "4000",
                           "--script", str(ROOT / "tools/debug/saverow.lua")])
    card = next((c for c in (OUT / "base").glob("*.mcd") if title(c)), None)
    if r.returncode or not card:
        sys.exit(f"base save: exit {r.returncode}, no save on the card")
    shutil.copy(card, OUT / "base.mcd")
    with ThreadPoolExecutor(a.jobs) as pool:
        results = list(pool.map(lambda n: one(n, cue, state), names))
    (OUT / "titles.tsv").write_text("".join(f"{n}\t{t}\n" for n, _, t in results if t), encoding="utf-8")
    failed = [f"{n}: {e}" for n, e, _ in results if e]
    print("\n".join(failed) or f"{len(names)} shot in {OUT.relative_to(ROOT)}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
