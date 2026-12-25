# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 3. Identity build (not started). Phases 0-2 passed 2026-12-25. Last build: none yet.
- **Done:** recon in `docs/re/` (index `docs/re/README.md`; game flow and warps `flow.md`). Debug tool:
  `tools/debug/regen.py` reaches 84 scenes on the four discs from a cold boot (every stage in every mode, endings,
  menus, save/load, library, game over) and loads a save the game wrote; `--var STRING=N` on scene `card_confirm` is
  the string viewer for the card messages. Helpers: `tools/arc.py`, `tim.py`, `survey.py`, `movies.py`,
  `sjis_strings.py`, `mips.py`. `work/ex/d1..d4`, `work/survey/`, `work/states/` are rebuildable.
- **Next:** phase 3: `tools/build.py` (check_rom first; dumpsxiso tree + mkpsxiso) with a test that the four rebuilt
  discs are byte-identical; add `tests/`. Set the phase-3 check.
- **Later:** a TIZ compressor (phase 3/4); `faster-whisper` for movie transcripts (phase 4); subtitle method (phase 5,
  `movies.md`). For phase 8 graphics coverage: boss name cards appear late in a stage, and the tutorial (`RL111`) and
  movie library need their entry point found (`flow.md`).
- **Open bugs:** none.
- **Waiting on the user:** (not blocking) physical keyboard input in the PCSX-Redux window is unconfirmed: keys posted
  to the unfocused window did not register, and taking focus unattended was avoided. Start
  `tools/pcsx/pcsx-redux.exe -portable`, load a disc and press Enter at the title to confirm.
  (not blocking) Movie subtitles may mean re-encoded footage in the patch (`docs/re/movies.md`); the default is to
  try run-time subtitles first.
