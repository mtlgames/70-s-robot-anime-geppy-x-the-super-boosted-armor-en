"""phase7.py: is everything inserted, fitting and checked? Exit 0 only when phase 7's done-when holds:

- phase6.py: text lint (with control codes), cues and card texts placed on all four discs, pictures, story verdicts
- tools/width_gate.py: every line of the English fits its box
- the tests
- tools/build.py builds the four discs, and tools/romcheck.py finds no write outside what may change
- docs/polish.md has no unticked line"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]
STEPS = [("phase 6", ["tools/phase6.py"]), ("box gate", ["tools/width_gate.py"]), ("tests", ["-m", "pytest", "-q", "tests"]),
         ("build", ["tools/build.py"]), ("writes", ["tools/romcheck.py"])]


def main():
    lines = (ROOT / "docs/polish.md").read_text(encoding="utf-8").splitlines()
    unticked = [f"docs/polish.md:{n}" for n, line in enumerate(lines, 1) if line.startswith("- [ ]")]
    print(f"== polish: {'ok' if not unticked else f'FAIL, {len(unticked)} unticked, first {unticked[0]}'}")
    failed = bool(unticked)
    for name, args in STEPS:
        r = subprocess.run(PY + args, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        print(f"== {name}: {'ok' if not r.returncode else f'FAIL (exit {r.returncode})'}")
        if r.returncode:
            print((r.stdout + r.stderr).strip()[-2000:])
            return 1
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
