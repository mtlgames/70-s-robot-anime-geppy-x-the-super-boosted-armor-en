# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| (none: `tools/subfont.py` reads the player's own disc at build time) | the game's 8x15 font, executable 0x4E19C | the game's | as a modification of the game: the glyphs end up in ENG.BIN, derived from the original | subtitles | made bold and proportional, one row dropped |
