"""engine.py: the patched executable and \\ENG.BIN (asm/eng.asm + font + voice cues), called by tools/build.py.

    python -X utf8 tools/engine.py [--marker]      # assemble for every disc into work/en/asm/, print sizes

Text in the executable (script/*.json):
  memory_card   card messages: one-byte ASCII, 32 half-width cells a row, moved into the dead debug menu's strings
  save_titles   `row` entries: rows of the save list, one-byte ASCII in the game's 32-byte buffers
                `title` entries: titles on the memory card, full-width, 30 characters, patched in place
  save_parts    pieces the game copies into both
In `en`, {tags} mark where the game writes numbers: the build moves the game's offsets there (ROWS, TITLES)."""
import argparse
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import subfont  # noqa: E402
import subs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ASM = ROOT / "asm/eng.asm"
WORK = ROOT / "work/en/asm"
ENG_BASE, ENG_END = 0x801F6C00, 0x801FB800
RAM = 0x8000F800                    # RAM address - file offset in the executable
CELLS = 29                          # half-width characters that stay inside the frame of the card screens (32 drawn)
TITLE_CHARS = 30
POOL = [(0x002090, 0x002684), (0x002CA4, 0x003010)]     # dead debug menu strings, the old card messages
BLANK = b"\x81\x40"                 # full-width space: the game writes two-byte digits over these

# Save-list rows: string offset -> {tag: file offsets of the `li` that holds the position}
ROWS = {
    0x2A24: {"lib": [0x159E8 + 0x800]}, 0x2AA4: {"ep": [0x1563C + 0x800]}, 0x2AC4: {"route": [0x1567C + 0x800]},
    0x2AE4: {"ep": [0x156A4 + 0x800], "route": [0x156AC + 0x800]}, 0x2B24: {"ep": [0x157A0 + 0x800]},
    0x2B64: {"ep": [0x157F0 + 0x800]}, 0x2BA4: {"ep": [0x15840 + 0x800]}, 0x2BE4: {"ep": [0x15890 + 0x800]},
    0x2C44: {"ep": [0x15914 + 0x800]},
}
# Card titles: the same, for full-width text. `again`, `clear` and `seven` are where another piece is copied over.
TITLES = {
    0x2794: {"no": [0x13450], "again": [0x13404], "no2": [0x13428], "ep": [0x135DC], "clear": [0x135F4],
             "route": [0x13550, 0x1357C, 0x135A8]},
    0x27E0: {"no": [0x134F0], "again": [0x134A4], "no2": [0x134C8], "ep": [0x135DC], "clear": [0x135F4],
             "route": [0x13550, 0x1357C, 0x135A8]},
    0x2844: {"no": [0x1363C], "ep": [0x13664], "clear": [0x1367C]},
    0x2898: {"no": [0x136C4], "ep": [0x136EC], "clear": [0x13704]},
    0x28E4: {"no": [0x1374C], "ep": [0x13774], "clear": [0x1378C]},
    0x2938: {"no": [0x137D4], "ep": [0x137FC], "clear": [0x13814]},
    0x2978: {"no": [0x13894], "ep": [0x138BC], "clear": [0x138D4], "seven": [0x13870]},
    0x29B8: {"no": [0x1391C]},
}
TITLES = {k: {t: [a + 0x800 for a in v] for t, v in d.items()} for k, d in TITLES.items()}
LIB_AT = 0x1399C + 0x800            # one instruction places the library percentage in every title
WIDTHS = {"no": 2, "no2": 2, "ep": 1, "lib": 3, "route": 1, "again": 0, "clear": 0, "seven": 0}
TAG = re.compile(r"\{(\w+)\}")


def load_script():
    out = []
    for name in ("memory_card", "save_titles", "save_parts"):
        out += json.loads((ROOT / f"script/{name}.json").read_text(encoding="utf-8"))
    return out


def kind(entry):
    """Which box an entry lands in."""
    off = int(entry["offset"], 16)
    if entry["status"] in ("data", "skip"):
        return None
    if entry["group"] == "memory_card":
        return "card_message"
    if off in TITLES:
        return "card_title"
    if entry["group"] == "save_titles" and off >= 0x2A04:
        return "save_row"
    return "title_part"


def fullwidth(text):
    out = bytearray()
    for c in text:
        out += BLANK if c == " " else chr(ord(c) + 0xFEE0).encode("cp932")
    return bytes(out)


def cells(text):
    """Half-width cells a row takes: letters 1, a {tag} the digits the game writes there."""
    return len(TAG.sub(lambda m: "0" * WIDTHS[m[1]], text))


def row_bytes(text):
    """(bytes, {tag: byte position}): the row centred in 32 cells. A digit takes two bytes but one cell."""
    pad = (CELLS - cells(text)) // 2
    out, at, pos = bytearray(b" " * pad), {}, 0
    for m in TAG.finditer(text):
        out += text[pos:m.start()].encode("ascii")
        at[m[1]] = len(out)
        out += BLANK * WIDTHS[m[1]]
        pos = m.end()
    out += text[pos:].encode("ascii")
    return bytes(out), at


def title_bytes(text):
    """The same for a card title: full-width throughout, padded to its 30 characters."""
    out, at, pos = bytearray(), {}, 0
    for m in TAG.finditer(text):
        out += fullwidth(text[pos:m.start()])
        at[m[1]] = len(out)
        pos = m.end()
        out += {"no": fullwidth("00"), "lib": BLANK * 3, "ep": BLANK, "route": b""}.get(m[1], b"")
    out += fullwidth(text[pos:])
    out += BLANK * (TITLE_CHARS - len(out) // 2)
    return bytes(out), at


class Exe:
    """Patches one executable; `put` refuses a write over bytes another write changed."""

    def __init__(self, data):
        self.data, self.orig, self.done = bytearray(data), bytes(data), {}

    def put(self, off, raw, by):
        for i in range(off, off + len(raw)):
            if self.done.setdefault(i, by) != by:
                raise ValueError(f"{by} overwrites {self.done[i]} at {i:#x}")
        self.data[off:off + len(raw)] = raw

    def immediate(self, off, value, by):
        """Set the 16-bit constant of an `addiu`."""
        word = struct.unpack_from("<I", self.orig, off)[0]
        if word >> 26 != 9:
            raise ValueError(f"{by}: no addiu at {off:#x}: {word:08x}")
        self.put(off, struct.pack("<H", value & 0xFFFF), by)

    def repoint(self, off, target, by):
        """Point the `addiu` of a lui/addiu pair at another string in the same 64 KB."""
        word = struct.unpack_from("<I", self.orig, off)[0]
        reg = word >> 21 & 31
        lui = next(struct.unpack_from("<I", self.orig, o)[0] for o in range(off - 4, off - 40, -4)
                   if struct.unpack_from("<I", self.orig, o)[0] >> 16 == 0x3C00 | reg)
        address = target + RAM
        if (lui & 0xFFFF) != (address + 0x8000) >> 16:
            raise ValueError(f"{by}: {address:#x} needs another lui")
        self.immediate(off, address, by)


def patch_text(exe, entries):
    """Write every `en` into the executable. An entry without English keeps its Japanese."""
    pool = [list(p) for p in POOL]
    keep = [e for e in entries if kind(e) == "card_message" and not e["en"]]
    if keep:                        # untranslated messages still live in the second pool
        pool = pool[:1]
    if any(e["en"] for e in entries if kind(e) == "card_message"):
        for start, end in pool:     # nothing else reads these strings: leave no dead Japanese behind
            exe.data[start:end] = bytes(end - start)
    lib_at = set()
    for e in entries:
        group, en, off = kind(e), e["en"], int(e["offset"], 16)
        if not group or not en:
            continue
        by = e["id"]
        if group == "card_message":
            text = en.removesuffix("{nl}")
            if len(text) > CELLS:
                raise ValueError(f"{by}: {len(text)} characters, the row holds {CELLS}")
            raw = text.encode("ascii") + b"\n\0"
            free = next((p for p in pool if p[1] - p[0] >= len(raw)), None)
            if not free:
                raise ValueError(f"{by}: no room left for card messages")
            exe.put(free[0], raw, by)
            for ref in e["refs"]:
                exe.repoint(int(ref, 16), free[0], by)
            free[0] += len(raw)
        elif group == "save_row":
            if cells(en) > CELLS:
                raise ValueError(f"{by}: {cells(en)} cells, the row holds {CELLS}")
            raw, at = row_bytes(en)
            if len(raw) > 31:       # the game copies rows into 32-byte buffers
                raise ValueError(f"{by}: {len(raw)} bytes with its numbers, at most 31")
            exe.put(off, raw.ljust(32, b"\0"), by)
            place(exe, by, ROWS.get(off, {}), at)
        elif group == "card_title":
            raw, at = title_bytes(en)
            if len(raw) != 2 * TITLE_CHARS:
                raise ValueError(f"{by}: {len(raw) // 2} characters, a title holds {TITLE_CHARS}")
            exe.put(off, raw + b"\0", by)
            lib_at.add(at.pop("lib", None))
            place(exe, by, TITLES[off], at)
        else:
            raw = fullwidth(en)
            if len(raw) != e["raw_len"] - 1:
                raise ValueError(f"{by}: {len(en)} characters, the game copies exactly {(e['raw_len'] - 1) // 2}")
            exe.put(off, raw + b"\0", by)
    if lib_at:
        if len(lib_at) != 1 or None in lib_at:
            raise ValueError(f"{{lib}} must be at one position in all card titles, got {lib_at}")
        exe.immediate(LIB_AT, lib_at.pop(), "library percentage")


def place(exe, by, wanted, found):
    if set(wanted) != set(found):
        raise ValueError(f"{by}: needs the tags {sorted(wanted)}, has {sorted(found)}")
    for tag, sites in wanted.items():
        for site in sites:
            if struct.unpack_from("<I", exe.orig, site)[0] >> 26 == 9:
                previous = exe.done.get(site)
                if previous:        # two titles share the instruction: the positions must agree
                    if struct.unpack_from("<H", exe.data, site)[0] != found[tag]:
                        raise ValueError(f"{by}: {{{tag}}} must be where {previous} has it")
                    continue
            exe.immediate(site, found[tag], by)


def markers(entries):
    """English that names its own entry, at the full width of its box."""
    out, glyphs = [], "".join(chr(c) for c in range(0x21, 0x7F) if chr(c) not in "\\~@")
    for e in entries:
        group, tag = kind(e), f"[{e['id'][-4:]}]"
        off = int(e["offset"], 16)
        en = ""
        if group == "card_message":
            room = CELLS - len(tag) - 2
            shown, glyphs = glyphs[:room], glyphs[room:]        # the first messages show every glyph
            en = f"{tag} {shown or 'The quick brown fox jumps over'[:room]}".ljust(CELLS - 1) + "|"
        elif group == "save_row":
            tags = {"ep": " Ep.{ep}", "route": " R.{route}", "lib": " {lib}%"}
            en = f"{tag} Quick fox" + "".join(tags[t] for t in tags if t in ROWS.get(off, {}))
        elif group == "card_title":
            en = marker_title(tag[1:-1], TITLES[off])
        elif group == "title_part":
            en = "QUICKBROWNFOX"[:(e["raw_len"] - 1) // 2]
        out.append(dict(e, en=en))
    return out


def marker_title(name, tags):
    """A title with every tag it needs; the library percentage at 0x34 as in the original."""
    text = f"M{name}{{again}} {{no}}{{no2}}   {{seven}}{{clear}}EPS{{ep}}{{route}}"
    text = TAG.sub(lambda m: m[0] if m[1] in tags else "", text)
    used = len(TAG.sub(lambda m: {"no": "00", "ep": "0"}.get(m[1], ""), text))
    return text + " " * (26 - used) + "{lib}%"


def assemble(disc, exe_bytes, blob, folder):
    """Run armips on a copy of the executable. Returns (exe bytes, ENG.BIN bytes). `folder`: its own for the marker, whose
    test runs while a build or tour reads the real one."""
    armips = next((ROOT / "tools/armips").rglob("armips.exe"), None) or next((ROOT / "tools/armips").rglob("armips"))
    out = WORK / folder
    out.mkdir(parents=True, exist_ok=True)
    glyphs = subfont.load()
    (out / "font_rows.bin").write_bytes(b"".join(struct.pack(f"<{subfont.ROWS}H", *rows) for rows, _ in glyphs))
    (out / "font_adv.bin").write_bytes(bytes(adv for _, adv in glyphs))
    (out / "voices.bin").write_bytes(blob)
    (out / "exe.bin").write_bytes(exe_bytes)
    names = {"EXE_FILE": "exe.bin", "ENG_FILE": "eng.bin", "ROWS_FILE": "font_rows.bin", "ADV_FILE": "font_adv.bin",
             "XA_FILE": "voices.bin"}
    cmd = [str(armips), str(ASM), "-erroronwarning", "-root", str(out), "-sym", "eng.sym", "-equ", "DISC", str(disc)]
    for key, value in names.items():
        cmd += ["-strequ", key, value]
    r = subprocess.run(cmd, cwd=out, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    if r.returncode:
        raise RuntimeError(f"armips failed:\n{r.stdout}{r.stderr}")
    return (out / "exe.bin").read_bytes(), (out / "eng.bin").read_bytes()


def make(disc, exe_bytes, marker=False, scripts=None, voices=None):
    """(patched executable, ENG.BIN) for one disc."""
    entries = scripts if scripts is not None else load_script()
    cues = voices if voices is not None else subs.read_cues(subs.VOICES)
    if marker:
        entries, cues = markers(entries), subs.with_markers(cues, short=True)
    exe = Exe(exe_bytes)
    patch_text(exe, entries)
    return assemble(disc, bytes(exe.data), subs.voice_blob(disc, cues), f"d{disc}" + ("_marker" if marker else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--marker", action="store_true")
    a = ap.parse_args()
    for disc in (1, 2, 3, 4):
        exe = next((ROOT / f"work/ex/d{disc}").glob("SLPS_019.*")).read_bytes()
        patched, eng = make(disc, exe, a.marker)
        changed = sum(x != y for x, y in zip(exe, patched))
        print(f"disc {disc}: {changed} bytes changed in the executable, ENG.BIN {len(eng)} of {ENG_END - ENG_BASE}")


if __name__ == "__main__":
    main()
