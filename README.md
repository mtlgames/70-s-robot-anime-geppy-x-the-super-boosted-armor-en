# 70's Robot Anime: Geppy-X - The Super Boosted Armor English translation

Unofficial English fan translation of **70's Robot Anime: Geppy-X - The Super Boosted Armor** (PlayStation, 4 discs,
Aroma, 1999): the source text and tools that build the patch. No pre-patched discs.

**Just want to play?** Download the patch from [Releases](../../releases) (when one is published) and follow its README
([how to patch](docs/release/README.md)). This repository holds no game data you can play; you need your own dump of
the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, mistranslations, typos, overflow, crashes.
Attaching a savestate helps most.

## Translation status

| Part | Status |
|---|---|
| Movies, story scenes and stage voice lines | Subtitled |
| Menus and memory card messages | Translated |
| Title cards, boss names, Beast Library and other pictures | Redrawn in English |
| Song lyrics and staff credits burned into movies | Japanese (songs have subtitles; staff list below) |
| Theme songs during stages | Not subtitled, on purpose |

Known limits: the Japanese was transcribed by speech recognition and corrected by AI, and nobody has checked it by ear.
Company names and decoration in the staff roll stay as they are, and so do the shop banners in the first stage of The
Star Geppys, kanji emblems on some enemies' costumes and marks too small to read.

## Supported dump

The Japanese release, four discs, raw `.bin` + `.cue`. The tools and patches refuse any other dump.

| Disc | Size (bytes) | SHA-1 |
|---|---|---|
| 1 | 709,026,864 | `09af4611392f035c3a770f820e8e66781743d193` |
| 2 | 751,734,480 | `8b3ae82778b89b571969d0b158be1a6f416d61b5` |
| 3 | 743,643,600 | `46571809430ba6a25051191c44752f139af7448c` |
| 4 | 658,583,520 | `a871ba1998501c164d4d7125120f156cc41fafae` |

Tested in PCSX-Redux (headless QA build), not on a real console. Start from a cold boot.

## Building

Put the dump in `rom/`, fetch the tools listed in `AGENTS.md`, then `python -X utf8 tools/build.py`.
`python -X utf8 tools/check.py` runs the tests and lints.

## What's here

| Path | What it is |
|---|---|
| `script/` | Every subtitle and picture text: Japanese and English. Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Disc archives, images, subtitles, build, checks, release. |
| `asm/` | The subtitle code added to the game. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/` | Reverse-engineering notes (`re/`), decisions, status, fonts and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |

## Staff of the original game

From the Japanese credits burned into the opening and ending movies. Romanised names are readings we could not all
confirm; the Japanese is what the screen shows.

**Opening.** Planning: Akihide Obara (小原明英). Original work and mechanical concept: Akira Yamato (八的あきら).
Character design: Yorihisa Uchida (内田順久). Mechanical design: Tatsuya Suzuki (鈴木竜也), Takuya Suzuki (鈴木卓也).
Theme song "Geppy-X no Uta": words and music Akira Yamato, arrangement Masashi Ogata (尾形雅史), sung by Isao Sasaki
(ささきいさお), Toshiba EMI. Cooperation: Aoshima Bunka Kyozai Co. (青島文化教材社). Production manager: Shoichi Kumabe
(隈部昌一). Production cooperation: Studio MAX, Studio Kyuma (九魔). Production: Aroma.

**Voice cast.** Kei: Akira Kamiya (神谷明). Jin: Show Hayami (速水奨). Riki: Kazuya Tatekabe (たてかべ和也).
Kyo: Yukiko Iwai (岩井由希子). Suzu: Aya Yamakawa (山川亜弥). Romi and Hisser: Konami Yoshida (吉田古奈美).
Mio: Yoko Wakana (若菜葉子). General Jarg: Shuichi Ikeda (池田秀一). Dr. Kureishi and narration: Ichiro Nagai (永井一郎).
Demon King Devin: Goro Naya (納谷悟朗).

**Animation.** Script and storyboards: Akihide Obara. Direction: Tsuyoshi Yoshimoto (吉本毅). Production desk: Shoichi
Munakata (宗像正一). Animation director: Yorihisa Uchida. Key animation: Tatsuya Suzuki, Takuya Suzuki, Masanori Nishii
(西井正典), Masami Obari (大張正己), Satoshi Shigeta (重田智), Kanae Sugiyama (杉山嘉苗), Yorihisa Uchida, Masahiro Yamane
(山根理宏). In-betweens: Tomoe Hashimoto (橋本知枝), KANON, PAKU PRO, Anime Roman (アニメ浪漫), AIC, TASK. In-between
check: Yoshihisa Nakagawa (中川義久). Colour coordination: Junko Sasaki (佐々木順子), Kumiko Nakayama (中山久美子).
Colour design: Kazuyuki Imagawa (今川和行). Finishing: KANON, PAKU PRO, AIC, Naoki Ito (伊藤直輝), Yukiko Arai
(荒井由希子), Aiko Matsuyama (松山愛子), Hiromi Noguchi (野口浩美). Finishing check: Isamu Ichimura (市村勇), Mayumi Kuge
(久下真由美). Photography: AIC, Hitoshi Sato (佐藤均), Hiroshi Tanigaki (谷垣宏), Kazuyuki Ota (太田和亨), Yasuhiko Abe
(阿部安彦), Viola (ヴィオラ), Toshiyuki Yasuhara (安原俊之), Shota Yamauchi (山内正太), Takeshi Yamamoto (山本猛),
T. Nishi (ティ・ニシ). Editing: Eiko Nishide (西出栄子). Art: Takeshi Waki (脇威志). Backgrounds: Green (グリーン), Yumi
Morikawa (森川祐美), Eri Nakamura (中村恵理), Satoshi Ano (阿野聡), Yasutada Kato (加藤靖忠), Takashi Aoi (青井孝),
Masayuki Ogi (小木斉之), Yoko Sasa (佐々揚子). Special effects: Yasuhiko Komori (小森靖彦), Masayuki Nakajima (中島正之).

**Sound and music.** Recording studio: Page One (ページワン). Recording and editing: Eiji Minami (南英司), Tomoya Fujita
(藤田知也). Sound director: Hisashi Fujioka (藤岡央). Music director: Masashi Ogata. Music production: Momo Michishita
(道下桃). Music effects: Dai Sasaki (佐々木大). (All three of Aims, エイムス.) Original music: Akira Yamato, Rikaon
(りかおん).

**Songs.** Ending theme "Ballad of Geppy-X": words Akira Yamato, music Rikaon, arrangement Masashi Ogata, sung by Isao
Sasaki. Insert songs sung by Isao Sasaki, Hironobu Kageyama (影山ヒロノブ), Monsieur Yoshizaki (ムッシュ吉﨑, Crystal
King), Akira Kushida (串田アキラ), MIO.

**Other.** Film processing: IMAGICA. Titles: Maki Pro (マキ・プロ). Animation director (ending): Yorihisa Uchida.

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text quoted here belongs to Aroma and the game's
rights holders and is included only so the translation can be checked against it. 70's Robot Anime: Geppy-X is
their property; this project is not affiliated with them. Do not share patched discs.

The translation is made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
