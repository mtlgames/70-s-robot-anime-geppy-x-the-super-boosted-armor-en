# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check (not started). Phases 0-6 passed 2026-12-26.
- **Everything is in English and reviewed:** 2136 subtitle cues (`script/movies.tsv`, `script/voices.tsv`), the memory card
  texts, about 620 pictures (`script/gfx/*.json`, drawn by `tools/gfx.py`, whose docstring is the manual). One command
  proves it: `python -X utf8 tools/phase6.py` (text lint, cue widths and space, every surveyed picture has an entry and
  draws, every chapter has a current story verdict). `tools/build.py` puts all of it on the discs; all four build and boot.
- **Changing a text:** rows `id<TAB>English` in a file under `work/tl/`, then `tools/batches.py fix FILE --since none`; a
  picture also needs `tools/gfx.py make ID`. A changed chapter loses its story verdict: `tools/review.py story` reviews
  only those again (about 5 minutes a chapter, 4 at a time). The story pass ran three rounds: chapters 4 and 12 ended on the
  reviewer's `ok`, the other twelve on `fixed`: their last findings were applied or ruled on (`docs/polish.md`) and that
  last wording was not reviewed again. The verdicts are in `work/` (not in git), so a fresh clone must run the pass again.
- **Where the cues come from:** the Japanese is speech recognition (`tools/recue.py`), corrected where it misled;
  `tools/gapscan.py` listened to every gap between cues. `script/speakers.tsv` says who speaks. A `-` cue is left out on
  purpose (songs during play, invented text, shouts in passing). Times of cues over loud music are rough: watch them in QA.
- **Seeing it:** `tools/debug/cards.py` (card messages), `tools/debug/voices.py` (cues in stages), `emu.py` with
  `tools/debug/warp.lua` and `--var NOSKIP=1` (crawl, opening, story scenes; scene names in `tools/debug/scenes_d*.tsv`),
  `tools/debug/regen.py` (84 scenes).
- **Next:** phase 7: a check that the build writes nothing outside the allowed files and ranges, `docs/polish.md` (8 small
  picture blemishes are open), then phase 8.
- **Listen to in phase 8:** laughs without a cue in `PROLOGS` (25.5-27.6 s) and `DEV1` (3-6 s, 41-46 s); `aec941fab194`
  (disc 4, before the last battle), subtitled last, after its transcript turned out to be invented.
- **Not yet seen in the game (phase 8):** disc change screens (`BG_B_090`-`093`, `600`), the TV apology (`EYE_K_793`/`794`),
  cast tag `EYE_K_908`, the film cards and pages of the library, boss name cards (late in a stage), the tutorial (`RL111`).
  `flow.md` has what is known about their entry points.
- **Open bugs:** none.
- **Waiting on the user:** (not blocking) physical keyboard input in the PCSX-Redux window is unconfirmed: keys posted
  to the unfocused window did not register, and taking focus unattended was avoided. Start
  `tools/pcsx/pcsx-redux.exe -portable`, load a disc and press Enter at the title to confirm.
