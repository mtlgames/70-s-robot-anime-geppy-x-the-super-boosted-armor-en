"""Geppy-X resource archives (SAKI, KAMI, BOSS, DATA ...): 32-byte entries, raw members.

Entry: name[20] (NUL padded, "..\\TIM\\X.TIM"), u32 offset in 4-byte words, u32 size in bytes, u32 zero.
    python -X utf8 tools/arc.py FILE [--extract DIR]
"""
import struct
import sys
from pathlib import Path


def entries(data, base=0):
    """(name, offset, size) for the directory at `base`; offsets are relative to `base`."""
    out, pos = [], base
    while data[pos:pos + 3] == b"..\\":
        name = data[pos:pos + 20].split(b"\0")[0].decode("ascii")
        words, size, zero = struct.unpack_from("<3I", data, pos + 20)
        out.append((name, base + words * 4, size))
        pos += 32
    return out


def unpack(data, base=0):
    """[(name, bytes), ...] for every member in the archive directory at `base`."""
    return [(name, data[offset:offset + size]) for name, offset, size in entries(data, base)]


def pack(members, header_align=0x1000):
    """Build a resource archive from [(name, bytes), ...]. Directory header is 0x1000-aligned; members 4-byte aligned."""
    dir_end = len(members) * 32
    # Keep at least one zero terminator slot after the directory entries.
    data_start = ((dir_end + 32 + header_align - 1) // header_align) * header_align
    head = bytearray()
    body = bytearray()
    for name, raw in members:
        encoded = name.encode("ascii")
        if len(encoded) > 19:
            raise ValueError(f"archive member name too long (max 19 bytes): {name!r}")
        offset = data_start + len(body)
        head += encoded.ljust(20, b"\0") + struct.pack("<3I", offset // 4, len(raw), 0)
        body += raw
        pad = (-len(body)) & 3
        if pad:
            body += b"\0" * pad
    head += b"\0" * (data_start - len(head))
    return bytes(head + body)


if __name__ == "__main__":
    blob = Path(sys.argv[1]).read_bytes()
    for name, offset, size in entries(blob):
        print(f"{offset:08x} {size:7d} {name}")
        if "--extract" in sys.argv:
            out = Path(sys.argv[sys.argv.index("--extract") + 1]) / name.replace("..\\", "").replace("\\", "/")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(blob[offset:offset + size])
