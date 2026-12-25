-- voicelog.lua: log every in-stage voice track as it starts and shoot the cues our engine draws (docs/re/engine.md).
--   emu.py DISC --script tools/debug/warp.lua --var "SCENE='stage_1_1'" --script tools/debug/voicelog.lua ...
-- PLAY=<track 1-188> (needs --debugger off; written once the stage runs, at frame PLAY_AT) asks the game for a track by
-- calling nothing: it only fakes the "now playing" state, so the cue timing and drawing can be seen without the sound.
-- Shots: v<frame>_t<track>.png, 12 frames after each new cue (at most VMAX, default 40).
local GPV = 0x78610
local ENG_STATE = 0x1F6C00          -- first word: address of the cue on screen, 0 = none
local m = function() return PCSX.getMemPtr() end
local function u16(a) return m()[a] + m()[a + 1] * 256 end
local function u32(a) return u16(a) + u16(a + 2) * 65536 end
local lastTrack, lastCue, pending, shots = -1, 0, nil, 0
local lastMovie, moviePending = 0, nil
local fakeLeft, fakeLen

-- ENG="path of the disc's ENG.BIN": every 300 frames, check that nothing wrote over the resident engine, and that the
-- stack never reached the 512 bytes above its buffers (0x801FCE00).
local ENG_AT, GUARD, GUARD_LEN = 0x1F6C00, 0x1FCE00, 512
local image
if ENG then
  local f = assert(io.open(ENG, "rb"))
  image = f:read("*a")
  f:close()
end
local guarded, bad = false, 0
local function guard(n)
  local p = m()
  for i = 16, 63 do                             -- loaded yet? (the first 16 bytes are state)
    if p[ENG_AT + i] ~= image:byte(i + 1) then
      if guarded then L.log("ENGINE GONE f=" .. n); bad = bad + 1 end
      return
    end
  end
  for i = 16, ENG_SIZE - 1 do
    if p[ENG_AT + i] ~= image:byte(i + 1) then
      L.log(string.format("ENGINE HIT f=%d at=%08X", n, ENG_AT + i)); bad = bad + 1
      break
    end
  end
  for i = 0, GUARD_LEN - 1 do
    if guarded and p[GUARD + i] ~= 0xA5 then
      L.log(string.format("GUARD HIT f=%d at=%08X", n, GUARD + i)); bad = bad + 1
      guarded = false
      break
    end
  end
  if not guarded then
    for i = 0, GUARD_LEN - 1 do p[GUARD + i] = 0xA5 end
    guarded = true
    L.log("GUARD SET f=" .. n)
  end
end

L.on_frame(function(n)
  if image and n % 300 == 0 and bad < 5 then guard(n) end
  if PLAY and n >= (PLAY_AT or 10200) then
    if not fakeLeft then fakeLen = PLAY_LEN or 3000; fakeLeft = fakeLen end
    fakeLeft = math.max(1, fakeLeft - 2.5)          -- 150 sectors a second at 60 frames
    local p = m()
    p[GPV + 0x0C], p[GPV + 0x0D] = PLAY, 0
    p[GPV + 0x27A], p[GPV + 0x27B] = 1, 0
    p[GPV + 0x278], p[GPV + 0x279] = fakeLen % 256, math.floor(fakeLen / 256)
    local left = math.floor(fakeLeft)
    p[GPV + 0x26C], p[GPV + 0x26D] = left % 256, math.floor(left / 256)
  end
  local on = u16(GPV + 0x27A)
  local track = on == 1 and u32(GPV + 0x0C) or 0
  if track ~= lastTrack then
    L.log(string.format("VOICE f=%d track=%d len=%d loop=%d", n, track, u16(GPV + 0x278), u32(GPV + 0x27C)))
    lastTrack = track
  end
  local cue = u32(ENG_STATE)
  if cue ~= lastCue then
    if cue ~= 0 then
      L.log(string.format("CUE f=%d track=%d at=%08X played=%d", n, track, cue,
                          u16(GPV + 0x278) - u16(GPV + 0x26C)))
      pending = n + 12
    end
    lastCue = cue
  end
  local movie = u32(ENG_STATE + 4)
  if movie ~= lastMovie then
    if movie ~= 0 then
      L.log(string.format("MOVIE f=%d cue=%08X", n, movie))
      moviePending = n + 6
    end
    lastMovie = movie
  end
  if moviePending == n then
    moviePending = nil
    L.shot(string.format("m%06d_%08X.png", n, lastMovie))
  end
  if pending == n and shots < (VMAX or 40) then
    shots, pending = shots + 1, nil
    L.shot(string.format("v%06d_t%03d.png", n, lastTrack))
  end
end)
