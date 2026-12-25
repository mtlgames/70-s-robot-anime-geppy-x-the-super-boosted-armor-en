"""Extraction roundtrip, coverage and reference checks for SLPS_019.95 text."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from extract import EXE_PATH, TBL_PATH, check_exe  # noqa: E402
from tbl import Table  # noqa: E402


def test_exe_extract_roundtrip_and_coverage():
    assert EXE_PATH.exists(), f"missing extracted executable: {EXE_PATH}"
    exe = EXE_PATH.read_bytes()
    tbl = Table.load(TBL_PATH)
    errors = check_exe(exe, tbl)
    assert not errors, "\n".join(errors)


def test_tbl_distinguishes_spaces_and_dashes():
    tbl = Table.load(TBL_PATH)
    assert tbl.encode(" ") == b"\x20"
    assert tbl.encode("\u3000") == b"\x81\x40"
    assert tbl.encode("ー") == b"\x81\x5b"
    assert tbl.encode("－") == b"\x81\x7c"
    for sample in (" {end}", "\u3000{end}", "ー－{nl}{end}"):
        assert tbl.decode(tbl.encode(sample), length=len(tbl.encode(sample)))[0] == sample
