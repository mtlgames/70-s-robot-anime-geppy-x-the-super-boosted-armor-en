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
- a black or empty tile between scenes;
- anything identical in the original's sheet;
- Japanese that is part of the film footage itself, which is left untouched: the song lyrics along the bottom and the
  staff credits of the openings and endings, title lettering, signs, packaging and captions inside films and commercials.
  It is an `issue` only if a caption or title in it that a viewer needs has no English subtitle at that moment;
- song subtitles at the top of the screen: they are there on purpose, clear of the burned-in lyrics below;
- a subtitle sentence that goes on in the next subtitle, ending in a comma or with no full stop;
- two speakers in one subtitle, each line starting with a dash;
- names with -san, -kun, -chan;
- the Star Geppys mode's own loud or odd English (`star` sheets: title, episode cards, "THE ... BEAST" boss cards,
  "BREAK THE OPPERATION DEEP-OCEAN!!!") and the black backgrounds of the boss rush (`usa` sheets);
- the game's own English as it was: PRESS STARTBUTTON, NOW LOADING, DATA SAVE, GATTAI ROBOT ATLANGER, and the staff
  roll's lettering with its company names and logos, which stay as they are (aroma, Aoshima, Studio Kyuma's 九魔);
- the robot, enemies or shots in front of or behind a subtitle, and score, armour and life numbers of any value;
- an empty box in the memory card screens at the one message that is blank in the original too (cards/, 7th tile).

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
