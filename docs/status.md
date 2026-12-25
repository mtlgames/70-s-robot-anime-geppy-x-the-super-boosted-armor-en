# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool (not started). Phases 0 (setup) and 1 (research and recon) passed 2026-12-25. Last build: none yet.
- **Done:** discs unpacked, containers, TIZ compression, text, graphics and movies recorded in `docs/re/` (index:
  `docs/re/README.md`). Tools: `tools/arc.py`, `tools/tim.py`, `tools/survey.py`, `tools/movies.py`,
  `tools/sjis_strings.py`. `work/ex/d1..d4` (dumpsxiso output) and `work/survey/`, `work/str/` are rebuildable.
- **Scope in short:** almost no font text (memory card messages and save titles, Shift-JIS in the EXE); about 700
  images with Japanese, the largest set 164 library description pages; 133 movies (73 minutes), many voiced; a 2026
  official English remaster gives the name spellings.
- **Next:** phase 2. The EXE still holds a stage-select and player-select debug menu (strings at 0x2090, handler
  code from 0x11CEC): find how to enter it (a flag or branch), then add warps for the screens in `graphics.md`
  (library, story crawls, tutorial, boss cards, endings). Write `tools/debug/scenes.tsv` and set the phase-2 check.
- **Later:** a TIZ compressor (phase 3/4); `faster-whisper` for movie transcripts (phase 4); subtitle method
  (phase 5, `movies.md`).
- **Open bugs:** none.
- **Waiting on the user:** (not blocking) physical keyboard input in the PCSX-Redux window is unconfirmed: keys posted to the unfocused window did not register, and taking focus on the desktop unattended was avoided. The default bindings are present (Start = Enter, Cross = X, Circle = D). Start `tools/pcsx/pcsx-redux.exe -portable`, load a disc and press Enter at the title to confirm.
  (not blocking) Movie subtitles may mean re-encoded footage in the patch (`docs/re/movies.md`); the default is to
  try run-time subtitles first.
