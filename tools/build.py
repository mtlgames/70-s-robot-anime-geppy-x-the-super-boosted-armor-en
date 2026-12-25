"""build.py: build the four Geppy-X discs in parallel.

    python -X utf8 tools/build.py [--out DIR] [--disc N]... [--marker | --verify]

Always runs tools/check_rom.py first. Missing extracted trees in work/ex/d<N> are dumped with relative paths so
d<N>.xml never bakes an absolute source path. Patched files are staged in work/en/ and named by work/ex/d<N>_en.xml;
the extracted trees stay as dumped. Output: <out>/geppyx_en_disc<N>.bin/.cue (default: build/)."""
import argparse
import hashlib
import os
import re
import subprocess
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree

import engine
import gfx
import subs
from check_rom import check as check_rom, listed

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "work/en"
ENG_SECTORS = 10        # engine.ENG_END - ENG_BASE, in whole sectors: a fixed size keeps the disc layout still
MKPSXISO_DIR = ROOT / "tools" / "mkpsxiso"
EX_DIR = ROOT / "work" / "ex"
DEFAULT_OUT = ROOT / "build"
PREFIX = "geppyx_en_disc"


def find_tool(name):
    """Locate mkpsxiso/dumpsxiso under tools/mkpsxiso/ regardless of version folder or OS extension."""
    candidates = (f"{name}.exe", name)
    for cand in candidates:
        hits = sorted(MKPSXISO_DIR.rglob(cand))
        if hits:
            return hits[0]
    raise FileNotFoundError(f"{name} not found under {MKPSXISO_DIR}")


def disc_entry(disc):
    """(expected_sha1, abs_cue_path) for 1-based disc number."""
    sha1, rel_bin = listed()[disc - 1]
    return sha1.lower(), (ROOT / rel_bin).resolve().with_suffix(".cue")


def check_xml_relative(xml_path, disc):
    """Refuse an XML whose source/license path isn't relative to work/ex/."""
    text = xml_path.read_text(encoding="utf-8")
    expected = f'source="d{disc}"'
    if expected not in text:
        raise ValueError(f"{xml_path}: expected {expected} (relative path)")
    m = re.search(r'<license\s+file="([^"]+)"', text)
    if not m or Path(m.group(1)).is_absolute():
        raise ValueError(f"{xml_path}: license file path must be relative")


def ensure_extracted(disc, ex_dir=EX_DIR):
    """Extract disc N into ex_dir/d<N> with relative paths if missing."""
    ex_dir = Path(ex_dir)
    tree = ex_dir / f"d{disc}"
    xml = ex_dir / f"d{disc}.xml"
    if not (tree.is_dir() and xml.is_file()):
        ex_dir.mkdir(parents=True, exist_ok=True)
        _, cue = disc_entry(disc)
        dumpsxiso = find_tool("dumpsxiso")
        cmd = [str(dumpsxiso), "-q", "-x", f"d{disc}", "-s", f"d{disc}.xml", str(cue)]
        # DEVNULL: an unattended harness may hand us an invalid stdin handle (WinError 6).
        r = subprocess.run(cmd, cwd=ex_dir, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise RuntimeError(f"dumpsxiso failed for disc {disc}:\n{r.stdout}{r.stderr}")
    check_xml_relative(xml, disc)
    return xml


def movie_job(args):
    """Write one movie with its cues in the padding, unless the staged copy already has them (runs in a process)."""
    source, target, key, cues = args
    stamp = target.with_suffix(".stamp")
    want = hashlib.md5(repr((key, cues, subs.MAGIC)).encode() + Path(subs.__file__).read_bytes()).hexdigest()
    if target.is_file() and stamp.is_file() and stamp.read_text(encoding="utf-8").split("\n")[0] == want:
        return stamp.read_text(encoding="utf-8").split("\n")[1:-1]
    data, notes = subs.embed(source.read_bytes(), cues, key)
    target.parent.mkdir(parents=True, exist_ok=True)
    stamp.unlink(missing_ok=True)
    target.write_bytes(data)
    stamp.write_text("\n".join([want, *notes]) + "\n", encoding="utf-8")
    return notes


def stage_movies(discs, marker):
    """{disc: {path inside the disc tree: staged file}} for every movie with English cues."""
    cues = subs.read_cues(subs.MOVIES)
    errors = subs.lint(cues)
    if errors:
        raise RuntimeError("movie cues:\n" + "\n".join(errors[:20]))
    if marker:
        cues = subs.with_markers(cues)
    grouped, jobs, out = subs.group(cues), [], {d: {} for d in discs}
    for key, paths in subs.movie_files(discs).items():
        rows = grouped.get(key, [])
        if not paths or not any(subs.text_of(r["en"]) for r in rows):
            continue
        target = STAGE / ("movies_marker" if marker else "movies") / key
        jobs.append((paths[0], target, key, rows))
        for path in paths:
            tree = path.relative_to(EX_DIR)
            out[int(tree.parts[0][1:])]["/".join(tree.parts[1:])] = target
    with ProcessPoolExecutor(min(gfx.JOBS, max(1, len(jobs)))) as pool:
        for notes in pool.map(movie_job, jobs):
            for note in notes:
                print("note:", note)
    return out


def stage_disc(disc, movies, marker, ex_dir=EX_DIR):
    """Patch one disc's files beside the pristine tree and write its layout. Returns the layout XML."""
    xml = ensure_extracted(disc, ex_dir)
    tree = ex_dir / f"d{disc}"
    stage = STAGE / f"d{disc}"
    stage.mkdir(parents=True, exist_ok=True)
    exe = next(tree.glob("SLPS_019.*"))
    patched, eng = engine.make(disc, exe.read_bytes(), marker)
    (stage / exe.name).write_bytes(patched)
    (stage / "ENG.BIN").write_bytes(eng)
    # ENG.BIN goes in front of the zero filler at the disc's end, which shrinks by as much: no other file moves.
    filler = STAGE / "CDEND.DAT"
    size = (tree / "CDEND.DAT").stat().st_size - ENG_SECTORS * 2048
    if not filler.is_file() or filler.stat().st_size != size:
        filler.write_bytes(bytes(size))
    if len(eng) > ENG_SECTORS * 2048:
        raise RuntimeError(f"ENG.BIN needs more than {ENG_SECTORS} sectors")
    (stage / "ENG.BIN").write_bytes(eng.ljust(ENG_SECTORS * 2048, b"\0"))
    replaced = {**movies, exe.name: stage / exe.name, "CDEND.DAT": filler}

    doc = ElementTree.parse(xml)
    root = doc.getroot().find("track/directory_tree")
    left = dict(replaced)

    def walk(node, prefix):
        for child in node:
            if child.tag == "dir":
                walk(child, f"{prefix}{child.get('name')}/")
            elif child.tag == "file" and prefix + child.get("name") in left:
                child.set("source", os.path.relpath(left.pop(prefix + child.get("name")), ex_dir).replace("\\", "/"))

    walk(root, "")
    if left:
        raise RuntimeError(f"disc {disc}: not in the layout: {sorted(left)}")
    at = next(i for i, n in enumerate(root) if n.tag == "file" and n.get("name") == "CDEND.DAT")
    entry = ElementTree.Element("file", {
        "name": "ENG.BIN", "type": "data", "date": "19990414000000",
        "source": os.path.relpath(stage / "ENG.BIN", ex_dir).replace("\\", "/")})
    root.insert(at, entry)
    out = ex_dir / f"d{disc}_en.xml"
    doc.write(out, encoding="utf-8", xml_declaration=True)
    return out


def build_disc(disc, out_dir=DEFAULT_OUT, ex_dir=EX_DIR, prefix=PREFIX, layout=None):
    """Build one disc image and return (disc, bin_path, cue_path)."""
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    xml = layout or ensure_extracted(disc, ex_dir)
    mkpsxiso = find_tool("mkpsxiso")
    bin_path = out_dir / f"{prefix}{disc}.bin"
    cue_path = out_dir / f"{prefix}{disc}.cue"
    cmd = [str(mkpsxiso), "-y", "-q", "-o", str(bin_path), "-c", str(cue_path), xml.name]
    r = subprocess.run(cmd, cwd=xml.parent, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"mkpsxiso failed for disc {disc}:\n{r.stdout}{r.stderr}")
    return disc, bin_path, cue_path


def sha1_file(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha1").hexdigest()


def verify_disc(disc, bin_path):
    want, _ = disc_entry(disc)
    got = sha1_file(bin_path)
    return disc, got, want, got == want


def build(discs=(1, 2, 3, 4), out_dir=DEFAULT_OUT, ex_dir=EX_DIR, prefix=PREFIX, verify=False):
    """Verify original dumps, rebuild the requested discs in parallel, and optionally check identity SHA-1s."""
    check_rom()
    with ThreadPoolExecutor(len(discs)) as pool:
        built = list(pool.map(lambda d: build_disc(d, out_dir, ex_dir, prefix), discs))
    if not verify:
        return built
    with ThreadPoolExecutor(len(built)) as pool:
        checks = list(pool.map(lambda item: verify_disc(item[0], item[1]), built))
    bad = [c for c in checks if not c[3]]
    if bad:
        lines = [f"disc {d}: SHA-1 {got}, expected {want}" for d, got, want, _ in bad]
        raise RuntimeError("identity mismatch:\n" + "\n".join(lines))
    return built


def build_english(discs, out_dir=DEFAULT_OUT, marker=False, draft=False):
    """The translated discs: patched executable, ENG.BIN and movie cues; every other file as it is in the dump."""
    check_rom()
    with ThreadPoolExecutor(len(discs)) as pool:
        list(pool.map(ensure_extracted, discs))
    movies = stage_movies(discs, marker)
    if not marker:
        for disc, files in gfx.stage_files(discs, STAGE / "pictures", draft).items():
            movies[disc].update(files)
    with ThreadPoolExecutor(len(discs)) as pool:
        def one(disc):
            return build_disc(disc, out_dir, layout=stage_disc(disc, movies[disc], marker))
        return list(pool.map(one, discs))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, help="output directory (default: build)")
    ap.add_argument("--disc", type=int, action="append", choices=(1, 2, 3, 4), help="only this disc (repeatable)")
    ap.add_argument("--verify", action="store_true",
                    help="no patches: rebuild the originals and check their SHA-1 (default --out: build/identity)")
    ap.add_argument("--marker", action="store_true",
                    help="every text replaced by [its id] (default --out: build/marker)")
    ap.add_argument("--draft", action="store_true", help="leave pictures that can't be drawn yet in Japanese")
    a = ap.parse_args()
    discs = a.disc or [1, 2, 3, 4]
    out = a.out or DEFAULT_OUT / ("identity" if a.verify else "marker" if a.marker else ".")
    if a.verify:
        built = build(discs=discs, out_dir=out, verify=True)
    else:
        built = build_english(discs, out, a.marker, a.draft)
    for disc, bin_path, _ in built:
        tag = "identical" if a.verify else "built"
        print(f"disc {disc}: {tag} -> {bin_path}")


if __name__ == "__main__":
    main()
