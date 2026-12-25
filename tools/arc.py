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


if __name__ == "__main__":
    blob = Path(sys.argv[1]).read_bytes()
    for name, offset, size in entries(blob):
        print(f"{offset:08x} {size:7d} {name}")
        if "--extract" in sys.argv:
            out = Path(sys.argv[sys.argv.index("--extract") + 1]) / name.replace("..\\", "").replace("\\", "/")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(blob[offset:offset + size])
