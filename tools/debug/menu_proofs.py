"""menu_proofs.py: pick one RAM byte per menu scene whose value no other menu scene has (scene_states proof flags).

    python -X utf8 tools/debug/menu_proofs.py DIR...    # each DIR is an emu.py run holding ram.bin, named w_<scene>

Looks in the game's globals (0x80078400..) and the title overlay's data (0x801D0000..), and prints
scene<TAB>0xADDR=VAL lines for tools/debug/gen_scenes.py MENUS."""
import sys
from pathlib import Path

RANGES = [(0x801D2000, 0x801D4000), (0x80078400, 0x80078A00), (0x801D0000, 0x801D2000), (0x801D4000, 0x801D8000)]


def main():
    dumps = {Path(d).name.removeprefix("w_"): (Path(d) / "ram.bin").read_bytes() for d in sys.argv[1:]}
    for name, ram in dumps.items():
        others = [o for n, o in dumps.items() if n != name]
        for lo, hi in RANGES:
            hit = next((a for a in range(lo, hi) if ram[a & 0x1FFFFF] not in (0, 0xFF)
                        and all(o[a & 0x1FFFFF] != ram[a & 0x1FFFFF] for o in others)), None)
            if hit:
                print(f"{name}\t0x{hit:08X}=0x{ram[hit & 0x1FFFFF]:02X}")
                break
        else:
            print(f"{name}\tNO UNIQUE BYTE")


if __name__ == "__main__":
    main()
