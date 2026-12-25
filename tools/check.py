"""check.py: the repo's one-command check (the pre-commit hook runs it). Exit 1 when any part fails.

Parts run at the same time: pytest over tests/, the text lint and the box gate once tools/batches.py and script/ exist,
and the room for cues and card texts once the discs are extracted."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]


def parts():
    jobs = [("tests", PY + ["-m", "pytest", "-q", "tests"])]
    if (ROOT / "tools/batches.py").exists() and (ROOT / "script").is_dir():
        jobs.append(("text lint", PY + ["tools/batches.py", "lint"]))
        jobs.append(("box gate", PY + ["tools/width_gate.py"]))
    if (ROOT / "work/ex/d4").is_dir():      # the real cues and card texts, placed on all four discs
        jobs.append(("cues and card texts", PY + ["tools/subs.py", "check"]))
    return jobs


def run(job):
    name, cmd = job
    # DEVNULL: an unattended harness may hand us an invalid stdin handle, and inheriting it raises WinError 6
    r = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return name, r.returncode, (r.stdout + r.stderr).strip()


def main():
    jobs = parts()
    with ThreadPoolExecutor(len(jobs)) as pool:
        results = list(pool.map(run, jobs))
    for name, code, out in results:
        print(f"== {name}: {'ok' if code == 0 else f'FAIL (exit {code})'}\n{out}")
    sys.exit(any(code for _, code, _ in results))


if __name__ == "__main__":
    main()
