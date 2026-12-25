# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release. The `fonts/*-OFL.txt` files are the licences. All
`.ttf` files are from github.com/google/fonts (`ofl/<name>`), fetched 2026-12-25, SIL Open Font License 1.1, unmodified.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for (`tools/gfx.py` name) | Changes made |
|---|---|---|---|---|---|
| (none: `tools/subfont.py` reads the player's own disc at build time) | the game's 8x15 font, executable 0x4E19C | the game's | as a modification of the game: the glyphs end up in ENG.BIN, derived from the original | subtitles | made bold and proportional, one row dropped |
| `fonts/ArchivoNarrow-wght.ttf` | ofl/archivonarrow | OFL 1.1 | yes | plain labels, library pages, places (`narrow`) | none |
| `fonts/Anton-Regular.ttf` | ofl/anton | OFL 1.1 | yes | machine names (`impact`) | none |
| `fonts/Bangers-Regular.ttf` | ofl/bangers | OFL 1.1 | yes | show titles (`comic`) | none |
| `fonts/RacingSansOne-Regular.ttf` | ofl/racingsansone | OFL 1.1 | yes | slanted logos (`speed`) | none |
| `fonts/Gelasio-wght.ttf` | ofl/gelasio | OFL 1.1 | yes | narration crawls (`serif`) | none |
| `fonts/Jersey10-Regular.ttf` | ofl/jersey10 | OFL 1.1 | yes | hardware-style plates (`pixel`) | none |
