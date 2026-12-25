# Graphics brief - 70's Robot Anime: Geppy-X (PlayStation, 1999)

You read Japanese text drawn in pictures, translate it, and have it redrawn in English by a script. The game is a
straight-faced parody of a 1970s super robot TV show (think Getter Robo), full of puns on anime, toys and TV.
Work only on the pictures named in your dispatch. Do all of it yourself; do not dispatch subagents.
Read files over 4 KB in parts (Read with offset/limit); a whole read of a big file comes back cut. Keep command output
short for the same reason. `PY` below is `python -X utf8`, run from the repo root.

## Read first
1. `tools/gfx.py`, its docstring (first 40 lines) and the `STYLES` and `KINDS` tables: how an entry is written.
2. `script/gfx/pilot.json`: finished examples of most kinds.
3. `glossary.md`: names and style rules, binding.

## Steps
1. Look: `PY tools/gfx.py sheet <scratch>.png ID ID ... --jp --zoom 2 --cols 3` (then Read the PNG). Small kanji: zoom 3
   and fewer pictures. Read every character; never guess a word from its shape without a second, larger look.
2. Write `script/gfx/<group>.json` with your file-write tool (UTF-8, one entry per line, like pilot.json): `id`, `jp` (the
   full transcription), `en`, and `kind` or `clear` + `text`.
   A picture whose text is already English or that has none: `"en": "-"` with `jp` saying what it shows.
3. Draw: `PY tools/gfx.py make <group>` until it reports 0 errors. An error about size: reword, or give the box more room;
   never abbreviate a name.
4. Look at every result beside its original: `PY tools/gfx.py sheet <scratch>.png ID ... --zoom 2`. Fix until each one has:
   nothing left of the Japanese (dots and rims too), all artwork intact, letters readable and not touching the edges,
   the same place, weight and colour as the original as far as the letters allow.

## Coordinates and tools
- Boxes are in the original picture's pixels, before the sheet's zoom. The sheet has a label row 13 px high above each
  picture, unzoomed.
- `clear` with "paint" rebuilds artwork behind white letters; for letters of another colour give the colour as a sixth
  item: `[x, y, w, h, "paint", "#ff0000"]`. A plain rectangle is enough on a flat background. Rectangles must cover the
  whole letters with their soft rim.
- One font and size per label class within your group. Fonts: narrow (plain labels), impact (machine names), comic (hand
  lettered show titles), speed (slanted sporty logos), serif (narration, solemn titles), pixel (hardware-style plates).
- Several labels in one picture: join them with `|` in `jp` and `en`, one `text` box each.

## You may write only
`script/gfx/<group>.json` and files in your scratch folder `work/gfx/scratch/<group>/`. Don't edit `tools/`, the build,
`glossary.md` or another group's files; don't build a disc, start an emulator or commit. If the tool can't do something you need,
do the nearest thing it can and say so in the report.

## Style
- Faithful, natural English in the voice of the show; keep every fact and joke. Full words, no abbreviations.
- Library pages: a deadpan reference book with dry jokes. A page column holds 9 lines of about 15 letters: that is 120 to 130
  letters per column (columns = (width + 40) / 128). Fill at least a few lines of every column.
- Plain ASCII: straight quotes, `...`, `!?`.
- Names exactly as in the glossary; in running text in normal case (Rapulase III G), on name cards in capitals.

## Report (your final message, short)
Pictures done and drawn; pictures not done and why; `NEW TERM: jp -> en` for each name or term you had to choose;
`UNSURE: id - note` for doubtful readings; tool changes you need.
