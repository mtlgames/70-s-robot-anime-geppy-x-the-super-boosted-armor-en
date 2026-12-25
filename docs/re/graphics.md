# Graphics text survey

Every unique TIM/TIZ on the four discs (1715) was rendered to contact sheets (`python -X utf8 tools/survey.py`
-> `work/survey/`, `index.tsv` maps `#number` to file and archive) and read by four read-only reviewers at thumbnail
size. Readings are not transcriptions: phase 6 transcribes each image at full size. Container: `docs/re/disc.md`.
Most text is white or solid lettering on black or transparent, so it can be typeset by script.

## Redraw list (file names inside the archives)
| Group | Files | Count | Content |
|---|---|---|---|
| Library descriptions | `BG\B_801..B_964` (KM8xx) | 164 | Prose pages, 88-600 x 142, vertical-column layout of horizontal lines: the biggest text body |
| Library name cards | `BG\B_601..B_726`, `B_758..B_764` | ~130 | Beast, mecha and machine names (128x213, each name split in two halves) |
| Movie library cards | `BG\B_655..B_658`, `B_673..B_675`, `B_727..B_757` | ~38 | Scene titles (`B_728` is already English) |
| Episode title cards | `BG\B_010, 021, 032, 040, 050, 062, 071` | 7 | 第一話.. with furigana |
| Act / operation titles | `BG\B_300..B_307`, `B_320..B_327` | 16 | ACT.1-8, 作戦1-8 |
| Mode title cards | `BG\B_308, 310, 328, 329, 332, 333, 340, 342, 345, 347` | 10 | Atlanger, R-64/R-74, Wild John, Queen Fairy |
| Logos ゲッP-X / XX | `BG\B_017..B_086`, `B_352, 355, 358`, `EYE\K_005` | ~25 | See D5: the official English logo exists on the title screen |
| Disc swap screen | `BG\B_090..B_093` | 4 | "Insert disc N", "wrong disc" |
| Misc UI | `BG\B_600` | 1 | "look forward to it", wrong disc, swap disc sprites |
| Option / config menus | `EYE\K_002, K_007` | 2 | Difficulty, controller settings etc. |
| Story crawl | `EYE\K_012, 013, K_034..K_047` | ~15 | Full-screen prose |
| Tutorial subtitles | `EYE\K_051..K_081` | 31 | Dr. Kureishi's voiced lines |
| Location cards, つづく, 完 | `EYE\K_101, 113, 118, 181, 201, 206, 209, 301, 485, 529, 598, 901, 906, 907, 920, 948` | 16+ | |
| Name and voice-actor tags | `EYE\K_121..K_583, K_749, K_908` | ~18 | "Name (CV: actor)" |
| In-scene signs and captions | `EYE\K_606, 700, 716, 717, 722, 723, 729, 751, 788, 793, 794, 820, 860, 868, 869, 960..992` | ~20 | Placards, monitors, TV apology, final episode card; 焼肉 headband |
| Stage location and boss name cards | `TIM\P_200..P_297` and shadow copies `P_300..P_397` (BOSS) | 71 + 71 | Name card + its drop shadow |
| Other sprites | `TIM\P_077` (ドカ), `P_512` (record this broadcast?), `P_575`, `P_775` (warnings) | 4 | |
| Energy gauge | `TIM\P_020` (エネルギー, 40x11 frame at 0,40) | 1 | Found by the phase 9 playtest; the first survey missed it. A second sweep of all 410 unlisted sprite sheets found nothing else |
| Now Loading pictures | `NOW\K_333, K_341` | 2 | Logo; devil-army poster with name tags. The rest are English |

Staff-roll art (`K_279/379` 心技体, `K_282` アオシマ, `K_295` 九魔) is company names and decoration.

## Check at full size in phase 6
`B_111`, `B_221` (tiny city signs), `K_342` (red seal), `P_530`, `P_750`, `P_751` (red glyphs), `K_430` (wall strips),
`K_723` (gate nameplate).

## Already English
Title logo and "PRESS START BUTTON", hiscore ranking, data save/load screens, most Now Loading art, several
end cards (`K_951`, `K_988`, `K_995`).

The American mode's stage cards (`TIM\P_203`, `P_204`, `P_208` .. `P_284`, list in `tools/phase6.py`) are English too and
stay (D15).

## Phase 6: how they are redrawn
`tools/gfx.py` (its docstring is the manual) draws every picture from the player's disc plus `script/gfx/<group>.json`;
`tools/build.py` puts them into their archives, which may not outgrow their sectors. `tools/phase6.py` fails when a
picture of the table above has no entry. `"en": "-"` = looked at, nothing to redraw.
- **Library name cards** (`BG\B_601..764`, 128 x 213) are a 194 x 142 picture cut up: the left 128 columns on top, under
  them the right part's upper half (62 wide, 71 rows) and lower half (66 wide). gfx.py shows and packs the whole.
- **Library pages**: one text column every 128 px, about 80 px of it visible, 9 lines of about 15 letters; a wider picture
  is more screens. Page `B_8nn`/`B_9nn` describes card number minus 200.
- **Crawls** longer than 240 px go on in the next picture (`EYE\K_012`+`013`, `034`+`035` ..; `with` in the entry);
  `K_046` has two copies of its lower half.
- **Stage cards** `TIM\P_2nn` have a shadow `P_3nn`, made from the new card.
- **Same art, other colours**: `B_320..326`, `B_300..303`/`304..307`, `B_010`/`040`/`050`: `twins` gives back the art
  behind the letters. `EYE\K_791`/`792` are the clean art of the captions `K_793`/`794`.
- **Cut-up sprites**: `EYE\K_007` (option labels), `B_090..093`, `B_600`, `K_749`, `K_793`, `K_794` are drawn piece by
  piece, so each English label stays inside the rectangle of the Japanese one.
- The coin with the red double X on `TIM\P_530` is the GEPPY-XX letter shape, not ゲ.

## Not yet seen in-game
The sheets come from files, not from a tour. Which screen shows each group is confirmed in phase 2 (debug tool)
and phase 5 (marker build).
