-- Playtest cheat: the lives never run out (0x80078740, docs/re/flow.md), so a playtester gets through a chapter.
--   play.py SESSION --rom <disc>.cue --state <chapter state> --script tools/lua/lives.lua
L.on_frame(function()
  PCSX.getMemPtr()[0x78740] = 5
end)
