# 70's Robot Anime: Geppy-X - The Super Boosted Armor: English translation v{VERSION}

Unofficial English fan translation of the PlayStation game (4 discs, Aroma, 1999). This package holds only patches:
you need your own dump of the Japanese discs. Do not share patched discs.

## What is in English

- Every movie, story scene and voiced line in the stages, as subtitles.
- Menus, title and boss cards, the Beast Library and the other Japanese pictures, redrawn.
- Memory card messages.

## How to patch

Each disc has its own patch (`GeppyX_EN_v{VERSION}_Disc1.xdelta` to `Disc4`). Use Delta Patcher, or xdelta3 on the
command line, once per disc:

```
xdelta3 -d -s "<your Japanese Disc 1>.bin" GeppyX_EN_v{VERSION}_Disc1.xdelta geppyx_en_disc1.bin
```

Then save this as `geppyx_en_disc1.cue` next to it (change the file name for discs 2-4):

```
FILE "geppyx_en_disc1.bin" BINARY
  TRACK 01 MODE2/2352
    INDEX 01 00:00:00
```

Start disc 1 from a cold boot, not from a savestate made with the Japanese discs. The first picture takes about
20 seconds to appear, as on the original.

## Your dump must be

{BASE}

## The patched discs are

{PATCHED}

## Tested in

PCSX-Redux (headless QA build). Not tested on a real console.

## Known limits

- Song lyrics and staff credits burned into the movies stay in Japanese (the songs are subtitled).
- Theme songs playing during a stage have no subtitles, so the screen stays clear while you play.
- A few bits of background art keep their Japanese: the shop banners in the first stage of The Star Geppys, kanji
  emblems on some enemies' costumes, and marks too small to read.
- The Japanese for the subtitles was transcribed by speech recognition and corrected by AI. No one who speaks
  Japanese has checked it by ear; a few lines and speaker attributions may be wrong. Reports are welcome.
- The patch was made and checked with AI agents (Claude by Anthropic, with a second model reviewing).

Report problems at the project page: https://github.com/mtlgames/70-s-robot-anime-geppy-x-the-super-boosted-armor-en
