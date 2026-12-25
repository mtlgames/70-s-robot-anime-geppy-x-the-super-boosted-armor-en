-- saverow.lua: from a state at the save prompt (tools/debug/cards.py makes it), show one card message or one kind of
-- save. Frames count from the loaded state.
--   STRING=0-25                                        that message in the save screen's box
--   ROW_MODE=0-7 ROW_EP=N ROW_AGAIN=0/1 ROW_ROUTE=0-2 ROW_LIB=N    slot 1's save is listed as that kind
--                                                      (row.png), then overwritten by one (the title on the card)
-- Three routines read those numbers: 0x80025DCC (message id), 0x800251A8 (the list's rows, from a 16-byte record) and
-- 0x8002328C (the title in the card's file header, from the game state at 0x80193898). Their reads become constants.
-- ROW_EP: two per episode from 0, 15 = cleared, plus 0x10 in modes 2-4 and 0x20 in mode 5.
local press = STRING and { { 60, "circle" }, { 1660, "circle" } }
  or { { 60, "circle" }, { 1660, "circle" }, { 2260, "left" }, { 2460, "circle" } }

local function constant(at, reg, value)         -- addiu reg, $zero, value
  local m = PCSX.getMemPtr()
  m[at], m[at + 1], m[at + 2], m[at + 3] = value % 256, math.floor(value / 256), reg, 0x24
end
local V0, V1 = 2, 3

L.on_frame(function(n)
  for _, p in ipairs(press) do
    if p[1] == n then L.press(p[2], 6) end
  end
  if n == 1600 and not STRING then L.shot("row.png") end
  if n ~= 30 then return end                    -- at frame 1 the state is not loaded yet
  if STRING then
    constant(0x25DE0, V0, STRING)
    constant(0x25DF4, V0, STRING)
    return
  end
  constant(0x2531C, V1, ROW_EP or 0)            -- the list
  constant(0x25364, V1, ROW_ROUTE or 0)
  constant(0x2537C, V1, ROW_LIB or 100)
  constant(0x25394, V1, ROW_MODE or 0)
  constant(0x253AC, V1, ROW_AGAIN or 0)
  for _, at in ipairs({ 0x232B0, 0x232CC, 0x232EC, 0x23308, 0x23328, 0x23344, 0x23364 }) do
    constant(at, V1, ROW_EP or 0)               -- the title
  end
  constant(0x23388, V0, ROW_MODE or 0)
  constant(0x233EC, V1, ROW_AGAIN or 0)
  constant(0x2348C, V1, ROW_AGAIN or 0)
  constant(0x23524, V0, ROW_ROUTE or 0)
end)
