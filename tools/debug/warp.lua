-- Debug warp: from a cold boot, drive the title and either replace the stage NEW GAME loads or walk to a menu.
--   emu.py <disc>.cue --out D --script tools/debug/warp.lua --var "SCENE='stage_8_1'" --frames 16000 --sheet
-- No exec hooks, so no --debugger. Scene list, ids and RAM: docs/re/flow.md.
-- Without SCENE it only logs the SCENE_FLAG check (scene_states.py --sav-cases).
-- Options: --var DUMP=N writes ram.bin at frame N; --var UNLOCK=1 opens every library entry (on in library scenes);
-- --var NOSKIP=1 lets a stage's crawl and movies play (else Start/Circle presses skip them until SKIP_END).
local GP = 0x78610           -- $gp 0x80078610 (lui 0x8008, addiu -0x79f0)
local ID, MODE = 0x178, 0x22c
local UNLOCKS, NUNLOCK = 0x78950, 24  -- library unlock bytes (cleared by the reset at 0x80020AEC)
-- NEW GAME's reset writes module 0 and asks for its disc in the same frame, which on discs 2-4 is the "insert
-- disc 1" screen: nop that one store (sb $zero,0x178($gp) at 0x80020BC4) so our id survives it
local RESET_STORE = 0x20BC4
local PATCH_AT = 1900        -- the EXE is loaded (code patches earlier are overwritten) and the menus not yet run
local PICK_END = 3700        -- the picked stage has started loading by then
local SKIP_END = 7200        -- stop skipping: the stage itself runs from about here

-- Title route, all frames from a cold boot: Start at 2000 skips the logos, Start at 2300 on PRESS START opens
-- GAME START / OPTION / EXTRA MODE / EXIT; GAME START then opens NEW GAME / DATA LOAD / EXIT
local MENU = { { 2000, "start" }, { 2300, "start" } }

local function route(base, ...)
  local t = {}
  for _, p in ipairs(base) do t[#t + 1] = p end
  for _, p in ipairs({ ... }) do t[#t + 1] = p end
  return t
end

local SCENES = {
  press_start = { press = { { 2000, "start" } } },
  main_menu = { press = MENU },
  load_menu = { press = route(MENU, { 2600, "circle" }) },
  data_load = { press = route(MENU, { 2600, "circle" }, { 2900, "down" }, { 2950, "circle" }) },
  option = { press = route(MENU, { 2600, "down" }, { 2650, "circle" }) },
  controller = { press = route(MENU, { 2600, "down" }, { 2650, "circle" }, { 3100, "down" }, { 3140, "down" },
    { 3180, "down" }, { 3220, "down" }, { 3260, "down" }, { 3300, "circle" }) },
  extra_menu = { press = route(MENU, { 2600, "down" }, { 2650, "down" }, { 2700, "circle" }) },
  library_grid = { unlock = true,
    press = route(MENU, { 2600, "down" }, { 2650, "down" }, { 2700, "circle" }, { 3100, "circle" }) },
  library_entry = { unlock = true,
    press = route(MENU, { 2600, "down" }, { 2650, "down" }, { 2700, "circle" }, { 3100, "circle" },
      { 3700, "circle" }) },
}
-- stage_<n>_<m> (normal), ex_ (EX), r64_ (R-64), usa_ (USA): ids 0x00.., 0x10.., 0x20.., 0x30..
-- What the title's mode select writes for each (title code 0x801CECE0 and 0x801CBFD0): mode 0x8007883C,
-- group 0x80078814, pilot 0x80197802. star_ is The Star Geppys: the normal stages with story scenes of its own.
-- lost<p>_ (chapters 5-8): 0x800786FA, set as chapter 4 ends, is the pilot who died (0-2) and picks that route's story
-- scenes; NEW GAME leaves 0xFF there, so a bare stage_5_1 and later has no story scenes at all
local MODES = {
  star = { base = 0x00, mode = 1, group = 0, pilot = 0 },
  lost0 = { base = 0x00, mode = 0, group = 0, pilot = 0, lost = 0 },
  lost1 = { base = 0x00, mode = 0, group = 0, pilot = 0, lost = 1 },
  lost2 = { base = 0x00, mode = 0, group = 0, pilot = 0, lost = 2 },
  stage = { base = 0x00, mode = 0, group = 0, pilot = 0 },
  ex = { base = 0x10, mode = 2, group = 1, pilot = 0 },
  r64 = { base = 0x20, mode = 5, group = 2, pilot = 0 },
  usa = { base = 0x30, mode = 7, group = 0, pilot = 0 },
}
local function stage_scene(m, s)
  return { id = m.base + s, mode = m.mode, group = m.group, pilot = m.pilot, lost = m.lost,
    press = route(MENU, { 2606, "circle" }, { 3212, "circle" }) }
end
for prefix, m in pairs(MODES) do
  for s = 0, 15 do
    SCENES[string.format("%s_%d_%d", prefix, math.floor(s / 2) + 1, s % 2 + 1)] = stage_scene(m, s)
  end
end
-- EX's other two pilots (modes 3 and 4)
SCENES.ex_pilot2_1_1 = stage_scene({ base = 0x10, mode = 3, group = 1, pilot = 1 }, 0)
SCENES.ex_pilot3_1_1 = stage_scene({ base = 0x10, mode = 4, group = 1, pilot = 2 }, 0)

-- Scenes that are a stage plus something done to it: the stage's end (CLEAR), its last life (LIVES), more presses
-- They let the movies play: a skip's Start would pause the stage just when CLEAR or LIVES has to act on it
local function after(stage, extra)
  local t = { noskip = true }
  for k, v in pairs(SCENES[stage]) do t[k] = v end
  for k, v in pairs(extra) do t[k] = v end
  return t
end
for _, m in ipairs({ "stage", "ex", "r64", "usa" }) do
  SCENES["ending_" .. m] = after(m .. "_8_2", { clear = 9000 })
end
SCENES.save_prompt = after("stage_1_2", { clear = 9000 })
SCENES.card_screen = after("stage_1_2", { clear = 9000,
  press = route(SCENES.stage_1_2.press, { 23000, "circle" }) })
SCENES.card_confirm = after("stage_1_2", { clear = 9000,
  press = route(SCENES.stage_1_2.press, { 23000, "circle" }, { 24600, "circle" }) })
-- answers Yes, so the game writes a real save to the card (regen.py's --sav-cases fixture)
SCENES.card_write = after("stage_1_2", { clear = 9000,
  press = route(SCENES.stage_1_2.press, { 23000, "circle" }, { 24600, "circle" }, { 25200, "left" },
    { 25400, "circle" }) })
SCENES.game_over = after("stage_1_1", { lives = 9000 })
-- Loading a save or starting an extra mode shows NOW/K_325 plus a random number below 24 (title code 0x801D0E60, called
-- at 0x801D17D0): here NEW GAME shows it too, and always K_341
SCENES.now_loading = after("stage_1_1", { loading = 341 })

local scene = SCENE and SCENE ~= "" and (SCENES[SCENE] or error("warp.lua: no scene " .. tostring(SCENE))) or nil
local ram = function() return PCSX.getMemPtr() end

local last
L.on_frame(function(n)
  if scene then
    if n == PATCH_AT and scene.id then
      for i = 0, 3 do ram()[RESET_STORE + i] = 0 end
    end
    -- String viewer: the card message routine (0x80025DCC, ids 0-25) prints message STRING whatever it was asked
    -- for, by turning both reads of its argument (0x80025DE0, 0x80025DF4) into addiu $v0,$zero,STRING
    if STRING and n == PATCH_AT then
      for _, at in ipairs({ 0x25DE0, 0x25DF4 }) do
        local word = { STRING, 0, 0x02, 0x24 }
        for i = 0, 3 do ram()[at + i] = word[i + 1] end
      end
    end
    for _, p in ipairs(scene.press) do
      if p[1] == n then L.press(p[2], 6) end
    end
    if scene.id and n >= 2606 and n < PICK_END then
      ram()[GP + ID] = scene.id
      ram()[GP + MODE] = scene.mode
      ram()[0x78814] = scene.group
      ram()[0x197802] = scene.pilot
      if scene.lost then ram()[0x786FA] = scene.lost end
    end
    if scene.id and not (NOSKIP or scene.noskip) and n > PICK_END and n <= SKIP_END then
      if n % 600 == 0 then L.press("start", 6) end   -- Start skips movies and crawls, Circle does not
      if n % 600 == 300 then L.press("circle", 6) end
    end
    -- a skip's Start that landed in the stage paused it (0x80078708 = 1 while paused): unpause
    if scene.id and not (NOSKIP or scene.noskip) and n > SKIP_END and n % 300 == 0 and ram()[0x78708] == 1 then
      L.press("start", 6)
    end
    if scene.loading and n < PICK_END and ram()[0x1D0E60] == 0x45 and ram()[0x1D0E62] == 0x43 and ram()[0x1D0E63] == 0x24 then
      ram()[0x1D0E60] = scene.loading % 256          -- addiu $v1,$v0,0x145 becomes addiu $v1,$zero,<picture>
      ram()[0x1D0E62] = 0x03
      for i = 0, 3 do ram()[0x1D17C8 + i] = 0 end    -- the branch round the call
    end
    if n == (CLEAR or scene.clear) then ram()[0x7873E] = CLEARVAL or 0 end
    if n == (LIVES or scene.lives) then ram()[0x78740] = 0 end
    if (scene.unlock or UNLOCK) and n >= 2000 then
      for i = 0, NUNLOCK - 1 do ram()[UNLOCKS + i] = 0xFF end
    end
  end
  if SCENE_FLAG then
    local ok = ram()[SCENE_FLAG % 0x200000] == SCENE_VAL
    if ok ~= last then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (SCENE or "-") .. " frame " .. n)
      last = ok
    end
  end
  if n % 600 == 0 then
    L.log(string.format("f=%d id=%02X mode=%d loop=%d lives=%d pause=%d", n, ram()[GP + ID], ram()[GP + MODE],
      ram()[0x7873E], ram()[0x78740], ram()[0x78834]))
  end
  if DUMP and n == DUMP then L.dump_ram("ram.bin") end
end)
