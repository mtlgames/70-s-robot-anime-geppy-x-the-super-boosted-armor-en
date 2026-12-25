"""The image check's rules, without the discs: what counts as a write outside the allowed places."""
import struct
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
import engine  # noqa: E402
import romcheck  # noqa: E402
import subs  # noqa: E402


def movie(used=100):
    """One video sector as dumpsxiso keeps it (2336 bytes) with `used` bytes of frame data."""
    sector = bytearray(subs.SECTOR)
    struct.pack_into("<HHHHII", sector, 8, 0x160, 0x8001, 0, 1, 1, used)
    sector[40:40 + used] = b"\x55" * used
    return bytes(sector)


def put(data, at, value):
    out = bytearray(data)
    out[at] = value
    return bytes(out)


def test_cue_bytes_in_the_padding_pass():
    old = movie()
    assert romcheck.movie_errors(old, put(old, 40 + 100, 7)) == []


def test_a_write_over_frame_data_fails():
    old = movie()
    assert romcheck.movie_errors(old, put(old, 40 + 99, 7))


def test_a_checksum_change_alone_fails():
    old = movie()
    assert romcheck.movie_errors(old, put(old, 8 + 2048, 7))


def test_the_executable_is_allowed_only_where_the_build_writes():
    allowed = romcheck.exe_allowed()
    assert engine.POOL[0][0] in allowed and 0x8001F808 - engine.RAM in allowed
    assert 0 not in allowed and engine.POOL[0][0] - 1 not in allowed
