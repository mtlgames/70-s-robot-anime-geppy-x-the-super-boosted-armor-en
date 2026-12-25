# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check (not started). Phases 0-6 passed 2026-12-25.
- **Everything is in English and reviewed:** 2142 subtitle cues (`script/movies.tsv`, `script/voices.tsv`), the memory card
  texts, about 620 pictures (`script/gfx/*.json`, drawn by `tools/gfx.py`, whose docstring is the manual). One command
  proves it: `python -X utf8 tools/phase6.py` (text lint, cue widths and space, every surveyed picture has an entry and
  draws, every chapter has a current story verdict). `tools/build.py` puts all of it on the discs; all four build and boot.
- **Changing a text:** rows `id<TAB>English` in a file under `work/tl/`, then `tools/batches.py fix FILE --since none`; a
  picture also needs `tools/gfx.py make ID`. A changed chapter loses its story verdict: `tools/review.py story` reviews
  only those again (about 5 minutes a chapter, 4 at a time).
- **Where the cues come from:** the Japanese is speech recognition (`tools/recue.py`), corrected where it misled;
  `tools/gapscan.py` listened to every gap between cues. `script/speakers.tsv` says who speaks. A `-` cue is left out on
  purpose (songs during play, invented text, shouts in passing). Times of cues over loud music are rough: watch them in QA.
- **Seeing it:** `tools/debug/cards.py` (card messages), `tools/debug/voices.py` (cues in stages), `emu.py` with
  `tools/debug/warp.lua` and `--var NOSKIP=1` (crawl, opening, story scenes; scene names in `tools/debug/scenes_d*.tsv`),
  `tools/debug/regen.py` (84 scenes).
- **Next:** phase 7: a check that the build writes nothing outside the allowed files and ranges, `docs/polish.md` (8 small
  picture blemishes are open), then phase 8.
- **Not yet seen in the game (phase 8):** disc change screens (`BG_B_090`-`093`, `600`), the TV apology (`EYE_K_793`/`794`),
  cast tag `EYE_K_908`, the film cards and pages of the library, boss name cards (late in a stage), the tutorial (`RL111`).
  `flow.md` has what is known about their entry points.
- **Open bugs:** none.
- **Waiting on the user:** (not blocking) physical keyboard input in the PCSX-Redux window is unconfirmed: keys posted
  to the unfocused window did not register, and taking focus unattended was avoided. Start
  `tools/pcsx/pcsx-redux.exe -portable`, load a disc and press Enter at the title to confirm.
