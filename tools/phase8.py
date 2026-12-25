"""phase8.py: has the English build been seen, whole, in the emulator? Exit 0 only when phase 8's done-when holds:

    python -X utf8 tools/phase8.py            # the check
    python -X utf8 tools/phase8.py --sheets   # after a tour: take its sheets into the manifest, write what needs a verdict

- smoke: the four discs boot
- fresh: every tour run (tools/tour.py) is younger than the disc it ran on
- words: every subtitle was drawn (textcover.py over the runs' logs)
- pictures: every redrawn picture was seen, or docs/pictures-unseen.tsv says why it can't be (tools/pictures.py)
- centred: the memory card messages sit in the middle of their box, to half a character cell (inkbox.py)
- verdicts: the review agent passed every contact sheet, on these discs (qa_gate.py)
The tour itself takes about 20 minutes: tools/tour.py; the review: vqa.py, see docs/status.md."""
import hashlib
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
QA = ROOT / "work/qa"
STAMP = ROOT / "build/discs.sha1"
DISCS = [ROOT / f"build/geppyx_en_disc{n}.bin" for n in (1, 2, 3, 4)]
GATE = [str(Path(SKILL) / "scripts/qa_gate.py")]
# the message box: three lines of 16 pixels, 29.5 cells of 8 pixels; half a cell off shifts the margins by 8
LINES = ["42,141,236,16", "42,157,236,16", "42,173,236,16"]


def run(args):
    r = subprocess.run(PY + args, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return r.returncode, (r.stdout + r.stderr).strip()


def stamp():
    """One file that stands for the four discs: qa_gate.py ties each sheet to its hash. As old as the newest disc."""
    text = ""
    for disc in DISCS:
        with open(disc, "rb") as f:
            text += f"{hashlib.file_digest(f, 'sha1').hexdigest()}  {disc.name}\n"
    if not STAMP.is_file() or STAMP.read_text(encoding="utf-8") != text:
        STAMP.write_text(text, encoding="utf-8", newline="\n")
        newest = max(d.stat().st_mtime for d in DISCS)
        os.utime(STAMP, (newest, newest))


def fresh():
    runs = [d for d in (QA / "cover").glob("*_*") if d.is_dir()]
    logs = {d.name: d / "log.txt" for d in runs}
    old = [name for name, log in logs.items() if not log.is_file() or log.stat().st_mtime < STAMP.stat().st_mtime
           or "final frame" not in log.read_text(encoding="utf-8", errors="replace")]
    missing = [g for g in ("movies", "voices", "library", "stages", "screens") if not any(n.startswith(g) for n in logs)]
    return int(bool(old or missing)), f"cut short or from before the build: {old[:8]}; no runs at all: {missing}"


def centred():
    bad = []
    for shot in sorted((QA / "cards").glob("[0-9][0-9].png")):
        for line in LINES:
            code, out = run([str(Path(SKILL) / "scripts/inkbox.py"), str(shot), line, "--tol", "12"])     # 8, and the letters' own room
            if code == 1:
                bad.append(f"{shot.name}: {out}")
    return int(bool(bad)), "\n".join(bad)


def sheets():
    stamp()
    code, out = run(GATE + ["init", "work/qa/manifest.tsv", "work/qa/tour", "--glob", "*.png", "--build", str(STAMP)])
    print(out[-600:])
    if not code:
        for old in (QA / "chunks").glob("*.txt"):
            old.unlink()
        code, out = run(GATE + ["todo", "work/qa/manifest.tsv", "work/qa/verdicts", "--size", "24", "--out-dir", "work/qa/chunks"])
        print(out[-600:])
    return code


STEPS = {
    "smoke": lambda: run(["tools/smoke.py"]),
    "fresh": fresh,
    "words": lambda: run([str(Path(SKILL) / "scripts/textcover.py"), "work/qa/cover", "work/qa/cover/strings.tsv"]),
    "pictures": lambda: run(["tools/pictures.py"]),
    "centred": centred,
    "verdicts": lambda: run(GATE + ["check", "work/qa/manifest.tsv", "work/qa/verdicts"]),
}


def main():
    if sys.argv[1:] == ["--sheets"]:
        return sheets()
    stamp()
    with ThreadPoolExecutor(len(STEPS)) as pool:
        results = {name: pool.submit(step) for name, step in STEPS.items()}
    failed = False
    for name, result in results.items():
        code, out = result.result()
        failed |= bool(code)
        print(f"== {name}: {'ok' if not code else f'FAIL (exit {code})'}" + (f"\n{out[-1500:]}" if code else ""))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
