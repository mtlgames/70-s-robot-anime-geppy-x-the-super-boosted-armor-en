-- shots.lua: a picture every EVERY frames from frame FROM on, as s<frame>.png, beside another script (warp.lua).
local STAGE_CUE, MOVIE_CUE = 0x1F6C00, 0x1F6C04
local seen = {}
L.on_frame(function(n)
  if n < FROM then return end
  local p = PCSX.getMemPtr()
  for _, at in ipairs({ STAGE_CUE, MOVIE_CUE }) do       -- which subtitles were up, for textcover.py
    local cue = p[at] + p[at + 1] * 256 + p[at + 2] * 65536 + p[at + 3] * 16777216
    if cue ~= seen[at] and cue ~= 0 and n > 3000 then L.log(string.format("TEXT %X", cue)) end
    seen[at] = cue
  end
  if n % EVERY == 0 then L.shot(string.format("s%06d.png", n)) end
end)
