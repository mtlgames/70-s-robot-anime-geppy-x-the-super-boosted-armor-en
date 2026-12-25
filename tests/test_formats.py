"""Archive directory and TIZ decompressor, on made-up data (no ROM needed)."""
import struct
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
from arc import entries, pack, unpack as arc_unpack  # noqa: E402
from tim import pack as tiz_pack, unpack  # noqa: E402


def test_archive_offsets_are_in_words():
    head = b"..\\TIM\\A.TIM".ljust(20, b"\0") + struct.pack("<3I", 16, 4, 0)
    blob = head.ljust(64, b"\0") + b"DATA"
    assert entries(blob) == [("..\\TIM\\A.TIM", 64, 4)]


def test_archive_pack_unpack_roundtrip():
    members = [("..\\TIM\\A.TIM", b"12345"), ("..\\TIM\\B.TIM", b"XY")]
    packed = pack(members)
    assert len(packed) == 0x1000 + 8 + 4
    assert arc_unpack(packed) == members
    assert pack(arc_unpack(packed)) == packed


def test_unpack_runs_pairs_literals_and_dictionary():
    words = b"XYZ"
    table = [3 << 12 | (6 + 128)] + [0] * 63
    stream = bytes([0x02]) + b"a" + bytes([0x41]) + b"bc" + bytes([0x81]) + b"de" + bytes([0xC0])
    body = b"aaa" + b"bcbc" + b"de" + words
    block = struct.pack("<HI64H", 0x0302, len(body), *table) + words + stream
    assert unpack(block) == body


def test_tiz_pack_unpack_roundtrip():
    samples = [
        b"",
        b"\x00",
        b"\x12" * 200,
        b"\x12\x34" * 150,
        bytes(range(256)),
        (b"ABCD123456" * 30) + (b"\xAA" * 70) + (b"\x01\x02" * 64) + bytes(range(100)),
    ]
    for raw in samples:
        packed = tiz_pack(raw)
        assert unpack(packed) == raw
        assert unpack(tiz_pack(raw, use_dict=False)) == raw
        table = struct.unpack_from("<64H", packed, 6)
        for entry in table:
            if entry:
                start, length = entry & 0x3FF, entry >> 12
                assert (entry & 0xFFF) == start and 1 <= length <= 15 and start + length <= 0x400
