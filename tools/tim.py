"""PS1 TIM and Geppy-X TIZ (TIM with a compressed pixel block) images.

    python -X utf8 tools/tim.py FILE.TIM|FILE.TIZ OUT.png [--clut N]

TIZ pixel payload (decompressor at 0x80015A70 in SLPS_019.95):
    u16 0x0302, u32 unpacked size, 64 x u16 dictionary (length << 12 | offset from the 0x0302 word), stream.
    Stream byte c, n = (c & 0x3F) + 1:  00 RLE (one byte, n times)  40 pair n times  80 n literals
    C0 dictionary entry c & 0x3F.
"""
import struct
import sys


def unpack(block):
    """Decompress a TIZ payload that starts with the 02 03 word."""
    magic, size = struct.unpack_from("<HI", block, 0)
    if magic >> 8 != 3 or magic & 0xFF >= 3:
        raise ValueError(f"not a TIZ payload: {magic:#x}")
    table = struct.unpack_from("<64H", block, 6)
    used = [e for e in table if e]
    if used:
        last = next(e for e in reversed(table) if e)
        pos = (last & 0xFFF) + (last >> 12)
    else:
        pos = 6 + 128
    out = bytearray()
    while len(out) < size:
        c = block[pos]
        pos += 1
        kind, n = c >> 6, (c & 0x3F) + 1
        if kind == 0:
            out += block[pos:pos + 1] * n
            pos += 1
        elif kind == 1:
            out += block[pos:pos + 2] * n
            pos += 2
        elif kind == 2:
            out += block[pos:pos + n]
            pos += n
        else:
            entry = table[c & 0x3F]
            start = entry & 0x3FF
            out += block[start:start + (entry >> 12)]
    return bytes(out)


def parse(data):
    """(bpp_mode, clut_rows, (x, y, w_words, h), pixels) of a TIM or TIZ."""
    magic, flags = struct.unpack_from("<II", data, 0)
    if magic != 0x10:
        raise ValueError("no TIM magic")
    mode, pos, cluts = flags & 7, 8, []
    if flags & 8:
        length, _, _, cw, ch = struct.unpack_from("<IHHHH", data, pos)
        for row in range(ch):
            cluts.append(struct.unpack_from(f"<{cw}H", data, pos + 12 + row * cw * 2))
        pos += length
    length, x, y, w, h = struct.unpack_from("<IHHHH", data, pos)
    body = data[pos + 12:pos + length]
    if len(body) != w * h * 2 and body[1:2] == b"\x03":
        # The length field of a compressed block can be short (K_577.TIZ): the game just reads on.
        body = unpack(data[pos + 12:])
    return mode, cluts, (x, y, w, h), body


def rgb(value):
    return tuple((value >> s & 31) * 255 // 31 for s in (0, 5, 10))


def image(data, clut=0):
    from PIL import Image

    mode, cluts, (_, _, w, h), body = parse(data)
    if mode == 0:
        width = w * 4
        pixels = [n for b in body for n in (b & 15, b >> 4)]
    elif mode == 1:
        width = w * 2
        pixels = list(body)
    else:
        width = w
        pixels = list(struct.unpack(f"<{len(body) // 2}H", body))
    if mode < 2:
        pal = [rgb(v) for v in cluts[clut % len(cluts)]] if cluts else [(i * 17,) * 3 for i in range(16)]
        colours = [pal[p] if p < len(pal) else (255, 0, 255) for p in pixels]
    else:
        colours = [rgb(p) for p in pixels]
    out = Image.new("RGB", (width, h))
    out.putdata(colours[:width * h])
    return out


if __name__ == "__main__":
    clut = int(sys.argv[sys.argv.index("--clut") + 1]) if "--clut" in sys.argv else 0
    with open(sys.argv[1], "rb") as handle:
        image(handle.read(), clut).save(sys.argv[2])
