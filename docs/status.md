# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 4. Extract (not started). Phases 0-3 passed 2026-12-25. Last build: `build/geppyx_en_disc1..4.bin/.cue` (identity, SHA-1 verified).
- **Done:** recon in `docs/re/` (index `docs/re/README.md`; game flow and warps `flow.md`). Debug tool:
  `tools/debug/regen.py` reaches 84 scenes on the four discs from a cold boot (every stage in every mode, endings,
  menus, save/load, library, game over) and loads a save the game wrote; `--var STRING=N` on scene `card_confirm` is
  the string viewer for the card messages. Identity build: `tools/build.py` (calls `check_rom.py` first, extracts
  missing `work/ex/dN` trees with relative paths, rebuilds all 4 discs in parallel with `mkpsxiso`), `tools/arc.py`
  `unpack`/`pack` verified byte-identical on all 426 `.BIN` resource archives, and `tests/test_identity.py` checks
  all 4 discs and all 426 archives (passes in `tools/check.py` in ~5.5 s). Helpers: `tools/arc.py`, `tim.py`,
  `survey.py`, `movies.py`, `sjis_strings.py`, `mips.py`. `build/`, `work/ex/d1..d4`, `work/survey/`, `work/states/`
  are rebuildable.
- **Next:** phase 4: extract text to `script/` with `tbl/` codec and roundtrip/coverage tests; add a TIZ compressor
  in `tools/tim.py` (roundtrip-tested on all 1715 unique images); `faster-whisper` for movie transcripts (`movies.md`);
  inspect XA voice lines (D11). Set the phase-4 check.
- **Later:** subtitle method (phase 5, `movies.md`). For phase 8 graphics coverage: boss name cards appear late in
  a stage, and the tutorial (`RL111`) and movie library need their entry point found (`flow.md`).
- **Open bugs:** none.
- **Waiting on the user:** (not blocking) physical keyboard input in the PCSX-Redux window is unconfirmed: keys posted
  to the unfocused window did not register, and taking focus unattended was avoided. Start
  `tools/pcsx/pcsx-redux.exe -portable`, load a disc and press Enter at the title to confirm.
  (not blocking) Movie subtitles may mean re-encoded footage in the patch (`docs/re/movies.md`); the default is to
  try run-time subtitles first.
