# Disc layout and containers

Verified on the four dumps (`rom.sha1`) with mkpsxiso 2.30 `dumpsxiso`, run from `work/ex/` with relative `-x d1..d4`.
Rebuilding all four discs with `tools/build.py --verify` (mkpsxiso 2.30) is byte-identical to `rom.sha1`.

## Files
- `SLPS_019.95..98`: the executable, **identical on all 4 discs** (verified, byte compare). PS-X EXE, entry 0x80026A74,
  text loaded at 0x80010000, size 0x68800, file offset 0x800. RAM address = 0x80010000 + offset - 0x800.
- `GAME??.BIN`, `EX1/`, `EX2/`, `EX3/GAME??M.BIN`: stage code overlays. No text in them (Shift-JIS scan: noise only).
- `TITLE.BIN`: title overlay, no Japanese strings.
- `DATA/`, `BOSS/`, `SAKI/`, `KAMI/`, `ROLET/`: resource archives (below). A disc carries only its own stages'
  files; shared ones (`KM8xx`, `SL9xx` ...) repeat across discs, so a build patches each archive on every disc that has it.
- `NOW/K_325..349.TIZ`: "Now Loading" pictures, loose TIZ files.
- `STR_00/`, `STR_01/`: 133 unique movies (`docs/re/movies.md`). `XA_1_1/`: XA voice and music.
- `CDEND.DAT`: 32 MiB of zeros (padding).

## Resource archive (verified: every archive on 4 discs parses, members in bounds) - `tools/arc.py`
Directory of 32-byte entries from offset 0, while the entry starts with `..\`:
`name[20]` NUL padded (`..\TIM\P_510.TIM`), `u32 offset/4`, `u32 size in bytes`, `u32 0`.
Members are stored raw, 4-byte aligned. Types: TIM, TIZ, ANM (animation), EVT (event script, no text), DAT, MIM.
Some archives hold further directories as members.
All 426 `.BIN` archives across discs 1-4 have a `0x1000`-aligned directory header, 4-byte-aligned members, zero-byte
gaps/tail, and repack byte-identically with `arc.pack(arc.unpack(raw))` (verified in `tests/test_identity.py`).

## TIZ: TIM with a compressed pixel block (verified: all 1715 unique images decode) - `tools/tim.py`
TIM header and CLUT are stored plain. The pixel block keeps its rect, then:
`u16 0x0302`, `u32 unpacked size`, `u16[64]` dictionary (`length << 12 | offset from the 0x0302 word`), stream.
Stream byte `c`, `n = (c & 0x3F) + 1`: `00` one byte n times, `40` a byte pair n times, `80` n literals,
`C0` dictionary entry `c & 0x3F`.
- Decompressor: 0x80015A70 (streaming, a slice per frame), setup 0x80015CA0; read in MIPS disassembly.
- Dictionary lookup (`0x80015C1C`/`0x80015C20`): `start = entry & 0x3FF` (offset `< 0x400`), `length = entry >> 12` (1..15).
- Stream start = table offset of the last non-zero entry plus its length (0x86 when the table is empty).
- In all 1,217 TIZ files, the TIM block length field holds the uncompressed `w*h*2+12` length (except `K_577.TIZ`,
  where `plen=228` is shorter than `usize=240`); the game reads on.
- Compressor: `tools/tim.py` `pack()` (dict + RLE1 + RLE2 + literal, no-dict fallback when smaller). Verified
  byte-identical roundtrip on all 1,715 unique TIM/TIZ images across discs 1-4 (total TIZ payload 16,720,393 B vs
  18,119,924 B original = 92.3%; 20 small files slightly larger, max +559 B). The unpacked size is free; the file
  must still fit the archive and its load buffer.
