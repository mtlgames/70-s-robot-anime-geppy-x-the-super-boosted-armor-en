-- autoplay.lua: with warp.lua, plays a chapter (stages N-1 and N-2) by itself, up to the start of the next one.
-- Start at N-1: a stage N-2 entered by a warp has no robot in it, its state comes from N-1.
--   emu.py DISC --script tools/debug/warp.lua --var "SCENE='stage_1_1'" --var NOSKIP=1 --script tools/debug/autoplay.lua
-- Armour and lives are pinned, fire is held, the robot moves up and down. A boss loses a twentieth of its health a
-- second until little is left (all at once would skip what it says on the way). Acts only while the stage's main loop
-- runs (0x8007873E = 1), so crawls, movies and story scenes play untouched. No exec hooks, so no --debugger.
-- Options: PLAY_FROM (default 7300); BOMB=N presses Triangle every N frames; EVERY=N shoots every N frames (default 90,
-- or 30 where captions come) as p<frame>.png, and every new voice cue as c<frame>.png, movies left out; GO_ON=1 plays on to the end of the mode.
local ARMOUR, LIVES, LOOP, ID = 0x193DCE, 0x78704, 0x7873E, 0x78788
local CODE_LO, CODE_HI = 0x1BFB60, 0x1D6000      -- where an overlay's health bar is drawn
local DATA_LO, DATA_HI = 0x190000, 0x1F6B60      -- the object pool and the overlay's variables: the boss is among them
local STAGE_CUE, MOVIE_CUE = 0x1F6C00, 0x1F6C04
local m = function() return PCSX.getMemPtr() end
local function u16(a) local p = m(); return p[a] + p[a + 1] * 256 end
local function u32(a) return u16(a) + u16(a + 2) * 65536 end
local function put16(a, v) local p = m(); p[a], p[a + 1] = v % 256, math.floor(v / 256) end

-- The bar's code: lui a0 / lhu / lhu / lw a0,LO(a0) / addiu v1,v1,9 / addu v0,v0,v1. LO is the health shown.
local function find_gauge()
  for a = CODE_LO, CODE_HI, 4 do
    if u32(a) == 0x24630009 and u32(a + 4) == 0x00431021 and u16(a - 2) == 0x8C84 and u16(a - 14) == 0x3C04 then
      local lo = u16(a - 4)
      return (u16(a - 16) * 65536 + lo - (lo >= 0x8000 and 65536 or 0)) % 0x200000
    end
  end
end

local function value(a) return a > 0 and u16(a) or u16(-a) + u16(2 - a) end
-- the bar shows v: exactly, or, for a boss with a bar per phase (stage 6-2: 32000 as four of 8000), less whole bars
local function shows(v, health, full) return v == health or (v > health and v <= 4 * full and (v - health) % full == 0) end

local gauge, module, first, last, found, step, calm, last_bit, finished = nil, nil, nil, 0, {}, 0, 0, 0, 0
local function drain(n)
  local id = m()[ID]
  if id ~= module then
    module, gauge, found, last = id, find_gauge(), {}, 0
    L.log(string.format("GAUGE id=%02X at=%X", id, gauge or 0))
  end
  if not gauge then return end
  local health, full = u32(gauge), u32(gauge + 4)
  if health == 0 or health > 32000 or full == 0 or full > 32000 then last = 0; found = {}; return end
  calm = health == last and calm + 1 or 0
  if calm == 3 and health < full and health ~= found.at then
    -- the object's own health: the halfwords that agree with the bar at rest (it follows a frame later) at two values
    -- (a boss in two parts, as in stage 2-1, has a bar that is the sum of two neighbours: listed as -address)
    local now = { at = health }
    if #found == 0 or not found.sure then
      if #found > 0 then
        for _, a in ipairs(found) do if shows(value(a), health, full) then now[#now + 1] = a end end
        now.sure = #now > 0
      else
        local before = 0
        for a = DATA_LO, DATA_HI, 2 do
          local v = u16(a)
          if a < gauge or a > gauge + 6 then
            if shows(v, health, full) then now[#now + 1] = a
            elseif v + before == health and v > 0 and before > 0 then now[#now + 1] = 2 - a end
          end
          before = v
        end
      end
      found = now
      if found.sure then
        L.log(string.format("BOSS f=%d health=%d of %d at=%X (%d)", n, health, full, found[1], #found))
      end
    end
  end
  last = health
  if found.sure and n >= step and calm >= 2 then
    step = n + 60
    local least = math.max(60, math.floor(full / 60))
    last_bit = health <= least and last_bit + 1 or 0
    if last_bit > 0 and last_bit % 4 == 0 then L.press("triangle", 6) end    -- the super attack: shots may never hit it
    -- a minute and a half on and still there: out of this robot's reach (stage 2-2's submarine). At 0 it dies as usual;
    -- not sooner: a boss of the movie version, set to 0 while an attack takes it off screen, never comes back. First to
    -- 1, so that the next hit kills it: the Fake Geppy (6-1) set to 0 between two hits fights on for ever
    if last_bit > 90 and #found <= 4 then
      finished = finished + 1
      for _, a in ipairs(found) do
        for part = math.abs(a), a < 0 and 2 - a or a, 2 do
          if u16(part) <= least then put16(part, finished % 3 == 0 and 0 or math.min(u16(part), 1)) end
        end
      end
      L.log("FINISHED OFF f=" .. n .. (finished % 3 == 0 and " to 0" or " to 1")); last_bit = 45
    end
    if health > least and #found <= 4 then
      for _, a in ipairs(found) do
        if not shows(value(a), health, full) then found = {} break end
        local bite = math.min(math.floor(full / 20), health - least)
        for part = math.abs(a), a < 0 and 2 - a or a, 2 do
          local v = u16(part)
          if v > least then put16(part, math.max(least, v - bite)) end
        end
      end
    end
  end
end

-- Movies are the only thing in 24-bit colour; tour.py movies shows them.
local film24 = {}
local function film()
  local depth = tonumber(PCSX.GPU.takeScreenShot().bpp)
  if not film24[depth] then film24[depth] = true; L.log("DEPTH " .. tostring(depth)) end
  return depth == 1 or depth == 24
end

local t, idle, boss, cue, shown, over, changed = 0, 0, 0, 0, nil, nil, nil
L.on_frame(function(n)
  if n < 2600 then return end
  local id = m()[ID]
  if n == (PLAY_FROM or 7300) then first = id end
  -- pictures
  local now = u32(STAGE_CUE)
  if now ~= cue then
    cue = now
    if now ~= 0 then L.log(string.format("TEXT %X", now)); shown = n + 10 end
  end
  boss = gauge and u32(gauge + 4) > 0 and u32(gauge + 4) <= 32000 and boss + 1 or 0
  -- captions stay about two seconds: closer together in story scenes, as a stage starts and as a boss arrives
  local every = EVERY or ((m()[LOOP] ~= 1 or t < 700 or (boss > 0 and boss < 700)) and 30 or 90)
  if (shown == n or n % every == 0) and not film() then
    L.shot(string.format(shown == n and "c%06d.png" or "p%06d.png", n))
  end
  -- the end: the next stage runs
  idle = m()[LOOP] == 1 and 0 or idle + 1
  if first and idle > 0 then                     -- skips nothing. A mode's own title menu wants Circle; after a chapter
    local beat = n % 300                         -- "Record the broadcast so far?" wants NO, the save screen X
    if beat == 0 and id ~= first then L.press("down", 6)
    elseif beat == 40 then L.press("circle", 6)
    elseif beat == 150 then L.press("cross", 6) end
  end
  -- module: a stage has been played (American mode's intro alone is longer than this)
  if module and GO_ON and idle > 12000 then L.log("STAGE LEFT f=" .. n); L.stop() end
  if first and id ~= first and id ~= first + 1 and not GO_ON then
    changed = changed or n
    if m()[LOOP] == 1 then
      over = over or n
      if n > over + 600 then L.log("NEXT STAGE f=" .. n); L.stop() end
      return
    elseif n > changed + 9000 then               -- the "insert disc" screen waits for ever
      L.log("STAGE LEFT f=" .. n); L.stop()
    end
  end
  if not first or m()[LOOP] ~= 1 then t = 0; return end
  t = t + 1
  m()[LIVES] = 3
  local hp = u16(ARMOUR)
  if hp > 0 and hp < 300 then put16(ARMOUR, 300) end
  if (id >= 0x10 or m()[0x7883C] == 1) and t < 900 then     -- an extra mode's title menu already counts as the main loop: up or down
    if t % 150 == 0 then L.press("circle", 6) end   -- would leave the cursor on EXIT
    return
  end
  if t < 120 then return end
  drain(n)
  if t % 8 == 0 then L.press("square", 4) end
  local phase = t % 240
  if phase == 0 then L.press("down", 70) elseif phase == 120 then L.press("up", 70) end
  if BOMB and t % BOMB == 0 then L.press("triangle", 6) end
end)
