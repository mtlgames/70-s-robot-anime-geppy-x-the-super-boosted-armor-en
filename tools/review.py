"""Independent reviews by the review agent (docs/decisions.md), several at once.

    python -X utf8 tools/review.py batch NAME ...     NAME = work/tl/NAME.tsv (a batch), or a file in script/gfx or
                                                      script (its whole text; long ones split in parts)
    python -X utf8 tools/review.py story [CHAPTER ..] every chapter without a current verdict (or the named ones):
                                                      writes the chapter files, reviews, records the verdicts
    python -X utf8 tools/review.py verdicts           records the verdicts of the story reports already written

Reports: work/review/NAME.md, work/qa/story/reports/CHAPTER.md. Spec: --agent or the default below.
"""
import argparse
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "tools"))
import batches  # noqa: E402
from skill import SKILL  # noqa: E402

AGENT = "antigravity:gemini-4-neon-high"
PART = 90           # entries in one review: a reviewer reads all of it, in one sitting
REVIEW = ROOT / "work/review"
STORY = ROOT / "work/qa/story"


def doc(name):
    path = ROOT / name
    return f"\n\n===== {name} =====\n{path.read_text(encoding='utf-8')}" if path.exists() else ""


def ask(agent, prompt, out):
    """Runs one review; the report's text, or None."""
    out.parent.mkdir(parents=True, exist_ok=True)
    # A reviewer isn't the agent of this Orca pane. With these set, Orca's status hook runs after each of its tool calls
    # and, on a busy machine, waits out its 30 seconds every time; without them the hook is a no-op by design.
    env = {k: v for k, v in os.environ.items() if k not in ("ORCA_PANE_KEY", "ORCA_AGENT_HOOK_PORT", "ORCA_AGENT_HOOK_TOKEN")}
    r = subprocess.run([sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/review_agent.py"), agent, "--out", str(out)],
                       input=prompt.encode("utf-8"), capture_output=True, timeout=3600, env=env)
    text = out.read_text(encoding="utf-8") if out.exists() else ""
    if r.returncode or "Assessment" not in text:
        print(f"{out.stem}: FAILED (exit {r.returncode}) {r.stderr.decode('utf-8', 'replace')[-300:]}")
        return None
    return text


def parts(name):
    """[batch names] whose pairs make up `name`: itself, or id lists made from a script file."""
    if (batches.TL / f"{name}.tsv").exists():
        return [name]
    entries = next((e for p, _, e in batches.docs() if p.stem == name), None)
    if entries is None:
        sys.exit(f"no batch or script file {name}")
    ids = [batches.entry_key(e) for e in entries if e.get("jp") and e.get("en") not in (None, "", batches.LEFT_OUT)]
    out = []
    count = -(-len(ids) // PART)
    for n in range(count):
        part = f"{name}_{n + 1}" if count > 1 else f"{name}_all"
        (batches.TL / f"{part}.tsv").write_text("".join(f"{i}\n" for i in ids[n * PART:(n + 1) * PART]), encoding="utf-8")
        out.append(part)
    return out


def batch(names, agent):
    jobs = []
    for part in (p for n in names for p in parts(n)):
        pairs = REVIEW / f"{part}.txt"
        batches.pairs([part], pairs)
        prompt = ((ROOT / "docs/reviewer-brief.md").read_text(encoding="utf-8")
                  + "\n\nEverything you need is below; the pairs file is the last section."
                  + doc("glossary.md") + doc("docs/style-reference.md") + doc("docs/synopsis.md")
                  + doc(pairs.relative_to(ROOT).as_posix()))
        jobs.append((prompt, REVIEW / f"{part}.md"))
    with ThreadPoolExecutor(4) as pool:
        texts = list(pool.map(lambda j: ask(agent, *j), jobs))
    for (_, out), text in zip(jobs, texts):
        if text:
            print(f"{out.relative_to(ROOT).as_posix()}: {text.strip().splitlines()[-1][:160]}")
    return 0 if all(texts) else 1


def gate(*args):
    return subprocess.run([sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/qa_gate.py"), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8")


def verdicts(names=None):
    bad = 0
    for report in sorted((STORY / "reports").glob("*.md")):
        if report.name.endswith(".prompt.md") or (names is not None and report.stem not in names):
            continue
        r = gate("verdict", report, STORY / "verdicts" / f"{report.stem}.tsv", "--polish", ROOT / "docs/polish.md")
        print(f"{report.stem}: {(r.stdout + r.stderr).strip()[:300]}")
        bad += r.returncode != 0
    return 1 if bad else 0


def story(names, agent):
    if batches.chapters(ROOT / "docs/synopsis.md", STORY / "chapters"):
        return 1
    r = gate("init", STORY / "manifest.tsv", STORY / "chapters", "--glob", "*.txt")
    if r.returncode:
        sys.exit(r.stdout + r.stderr)
    if not names:
        todo = gate("todo", STORY / "manifest.tsv", STORY / "verdicts", "--size", "1").stdout
        names = [p.stem for p in sorted((STORY / "chapters").glob("*.txt")) if p.stem in todo]
    print("to review:", ", ".join(names) or "nothing")
    jobs = []
    for name in names:
        prompt = ((ROOT / "docs/story-reviewer-brief.md").read_text(encoding="utf-8")
                  + "\n\nEverything you need is below; the chapter file is the last section."
                  + doc("glossary.md") + doc("docs/style-reference.md") + doc("docs/synopsis.md")
                  + doc((STORY / "chapters" / f"{name}.txt").relative_to(ROOT).as_posix()))
        jobs.append((prompt, STORY / "reports" / f"{name}.md"))
    with ThreadPoolExecutor(4) as pool:
        texts = list(pool.map(lambda j: ask(agent, *j), jobs))
    done = [n for n, t in zip(names, texts) if t]
    return max(verdicts(done), 0 if all(texts) else 1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("batch", "story", "verdicts"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--agent", default=AGENT)
    a = ap.parse_args()
    sys.exit(batch(a.names, a.agent) if a.mode == "batch" else
             story(a.names, a.agent) if a.mode == "story" else verdicts(a.names or None))
