# Story reviewer brief - 70's Robot Anime: Geppy-X (PlayStation, 1999)

The text is subtitles (movies and in-stage voices) and text drawn in pictures; the game parodies a 1970s super robot TV
show with a straight face. The JP of subtitle cues is speech recognition with mishearings: judge the English against
what is plausibly said. `-` = left out on purpose; `|` breaks a line; a leading `^` moves a cue to the top.
Branches: from episode 5 the story splits into routes A, B and C; the chapter file says where, don't read routes as one.

You read one chapter of a JP->English fan translation straight through, in story order, the way a player
meets it, judging what per-batch review (single lines, +-2 context) can't see.
Read-only: no edits, no git, no subagents. Return the report as your final message.

## Inputs (paths in your dispatch)
- Chapter file: every line of the chapter in story order, `>> id | speaker | JP` / `EN`. Read ALL of it before
  judging, in passes (Read with offset/limit) if over ~4 KB, until you reach its last line, `## END - N entries`.
- `docs/synopsis.md` (plot, who is who, late reveals), `docs/style-reference.md` (voice per character),
  `glossary.md` (rulings at the top).

## Judge, across the whole chapter
- Continuity: each line follows from the one before; setups, callbacks and references back are kept; who knows what
  stays coherent; nothing gives a later reveal away early.
- Voice: each character sounds like the same person all chapter and matches their style-reference row: speech quirks,
  register, how they address others. Name the line where a voice drifts or goes neutral.
- Emotion: anger, fear, grief and comedy beats are as strong as the Japanese; a running gag keeps its punchline.
- Accuracy only where a line breaks one of the above; single-line accuracy was reviewed already.

## Report
### Issues
#### Critical (continuity break, reveal given away, wrong speaker)
#### Important (voice drift or flattened, emotional beat lost, setup or callback dropped, joke dead)
#### Minor (deferred to the polish pass)
Each: `id - JP gist - problem - suggested EN`.
### Assessment
`ok` (no Critical/Important) | `issue` - one sentence why.
