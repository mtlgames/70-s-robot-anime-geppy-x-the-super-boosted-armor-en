-- tutorial.lua: shows the pilots' drill (archive RL111, EYE_K_052-081), which no code in the game calls: its routine in
-- GAME11.BIN (0x801EE5EC) has no caller on any disc. With warp.lua, SCENE='stage_1_1' and NOSKIP=1 on disc 1:
-- the call at 0x801EE2C8 (the launch scene, 0x801EE420) is turned to it before that code first runs.
-- SKILL=1 follows the drill (each button in turn), SKILL=0 presses nothing: the closing words depend on the score.
-- Shots t<frame>.png every 60 frames once the drill has started.
local CALL, LAUNCH, DRILL = 0x1EE2C8, 0x0C07B908, 0x0C07B97B
local BUTTONS = { "square", "cross", "triangle", "r1", "l1", "circle" }
local function u32(a)
  local p = PCSX.getMemPtr()
  return p[a] + p[a + 1] * 256 + p[a + 2] * 65536 + p[a + 3] * 16777216
end

local turned
L.on_frame(function(n)
  if n < 3700 then return end
  if not turned and u32(CALL) == LAUNCH then
    local p = PCSX.getMemPtr()
    for i = 0, 3 do p[CALL + i] = math.floor(DRILL / 256 ^ i) % 256 end
    turned = n
    L.log("DRILL call turned f=" .. n)
  end
  if not turned then
    if n > 20000 then error("tutorial.lua: the launch call never came") end
    return
  end
  if n % 60 == 0 then L.shot(string.format("t%06d.png", n)) end
  if SKILL == 1 then
    local button = BUTTONS[math.floor(n / 240) % #BUTTONS + 1]
    if n % 240 < 120 then
      if n % 8 == 0 then L.press(button, 4) end
    elseif n % 240 == 120 then L.press(button, 100) end
  end
end)
