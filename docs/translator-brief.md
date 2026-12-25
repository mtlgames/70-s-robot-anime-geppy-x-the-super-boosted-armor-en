# Translator brief - 70's Robot Anime: Geppy-X (PlayStation, 1999)

You write the English subtitles for the voiced movies and in-stage voices of Geppy-X, a side-scrolling shooter that is a
straight-faced parody of a 1970s super robot TV show (think Getter Robo and Mazinger, with Gundam villains).
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the next.
Do all translation yourself; do not dispatch subagents. Read files over 4 KB in parts (Read with offset/limit); a whole
read of a big file comes back cut. `PY` is `python -X utf8`, run from the repo root.

## Read first
1. `docs/style-reference.md` - character voices and approved example pairs. Match them.
2. `glossary.md` - binding names; `build/terms_<batch>.txt` lists the ones your batch uses.
3. `docs/synopsis.md` - plot, who is who, the late reveals. Don't give a reveal away early.

## Input: `work/tl/<batch>.tsv`
`id<TAB>start-end<TAB>letters<TAB>other readings<TAB>Japanese`, one subtitle cue a row, in playing order; cues with the same
id before the last `:` are one movie or one sound. `letters` is the comfortable length for the time it is on screen.
Other readings: `second recogniser // first pass` (the first pass covers a longer stretch, often several cues).
**All three are speech recognition and full of mishearings**: weigh them against each other, the neighbouring cues, the synopsis and genre sense, work out what is really said, then translate that. (`友軍を語るとは` is
友軍を騙るとは; `まだ嫌がったのか` is まだいやがったのか.) A recogniser also invents text over music and silence
(`ご視聴ありがとうございました`, `作詞・作曲...`): such a cue gets `-`.
For every movie, Read its sheet `work/tl/frames/<MOVIE>.png` first (one frame per cue, labelled with the cue number): who is on
screen, whose mouth moves, what is happening. Lyrics, names and titles burned into a frame are the best source of all; to
read one at full size: `ffmpeg -v error -f psxstr -ss SECONDS -i work/str/<MOVIE> -frames:v 1 work/tl/frames/x_<batch>.png`.
Voice cues (12-digit ids) are heard during a stage: judge the speaker from the words and the synopsis.

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order. Plain ASCII: straight quotes, `...`, `--`; no backslash or `~`.
- `|` breaks the line; at most 2 lines, each at most 304 pixels (about 46 letters). Break at a phrase, lines of like length.
- `^` as the first letter puts the cue at the top of the screen: use it for songs whose lyrics or credits are burned in
  at the bottom, and wherever Japanese is burned in at the bottom.
- `-` leaves the cue out: invented text, wordless shouts and laughter, an exact echo of the cue before, and songs sung
  while a stage is being played (voice cues). Exceptions, which get English: a villain's laugh that opens or closes a scene on
  its own, and an announcement repeated on purpose. Songs inside movies are translated, as singable-sounding plain lyrics.
- A sentence cut across cues: make each piece read in sequence. Don't move information to an earlier cue.
- Two speakers in one cue: `-Line one.|-Line two.`

Also write `work/tl/<batch>.who.tsv`: `id<TAB>speaker` for every id, the speaker's short name (Keiichi, Jin, Riki, Doctor, Mio,
Maya, Kyoko, Suzuka, Romi, Yuko, Hisser, Jarg, Devin, Narrator, Singers, ...; `Name?` when unsure). Decide it before you translate.

## Validate
`PY tools/batches.py check <batch>` until it prints OK. Dry-run one line: `PY tools/batches.py fit "text|more" --id ID`.

## Style
- Faithful: keep the information and the joke; adapt idiom, not meaning; add nothing, skip nothing real.
- Keep the speaker audible, with the devices in the style reference: the Doctor's じゃ/のう/わし, Riki's Osaka
  brawler talk, the villagers' だべ, Jin's cool brevity, Jarg's and Hisser's stiff military grandeur, the narrator's solemn broadcast prose, the
  salesman gush of the commercials. A line any speaker could have said is a mistake.
- Names and terms exactly as in the glossary; honorifics kept (-san, -sama); never abbreviate. Attack names stay English and loud.
- Subtitles are read at a glance: short words, strong verbs. If the limit forces a cut, keep the meaning and report `LONG`.

## Consistency
Never edit `glossary.md`. For a recurring name or term not in it, pick a form, use it consistently, and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`.
