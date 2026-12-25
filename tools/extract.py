"""Extract Shift-JIS font text from SLPS_019.95 into script/*.json with tbl/jp.tbl roundtrip.

    python -X utf8 tools/extract.py              # writes missing script/*.json (never clobbers existing `en`)
    python -X utf8 tools/extract.py --write-tbl  # (re)generate tbl/jp.tbl from the EXE text ranges
    python -X utf8 tools/extract.py --force      # overwrite existing script/*.json (drops edits to `en`)
    python -X utf8 tools/extract.py --check      # verify roundtrip, coverage, and refs against SLPS_019.95
"""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tbl import Table  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EXE_PATH = ROOT / "work/ex/d1/SLPS_019.95"
TBL_PATH = ROOT / "tbl/jp.tbl"
SCRIPT_DIR = ROOT / "script"

RAM_BASE = 0x8000F800  # PS-X EXE loaded at 0x80010000 after 0x800 header

# (output_file, group, file_start, file_end, data_offsets)
RANGES = [
    ("debug_menu.json", "debug_menu", 0x002090, 0x002684, set()),
    ("save_titles.json", "save_titles", 0x002788, 0x002CA4, {0x002788, 0x0029F8}),
    ("memory_card.json", "memory_card", 0x002CA4, 0x003010, set()),
    ("save_parts.json", "save_parts", 0x068E88, 0x068EAC, set()),
]

# Non-text EXE regions that contain Shift-JIS-like byte sequences (verified by inspection).
NON_TEXT_RANGES = [
    (0x00327C, 0x0034A8),  # full-width charset table pointed to by 0x68ED0
    (0x04DF00, 0x04F300),  # 1bpp bitmap font/sprite data (includes 0x4E173 full-width digits)
    (0x057A00, 0x057C00),  # Sony library punctuation/font table after Library Programs notice
]

# Jump table for 0x80025DCC(id 0..25) at file 0x3050 (RAM 0x80012850).
MC_JUMPTABLE_OFF = 0x003050
MC_CASE_COUNT = 26
MC_RETURN_J = 0x08009920  # j 0x80026480


def find_lui_refs(exe: bytes, lo: int, hi: int) -> dict[int, list[int]]:
    """Return {target_file_offset: [code_file_offset, ...]} for lui+addiu/ori/load pairs."""
    out: dict[int, list[int]] = {}
    lui: dict[int, int] = {}
    for off in range(0x800, len(exe) - 4, 4):
        w = struct.unpack_from("<I", exe, off)[0]
        op = w >> 26
        rs = (w >> 21) & 31
        rt = (w >> 16) & 31
        imm = w & 0xFFFF
        simm = imm - 0x10000 if imm & 0x8000 else imm
        if op == 0x0F:  # lui
            lui[rt] = imm << 16
        elif op in (0x09, 0x0D) and rs in lui:  # addiu / ori
            addr = (lui[rs] + simm) & 0xFFFFFFFF if op == 0x09 else (lui[rs] | imm)
            if RAM_BASE + lo <= addr < RAM_BASE + hi:
                out.setdefault(addr - RAM_BASE, []).append(off)
            if rt != rs:
                lui.pop(rt, None)
        elif op in (0x20, 0x21, 0x23, 0x24, 0x25):  # lb/lh/lw/lbu/lhu
            if rs in lui:
                addr = (lui[rs] + simm) & 0xFFFFFFFF
                if RAM_BASE + lo <= addr < RAM_BASE + hi:
                    out.setdefault(addr - RAM_BASE, []).append(off)
            lui.pop(rt, None)
        elif op == 0x00:
            lui.pop((w >> 11) & 31, None)
        elif op in (0x0C, 0x0E, 0x0A, 0x0B):
            lui.pop(rt, None)
        elif op in (0x02, 0x03):  # j / jal
            lui.clear()
    return out


def mc_msg_map(exe: bytes) -> dict[int, list[int]]:
    """Return {string_file_offset: [mc_msg_id, ...]} from the switch in 0x80025DCC."""
    mapping: dict[int, list[int]] = {}
    for mid in range(MC_CASE_COUNT):
        addr = struct.unpack_from("<I", exe, MC_JUMPTABLE_OFF + mid * 4)[0]
        foff = addr - RAM_BASE
        lui: dict[int, int] = {}
        for off in range(foff, foff + 0x60, 4):
            w = struct.unpack_from("<I", exe, off)[0]
            if w == MC_RETURN_J:
                break
            op = w >> 26
            rs, rt, imm = (w >> 21) & 31, (w >> 16) & 31, w & 0xFFFF
            simm = imm - 0x10000 if imm & 0x8000 else imm
            if op == 0x0F:
                lui[rt] = imm << 16
            elif op == 0x09 and rs in lui and rt == 5:  # $a1
                sa = (lui[rs] + simm) - RAM_BASE
                mapping.setdefault(sa, []).append(mid)
    return mapping


def iter_strings(exe: bytes, lo: int, hi: int):
    """Yield (start, end_excl, slot_end_excl, raw_bytes_with_nul) covering [lo, hi)."""
    spans = []
    p = lo
    while p < hi:
        while p < hi and exe[p] == 0:
            p += 1
        if p >= hi:
            break
        s = p
        while p < hi and exe[p] != 0:
            p += 1
        # Include the single NUL terminator inside raw; track padding up to next string.
        if p >= hi:
            raise ValueError(f"unterminated string at {s:#x} in range {lo:#x}..{hi:#x}")
        spans.append([s, p + 1, p + 1])
        p += 1
    for i, sp in enumerate(spans):
        sp[2] = spans[i + 1][0] if i + 1 < len(spans) else hi
    for s, e, slot_end in spans:
        yield s, e, slot_end, exe[s:e]


def build_tbl_lines(exe: bytes) -> list[str]:
    """Generate a minimal, collision-free cp932 table covering every byte in RANGES plus ASCII."""
    singles: dict[int, str] = {}
    pairs: dict[bytes, str] = {}
    for code in range(0x20, 0x7F):
        singles[code] = r"\s" if code == 0x20 else chr(code)
    for _, _, lo, hi, _ in RANGES:
        for _, _, _, raw in iter_strings(exe, lo, hi):
            i = 0
            while i < len(raw):
                b = raw[i]
                if b in (0x00, 0x0A):
                    i += 1
                elif 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xFC:
                    pair = raw[i:i + 2]
                    if len(pair) != 2:
                        raise ValueError(f"truncated Shift-JIS byte at {lo:#x}")
                    pairs[pair] = pair.decode("cp932")
                    i += 2
                elif 0x20 <= b <= 0x7E:
                    i += 1
                else:
                    raise ValueError(f"unexpected byte {b:#04x} in text range {lo:#x}..{hi:#x}")
    # Ensure no two distinct byte sequences share the same decoded character.
    seen_val: dict[str, str] = {}
    for code, ch in singles.items():
        val = " " if ch == r"\s" else ch
        if val in seen_val:
            raise ValueError(f"duplicate char {val!r} for {code:02X} and {seen_val[val]}")
        seen_val[val] = f"{code:02X}"
    for pair, ch in pairs.items():
        if ch in seen_val:
            raise ValueError(f"duplicate char {ch!r} for {pair.hex().upper()} and {seen_val[ch]}")
        seen_val[ch] = pair.hex().upper()

    lines = [
        "# Shift-JIS (cp932) table for SLPS_019.95 font text (BIOS Krom2RawAdd).",
        "# 00={end} is the C NUL terminator, 0A={nl} is newline.",
        "# 20=\\s is ASCII space; 8140 is full-width ideographic space (U+3000).",
        "# Full-width hyphen-minus 817C (－) and katakana prolonged mark 815B (ー) are kept distinct.",
        "00={end}",
        "0A={nl}",
    ]
    for code in sorted(singles):
        lines.append(f"{code:02X}={singles[code]}")
    for pair in sorted(pairs):
        lines.append(f"{pair.hex().upper()}={pairs[pair]}")
    return lines


def extract_range(exe: bytes, tbl: Table, group: str, lo: int, hi: int,
                  data_offsets: set[int], refs: dict[int, list[int]], mc_ids: dict[int, list[int]]) -> list[dict]:
    entries = []
    for s, e, slot_end, raw in iter_strings(exe, lo, hi):
        text, used = tbl.decode(raw, length=len(raw))
        if used != len(raw):
            raise ValueError(f"decode length mismatch at {s:#x}: {used} != {len(raw)}")
        re_encoded = tbl.encode(text)
        if re_encoded != raw:
            raise ValueError(f"roundtrip mismatch at {s:#x}: {re_encoded.hex()} != {raw.hex()}")
        if "[" in text and re.search(r"\[[0-9A-Fa-f]{2}\]", text):
            raise ValueError(f"unmapped byte escaped as [XX] at {s:#x}: {text!r}")

        is_data = s in data_offsets
        notes = []
        if is_data:
            notes.append("ASCII memory card filename format/fallback; do not translate")
        if s in mc_ids:
            notes.append("mc msg ids: " + ", ".join(str(x) for x in mc_ids[s]))
        if group == "debug_menu":
            notes.append("Unreferenced leftover debug menu (0x8001575C)")
        if group in ("save_titles", "save_parts") and not is_data:
            notes.append("Keep full-width Shift-JIS; patched in-place by memcpy offsets in save builder")

        entry = {
            "id": f"exe_{s:06X}",
            "offset": f"0x{s:06X}",
            "ram": f"0x{RAM_BASE + s:08X}",
            "group": group,
            "refs": [f"0x{r:06X}" for r in refs.get(s, [])],
            "jp": text,
            "en": "",
            "raw_len": len(raw),
            "max": slot_end - s,
            "status": "data" if is_data else ("skip" if group == "debug_menu" else "todo"),
            "notes": "; ".join(notes),
        }
        entries.append(entry)
    return entries


def check_exe(exe: bytes, tbl: Table) -> list[str]:
    errors: list[str] = []
    # Check each script file matches EXE bytes and covers its entire range.
    for filename, group, lo, hi, data_offsets in RANGES:
        path = SCRIPT_DIR / filename
        if not path.exists():
            errors.append(f"missing {path}")
            continue
        entries = json.loads(path.read_text(encoding="utf-8"))
        refs = find_lui_refs(exe, lo, hi)
        covered = bytearray(hi - lo)
        seen_offsets = set()
        for ent in entries:
            off = int(ent["offset"], 16)
            raw_len = int(ent["raw_len"])
            if not (lo <= off and off + raw_len <= hi):
                errors.append(f"{ent['id']}: out of range {lo:#x}..{hi:#x}")
                continue
            orig = exe[off:off + raw_len]
            if tbl.encode(ent["jp"]) != orig:
                errors.append(f"{ent['id']}: tbl.encode(jp) != original bytes")
            decoded, used = tbl.decode(orig, length=raw_len)
            if used != raw_len or decoded != ent["jp"]:
                errors.append(f"{ent['id']}: tbl.decode(orig) != jp")
            if re.search(r"\[[0-9A-Fa-f]{2}\]", decoded):
                errors.append(f"{ent['id']}: unmapped byte in {decoded!r}")
            for i in range(off - lo, off - lo + raw_len):
                if covered[i]:
                    errors.append(f"{ent['id']}: overlapping byte at {lo + i:#x}")
                covered[i] = 1
            seen_offsets.add(off)
            if off in data_offsets and ent.get("status") != "data":
                errors.append(f"{ent['id']}: expected status 'data'")
        # Any uncovered non-zero byte in [lo, hi) is a gap.
        for i in range(hi - lo):
            if not covered[i] and exe[lo + i] != 0:
                errors.append(f"{group}: uncovered non-zero byte {exe[lo + i]:02x} at {lo + i:#x}")
                break
        # Every code ref into [lo, hi) must land on an extracted entry's start.
        for target, sites in sorted(refs.items()):
            if target not in seen_offsets:
                errors.append(f"{group}: code ref at {[hex(s) for s in sites]} lands on unextracted {target:#x}")

    # Check there are no unextracted Japanese kana runs anywhere else in SLPS_019.95.
    covered_all = [(lo, hi) for _, _, lo, hi, _ in RANGES] + NON_TEXT_RANGES
    pat = re.compile(rb"(?:[\x81-\x9f\xe0-\xea][\x40-\xfc])+")
    for m in pat.finditer(exe):
        s = m.start()
        if any(a <= s < b for a, b in covered_all):
            continue
        try:
            text = m.group().decode("cp932")
        except UnicodeDecodeError:
            continue
        kana = sum("\u3040" <= c <= "\u30ff" for c in text)
        if kana >= 2:
            errors.append(f"unextracted Japanese at {s:#08x}: {text!r}")
    return errors


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write-tbl", action="store_true", help="Write tbl/jp.tbl from SLPS_019.95")
    ap.add_argument("--force", action="store_true", help="Overwrite existing script/*.json")
    ap.add_argument("--check", action="store_true", help="Verify roundtrip, coverage and refs")
    a = ap.parse_args()

    exe = EXE_PATH.read_bytes()
    if a.write_tbl:
        TBL_PATH.parent.mkdir(parents=True, exist_ok=True)
        lines = build_tbl_lines(exe)
        with TBL_PATH.open("w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        print(f"wrote {TBL_PATH.relative_to(ROOT)} ({len(lines)} lines)")

    tbl = Table.load(TBL_PATH)
    if a.check:
        errors = check_exe(exe, tbl)
        if errors:
            for err in errors:
                print("ERROR:", err)
            sys.exit(1)
        print("extract check ok")
        return

    SCRIPT_DIR.mkdir(parents=True, exist_ok=True)
    mc_ids = mc_msg_map(exe)
    total = 0
    for filename, group, lo, hi, data_offsets in RANGES:
        out = SCRIPT_DIR / filename
        refs = find_lui_refs(exe, lo, hi)
        entries = extract_range(exe, tbl, group, lo, hi, data_offsets, refs, mc_ids)
        total += len(entries)
        if out.exists() and not a.force:
            print(f"skip existing {out.relative_to(ROOT)} ({len(entries)} entries; use --force to overwrite)")
            continue
        with out.open("w", encoding="utf-8", newline="\n") as f:
            json.dump(entries, f, indent=1, ensure_ascii=False)
            f.write("\n")
        print(f"wrote {out.relative_to(ROOT)} ({len(entries)} entries)")
    print(f"total extracted: {total} entries")


if __name__ == "__main__":
    main()
