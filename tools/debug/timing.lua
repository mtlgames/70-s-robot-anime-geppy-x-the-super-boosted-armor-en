-- timing.lua: when does each module load and each movie start and end? For comparing a build's speed with the original.
-- Logs "MODULE f=.. id=.." when 0x80078788 (module state) changes and "STREAM f=.. sector=.." every 60 frames while the
-- CD position moves in a movie: the player's frame counter (0x800924D0 + 0x00..0x3C, all words that changed).
local m = function() return PCSX.getMemPtr() end
local function u32(a)
  local p = m()
  return p[a] + p[a + 1] * 256 + p[a + 2] * 65536 + p[a + 3] * 16777216
end
local last = {}
L.on_frame(function(n)
  if n % 60 ~= 0 then return end
  local t = {}
  for i = 0, 0x3C, 4 do
    local v = u32(0x924D0 + i)
    if v ~= last[i] then t[#t + 1] = string.format("%02X=%X", i, v) end
    last[i] = v
  end
  if #t > 0 then L.log("STREAM f=" .. n .. " " .. table.concat(t, " ")) end
end)
