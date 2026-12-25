# Font text

The game has almost no font text: nearly everything Japanese is drawn in pictures (`graphics.md`) or spoken
(`movies.md`). The only strings are in `SLPS_019.95`, **Shift-JIS (cp932), NUL terminated, `\n` as line break**
(verified: decoded). No custom table and no control codes; `tbl/` is not needed.

List them with `python -X utf8 tools/sjis_strings.py work/ex/d1/SLPS_019.95 --ascii`.

## Pointers (verified for the samples listed)
No pointer tables: each string is addressed by a `lui` + `addiu` pair in code (RAM = 0x80010000 + offset - 0x800).
Samples: 0x2090 from 0x11CEC, 0x2794 from 0x13BD8, 0x2CA4 from 0x16628, 0x2ED0 from 0x168B4/0x16A90/0x16B18.
The one pointer word seen is 0x68ED0 -> the full-width character list at 0x327C.

## Text ranges (file offsets)
| Range | Content | Player sees it? |
|---|---|---|
| 0x2090-0x2680 | Leftover debug menu: stage select (all stages, EX, R-64, USA), player select | No (debug; candidate for the phase-2 debug tool) |
| 0x2794-0x2CA3 | Save titles `ゲッＰＸ．00 ... 第 話 ルートA` (memory card file names, per mode) | Yes, in the console's memory card manager (guess: not yet seen) |
| 0x2CA4-0x3010 | Memory card messages and yes/no prompts (`⇒` marks the choice) | Yes |

## Font
`Krom2RawAdd` (BIOS B0:51, stub at 0x80057164) is called from 0x80054C04, 0x80054C24, 0x80054C54. So font text is
drawn with the BIOS kanji font (guess until hooked in the emulator, phase 5). The BIOS has full-width Latin, so
English fits without a new font, at 16 dots a letter; half-width needs a small hook (platform-ps1.md §Text).
Save titles must stay full-width Shift-JIS, at most 32 characters.

## Free space (candidates, unverified)
Zero runs in the EXE: 0x4F318 (1056 bytes, RAM 0x8005EB18), 0x4FCF5 (4203 bytes, RAM 0x8005F4F5).
Trap-fill and tour before using either (they may be BSS-like data).
