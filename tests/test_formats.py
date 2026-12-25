"""Archive directory and TIZ decompressor, on made-up data (no ROM needed)."""
import struct
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
from arc import entries  # noqa: E402
from tim import unpack  # noqa: E402


def test_archive_offsets_are_in_words():
    head = b"..\\TIM\\A.TIM".ljust(20, b"\0") + struct.pack("<3I", 16, 4, 0)
    blob = head.ljust(64, b"\0") + b"DATA"
    assert entries(blob) == [("..\\TIM\\A.TIM", 64, 4)]


def test_unpack_runs_pairs_literals_and_dictionary():
    words = b"XYZ"
    table = [3 << 12 | (6 + 128)] + [0] * 63
    stream = bytes([0x02]) + b"a" + bytes([0x41]) + b"bc" + bytes([0x81]) + b"de" + bytes([0xC0])
    body = b"aaa" + b"bcbc" + b"de" + words
    block = struct.pack("<HI64H", 0x0302, len(body), *table) + words + stream
    assert unpack(block) == body
