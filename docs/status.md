# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 6. Translate (not started). Phases 0-5 passed 2026-12-25.
- **Engine (phase 5, `docs/re/engine.md`):** subtitles are drawn at run time over untouched footage, in movies and in
  stages; card screens take one-byte English. `tools/build.py` builds the English discs to `build/`, `--marker` to
  `build/marker`, `--verify` the byte-identical originals to `build/identity`. A string with an empty `en` keeps its
  Japanese; a cue with an empty `en` draws nothing. Module loads and movies take the same time as on the original.
- **Where the text is:**
  - `script/movies.tsv` (696 cues), `script/voices.tsv` (1275 cues, by sound digest): fill `en`; `|` breaks the line,
    `^` puts it at the top (use it over burned-in lyrics and credits), `-` = left out on purpose (mishearings by the
    speech recogniser, songs in a stage, D13). `jp` comes from the recogniser: correct it by context. 304 px a line
    (about 46 letters), 2 lines: `python -X utf8 tools/subs.py check`. Voice cues share about 14 KB a disc.
  - `script/memory_card.json` (31 rows, 29 cells), `script/save_titles.json`, `script/save_parts.json`: rules and
    `{tags}` in `tools/engine.py`; the build refuses what doesn't fit.
  - Pictures: about 560 images, `docs/re/graphics.md`. This is most of the work and has no import path yet:
    `tools/tim.py` packs an image and `tools/arc.py` an archive, but `tools/build.py` doesn't stage archives.
- **Seeing it:** `tools/debug/cards.py` (all card messages and kinds of save), `tools/debug/voices.py` (cues in stages,
  `--var NOSKIP=1` for movies, checks that nothing overwrites the engine), `tools/debug/regen.py --dir build/marker`
  (84 scenes), `tools/width_gate.py [--marker]`.
- **Next:** phase 6: `docs/translator-brief.md` and `docs/reviewer-brief.md` from the skill's templates,
  `tools/batches.py` over the cue files and JSON, `docs/synopsis.md`, terms pass; picture import in `tools/build.py`,
  a typesetting tool and `docs/graphics-brief.md`, then text and pictures side by side.
- **Later (phase 8):** boss name cards appear late in a stage, and the tutorial (`RL111`) and movie library need their
  entry point found (`flow.md`).
- **Open bugs:** none.
- **Waiting on the user:** (not blocking) physical keyboard input in the PCSX-Redux window is unconfirmed: keys posted
  to the unfocused window did not register, and taking focus unattended was avoided. Start
  `tools/pcsx/pcsx-redux.exe -portable`, load a disc and press Enter at the title to confirm.
