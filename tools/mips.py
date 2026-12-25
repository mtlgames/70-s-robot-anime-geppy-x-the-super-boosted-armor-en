"""mips.py: disassemble or scan the game's PS-X EXE or a stage/title overlay (RE helper).

    python -X utf8 tools/mips.py dis ADDR [COUNT] [--file F --base HEX]
    python -X utf8 tools/mips.py grep REGEX [--file F --base HEX]     # match against "mnemonic operands"

The default file is work/ex/d1/SLPS_019.95 (loaded at 0x80010000 after a 0x800 header).
`jal`/`j` to a target and lui+addiu pairs are found with the skill's disasm.py xref."""
import argparse
import re
import struct
from pathlib import Path

import capstone

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("dis", "grep"))
    ap.add_argument("what")
    ap.add_argument("count", type=int, nargs="?", default=40)
    ap.add_argument("--file", default=str(ROOT / "work/ex/d1/SLPS_019.95"))
    ap.add_argument("--base", help="RAM address of file offset 0 (default: the PS-X EXE mapping)")
    a = ap.parse_args()
    data = Path(a.file).read_bytes()
    base = int(a.base, 16) if a.base else 0x80010000 - 0x800
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN)

    def one(off):
        word = data[off:off + 4]
        ins = next(md.disasm(word, base + off), None)
        return f"{ins.mnemonic} {ins.op_str}" if ins else f".word {struct.unpack('<I', word)[0]:08X}"

    if a.cmd == "dis":
        start = int(a.what, 16) - base
        for off in range(start, start + 4 * a.count, 4):
            print(f"{base + off:08X} {one(off)}")
    else:
        pattern = re.compile(a.what)
        for off in range(0 if a.base else 0x800, len(data) - 3, 4):
            text = one(off)
            if pattern.search(text):
                print(f"{base + off:08X} {text}")


if __name__ == "__main__":
    main()
