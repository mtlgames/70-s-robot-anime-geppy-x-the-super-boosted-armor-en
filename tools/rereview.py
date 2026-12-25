"""rereview.py: chunks for the sheets whose verdict is still "issue" although nothing in them changed.

    python -X utf8 tools/rereview.py [--drop]      # prints them; --drop: takes their old verdicts out, so that
                                                   # `phase8.py --sheets` lists them as open again

Run it after docs/visual-qa-brief.md got a new line that settles a finding: the review agent then judges those sheets
again under the new brief (nobody writes an "ok" by hand). A sheet that changed is listed by qa_gate.py anyway."""
import argparse
import os
from pathlib import Path

VERDICTS = Path(__file__).resolve().parents[1] / "work/qa/verdicts"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--drop", action="store_true")
    a = ap.parse_args()
    total = 0
    for path in sorted(VERDICTS.glob("*.tsv")):
        rows = [line for line in path.read_text(encoding="utf-8").splitlines() if line]
        keep = [r for r in rows if r.split("\t")[1:2] != ["issue"]]
        for row in rows:
            if row not in keep:
                print(row[:160])
        total += len(rows) - len(keep)
        if a.drop and len(keep) < len(rows):
            was = path.stat()       # qa_gate.py dates a verdict by its file: a newer date would pass sheets changed since
            path.write_text("".join(r + "\n" for r in keep), encoding="utf-8", newline="\n")
            os.utime(path, (was.st_atime, was.st_mtime))
    print(f"{total} issue verdicts" + (" taken out" if a.drop else ""))


if __name__ == "__main__":
    main()
