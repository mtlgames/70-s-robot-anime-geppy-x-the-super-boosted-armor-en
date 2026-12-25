# 70's Robot Anime: Geppy-X - The Super Boosted Armor (PS1, 4 discs) English translation

Skill: translate-retro-game (Claude Code: plugin, enabled in .claude/settings.json; other agents: read SKILL.md in the folder `python tools/skill.py` prints). Read it before ROM, text or QA work.

## Commands (run from repo root, Git Bash or PowerShell)
- Setup:    `python -X utf8 tools/setup_check.py` (fresh clone first: `git config core.hooksPath tools/hooks`, then `fetch_emu.py` for each tool under Paths)
- Build:    `python -X utf8 tools/build.py` -> build/geppyx_en_disc1..4.cue/.bin (calls `tools/check_rom.py` first; `--marker`: every text names its id, to build/marker; `--verify`: originals rebuilt and SHA-1 checked, to build/identity)
- Check:    `python -X utf8 tools/check.py` (tests + lint; the pre-commit hook runs this)
- Text:     `python -X utf8 tools/phase6.py` (all text and pictures translated, fitting and story-reviewed; how to change one: `docs/status.md`)
- Verify:   `python -X utf8 tools/phase7.py` (the above, tests, build, `tools/romcheck.py`: no write outside what may change)
- Debug:    `python -X utf8 tools/debug/regen.py` (every scene, state + proof shot; scenes and flags: `docs/re/flow.md`)
- Tour:     `python -X utf8 tools/tour.py stages|movies|voices|library|screens|cards` (the build played and shot, 4 emulators; ~40 min in all), then `tools/pictures.py`
- Seen:     `python -X utf8 tools/phase8.py` (smoke, tour younger than the build, every subtitle and picture seen, review verdicts; `--sheets` after a tour)
- Smoke:    `python -X utf8 tools/smoke.py` (all 4 built discs in parallel; `--original` boots the dumps, `--disc N` picks one)
- One run:  `python -X utf8 "$(python tools/skill.py)/scripts/emu.py" "<disc>.cue" --out work/qa/<name> --frames 5400 --shot-every 300 --sheet`
- Release:  `python -X utf8 tools/release.py --version X.Y` (planned, phase 9; never publish without the user)
- Clean:    `python -X utf8 tools/clean.py` (published projects: lists rebuildable/downloadable files; `--yes` deletes)

## Paths
- Original discs: `rom/70's Robot Anime - Geppy-X - The Super Boosted Armor (Japan) (Disc 1..4).bin/.cue` (gitignored; SHA-1 in `rom.sha1`). The apostrophe breaks single-quoted shell strings: take the names from `check_rom.listed()` or use double quotes.
- Tools, this repo's own copies (gitignored; `python "$(python tools/skill.py)/scripts/fetch_emu.py" <name> --version <v>`): `tools/pcsx/` PCSX-Redux QA fork qa-3 (github.com/mtlgames/pcsx-redux/releases/tag/qa-3), `tools/bios/scph5500.bin` (`psx-bios`), `tools/mkpsxiso/` v2.30, `tools/armips/` v0.11.0, `tools/xdelta3/` v3.1.0.
- Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/`. Tables: `tbl/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose: their short tool list cuts each agent's start-up context from ~43k to ~9k tokens.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- Boot is slow: the first picture comes ~1300 frames after a cold boot, so `emu.py --smoke/--selfcheck` needs `--frames 1800` or more (the 900 default ends on black).
- Keep slow work parallel: run the four discs at once (`tools/smoke.py` does), and never drop a disc or a check to save time.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
