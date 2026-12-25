"""width_gate.py: every string with the box it lands in, checked by the skill's boxes.py against docs/boxes.tsv.

    python -X utf8 tools/width_gate.py [--marker]      # exit 0: every group has a measured box and every line fits

--marker checks the marker build's text (tools/engine.py markers, tools/subs.py with_markers) instead of the English.
Writes work/qa/text.tsv. Pixel groups (movie, voice) are measured by tools/subs.py."""
import argparse
import subprocess
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import engine  # noqa: E402
import subs  # noqa: E402
from skill import SKILL  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work/qa/text.tsv"


def drawn(entry, group):
    """The English as cells on screen: tags become the widest thing the game writes there."""
    en = entry["en"].removesuffix("{nl}")
    if group == "save_row":
        return engine.TAG.sub(lambda m: "0" * engine.WIDTHS[m[1]], en)
    if group == "card_title" and en:
        return engine.title_bytes(en)[0].decode("cp932")
    return en


def rows(marker=False):
    entries, movies, voices = engine.load_script(), subs.read_cues(subs.MOVIES), subs.read_cues(subs.VOICES)
    if marker:
        entries, movies = engine.markers(entries), subs.with_markers(movies)
        voices = subs.with_markers(voices, short=True)
    for e in entries:
        group = engine.kind(e)
        if group:
            jp = e["jp"].replace("{end}", "").replace("{nl}", "").strip("\u3000")   # rows are centred with spaces
            yield e["id"], group, jp, drawn(e, group)
    for name, cues in (("movie", movies), ("voice", voices)):
        for c in cues:
            en = "" if c["en"] == "-" else c["en"].removeprefix("^").replace("|", "\\n")
            yield c["id"], name, c["jp"], en
    errors = subs.lint(movies) + subs.lint(voices)
    if errors:
        sys.exit("\n".join(errors[:20]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--marker", action="store_true")
    a = ap.parse_args()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("".join("\t".join(r) + "\n" for r in rows(a.marker)), encoding="utf-8")
    sys.exit(subprocess.run([sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/boxes.py"), str(OUT),
                             str(ROOT / "docs/boxes.tsv"), "--root", str(ROOT)]).returncode)


if __name__ == "__main__":
    main()
