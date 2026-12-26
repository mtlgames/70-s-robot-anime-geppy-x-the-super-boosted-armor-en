# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-25 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order, given name first (owner's standing answers) |
| D2 | 2026-12-25 | Romanization source for names | official art, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons (owner's standing answers) |
| D3 | 2026-12-25 | Credits | stay Japanese, translate | English (owner's standing answers) |
| D4 | 2026-12-25 | Abbreviations | engine work first (default), abbreviate | Skill default, not asked: full names, engine work first |
| D5 | 2026-12-25 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards); keep the original Japanese logo only if it has no official English version (owner's standing answers). The title screen logo is already in English |
| D6 | 2026-12-25 | Specs and plans | need approval, pre-approved | Pre-approved: keep going through checkpoints (owner's standing answers) |
| D7 | 2026-12-25 | Review agent | agent[:model[:effort]] | `antigravity:gemini-4-neon-high` (the harness's setting; it wins over this file) |
| D8 | 2026-12-25 | Existing saves or savestates | provide, none | None provided: build the debug tool as usual |
| D9 | 2026-12-25 | Publishing | - | Pushing commits to main is approved. Never run `gh release create` or change the repo's visibility; the run ends at a built, verified release zip |
| D10 | 2026-12-25 | Official names | - | Under D2: the 2026 remaster "70s-style Robot Anime Geppy-X" is the official English release; use its spellings (`docs/re/prior-work.md`). Its files and translation text are not copied |
| D11 | 2026-12-25 | In-stage voice lines (XA) | subtitle, leave | Not asked: skill default covers voiced movies; look at XA lines in phase 4 and subtitle them if the game can draw text over play |
| D12 | 2026-12-25 | Subtitle method (phase 5) | burned into re-encoded footage, drawn at run time | Not asked, follows D11 and the stated default: drawn at run time, movies and stages both. The footage stays untouched and the patch small (`docs/re/engine.md`) |
| D14 | 2026-12-25 | Machine names | the game's own American-mode cards, new romanisation | Not asked, follows D2: the English the developers put on the disc 3 cards (RAPULASE, NOTIRAH, TREVIAN ...) binds, except where that dub renames for a joke (DiCAPLION, THE DEVIL GEPPY) or misspells a character (JERG) |
| D15 | 2026-12-25 | American mode (disc 3) | leave, rewrite its English | Not asked: its cards are already English and part of the joke, left as they are |
| D18 | 2026-12-26 | Staff credits and lyrics burned into the footage | leave Japanese, cover them with subtitles, re-encode | Not asked, follows D12 (the footage stays untouched): they stay as they are; song lines have subtitles at the top, and the README gets the staff list in English (phase 9) |
| D19 | 2026-12-26 | Spelling of スターゲッピーズ | Star Geppies, Star Geppys | Not asked, follows D2: Star Geppys, as the mode's own title screen has it ("THE STAR GEPPYS") |
| D20 | 2026-12-26 | Kanji emblems on sprites (金/銀 on the pavilion robots' aprons) | redraw, keep | Not asked: kept. They are costume design (a Kintaro apron), not text the player needs; a letter in their place would read as a different emblem |
| D22 | 2026-12-26 | Publishing 1.0 | make the repo public and release, release but stay private | Public, with release v1.0, once every check passes. Replaces D9 for this release; later releases and visibility changes still need the owner's word |
| D21 | 2026-12-26 | Japanese shop banners in the backdrop of The Star Geppys' first stage | redraw, keep | Not asked, follows D15: kept. The joke of that mode is Tokyo scenery captioned "NEW YORK", and the backdrop is put together at run time from no picture file we found |
| D13 | 2026-12-25 | Theme songs playing during a stage | subtitle, leave | Not asked: left without subtitles, a line of lyrics over play for minutes hides the game. Songs in movies and story dialogue in stages get them |
| D16 | 2026-12-25 | Text in pictures | redraw all, caption, leave | Not asked, follows the skill default: every Japanese picture is redrawn in English on the player's own art (`tools/gfx.py`, free fonts listed in `docs/fonts.md`). Kept: company names and decoration in the staff roll |
| D17 | 2026-12-25 | Where a rectangle can't hold the full form | shorten, move the sprite | Not asked: shortened only on the memory card save titles (console limit) and the cast tag `EYE_K_908` (names without rank); everything else has its full names |