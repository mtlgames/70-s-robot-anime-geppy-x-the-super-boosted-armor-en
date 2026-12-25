"""gen_scenes.py: write the scene lists scene_states.py runs, one per disc (tools/debug/scenes_d<N>.tsv).

    python -X utf8 tools/debug/gen_scenes.py        # needs work/ex/d1..d4 (dumpsxiso output)

Columns: scene, proof flag (address=value), frames. A stage's proof is a byte of its overlay's own code, loaded at
0x801BFB60; a menu's is the title's state byte found with menu_proofs.py. Scene names are warp.lua's."""
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = 0x801BFB60
TABLE = 0x8005AB24          # per module id: file name pointer, entry point
STAGE_FRAMES = 10200
MENUS = [  # disc 1: scene, flag, frames
    ("press_start", "0x801D2ADC=0xD6", 2500),
    ("main_menu", "0x801D2088=0x01", 2900),
    ("load_menu", "0x801D2088=0x02", 3200),
    ("data_load", "0x801D2088=0x5F", 3500),
    ("option", "0x801D2088=0x61", 3200),
    ("controller", "0x801D2088=0x5D", 3900),
    ("extra_menu", "0x801D2088=0x03", 3100),
    ("library_grid", "0x801D2B68=0x03", 3900),
    ("library_entry", "0x801D2AE0=0x01", 4600),
]
EVENTS = {  # disc: scene, flag, frames. A cleared stage moves the module id on; an ending leaves lives at 0xFF
    1: [("save_prompt", "0x80078788=0x02", 22200), ("card_screen", "0x80078788=0x02", 25000),
        ("card_confirm", "0x80078788=0x02", 25000),
        ("card_write", "0x80078788=0x02", 28000),("game_over", "0x80078740=0x00", 33600)],
    3: [("ending_usa", "0x80078740=0xFF", 40200)],
    4: [("ending_stage", "0x80078740=0xFF", 40200), ("ending_ex", "0x80078740=0xFF", 40200),
        ("ending_r64", "0x801D2ADC=0xD6", 40200)],  # R-64 ends on the title, not on a save prompt
}
FILES = {"stage": "GAME{}.BIN", "ex": "EX1/EX{}.BIN", "r64": "EX2/R64_{}.BIN", "usa": "EX3/GAME{}M.BIN"}


def overlays():
    """scene -> (disc, path), for every stage overlay on the four discs."""
    found = {}
    for disc in range(1, 5):
        tree = ROOT / f"work/ex/d{disc}"
        for mode, pattern in FILES.items():
            for stage in range(1, 9):
                for half in (1, 2):
                    path = tree / pattern.format(f"{stage}{half}")
                    if path.is_file():
                        found.setdefault(f"{mode}_{stage}_{half}", (disc, path))
    return found


def entry_offset(exe, scene):
    mode, stage, half = scene.split("_")
    module = list(FILES).index(mode) * 16 + (int(stage) - 1) * 2 + int(half) - 1
    return struct.unpack_from("<I", exe, TABLE - 0x80010000 + 0x800 + module * 8 + 4)[0] - BASE


def main():
    exe = (ROOT / "work/ex/d1/SLPS_019.95").read_bytes()
    stages = overlays()
    data = {s: p.read_bytes() for s, (_, p) in stages.items()}
    title = (ROOT / "work/ex/d1/TITLE.BIN").read_bytes()
    lists = {1: [f"{n}\t{f}\t{c}" for n, f, c in MENUS], 2: [], 3: [], 4: []}
    for scene, (disc, _) in stages.items():
        mine = data[scene]
        entry = entry_offset(exe, scene)

        def shared(off):
            others = [d for s, d in data.items() if s != scene] + [title]
            return sum(off < len(d) and d[off] == mine[off] for d in others)

        offset = min((o for o in range(max(0, entry - 0x400), entry + 0x100) if mine[o] not in (0, 0xFF)),
                     key=shared)
        lists[disc].append(f"{scene}\t0x{BASE + offset:08X}=0x{mine[offset]:02X}\t{STAGE_FRAMES}")
    for pilot in (2, 3):  # EX's other two pilots share stage 1-1's overlay and proof
        lists[1].append(f"ex_pilot{pilot}_1_1\t" + next(r for r in lists[1] if r.startswith("ex_1_1\t")).split("\t", 1)[1])
    for disc, events in EVENTS.items():
        lists[disc] += [f"{n}\t{f}\t{c}" for n, f, c in events]
    for disc, rows in lists.items():
        out = ROOT / f"tools/debug/scenes_d{disc}.tsv"
        head = f"# disc {disc}; written by tools/debug/gen_scenes.py\n"
        out.write_text(head + "\n".join(rows) + "\n", encoding="utf-8", newline="\n")
        print(out.name, len(rows))


if __name__ == "__main__":
    main()
