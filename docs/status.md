# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 8. QA in the emulator (not started). Phases 0-7 passed 2026-12-26.
- **Phase 7:** `python -X utf8 tools/phase7.py` (phase 6, tests, build, `tools/romcheck.py`, `docs/polish.md` ticked).
  `romcheck.py` compares the built images with the dumps sector by sector: nothing outside the allowed places changes and
  no file moves. It found that redrawn archives came out shorter and pulled later files forward; they are now padded to
  their old length (`gfx.py stage_files`). Two new ways to clear lettering in a picture: `synth` (patches over textured
  art) and `radial` (a lens flare), both in the `gfx.py` docstring.
  The phase 7 review (2026-12-26) failed on two Important points, both fixed: `check.py` now runs `batches.py lint` and
  `width_gate.py` (`phase7.py` the gate too), and `BG_B_310`/`345`/`347` are redrawn clean (new in `gfx.py`: a synth
  `avoid` rectangle, a `poly` that copies art with `@dx,dy`). Its five Minors are open and do not block: `romcheck.py`
  trusts staged files and misses unwritten movies; `engine.py`/`extract.py` do not assert original bytes before
  patching; card texts allow `\ ~ @`; `EYE_K_907`'s short name is not in D17 (settle with the card order, phase 8);
  `gfx.py` does not pin Pillow's layout engine.
- **Everything is in English and reviewed:** 2136 subtitle cues (`script/movies.tsv`, `script/voices.tsv`), the memory card
  texts, about 620 pictures (`script/gfx/*.json`, drawn by `tools/gfx.py`, whose docstring is the manual). One command
  proves it: `python -X utf8 tools/phase6.py` (text lint; the real cues placed in every movie and in ENG.BIN on each disc;
  every surveyed picture has an entry and draws; drawings that may show old strokes or spill over their sign were looked
  at, `docs/gfx-seen.tsv`; every chapter has a current story verdict). `tools/build.py` puts all of it on the discs.
- **Changing a text:** rows `id<TAB>English` in a file under `work/tl/`, then `tools/batches.py fix FILE --since none`; a
  picture also needs `tools/gfx.py make ID`, and `tools/gfx.py strays` names it if it must be looked at again. A changed
  chapter loses its story verdict: `tools/review.py story` reviews only those again (1-5 minutes a chapter, 4 at a time).
  All 14 chapters stand on the independent reviewer's own `ok` for the wording as it is now. Never write a verdict by
  hand: the gate remembers it in `work/qa/story/manifest.tsv.ok` even after the file is deleted. Ticking a Minor in
  `docs/polish.md` that changes text means reviewing that chapter again. The verdicts are in `work/` (not in git), so a
  fresh clone must run the pass again.
- **Where the cues come from:** the Japanese is speech recognition (`tools/recue.py`), corrected where it misled;
  `tools/gapscan.py` listened to every gap between cues. `script/speakers.tsv` says who speaks. A `-` cue is left out on
  purpose (songs during play, invented text, shouts in passing). Times of cues over loud music are rough: watch them in QA.
- **Seeing it:** `tools/debug/cards.py` (card messages), `tools/debug/voices.py` (cues in stages), `emu.py` with
  `tools/debug/warp.lua` and `--var NOSKIP=1` (crawl, opening, story scenes; scene names in `tools/debug/scenes_d*.tsv`),
  `tools/debug/regen.py` (84 scenes).
- **Next:** phase 8: smoke, tours of every changed scene with contact sheets, visual-QA verdicts by the review agent,
  every graphics-text row checked in a cold-boot shot. Check there that the card before `EYE_K_907` is the Type 64 Robot.
  A story round after a text fix brings new Minors into `docs/polish.md`: phase 9 wants them ticked.
- **Listen to in phase 8:** laughs without a cue in `PROLOGS` (25.5-27.6 s) and `DEV1` (3-6 s, 41-46 s); `aec941fab194`
  (disc 4, before the last battle), subtitled last, after its transcript turned out to be invented; the speakers marked
  `?` in `script/speakers.tsv` (187 cues, `FINALE3S` 47-54 first): nobody has confirmed them by ear, so the marks stay.
- **Not yet seen in the game (phase 8):** disc change screens (`BG_B_090`-`093`, `600`), the TV apology (`EYE_K_793`/`794`),
  cast tag `EYE_K_908`, the film cards and pages of the library, boss name cards (late in a stage), the tutorial (`RL111`).
  `flow.md` has what is known about their entry points.
- **Open bugs:** none.
- **Waiting on the user:** (not blocking) physical keyboard input in the PCSX-Redux window is unconfirmed: keys posted
  to the unfocused window did not register, and taking focus unattended was avoided. Start
  `tools/pcsx/pcsx-redux.exe -portable`, load a disc and press Enter at the title to confirm.
