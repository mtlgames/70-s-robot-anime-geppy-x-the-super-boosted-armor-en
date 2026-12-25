# 70's Robot Anime: Geppy-X - The Super Boosted Armor English translation

Unofficial English fan translation of **70's Robot Anime: Geppy-X - The Super Boosted Armor** (PlayStation, 4 discs,
Aroma, 1999): the source text and tools that build the patch. **Work in progress: there is no patch to download yet.**

**Just want to play?** When it is finished, download the patch from [Releases](../../releases) and follow its README.
This repository holds no game data you can play; you need your own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Story crawls, tutorial subtitles, library | Not started |
| Menus and memory card messages | Not started |
| Title cards, boss names and other graphics with text | Not started (the title screen is already in English) |
| Movie subtitles and credits | Not started |

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. (Not there yet.) |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python tools: disc archives, images, movies, checks. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Supported dump

The Japanese release, four discs, raw `.bin` + `.cue`. The SHA-1 of each disc is in `rom.sha1`; the tools refuse
any other dump. Building the patch is not possible yet; `python -X utf8 tools/check.py` runs the tests.

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text quoted here belongs to Aroma and the game's
rights holders and is included only so the translation can be checked against it. 70's Robot Anime: Geppy-X is
their property; this project is not affiliated with them. Do not share patched discs.

The translation is made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
