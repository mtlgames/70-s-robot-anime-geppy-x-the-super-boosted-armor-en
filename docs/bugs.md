# Bugs

## Human QA (from 2026-12-26)

- [x] 002: stray pixels in the option and controller menus' labels: fixed, `EYE\K_007`. It is 4-bit but its palette row
  has 48 colours; `gfx.py` used numbers past 15, which spilled into the next pixel when packed. The preview PNGs, made
  before packing, looked right. It was the only one of the 341 redrawn 4-bit pictures; `pack` now refuses such numbers.

## Agent playtest of the release candidate (phase 9, 2026-12-26)

Five playtesters played every chapter from `tools/debug/play_states.py` states (session dirs `work/playtest2/`). A
ticked line is fixed, or ruled not a bug of the patch with the reason.

- [x] Japanese `エネルギー` label on the charging enemies' gauge (stage, EX and R-64 chapters 6 and 8): fixed, `TIM\P_020`
  redrawn. The survey had missed it; a second sweep of every picture without an entry then found four mode logos
  (`EYE\K_021`-`024`) and four `つづく` strips, all redrawn.
- [x] Smudges of the old lettering on the R-64 operation cards: fixed (`synth` in place of `paint`).
- [x] Cannon diagram circle read only `HIGH`: fixed, `CANNON`.
- [x] "Then they're out to wipe out..." repeats "out": fixed.
- [x] "High officer, high roller, whatever!" did not echo "senior officer": fixed.
- [x] Japanese shop banners in The Star Geppys' first stage: ruled, D21.
- [x] A voice subtitle crosses the "BE FOREVER" lettering of the Episode 8 card: ruled. The line is spoken while the card
  is up, the card stays readable round it, and the subtitle sits where every other one does.
- [x] A Zakkyun name card drawn over "CREDIT 3" on the R-64 continue screen: ruled, the game's own layering (the card's
  sprite and position are unchanged).
- [x] Two-line subtitles' outlines nearly touch: ruled, the line pitch is what keeps two lines clear of the game's own
  gauges; the visual QA passed them.
- [x] Emulator crash (0xC0000005) when resuming some savestates taken during a movie: ruled, the emulator. The same
  points run straight through, and warp, save and resume of the build and the original at three points both passed.
- [x] No player ship in warped `_2` states: ruled, the warp's own side effect (the original does it too).
