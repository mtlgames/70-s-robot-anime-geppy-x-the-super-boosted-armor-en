# Visual-QA reviewer brief - 70's Robot Anime: Geppy-X

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original discs' sheets (`work/qa/tour_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text. Where text is small, zoom into it
  with `sheet.py SHEET.png --crop x,y,w,h --zoom 3 --out <scratch>/<your chunk>/crop.png` and read that.
- When something looks wrong, open the same id from `tour_jp/` (`sheet.py EN.png --compare JP.png`). If the
  original shows the same thing, it is the game's own behaviour: `ok`, with a note.
- Zoom into every Yes/No prompt, selection box and menu row.

## Judge
The game is a parody of 1970s robot anime on the PlayStation: a side-scrolling shooter with animated films, story scenes,
fake commercials and a beast library. A sheet is a grid of 320x240 game screens. Ids: `movies/` every subtitle of a film,
`voices/` and `stages/` subtitles over play and story scenes, `library/` the beast library, `screens/` menus, saving, game
over and endings, `cards/` memory card messages, `pictures/` redrawn lettering.

An `issue` is any of:
- Japanese still visible, except where the list below allows it;
- text overflowing a box, clipped by a frame, or running off screen;
- text off-centre where the original centres it: an option in its selection box, a label, a caption;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split in the middle, a one-word last line that could have fitted above;
- an empty box where text belongs;
- a cursor or icon covering a letter; two choices joined on one line; text left over from the previous screen; Japanese
  strokes left beside or under the English;
- a subtitle that lies across other lettering so that either can't be read;
- a name that differs from the glossary.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok`:
- a frame caught in a fade, a wipe, a flash or the film's scratches and grain, or a card still sliding in or fading;
- a black or empty tile between scenes, or a tile with no subtitle just before the picture changes (the shot fell in the
  few frames of the switch; another check proves that every subtitle is drawn);
- anything identical in the original's sheet;
- Japanese that is part of the film footage itself, which is left untouched: the song lyrics along the bottom and the
  staff credits of the openings and endings, title lettering, signs, packaging and captions inside films and commercials.
  It is an `issue` only if a caption or title in it that a viewer needs has no English subtitle at that moment;
- song subtitles at the top of the screen: they are there on purpose, clear of the burned-in lyrics below;
- a subtitle sentence that goes on in the next subtitle, ending in a comma or with no full stop;
- the short tails of g, p, q, y and the comma in the subtitles: that is the game's own font, nothing is cut off;
- how wide a space or how many dots a subtitle or name caption seems to have: a program checks the script for missing or
  double spaces and for "..", and the narrow font hides them at sheet scale;
- in films, spoken "Double X Thunder!" and the like for XX Thunder;
- two speakers in one subtitle, each line starting with a dash;
- names with -san, -kun, -chan;
- the Star Geppys mode's own loud or odd English (`star` sheets: title, episode cards, "THE ... BEAST" boss cards,
  "BREAK THE OPPERATION DEEP-OCEAN!!!") and the black backgrounds of the boss rush (`usa` sheets);
- the game's own English as it was: PRESS STARTBUTTON, NOW LOADING, DATA SAVE, GATTAI ROBOT ATLANGER, and the staff
  roll's lettering with its company names and logos, which stay as they are (aroma, Aoshima, Studio Kyuma's 九魔);
- the robot, enemies, shots or the flashing WARNING box in front of or behind a subtitle, and score, armour and life numbers of any value;
- an empty box in the memory card screens at the two messages that are blank in the original too (`cards/cards` 7th tile,
  `cards/cards_2` 10th tile);
- white recap text on black cut at the screen's top or bottom edge (`eyetext` sheets, the story recaps): it is scrolling;
- a subtitle over a commercial's or a magazine's own lettering when the subtitle itself is readable;
- in the library's narrow text column (`library` sheets): a one-word line, and text that comes close to the frame on the
  right; it is an `issue` only if a letter really lies on the orange;
- the boss card "Reincarnated Peacock Beast / Sbx-0" dark grey on black (`pictures` sheets): the shot is from its fade-out;
  it stands in white for about a second before (dense shots checked);
- a library entry whose text stops in mid-sentence, down arrow showing, on a sheet's last tile: its next page is the first
  tile of the sheet's second part (`l104` goes on in `l104_2`);
- a library card whose small upper line ("Meteoborg") stands left of the big name: where the robot fills the middle, the
  original puts it there too (entry 37);
- "Demon King Devin (Voice: Goro Naya)": the gap before the bracket is there, a pale fang of the picture shows through it;
- "...!" on a heavy title card looking like four dots (entry 143): the fourth is the foot of the exclamation mark;
- the library's scroll arrows touching the corner of its text column without covering a letter;
- a boss name card drawn see-through or dark against its picture ("Jellyfish Beast / CRAMGEI V3" over the Earth,
  `pictures/stagecards_4`): the shot is from the card's fade, it stands in solid white before and after;
- the CAUTION / WARNING box's small top line in red or orange against a red or orange sky (`pictures/signs_2`): the box
  is half see-through and its colours are the original's;
- an enemy's "ENERGY nn%" gauge crossing the score line or another gauge (`pictures/signs_3`): the gauge follows the
  enemy, and the Japanese label crossed them the same way;
- the upright yellow nameplates of the villains' loading picture (`pictures/signs_3`, "SCIENTIST A" and the others):
  checked at 3x, each name is whole and inside its plate;
- the two "Transform" labels of the controller menu (`screens/controller`) running up to the slanted blue lines: the
  Japanese labels end at the same column and touch the lines the same way;
- the small board of wavy red lines in the protest crowd (`pictures/signs`, beside "NO PRICE HIKES"): scribble in the
  original art, five wavy strokes and no letters (checked at 10x).

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
