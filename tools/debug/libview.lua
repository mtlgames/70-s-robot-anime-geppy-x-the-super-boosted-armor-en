-- libview.lua: library viewer. From warp.lua's scene library_entry (entry 1, everything unlocked) it shoots every page of
-- FIRST..LAST (0-163) as l<entry>_<page>.png, scrolling with Down and going on with R1, as a player would.
--   emu.py DISC1 --script tools/debug/warp.lua --var "SCENE='library_entry'" --script tools/debug/libview.lua \
--     --var FIRST=0 --var LAST=40 --frames 60000
-- MOVIE=1 plays the movie of entry LAST and shoots s<frame>.png for 15 seconds (another disc's movie: "Insert DISC",
-- then OK without changing it: "Wrong DISC"). LOCKED=N writes N (one bit an entry) in the unlock bytes.
-- FIRST is reached by writing the entry number before the entry opens. TITLE.BIN variables: state (2 = waiting for a
-- button), entry, pages of text, page shown.
local STATE, ENTRY, PAGES, PAGE, OPEN = 0x1D2AE4, 0x1D2AEC, 0x1D2B6C, 0x1D2B70, 0x1D2AE0
local ENTRIES = 164
local function u32(a) local p = PCSX.getMemPtr(); return p[a] + p[a + 1] * 256 end
local first, last = FIRST or 0, LAST or ENTRIES - 1
local calm, key, asked, played = 0, "", 0, nil

L.on_frame(function(n)
  if LOCKED and n >= 2000 then      -- after warp.lua's own write in the same frame
    for a = 0x78950, 0x78967 do PCSX.getMemPtr()[a] = LOCKED end
  end
  if n < 3800 then return end
  if played then
    if n - played == 480 then L.press("circle", 6) end      -- OK with the same disc still in
    if (n - played) % 30 == 0 then L.shot(string.format("s%06d.png", n)) end
    if n - played >= 900 then L.stop() end
    return
  end
  if u32(OPEN) ~= 1 or u32(STATE) ~= 2 then calm = 0; return end
  calm = calm + 1
  local entry, page, pages = u32(ENTRY), u32(PAGE), u32(PAGES)
  if calm == 1 and n < 5000 and entry ~= first and key == "" then
    -- one before the first, then R1: the game loads the entry itself
    PCSX.getMemPtr()[ENTRY] = (first - 1) % ENTRIES
    L.press("r1", 6)
    return
  end
  local now = entry .. "_" .. page
  if calm == 14 and now ~= key then
    key = now
    L.log(string.format("ENTRY %d page %d of %d f=%d", entry, page, pages, n))
    L.shot(string.format("l%03d_%d.png", entry, page))
  end
  if calm == 18 then
    if MOVIE and entry == last then L.press("circle", 6); played = n; L.log("PLAYED f=" .. n)
    elseif page < pages - 1 then L.press("down", 6)
    elseif entry == last then L.log("ALL SHOWN f=" .. n); L.stop()
    else L.press("r1", 6) end
  end
  if calm > 200 then calm = 0; asked = asked + 1; L.log("STUCK " .. now); if asked > 5 then L.stop() end end
end)
