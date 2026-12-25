"""check_rom.py accepts the listed file and refuses a changed, missing or unlisted one."""
import hashlib
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
import check_rom  # noqa: E402


@pytest.fixture
def dump(tmp_path, monkeypatch):
    monkeypatch.setattr(check_rom, "ROOT", tmp_path)
    (tmp_path / "it's (Disc 1).bin").write_bytes(b"disc")
    listing = tmp_path / "rom.sha1"
    listing.write_text(f"# header\n{hashlib.sha1(b'disc').hexdigest()}  it's (Disc 1).bin\n", encoding="utf-8")
    return listing


def test_accepts_listed_dump(dump):
    check_rom.check(dump)


def test_refuses_changed_dump(dump):
    (dump.parent / "it's (Disc 1).bin").write_bytes(b"disk")
    with pytest.raises(SystemExit, match="expected"):
        check_rom.check(dump)


def test_refuses_missing_dump(dump):
    (dump.parent / "it's (Disc 1).bin").unlink()
    with pytest.raises(SystemExit, match="missing"):
        check_rom.check(dump)


def test_refuses_empty_listing(dump):
    dump.write_text("# header only\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="no dump listed"):
        check_rom.check(dump)


def test_repo_lists_four_discs():
    root = Path(check_rom.__file__).resolve().parents[1]
    assert len(check_rom.listed(root / "rom.sha1")) == 4
