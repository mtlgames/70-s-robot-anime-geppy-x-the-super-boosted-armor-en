# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- emulator-qa.md: `emu.py --selfcheck` on PS1 with a real BIOS fails as "black screen" at its default 900 frames when the game's first load is long (Geppy-X shows its first picture at ~1300-1500): pass `--frames 1900`.
- emulator-qa.md: PCSX-Redux's window (SDL) ignores `PostMessage` WM_KEYDOWN while unfocused, so the GUI keyboard check can't be done from an unattended session that must not take focus.
- emulator-qa.md: when stopping an emulator by hand, match `ExecutablePath` against this repo's `tools/`; "every pcsx-redux process newer than mine" also matches other repos' parallel runs.
- emulator-qa.md: `scene_states.py regen` can't pass `--debugger` to emu.py, so a PS1 warp can't use `L.on_exec`: warp by writing RAM in `L.on_frame`, and patch code (a nop, a `li`) only after the EXE has loaded from disc (a patch at frame 1 is overwritten).
- emulator-qa.md: `scene_states.py` takes one `--rom` and no per-scene `--var`: a multi-disc game needs one scenes TSV per disc and event scenes named in warp.lua itself.
- setup.md: `setup_repo.py --rom` takes one file; a multi-disc game's `rom.sha1` is written by hand, one line per .bin.
- setup.md: an unattended harness on Windows can start a check with an invalid stdin handle, and `subprocess.run(capture_output=True)` then dies with `WinError 6`: pass `stdin=subprocess.DEVNULL` in every repo script that starts a child (`doctor.py` and `emu.py` do not; ours shield them by passing it on).
- platform-ps1.md: `faster-whisper` 1.2.1 with `av` 19.1.0 crashes with `TypeError: open() got an unexpected keyword argument 'metadata_errors'`; decode audio to 16 kHz mono WAV with ffmpeg and pass a float32 numpy array loaded via stdlib `wave` instead.
- pipeline.md: `jp_left.py --sjis --kanji-runs` skips short katakana-only strings in the data section (`0x068E88` `クリア` in Geppy-X); scan the whole EXE for Shift-JIS kana runs and cross-check `lui`/`addiu` refs too.
- platform-ps1.md: STR movies often have zero padding after each frame's data (StHEADER size vs chunks x 2016): subtitle text fits there, read by a hook on the frame fetch, so no re-encoding and no timing table.
- platform-ps1.md: mkpsxiso 2.30 recomputes EDC/ECC for `type="mixed"` files, so 2336-byte STR sectors can be edited in place.
- pipeline.md: armips `-strequ` names are case-insensitive and replace labels too: a constant FONT_ROWS breaks a label font_rows.
- emulator-qa.md: with `emu.py --state-in` on PCSX-Redux, `L.on_frame` frame 1 runs before the state is loaded: RAM patches must wait some frames.
- emulator-qa.md: a PS1 game may overwrite a save by writing a new block and freeing the old one: find the file through the card directory (state byte 0x51), not at the first block.
- translation.md: `review_agent.py` with `antigravity` inside an Orca pane: Orca's status hook runs after every tool call of the reviewer and waits out its 30 s on a busy machine (10 min a review); without ORCA_PANE_KEY / ORCA_AGENT_HOOK_PORT / _TOKEN in the child's environment the hook is a no-op (`tools/review.py`, 4-6 min a review).
- graphics.md: letters over cel art: averaging the surroundings leaves blotches; fill with whole flat colours by majority vote (`flat` in `tools/gfx.py`), and look for sibling pictures with the same art in other colours first (`twins`).
- graphics.md: check the survey table by script (every surveyed id has an entry, `tools/phase6.py`), or a missed row shows up in phase 8.
- translation.md: `batches.py split` follows file order; with a synopsis, split along `story()` so a translator gets one stretch of the plot.
- translation.md: whisper with a prompt of character names echoes the names over music and swallows the line under it: hear those cues again without a prompt (`mend` in `tools/recue.py`).
- translation.md: a second, better speech pass still loses lines the first one heard: fill its gaps from the first pass, then listen to every gap between cues (`tools/gapscan.py`).
- translation.md: laughs and cries in passing: write one rule for them (cue or `-`) in the translator brief before the batches start, or every batch decides for itself.
- translation.md: the story reviewer finds new Minors every round; after two rounds rule on each (applied, or kept with the reason) in `docs/polish.md` so the next reviewer and phase 7 see it.
- translation.md: whisper can invent a whole clip (a count from 1 to 56 over a spoken scene): list clips whose cues are all left out or full of digits and hear them again in 3 to 10 s pieces before calling them silent.
- emulator-qa.md: `qa_gate.py` keeps every hash that ever had an ok/fixed in `MANIFEST.ok`: deleting a wrong verdict file does not reopen the sheet, its hash must leave that file too (a hand-written `fixed` hid 11 unreviewed chapters).
- graphics.md: `rectcover.py` calls a stroke that touches a frame line "joins art" and passes it, which hid cut-off kanji tops: list those too, look at each once, and store the digest of the drawing so a redraw is looked at again (`tools/gfx.py strays`).
- platform-ps1.md: a rebuilt archive that is shorter than the dump's pulls every later file forward in mkpsxiso; pad it to the old length and compare the built image with the dump sector by sector (`tools/romcheck.py`).
- emulator-qa.md: before trusting a tour, list the story flags that choose scenes: a warp straight into chapter 5 leaves "who died" unset and the game then skips every branch scene without a sign (three routes and a whole mode were missing from the first tour).
- emulator-qa.md: a tour that shoots only text on screen misses cards the game shows in two halves; compare every two-line picture with the original at the same moment (`TIM_P_295`: lines cut in half, all gates green).
- emulator-qa.md: `emu.py --var` values are shared by every `--script`: two probes that both read `EVERY` or `FROM` change each other.
- emulator-qa.md / qa_gate.py: verdicts are dated by file time and remembered in `verdicts/.mtimes` and `manifest.tsv.ok`. A script that edits a verdict file must keep its mtime, or sheets that changed since pass unseen; if it slipped, delete both records and list again.
- vqa.py: `--jp` pairs of 12-tile sheets (24 frames an image) are too dense: the reviewer reported 40 film sheets as unreadable, off centre or clipped that were fine. The same sheets alone were judged well; pair only where the original decides.
- emulator-qa.md: give the reviewer a program for what no sheet can show (double spaces, two dots, a missing space after a comma), say so in the brief, and lint it.
- emulator-qa.md: an autoplayer that forces a boss to 0 health can miss the moment the game checks for it; set 1 and let the next hit kill it. A tour must also report a run that showed no text at all.
- translation.md §Voiced FMV: song cues timed by speech recognition ran up to 1.4 s ahead of the burned-in lyrics. Time them to the caption instead: take its white pixels a second into the cue and walk back to the first frame that has them.
- graphics.md: after a drawing fix, look at the drawn picture before rebuilding; splitting a line to free a full stop from the foot of a "1" changed nothing until it also got two pixels of space.
