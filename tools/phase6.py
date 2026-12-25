"""phase6.py: is everything translated and reviewed? Exit 0 only when phase 6's done-when holds. Parts run at once:

- text: `batches.py lint`: every Japanese line has checked English (or a reason in script/keep_jp.txt)
- cues: `subs.py check`: every subtitle fits its lines, its movie's frames and ENG.BIN on each disc
- pictures: every one in script/gfx draws without a problem, every picture of the survey (docs/re/graphics.md) has an
  entry there, and a drawing that may show old strokes or spill over its sign was looked at (docs/gfx-seen.tsv)
- story: every chapter of docs/synopsis.md, as the script stands now, has a story verdict `ok` or `fixed`"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import batches  # noqa: E402
import gfx  # noqa: E402
from skill import SKILL  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
STORY = ROOT / "work/qa/story"
RANGES = {   # the survey's rows; numbers without a picture are skipped
    "BG_B": "10 17 19 21 27 28 32 37 38 40 43 45 46 50 55 56 62 65 66 71 75 76 85 86 90-93 111 221 300-308 310 320-329 "
            "332 333 340 342 345 347 350 352 353 355 356 358 600-764 801-964",
    "EYE_K": "2 5 7 12 13 34-47 51-82 101 113 118 121 131 141 161 171 176 181 201 206 209 228 301 406 430 485 529 552 562 "
             "567 575 583 598 606 700 716 717 722 723 729 749 751 788 793 794 820 860 868 869 901 906-908 920 948 960-965 992",
    "TIM_P": "77 371 372 512 530 575 750 751 775 200-297",
    "NOW_K": "333 341 342",
}
AMERICAN = ("203 204 208 209 213 214 218 219 223 224 228 229 233 234 238 239 243 244 245 249 253 254 258 259 263 264 268 "
            "269 273 274 278 279 281-284")     # TIM_P: the American mode's cards, English in the original (D15)


def numbers(folder, spans):
    out = set()
    for span in spans.split():
        lo, _, hi = span.partition("-")
        out |= {f"{folder}_{n:03d}" for n in range(int(lo), int(hi or lo) + 1)}
    return out


def surveyed():
    return set().union(*(numbers(f, spans) for f, spans in RANGES.items())) - numbers("TIM_P", AMERICAN)


def pictures():
    found = gfx.members()
    names, specs = gfx.ids(found), gfx.specs()
    have = {pid for pid, e in specs.items() if e.get("en")} | {t for e in specs.values() for t in e.get("with", [])}
    want = surveyed()
    missing = sorted(p for p in names if "_".join(p.split("_")[:3]) in want and p not in have)
    _, images, errors = gfx.make(found=found)
    seen = gfx.seen()
    errors += [f"{pid}: {notes}: look at it, then `gfx.py strays {pid} --seen WHY`"
               for pid, (digest, notes) in gfx.strays(images, found).items() if seen.get(pid) != digest]
    return missing, errors


def run(cmd):
    r = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, (r.stdout + r.stderr).strip()


def story():
    if batches.chapters(ROOT / "docs/synopsis.md", STORY / "chapters"):
        return 1, "text in no chapter"
    gate = [*PY, str(Path(SKILL) / "scripts/qa_gate.py")]
    code, text = run([*gate, "init", str(STORY / "manifest.tsv"), str(STORY / "chapters"), "--glob", "*.txt"])
    return (code, text) if code else run([*gate, "check", str(STORY / "manifest.tsv"), str(STORY / "verdicts")])


def main():
    with ThreadPoolExecutor(3) as pool:
        text = pool.submit(run, [*PY, "tools/batches.py", "lint"])
        cues = pool.submit(run, [*PY, "tools/subs.py", "check"])
        told = pool.submit(story)
        missing, errors = pictures()
        parts = [("text", *text.result()), ("cues", *cues.result()), ("story", *told.result()),
                 ("pictures", 1 if missing or errors else 0, "\n".join(
                     [f"no entry for {len(missing)}: {', '.join(missing[:30])}"] * bool(missing) + errors[:20]) or "all drawn")]
    for name, code, out in parts:
        print(f"== {name}: {'ok' if not code else 'FAIL'}\n{out[-1500:]}")
    return 1 if any(code for _, code, _ in parts) else 0


if __name__ == "__main__":
    sys.exit(main())
