"""Identity build tests: rebuilding all 4 discs and all 426 resource archives produces exact byte matches."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import arc  # noqa: E402
import build  # noqa: E402


def test_all_four_discs_rebuild_byte_identical(tmp_path):
    """Build all 4 discs into a temp dir, check SHA-1 against rom.sha1, and verify each .cue sheet."""
    built = build.build(discs=(1, 2, 3, 4), out_dir=tmp_path, verify=False)
    try:
        assert len(built) == 4
        with ThreadPoolExecutor(4) as pool:
            checks = list(pool.map(lambda item: build.verify_disc(item[0], item[1]), built))
        for disc, got, want, ok in checks:
            assert ok, f"disc {disc}: SHA-1 {got} != expected {want}"
        for disc, bin_path, cue_path in built:
            assert cue_path.is_file()
            cue = cue_path.read_text(encoding="utf-8")
            assert f'FILE "{bin_path.name}" BINARY' in cue
            assert "TRACK 01 MODE2/2352" in cue
    finally:
        # Remove ~2.8 GB of temp disc images right away.
        for _, bin_path, cue_path in built:
            bin_path.unlink(missing_ok=True)
            cue_path.unlink(missing_ok=True)


def test_all_archives_repack_byte_identical():
    """Every resource archive across all 4 extracted discs repacks byte-identically."""
    count = 0
    for d in range(1, 5):
        ex = build.EX_DIR / f"d{d}"
        assert ex.is_dir(), f"missing extracted tree {ex}; run tools/build.py first"
        for path in sorted(ex.rglob("*.BIN")):
            raw = path.read_bytes()
            if raw[:3] != b"..\\":
                continue
            count += 1
            repacked = arc.pack(arc.unpack(raw))
            assert repacked == raw, f"d{d} {path.relative_to(ex)}: archive repack mismatch"
    assert count == 426, f"expected 426 archives across 4 discs, saw {count}"
