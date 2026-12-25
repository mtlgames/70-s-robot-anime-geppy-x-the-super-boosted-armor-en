# Font text

The game has almost no font text: nearly everything Japanese is drawn in pictures (`graphics.md`) or spoken
(`movies.md`). The only strings are in `SLPS_019.95`, **Shift-JIS (cp932), NUL terminated, `\n` as line break**
(verified: decoded). Extracted to `script/*.json` by `python -X utf8 tools/extract.py` using `tbl/jp.tbl`
(`tools/tbl.py`), with full byte-exact roundtrip, coverage and `lui`/`addiu` reference checks in `tests/test_extract.py`.

List them with `python -X utf8 tools/sjis_strings.py work/ex/d1/SLPS_019.95 --ascii`.

## Pointers (verified)
No pointer tables: each string is addressed by a `lui` + `addiu` pair in code (RAM = 0x80010000 + offset - 0x800).
All references into the text ranges below resolve to extracted entry starts (`tests/test_extract.py`).
The one pointer word seen is 0x68ED0 -> the full-width character list at 0x327C..0x34A8 (non-text table).
`0x2688..0x2787` is a 64-entry jump table, not text; `0x2788` (`<GPX %02d>`) and `0x29F8` (`<GPX ??>`) are ASCII
memory card filename format/fallback tags marked `status: "data"`.

## Text ranges (file offsets)
| Range | Script file | Entries | Content | Player sees it? |
|---|---|---|---|---|
| 0x002090-0x002684 | `script/debug_menu.json` | 70 | Leftover debug menu: stage select (all stages, EX, R-64, USA), player select | No (`status: "skip"`) |
| 0x002788-0x002CA4 | `script/save_titles.json` | 38 (2 data) | Save titles `ゲッＰＸ．００ ... 第 話 ... 図鑑 ％` and save-list templates (60B/30B fixed buffers, patched in-place by `memcpy` offsets) | Yes (memory card manager & save/load screen) |
| 0x002CA4-0x003010 | `script/memory_card.json` | 31 | Memory card messages and yes/no prompts (`⇒` marks the choice), switch `0x80025DCC(id 0..25)` (jump table `0x3050`; IDs 6 and 21 are empty) | Yes |
| 0x068E88-0x068EAC | `script/save_parts.json` | 6 | Save builder fragments in data section (`クリア`, `７`, `ゲッＰＸ`, `Ａ`, `Ｂ`, `Ｃ`) copied into save titles via `memcpy` | Yes |

## Encoding notes
`tbl/jp.tbl` maps ASCII (`20=\s` for ASCII space), `00={end}`, `0A={nl}`, and every 2-byte cp932 glyph present in
the extracted ranges (280 lines, collision-free). `8140` (full-width ideographic space `　`) is kept distinct from
ASCII space `20`; `815B` (`ー`) and `817C` (`－`) are kept distinct for exact roundtrip. Non-text EXE regions that
contain Shift-JIS-like bytes: `0x00327C..0x0034A8` (charset table), `0x04DF00..0x04F300` (1bpp bitmap font/sprites),
`0x057A00..0x057C00` (Sony library punctuation table). No real Japanese text exists in overlays, `.EVT`, `.DAT`,
`.ANM`, or `.MIM` files (verified by Shift-JIS/hiragana scan across all 4 discs).

## Font
`Krom2RawAdd` (BIOS B0:51, stub at 0x80057164) is called from 0x80054C04, 0x80054C24, 0x80054C54. So font text is
drawn with the BIOS kanji font (guess until hooked in the emulator, phase 5). The BIOS has full-width Latin, so
English fits without a new font, at 16 dots a letter; half-width needs a small hook (platform-ps1.md §Text).
Save titles must stay full-width Shift-JIS, at most 32 characters.

## Free space (candidates, unverified)
Zero runs in the EXE: 0x4F318 (1056 bytes, RAM 0x8005EB18), 0x4FCF5 (4203 bytes, RAM 0x8005F4F5).
Trap-fill and tour before using either (they may be BSS-like data).
