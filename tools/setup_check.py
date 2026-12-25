"""setup_check.py: phase 0's done-when as one command. Runs the skill's doctor.py with the guard canary and a
smoke boot of the four original discs; exit 0 only when every line passes.

    python -X utf8 tools/setup_check.py"""
import subprocess
import sys
from pathlib import Path

from skill import SKILL

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    # DEVNULL: an unattended harness may hand us an invalid stdin handle, and inheriting it raises WinError 6
    sys.exit(subprocess.run(
        [sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/doctor.py"), str(ROOT), "--guard",
         "--smoke", "python -X utf8 tools/smoke.py --original"], cwd=ROOT, stdin=subprocess.DEVNULL).returncode)
