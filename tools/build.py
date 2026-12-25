"""build.py: build the four Geppy-X discs in parallel (identity build until patches are wired in).

    python -X utf8 tools/build.py [--out DIR] [--disc N]... [--verify]

Always runs tools/check_rom.py first. Missing extracted trees in work/ex/d<N> are dumped with relative paths so
d<N>.xml never bakes an absolute source path. Output: <out>/geppyx_en_disc<N>.bin/.cue (default: build/)."""
import argparse
import hashlib
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from check_rom import check as check_rom, listed

ROOT = Path(__file__).resolve().parents[1]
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


def build_disc(disc, out_dir=DEFAULT_OUT, ex_dir=EX_DIR, prefix=PREFIX):
    """Build one disc image and return (disc, bin_path, cue_path)."""
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    xml = ensure_extracted(disc, ex_dir)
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output directory (default: build)")
    ap.add_argument("--disc", type=int, action="append", choices=(1, 2, 3, 4), help="only this disc (repeatable)")
    ap.add_argument("--verify", action="store_true", help="verify rebuilt .bin SHA-1 matches rom.sha1")
    a = ap.parse_args()
    discs = a.disc or [1, 2, 3, 4]
    built = build(discs=discs, out_dir=a.out, verify=a.verify)
    for disc, bin_path, _ in built:
        tag = "identical" if a.verify else "built"
        print(f"disc {disc}: {tag} -> {bin_path}")


if __name__ == "__main__":
    main()
