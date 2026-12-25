# Game flow and debug warps

Verified on the dumps by disassembly and emulator runs. `$gp` = 0x80078610.

## Module dispatcher (0x80014110)
| RAM | Meaning |
|---|---|
| 0x80078788 (`0x178($gp)`) | stage module id: 0x00-0x0F normal `GAME11..82`, 0x10 EX (`EX1/`), 0x20 R-64 (`EX2/`), 0x30 USA (`EX3/GAME..M`, disc 3) |
| 0x80078789 | one-shot module override (title 0x40, movies 0x41..); table of (file name, entry) pairs at 0x8005AB24 |
| 0x8007883C | mode: 0 normal, 1 The Star Geppys (the normal stage modules, English cards, story scenes `KM2xx`), 2/3/4 EX (pilot 1-3), 5 R-64, 7 the movie version, a boss rush (its scenes and modules are called `usa` here) (title code 0x801CECE0, 0x801CBFD0) |
| 0x800786FA | the pilot who died at the end of chapter 4 (GAME42 0x801EC008/0x801EC050): 0-2 pick one of three story routes in chapters 5-8 (`KM51x`, `KM60x`, `KM70x`, `KM08x`); NEW GAME writes 0xFF, and then those chapters have no story scenes |
| 0x80078814 / 0x80197802 | group (1 EX, 2 R-64) / EX pilot 0-2 |
| 0x80078708 | 1 while the stage is paused |
| 0x8007873E | stage main loop: 1 playing, 0 ends the stage (writing 0 clears it: the next stage, ending or save prompt follows) |
| 0x80078740 | lives left |
| 0x80078950-0x80078967 | library unlock bytes (0xFF each opens all 164 entries) |
| 0x801D2088 | title menu state (title overlay) |

- Stage overlays and `TITLE.BIN` load at **0x801BFB60**.
- Stages 1-4 are on disc 1, 5-6 on disc 2, 7 (and every USA stage) on disc 3, 8 on disc 4. The disc a stage needs comes
  from the id (0x8001EB7C); a wrong disc shows the change-disc screen (title code 0x801D0ABC).
- The leftover debug menu (0x8001575C, strings at file 0x2090) is called by nothing: the warps write the ids instead.

## Title flow
logos (Start skips) -> PRESS START -> GAME START / OPTION / EXTRA MODE / EXIT; GAME START -> NEW GAME / DATA LOAD / EXIT;
EXTRA MODE -> BEAST LIBRARY. NEW GAME -> prologue crawl, opening movie, episode card, stage.
NEW GAME writes module 0 at 0x80020BC4 and checks its disc in the same frame, so the warp nops that store.

## String viewer
The only font text is the memory card messages, drawn by 0x80025DCC(id 0-25). `--var STRING=N` with scene
`card_confirm` makes that routine print message N in the save screen's own box, whatever the game asked for:

    python -X utf8 "$(python tools/skill.py)/scripts/emu.py" "<disc 1>.cue" --out work/qa/msg --script tools/debug/warp.lua \
      --var "SCENE='card_confirm'" --var STRING=19 --frames 25000

## Warps (`tools/debug/warp.lua`)
Scenes: `stage_N_M`, `lost0_N_M` `lost1_` `lost2_` (the same with a pilot dead: use these from chapter 5 on),
`star_N_M` (The Star Geppys), `now_loading` (the random loading picture, fixed), `ex_N_M`, `r64_N_M`, `usa_N_M`, `ex_pilot2_1_1`, `ex_pilot3_1_1`, `ending_stage|ex|r64|usa`,
`save_prompt`, `card_screen`, `card_confirm`, `game_over`, the title menus, option, controller, data load, library.
Graphics not yet on the list (phase 8): boss name cards come late in a stage (warp a stage, then run long), and the
tutorial and movie library need their unlock found.
`--var CLEAR=N` ends the stage at frame N, `--var LIVES=N` takes the last lives, `--var UNLOCK=1` opens the library.

    python -X utf8 tools/debug/regen.py                 # every scene on the four discs, states and proof shots
    python -X utf8 tools/debug/gen_scenes.py            # rewrite scenes_d1..d4.tsv (after adding a scene)
