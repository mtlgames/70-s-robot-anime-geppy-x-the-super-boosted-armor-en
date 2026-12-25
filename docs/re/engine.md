# English engine

Source `asm/eng.asm`, assembled by `tools/engine.py`, put on the discs by `tools/build.py`. RAM = 0x8000F800 + offset
in the executable (identical on the four discs). `$gp` = 0x80078610. No footage is re-encoded and no file moves.

| Hook | What it does |
|---|---|
| 0x8001F808 | every module load also loads `\ENG.BIN` to 0x801F6C00 (stub in the dead debug menu, 0x8001575C) |
| 0x80028A54 | card row drawer: a byte 0x20-0x7E is one half-width ASCII character of the game's own font |
| 0x80019D0C | movie frame fetched: read the cue behind the frame's data |
| 0x8001994C | movie strip upload (16x240, 24 bit): draw the cue into the strip first |
| 0x80015000, 0x8001573C | stage drawing: add the voice cue on top of the ordering table |

## Memory
- ENG.BIN 0x801F6C00, at most 0x801FB800; buffers to 0x801FCE00. Free in 84 savestates: 0x801F6B60 (end of the largest
  module) to 0x801FDB98 (deepest stack). `tools/debug/voices.py` checks on every run that nothing writes there.
- 0x80078B90-0x8008C4F8 looks free but is the double packet buffer.
- VRAM for the stage line: x 272, y 482 (48x18 words) and y 501 (48x9), unused in 66 stage dumps and by every TIM.
- `\ENG.BIN` (10 sectors, fixed) sits in front of `CDEND.DAT`, 32 MiB of zeros that ends every disc and shrinks by as
  much. mkpsxiso recomputes EDC/ECC of edited movie sectors (checked by sampling: 192 sectors, 0 bad).

## Movie cues
`script/movies.tsv`. Each frame's data ends before its last sector does; the gap (zeros in all 143 files, 360 bytes
or more in 90% of frames) carries `u32 0x53425547, u32 cue id (0 = clear), text`. `tools/subs.py embed` writes it and
reports cues that too few frames can carry. Player 0x80019260, state 0x800924D0, 15 fps.

## Voice cues
`script/voices.tsv`, by sound digest; `script/voice_slots.tsv` maps file and channel to the digest. Track table
0x8005B738: 188 x {u32 file, s16 channel, u8, u8, u16 sectors, u16}, file names 0x8005B4D4. play(track, loop) =
0x8001A434. Track playing `0xC($gp)`, on `0x27A`, length `0x278`, sectors left `0x26C`; 150 sectors a second.
ENG.BIN holds only the tracks on its disc, byte-pair compressed (`pack_texts` / `expand`). Limit about 14 KB a disc.

## Text on the card screens
0x80021B20(row, string) draws a 256x15 row from the 8x15 font at 0x4E19C in the file (278 glyphs, ordered by the
full-width code table at 0x327C; the first 94 are ASCII, but `\` is a yen sign and `~` an overline). `@` is a control
character there. Characters outside the table (kanji) come from the BIOS font (0x80028E30 -> 0x80054BC4).
- Messages move into the dead debug menu's strings (0x2090) and their own old space (0x2CA4).
- Rows of the save list (0x800251A8) are copied to 32-byte buffers; the game writes two-byte digits into them at fixed
  offsets, which `ROWS` in `tools/engine.py` moves to the `{tags}` of the English.
- Card titles (0x8002328C) are 30 full-width characters, handled the same way (`TITLES`).
- Mode numbers: 0 Geppy-X and XX, 1 Star Geppies, 2 Atlanger, 3 W. John, 4 Q. Fairy, 5 R-64, 7 movie (6 unused).
  Episode shown = (n + 1) / 2 + 1; n = 15 means cleared; modes 2-4 add 0x10 and mode 5 adds 0x20.

## Seeing it
    python -X utf8 tools/build.py --marker          # every text names itself: build/marker
    python -X utf8 tools/debug/cards.py             # all 26 messages, every kind of save, titles read from the card
    python -X utf8 tools/debug/voices.py [scene...] # voice cues in the stages, movie cues with --var NOSKIP=1
