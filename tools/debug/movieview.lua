-- movieview.lua: movie viewer. Plays any list of the disc's movies back to back from a cold boot (tools/tour.py movies).
--   emu.py DISC --script tools/debug/movieview.lua --var "MOVIES='15,16'" [--var "AT='shots.txt'"] --frames 200000
-- The boot sequence (0x801D1154 in TITLE.BIN) plays movies 0, 0x85, 1 and 2; its first call becomes a loop over our list.
-- Movie numbers: the player's table at 0x8005AD2C (docs/re/movies.md). No exec hooks, so no --debugger.
-- Shots: m<movie>_<vsyncs since the movie began>.png, 12 frames after each new cue, or at the times AT lists
-- ("movie offset" lines), so the original can be shot at the same moments. Each cue logs "TEXT <cue id>".
-- The dumps run into it in the frame that loads it, before a script can act: there the loop is met later, after the logos
-- (LATE), and DISC, which the branch before the sequence tests, already says disc 1.
local CODE, LATE, CNT, LIST, DISC = 0x1D116C, 0x1D11D0, 0x1D1200, 0x1D1204, 0x786F8
local DISC1_ONLY = 0x1D16AC                    -- the branch that skips the boot sequence on discs 2-4
local FIRST = 0x0C006498                     -- jal 0x80019260 at 0x801D1170, in the untouched overlay
local LOOP = { 0x3C08801D, 0x8D091200, 0, 0x01095021, 0x91441204, 0x25290001, 0xAD091200, 0x0C006498, 0, 0x08074474, 0 }
local MOVIE_CUE = 0x1F6C04                     -- the engine's cue id of the movie frame on screen
local m = function() return PCSX.getMemPtr() end
local function u32(a) local p = m(); return p[a] + p[a + 1] * 256 + p[a + 2] * 65536 + p[a + 3] * 16777216 end
local function put(a, v)
  local p = m()
  for i = 0, 3 do p[a + i] = math.floor(v / 256 ^ i) % 256 end
end

local movies, at = {}, nil
for v in tostring(MOVIES):gmatch("%d+") do movies[#movies + 1] = tonumber(v) end
if AT then
  at = {}
  for line in io.lines(AT) do
    local movie, off = line:match("^(%d+)%s+(%d+)")
    if movie then at[movie .. ":" .. off] = true end
  end
end

local patched, count, began, cue, pending = false, 0, 0, 0, nil
L.on_frame(function(n)
  if count == 0 and n > 600 then m()[DISC] = 1 end
  if not patched then
    if u32(CODE + 4) == FIRST then
      for i, word in ipairs(LOOP) do put(LATE + 4 * (i - 1), word) end
      put(CODE, LOOP[10]); put(CODE + 4, 0)      -- not reached yet: go straight to the loop
      put(DISC1_ONLY, 0)
      put(CNT, 0)
      for i, v in ipairs(movies) do m()[LIST + i - 1] = v end
      m()[LIST + #movies] = 255
      patched = true
      L.log("PATCHED f=" .. n)
    end
    return
  end
  if count == 0 and n > 4000 then error("movieview.lua: the boot sequence never ran") end
  local c = u32(CNT)
  if c ~= count then
    if count > 0 then L.log(string.format("ENDED movie=%d length=%d", movies[count], n - began)) end
    if c > #movies then L.stop(); return end
    count, began, cue, pending = c, n, 0, nil
    L.log(string.format("PLAY movie=%d f=%d", movies[c], n))
  end
  if count == 0 then return end
  local off, name = n - began, nil
  if at then
    if at[movies[count] .. ":" .. off] then name = off end
  else
    local now = u32(MOVIE_CUE)
    if now ~= cue then
      cue = now
      if now ~= 0 then
        L.log(string.format("TEXT %X", now))
        L.log(string.format("CUE movie=%d id=%X off=%d", movies[count], now, off))
        pending = n + 12
      end
    end
    if pending == n then name = off end
  end
  if name then L.shot(string.format("m%03d_%05d.png", movies[count], name)) end
end)
