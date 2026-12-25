# Movies and voice

`python -X utf8 tools/movies.py` -> `work/str/`: 2352-byte sector copies ffmpeg can read (`dumpsxiso` writes
2336), frame strips, `movies.tsv` (133 unique movies, 73 minutes). Video is MDEC 320x240 15 fps with XA audio
37.8 kHz stereo (verified with ffprobe on samples). Speech and text below were judged from 10 frames per movie:
confirm by listening in phase 4.

| Group | Movies | Speech / Japanese text |
|---|---|---|
| Next-episode previews | `YK*` (22) | Narration; 予告 and the episode title burned in |
| Parody commercials and trailer | `*_CMS`, `CGK_CM1S/2S`, `KLU_CMS` | Voiced; product names and notices burned in |
| Opening / ending songs | `OPNG_XS, OPNG_XXS, ENDING1S, ENDING2S` | Sung; lyrics and staff credits burned in |
| Story | `PROLOGS, S51NM*, FINALE*, EIGABANS` (271 s) | Voiced; little text (`PROLOGS` dedication, しかし…) |
| Transformations | `CHG_*` | Shouted attack calls |
| Attack and boss animations | `M*`, `DEV*`, `USI*`, `BDBA*`, others | Mostly shouts, none seen |

In-stage voice is in `XA_1_1/*.XA` (29 files, 701 MiB over the 4 discs with repeats), not looked into yet.
No speech-to-text is installed (`faster-whisper` needed for phase 4; the machine has an RTX 5060).

Subtitling options (decide in phase 5): burn into the STR frames (jPSXdec `-replaceframes`, needs Java; the patch
then carries re-encoded footage, `platform-ps1.md` §FMV) or draw at run time from a hook in the movie player.
