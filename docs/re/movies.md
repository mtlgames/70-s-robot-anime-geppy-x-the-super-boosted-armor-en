# Movies and voice

`python -X utf8 tools/movies.py` -> `work/str/`: 2352-byte sector copies ffmpeg can read (`dumpsxiso` writes
2336), frame strips, `movies.tsv` (133 unique movies, 73 minutes). Video is MDEC 320x240 15 fps with XA audio
37.8 kHz stereo (verified with ffprobe on samples).

All 133 unique movies are transcribed with `faster-whisper` (`large-v3-turbo`, CUDA `float16`, **VAD off**) via
`work/whisper-venv/Scripts/python.exe -X utf8 tools/transcribe.py` -> `work/str/transcripts/<NAME>.tsv` and combined
`work/str/transcripts.tsv` (696 segments, 110.8 s total on RTX 5060; rebuildable). Rows include `avg_logprob` and
`no_speech_prob` so silence hallucinations (`ご視聴ありがとうございました`, `作詞・作曲・編曲 初音ミク` on music intros;
27 flagged in STR) can be filtered in phase 6.

| Group | Movies | Speech / Japanese text |
|---|---|---|
| Next-episode previews | `YK*` (22) | Narration; 予告 and the episode title burned in |
| Parody commercials and trailer | `*_CMS`, `CGK_CM1S/2S`, `KLU_CMS` | Voiced; product names and notices burned in |
| Opening / ending songs | `OPNG_XS, OPNG_XXS, ENDING1S, ENDING2S` | Sung; lyrics and staff credits burned in |
| Story | `PROLOGS, S51NM*, FINALE*, EIGABANS, ST3_EPS` | Voiced; little text (`PROLOGS` dedication, しかし…) |
| Transformations | `CHG_*` | Shouted attack calls |
| Attack and boss animations | `M*`, `DEV*`, `USI*`, `BDBA*`, `BANDAX*`, `JARG_X*`, others | Mix of shouts and short story dialogue (`BANDAX*`, `DEV1_X*`, `JARG_X*`, `USI_X*`) |

## In-stage XA audio (D11, verified)
`XA_1_1/*.XA` contains **29 unique files** (188 `file:ch` slots, **180 unique tracks** by payload MD5, 96.4 minutes
total, all 37.8 kHz stereo 4-bit ADPCM `coding=0x01`, 2336-byte sectors, 8-sector interleave). Each disc's tracks are
grouped into `_A` (longest) down to `_D`/`_E` (shortest):
- **Long tracks (`_A`, `BDBA.XA`, ~54-162 s):** full vocal theme/insert songs.
- **Medium/short tracks (`_B`, `_C`, `_D`, `_E`, `EXTRA*`, 1-65 s):** in-stage story dialogue, banter, and combat
  callouts (e.g., `DISK1_B ch0` Riki ejection scene, `DISK1_C ch0` villagers, `DISK1_D ch0/3/6` battle callouts,
  `DISK4_E ch0` boss line, `EXTRA5_B ch0` launch dialogue).
- Filename table in `SLPS_019.95`: file `0x04BCD4` (RAM `0x8005B4D4`, 21-byte stride). Playback starts at one clean
  entry point: `xa_ini(filename, ch, loop)` at `0x80026B40` (reads `0x8001A388` pos / `0x8001A3DC` size). Hooking
  `0x80026B40` uniquely identifies the active `(file_idx, ch)` and enables runtime subtitles over gameplay (decide
  exact renderer in phase 5).
- Full transcripts for all 180 unique tracks: `work/xa/transcripts/<digest>.tsv` and `work/xa/transcripts.tsv`
  (`tools/transcribe.py --xa-all`, 1,339 segments across 188 `file:ch` slots, 152.9 s on RTX 5060; 40 likely
  silence/music hallucinations flagged).

Subtitling options (decide in phase 5): burn into the STR frames (jPSXdec `-replaceframes`, needs Java; the patch
then carries re-encoded footage, `platform-ps1.md` §FMV) or draw at run time from a hook in the movie/XA players.
