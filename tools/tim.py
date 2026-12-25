"""PS1 TIM and Geppy-X TIZ (TIM with a compressed pixel block) images.

    python -X utf8 tools/tim.py FILE.TIM|FILE.TIZ OUT.png [--clut N]

TIZ pixel payload (decompressor at 0x80015A70 in SLPS_019.95):
    u16 0x0302, u32 unpacked size, 64 x u16 dictionary (length << 12 | offset from the 0x0302 word), stream.
    Stream byte c, n = (c & 0x3F) + 1:  00 RLE (one byte, n times)  40 pair n times  80 n literals
    C0 dictionary entry c & 0x3F.
"""
from collections import Counter
import struct
import sys


DICT_OFFSET = 6 + 128  # 0x86: right after u16 magic, u32 size, u16[64] table
DICT_END_LIMIT = 0x400  # decompressor masks entry start with 0x3FF (0x80015C1C)
DICT_MAX_ENTRIES = 64
DICT_MAX_LEN = 15  # 4-bit length field in bits 12..15


def _run1(data, i, n):
    b = data[i]
    j = i + 1
    limit = min(n, i + 64)
    while j < limit and data[j] == b:
        j += 1
    return j - i


def _run2(data, i, n):
    if i + 2 > n:
        return 0
    b0, b1 = data[i], data[i + 1]
    j = i + 2
    limit = min(n, i + 128)
    while j + 2 <= limit and data[j] == b0 and data[j + 1] == b1:
        j += 2
    return (j - i) // 2


def _build_dict(data):
    """Select up to 64 repeated substrings (len 2..15) from non-RLE spans, fitting within offset < 0x400."""
    n = len(data)
    spans = []
    lit_start = None
    i = 0
    while i < n:
        r1 = _run1(data, i, n)
        if r1 >= 3:
            if lit_start is not None:
                spans.append(data[lit_start:i])
                lit_start = None
            i += r1
            continue
        r2 = _run2(data, i, n)
        if r2 >= 3:
            if lit_start is not None:
                spans.append(data[lit_start:i])
                lit_start = None
            i += r2 * 2
            continue
        if lit_start is None:
            lit_start = i
        i += 1
    if lit_start is not None:
        spans.append(data[lit_start:n])

    # Count substrings of lengths 2..15 inside literal spans (cap length work for very large images).
    counts = Counter()
    for span in spans:
        sn = len(span)
        for length in range(2, min(DICT_MAX_LEN, sn) + 1):
            for j in range(0, sn - length + 1):
                counts[span[j:j + length]] += 1

    # Score by approximate net bytes saved: each hit replaces `length` literal bytes with 1 code byte,
    # minus the `length` bytes stored in the dictionary pool itself.
    ranked = []
    for word, cnt in counts.items():
        if cnt < 2:
            continue
        score = cnt * (len(word) - 1) - len(word)
        if score > 0:
            ranked.append((score, len(word), word))
    ranked.sort(reverse=True)

    chosen = []
    used_bytes = 0
    budget = DICT_END_LIMIT - DICT_OFFSET
    covered = set()
    for _, length, word in ranked:
        if len(chosen) >= DICT_MAX_ENTRIES:
            break
        if used_bytes + length > budget:
            continue
        # Avoid wasting slots on pure sub-slices of an already chosen word unless very frequent.
        if word in covered:
            continue
        chosen.append(word)
        used_bytes += length
        # Mark identical word; allow overlapping words if they are still high-scoring.
        covered.add(word)
    return chosen


def pack(data, use_dict=True):
    """Compress raw pixel bytes into a TIZ payload starting with u16 0x0302."""
    n = len(data)
    if use_dict and n >= 16:
        with_dict = _pack_impl(data, True)
        if n <= 4096 or with_dict[6:134] != b"\x00" * 128:
            # For small inputs (or when dict is marginal), keep no-dict if smaller.
            without_dict = _pack_impl(data, False) if n <= 16384 else None
            if without_dict is not None and len(without_dict) < len(with_dict):
                return without_dict
        return with_dict
    return _pack_impl(data, False)


def _pack_impl(data, use_dict):
    n = len(data)
    words = _build_dict(data) if use_dict and n >= 16 else []
    table = [0] * DICT_MAX_ENTRIES
    dict_bytes = bytearray()
    by_prefix = {}
    pos = DICT_OFFSET
    for idx, word in enumerate(words):
        table[idx] = (len(word) << 12) | pos
        dict_bytes += word
        pos += len(word)
        by_prefix.setdefault(word[:2], []).append((len(word), idx, word))
    for lst in by_prefix.values():
        lst.sort(reverse=True)

    stream = bytearray()
    lit = bytearray()

    def flush_lit():
        p = 0
        while p < len(lit):
            chunk = lit[p:p + 64]
            stream.append(0x80 | (len(chunk) - 1))
            stream.extend(chunk)
            p += len(chunk)
        lit.clear()

    i = 0
    while i < n:
        r1 = _run1(data, i, n)
        r2 = _run2(data, i, n)
        dlen, didx = 0, -1
        if i + 2 <= n:
            for length, idx, word in by_prefix.get(data[i:i + 2], ()):
                if i + length <= n and data[i:i + length] == word:
                    dlen, didx = length, idx
                    break

        # Choose the highest net byte saving among RLE1, RLE2, and dict match.
        # Account for the extra 1-byte literal header if we interrupt an open literal run.
        break_cost = 1 if lit else 0
        best_kind = None
        best_score = 0
        if r1 >= 2:
            score = r1 - 2 - break_cost
            if score > best_score:
                best_score, best_kind = score, "r1"
        if r2 >= 2:
            score = r2 * 2 - 3 - break_cost
            if score > best_score:
                best_score, best_kind = score, "r2"
        if dlen >= 2:
            score = dlen - 1 - break_cost
            if score > best_score:
                best_score, best_kind = score, "d"

        if best_kind == "r1":
            if lit:
                flush_lit()
            stream.append(r1 - 1)
            stream.append(data[i])
            i += r1
        elif best_kind == "r2":
            if lit:
                flush_lit()
            stream.append(0x40 | (r2 - 1))
            stream += data[i:i + 2]
            i += r2 * 2
        elif best_kind == "d":
            if lit:
                flush_lit()
            stream.append(0xC0 | didx)
            i += dlen
        else:
            lit.append(data[i])
            if len(lit) == 64:
                flush_lit()
            i += 1
    if lit:
        flush_lit()

    header = struct.pack("<HI64H", 0x0302, n, *table)
    return header + bytes(dict_bytes) + bytes(stream)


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
