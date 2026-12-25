# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 5. Engine spike and marker build (not started). Phases 0-4 passed 2026-12-25. Last build: `build/geppyx_en_disc1..4.bin/.cue` (identity, SHA-1 verified).
- **Done:** recon in `docs/re/` (index `docs/re/README.md`; game flow and warps `flow.md`). Debug tool:
  `tools/debug/regen.py` reaches 84 scenes on the four discs from a cold boot (every stage in every mode, endings,
  menus, save/load, library, game over) and loads a save the game wrote; `--var STRING=N` on scene `card_confirm` is
  the string viewer for the card messages. Identity build: `tools/build.py` (calls `check_rom.py` first, extracts
  missing `work/ex/dN` trees with relative paths, rebuilds all 4 discs in parallel with `mkpsxiso`), `tools/arc.py`
  `unpack`/`pack` verified byte-identical on all 426 `.BIN` resource archives, and `tests/test_identity.py` checks
  all 4 discs and all 426 archives (passes in `tools/check.py`). Phase 4 extract: `tbl/jp.tbl` (280 lines,
  collision-free cp932), `tools/tbl.py`, `tools/extract.py`, `script/{debug_menu,save_titles,memory_card,save_parts}.json`
  (145 entries covering `0x002090..0x002684`, `0x002788..0x003010`, and newly found data-section fragments
  `0x068E88..0x068EAC`), verified by `tests/test_extract.py` (byte-exact roundtrip, coverage, `lui`/`addiu` refs, no
  unextracted kana in EXE). No real Japanese text exists in overlays or `.EVT`/`.DAT`/`.ANM`/`.MIM`. `tools/tim.py`
  now includes `pack()` TIZ compressor (verified byte-identical roundtrip on all 1,715 unique TIM/TIZ images,
  92.3% of original TIZ payload total: 16,720,393 B vs 18,119,924 B; 20 small files slightly larger, max +559 B).
  `tools/transcribe.py` transcribed all 133 unique STR movies (696 segments, `work/str/transcripts.tsv`, 110.8 s on
  RTX 5060, VAD off) and all 180 unique XA tracks (1,339 segments across 188 `file:ch` slots, `work/xa/transcripts.tsv`,
  152.9 s). XA inspection (D11) found `_A`/`BDBA.XA` are full vocal songs while `_B.._E`/`EXTRA*` are in-stage story
  dialogue and callouts; single playback entry point `xa_ini` at `0x80026B40` (table `0x04BCD4`). Helpers: `tools/arc.py`,
  `tim.py`, `tbl.py`, `extract.py`, `transcribe.py`, `survey.py`, `movies.py`, `sjis_strings.py`, `mips.py`. `build/`,
  `work/ex/d1..d4`, `work/survey/`, `work/states/`, `work/str/`, `work/xa/`, `work/whisper-venv/` are rebuildable.
- **Next:** phase 5: engine spike and marker build (decide font/half-width hook for BIOS `Krom2RawAdd`, decide
  runtime vs burned subtitles for STR movies and XA dialogue per D11, build marker build, measure all boxes in-game
  with `boxes.py` and `docs/boxes.tsv`, run `jp_left.py` on marker build). Set the phase-5 check.
- **Later:** subtitle method (phase 5, `movies.md`). For phase 8 graphics coverage: boss name cards appear late in
  a stage, and the tutorial (`RL111`) and movie library need their entry point found (`flow.md`).
- **Open bugs:** none.
- **Waiting on the user:** (not blocking) physical keyboard input in the PCSX-Redux window is unconfirmed: keys posted
  to the unfocused window did not register, and taking focus unattended was avoided. Start
  `tools/pcsx/pcsx-redux.exe -portable`, load a disc and press Enter at the title to confirm.
  (not blocking) Movie subtitles may mean re-encoded footage in the patch (`docs/re/movies.md`); the default is to
  try run-time subtitles first.
