# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon (not started). Phase 0 (setup) passed 2026-12-25. Last build: none yet.
- **Done:** repo wired (hooks, `rom.sha1` for 4 discs, `tools/check.py`, `tools/smoke.py`, `tools/setup_check.py`), tools fetched, and all 4 original discs pass `emu.py --selfcheck --frames 1900` (boot, injected input, Lua) with the SCPH-5500 BIOS.
- **Seen so far (cold boots, no input):**
  - Disc 1 plays logos and an opening movie from frame ~1500, including large ゲッ... katakana title text inside the movie.
  - Disc 2 goes straight to the title screen by frame 1500, then a "HISCORE RANKING" attract screen. Both are already in English. Contact sheets for all discs: `work/qa/long1..4/` (discs 3-4 not looked at yet).
- **Next:** phase 1. Unpack the 4 discs with dumpsxiso (relative `-x` paths, all four at once), compare which files are shared between discs, then find the text encoding, archives, movies (voiced FMV needs English subtitles) and graphics text; record it in `docs/re/`. Look for an earlier patch and official English names. Set the register lines in `glossary.md` and the remaining README placeholders.
- **Open bugs:** none.
- **Waiting on the user:** (not blocking) physical keyboard input in the PCSX-Redux window is unconfirmed: keys posted to the unfocused window did not register, and taking focus on the desktop unattended was avoided. The default bindings are present (Start = Enter, Cross = X, Circle = D). Start `tools/pcsx/pcsx-redux.exe -portable`, load a disc and press Enter at the title to confirm.
