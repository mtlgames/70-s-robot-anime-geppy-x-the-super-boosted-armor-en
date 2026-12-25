-- voiceview.lua: voice cue viewer. Shows any list of in-stage cues through the engine's own drawing (tools/tour.py voices).
--   emu.py DISC --script tools/debug/warp.lua --var "SCENE='stage_1_1'" --script tools/debug/voiceview.lua \
--     --var "CUES='cues.txt'" --frames 40000
-- cues.txt: one "track start_sector name" per line. The sound itself does not play: the "now playing" state the engine
-- reads (docs/re/engine.md) is written for each cue in turn. Each cue drawn logs "TEXT <address>" and is shot as
-- <name>.png; one the engine does not draw logs "MISSING <name>" and the run goes on.
-- Lives are pinned, and the stage clock runs on, so give one run at most about 150 cues.
local GPV, STATE = 0x78610, 0x1F6C00
local START, HOLD, PATIENCE = 10300, 4, 60
-- A boss warning stops the stage until the voice has ended: a cue that isn't drawn in time lets go for 300 frames and
-- tries again, five times.
local m = function() return PCSX.getMemPtr() end
local function u32(a) local p = m(); return p[a] + p[a + 1] * 256 + p[a + 2] * 65536 + p[a + 3] * 16777216 end
local function put16(a, v) local p = m(); p[a], p[a + 1] = v % 256, math.floor(v / 256) end

local cues = {}
for line in io.lines(CUES) do
  local track, start, name = line:match("^(%d+)%s+(%d+)%s+(%S+)")
  if track then cues[#cues + 1] = { track = tonumber(track), start = tonumber(start), name = name } end
end
local at, since, seen, before, idle, tries = 0, 0, nil, 0, 0, 0

local function play(cue)                       -- the sound is `start` sectors in, with plenty left
  put16(GPV + 0x0C, cue and cue.track or 0); put16(GPV + 0x0E, 0)
  put16(GPV + 0x27A, cue and 1 or 0)
  put16(GPV + 0x278, cue and cue.start + 2000 + 3 or 0)
  put16(GPV + 0x26C, cue and 2000 or 0)
end

L.on_frame(function(n)
  if n < START then return end
  m()[0x78704] = 3                             -- lives
  if at == 0 then at, since = 1, n; before = 0 end
  local cue = cues[at]
  if not cue then L.log("ALL SHOWN f=" .. n); L.stop(); return end
  if n < idle then play(nil); before = u32(STATE); return end
  play(cue)
  local now = u32(STATE)
  if not seen and now ~= 0 and now ~= before then
    seen = n
    L.log(string.format("TEXT %X", now))
  end
  if seen and n == seen + HOLD then L.shot(cue.name .. ".png") end
  if seen and n >= seen + HOLD + 1 then
    before, at, since, seen = now, at + 1, n, nil
  elseif not seen and n > since + PATIENCE then
    if tries < 5 then
      tries, idle, since = tries + 1, n + 300, n + 300
    else
      L.log("MISSING " .. cue.name .. " f=" .. n)
      before, at, since, tries = now, at + 1, n, 0
    end
  end
end)
