# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 9. Done: 1.0 published 2026-12-27 (repo public, release `v1.0`; D22).
- **Human QA:** closed by the owner 2026-12-26 ("all good"). One report, 002, fixed and in 1.0 (`docs/bugs.md`); the
  records are in `work/qa/human/`.
- **Release 1.0:** `release/GeppyX_EN_v1.0.zip` (not in git; four xdelta patches and README, SHA-1
  `dab647fcc86bc15a7a1aecab851395c633f0aee7`, the same file as on GitHub), built by
  `python -X utf8 tools/release.py --version 1.0 --force` (about 35 minutes, 5 a disc to encode). If a patch step dies
  with exit code 1 and no message, another project's harness ended it for memory: run that disc again. Agent playtests of
  every chapter are in `docs/bugs.md`, all fixed or ruled.
- **Cleaned 2026-12-27** (`tools/clean.py --yes`): `build/`, most of `work/` and the emulators in `tools/` are gone.
  Before new work: `fetch_emu.py` for each tool under Paths in `AGENTS.md`, `python -X utf8 tools/build.py`, then
  `tools/debug/regen.py`. A new release needs a fresh tour.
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
- **Everything is in English and reviewed:** 2141 subtitle cues (`script/movies.tsv`, `script/voices.tsv`), the memory card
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
- **Phase 8** (passed again on the release build; a rebuild that changes the discs needs the tour again):
  `python -X utf8 tools/phase8.py`: smoke; every tour run younger than the build; every subtitle drawn
  (`textcover.py`); every redrawn picture seen (`tools/pictures.py`, with `docs/pictures-shown.tsv` for the ones found by
  eye and `docs/pictures-unseen.tsv` for the 39 the game never shows: tutorial, two old eyecatch sets, unused cards);
  card messages centred; the review agent's verdict on every sheet.
  After a change: `tools/build.py`, then `tools/tour.py stages|movies|voices|library|screens|cards` (one at a time,
  4 emulators, about 40 minutes in all; never `pictures.py` while a tour runs), `tools/phase8.py --sheets`, and the review:
  `vqa.py antigravity:gemini-4-neon-high work/qa/chunks/*.txt --verdicts work/qa/verdicts --brief docs/visual-qa-brief.md
  --glossary glossary.md --batch 6 --jobs 5` (`$SKILL/scripts`; no `--jp`: 24 small tiles an image gave a hundred false
  findings), without Orca's `ORCA_PANE_KEY`, `ORCA_AGENT_HOOK_PORT`
  and `ORCA_AGENT_HOOK_TOKEN` in the environment. Sheets whose pixels did not change keep their verdict.
  An `issue` that turns out to be no bug gets a line in the brief, then `tools/rereview.py --drop` puts the sheet before
  the reviewer again; never write the `ok` by hand.
  The tour plays all 43 chapters: chapters 5-8 once for each pilot who may have died in chapter 4 (`lost0`-`lost2`: the
  story branches there), The Star Geppys (`star`), the EX and R-64 modes, the movie version (`usa`, a boss rush).
  Found and fixed in it: captions missing or over a label, card texts off centre, and the Go-Zakkyun card, whose two lines
  the game shows one after the other (`halves` in `gfx.py`). The review found the songs' subtitles up to 1.4 s ahead of
  the burned-in lyrics (now timed to them), lines over the endings' staff credits, "The End" and the flavours in the
  commercials without English, and library lines cut or touching the frame.
- **Not checked by ear:** laughs without a cue in `PROLOGS` (25.5-27.6 s) and `DEV1` (3-6 s, 41-46 s); `aec941fab194`
  (disc 4, before the last battle), whose transcript was once invented; the speakers marked `?` in `script/speakers.tsv`
  (187 cues, `FINALE3S` 47-54 first). An agent can't listen: worth a look by a player who knows Japanese.
- **When memory is short:** `JOBS=2 python -X utf8 tools/build.py` (other projects' runs share this machine).
- **Next:** nothing planned. Player reports go through GitHub issues.
- **Open bugs:** none.
- **Waiting on the user:** (not blocking) physical keyboard input in the PCSX-Redux window is unconfirmed: keys posted
  to the unfocused window did not register, and taking focus unattended was avoided. Start
  `tools/pcsx/pcsx-redux.exe -portable`, load a disc and press Enter at the title to confirm.
