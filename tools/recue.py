"""recue.py: second, better speech pass for the subtitle cues (phase 6).

Run with work/whisper-venv/Scripts/python.exe -X utf8 tools/recue.py STEP
    wav      decode every unique movie and XA sound to work/asr/wav/<key>.wav (16 kHz mono)
    listen   large-v3 with word times and the glossary's names as a prompt -> work/asr/words/<key>.json
    mend     files where the prompt was read back over music, once more without it -> work/asr/plain/<key>.json
    cues     cut the words into subtitle-sized cues -> work/asr/cues.tsv (key, n, start, end, text)
    second   anime-whisper on each cue's own clip -> work/asr/second.tsv (the translator's second reading)
    write    script/movies.tsv and script/voices.tsv (refuses to drop English that is already there)
             and work/asr/alt.tsv (id, second reading, first pass)

<key> is the movie name (as tools/subs.py movie_files) or the voice digest. transcribe.py was the first pass."""
import difflib
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import subs  # noqa: E402
from transcribe import add_cuda_dlls, extract_xa_channel_to_wav, load_wav_16k  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ASR = ROOT / "work/asr"
WAV, WORDS, PLAIN = ASR / "wav", ASR / "words", ASR / "plain"
FIRST = ROOT / "work/tl/first_pass"     # the tables transcribe.py wrote (git show 818d6e5:script/movies.tsv)
NAMES = ("宇宙ロボット研究所の呉石博士、ミオ、けいいち、ひとし、りき。ゲッP-X、ゲッP-XX、エックスビーム、チェンジエックス。"
         "宇宙悪魔帝国、ジャーグ将軍、ヒッサー将軍、魔王デービン、宇宙ビースト、メテヲボーグ。")
HARD, SOFT = "。！？!?", "、 　"
MAX_CHARS, MAX_SECONDS, GAP = 30, 6.5, 0.6
LINGER, SHORTEST = 0.4, 1.0
STRETCH = 1.8       # seconds a single word may last
STOCK = ("ご視聴ありがとう", "チャンネル登録", "字幕作成", "字幕by", "ご覧いただき")


def sources():
    """{key: callable(wav path)} for every movie with sound and every unique voice."""
    out = {}
    for key in subs.movie_files():
        path = ROOT / "work/str" / key
        out[key] = lambda wav, path=path: subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(path), "-ac", "1", "-ar", "16000", str(wav)],
            stdin=subprocess.DEVNULL, check=True)
    for (file, channel), digest in subs.slots().items():
        xa = next(p for d in (1, 2, 3, 4) if (p := subs.EX / f"d{d}/XA_1_1/{file}").is_file())
        out.setdefault(digest, lambda wav, xa=xa, channel=channel: extract_xa_channel_to_wav(xa, channel, wav))
    return out


def wav():
    WAV.mkdir(parents=True, exist_ok=True)
    todo = [(k, f) for k, f in sources().items() if not (WAV / f"{k}.wav").is_file()]
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda job: job[1](WAV / f"{job[0]}.wav"), todo))
    print(len(todo), "decoded,", len(list(WAV.glob("*.wav"))), "in all")


def mine(items):
    """This process's share: RECUE_SHARD=0/2 and 1/2 run side by side on one GPU."""
    i, n = map(int, os.environ.get("RECUE_SHARD", "0/1").split("/"))
    return items[i::n]


def load(model):
    add_cuda_dlls()
    from faster_whisper import WhisperModel
    return WhisperModel(model, device="cuda", compute_type="int8_float16")


def listen():
    WORDS.mkdir(parents=True, exist_ok=True)
    model = load("large-v3")
    for path in mine(sorted(WAV.glob("*.wav"), key=lambda p: -p.stat().st_size)):
        out = WORDS / f"{path.stem}.json"
        if out.is_file():
            continue
        hear(model, path, out, NAMES)


def hear(model, path, out, prompt):
    # two temperatures and a length cap: songs and noise otherwise run through six decodes of 448 tokens each
    found, _ = model.transcribe(load_wav_16k(path), language="ja", beam_size=5, vad_filter=False,
                                temperature=(0.0, 0.4), max_new_tokens=220,
                                condition_on_previous_text=False, initial_prompt=prompt, word_timestamps=True)
    rows = [{"lp": s.avg_logprob, "ns": s.no_speech_prob, "cr": s.compression_ratio,
             "words": [[w.start, w.end, w.word] for w in s.words or []]} for s in found]
    out.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    print(path.stem, len(rows), flush=True)


def plain(text):
    return re.sub(r"[\W_]", "", text)


def doubtful(seg):
    """The name prompt read back (over music it replaces the real line), a loop, or a guess."""
    text, names = plain("".join(w for _, _, w in seg["words"])), plain(NAMES)
    echo = difflib.SequenceMatcher(None, text, names, autojunk=False).find_longest_match(0, len(text), 0, len(names)).size
    return bool(text) and (echo >= 12 or seg["cr"] > 2.4 or seg["lp"] < -1.0)


def mend():
    """Listens again, without the prompt, to every file with a doubtful segment."""
    PLAIN.mkdir(parents=True, exist_ok=True)
    todo = mine([p for p in sorted(WORDS.glob("*.json"))
                 if any(map(doubtful, json.loads(p.read_text(encoding="utf-8")))) and not (PLAIN / p.name).is_file()])
    model = load("large-v3")
    for path in todo:
        hear(model, WAV / f"{path.stem}.wav", PLAIN / path.name, None)
    print(len(todo), "heard again")


def segments(path):
    """A file's segments; each stretch of doubtful ones as heard without the prompt."""
    segs = json.loads(path.read_text(encoding="utf-8"))
    second = PLAIN / path.name
    if not second.is_file():
        return segs
    other = [s for s in json.loads(second.read_text(encoding="utf-8")) if s["words"] and not doubtful(s)]
    segs = [s for s in segs if s["words"]]
    out, i = [], 0
    while i < len(segs):
        if not doubtful(segs[i]):
            out.append(segs[i])
            i += 1
            continue
        start = segs[i - 1]["words"][-1][1] if i else 0
        while i < len(segs) and doubtful(segs[i]):
            i += 1
        end = segs[i]["words"][0][0] if i < len(segs) else 1e9
        out += [s for s in other if start <= (s["words"][0][0] + s["words"][-1][1]) / 2 <= end]
    return out


def tidy(words):
    """The recogniser's known faults: its stock phrases over noise, a word repeated without end, and a word stretched
    over a silence (after up to 4 letters the silence was before the sentence, else inside it)."""
    if any(s in "".join(w for _, _, w in words) for s in STOCK):
        return []
    out = []
    for start, end, word in words:
        if len(out) >= 3 and len({w for _, _, w in out[-3:]} | {word}) == 1:
            continue
        if end - start > STRETCH:
            if sum(len(w) for _, _, w in out) <= 4:
                shift = end - 0.4 - start
                out = [(a + shift, b + shift, w) for a, b, w in out]
                start = end - 0.4
            else:
                end = start + 0.4
        out.append((start, end, word))
    return out


def cut(segments):
    """[(start, end, text)]: a new cue at each segment, sentence end, pause, or when the line gets long."""
    out = []
    for seg in segments:
        cur = []
        for start, end, word in tidy(seg["words"]):
            if cur:
                text = "".join(w for _, _, w in cur)
                long = len(text) + len(word) > MAX_CHARS or end - cur[0][0] > MAX_SECONDS
                sentence = text.rstrip()[-1:] in HARD and (len(text) >= 8 or end - cur[0][0] > 2.5)
                if start - cur[-1][1] > GAP or sentence or long:
                    if long and not sentence:      # go back to the last comma, when there is one
                        at = max((i for i, w in enumerate(cur[:-1], 1) if w[2].rstrip()[-1:] in SOFT), default=0)
                        if at > len(cur) // 3:
                            out.append(cur[:at])
                            cur = cur[at:]
                        else:
                            out.append(cur)
                            cur = []
                    else:
                        out.append(cur)
                        cur = []
            cur.append((start, end, word))
        if cur:
            out.append(cur)
    cues = []
    for c in out:
        text = re.sub(r"(.{2,12}?)\1{2,}", r"\1\1", "".join(w for _, _, w in c).strip())       # a phrase in a loop
        if not text.strip(HARD + SOFT + "…・"):
            continue
        if cues:        # a scrap of up to 3 letters belongs to the sentence beside it
            a, b, before = cues[-1]
            scrap = min(len(before), len(text)) <= 3 and before[-1:] not in HARD
            if scrap and c[0][0] - b < 0.5 and len(before) + len(text) <= MAX_CHARS + 4 and c[-1][1] - a < 8:
                cues[-1] = [a, c[-1][1], before + text]
                continue
        cues.append([c[0][0], c[-1][1], text])
    for i, c in enumerate(cues):        # hold a line a little longer when nothing follows
        limit = cues[i + 1][0] if i + 1 < len(cues) else c[1] + 1
        c[0] = max(c[0], cues[i - 1][1]) if i else c[0]
        c[1] = min(limit, max(c[1] + LINGER, c[0] + SHORTEST))
        if c[1] <= c[0]:
            c[1] = c[0] + 0.2
    return cues


def cues():
    n = 0
    with (ASR / "cues.tsv").open("w", encoding="utf-8", newline="\n") as f:
        for path in sorted(WORDS.glob("*.json")):
            for i, (a, b, text) in enumerate(cut(segments(path)), 1):
                f.write(f"{path.stem}\t{i}\t{a:.2f}\t{b:.2f}\t{text}\n")
                n += 1
    print(n, "cues")


def second():
    model = load(str(ROOT / "work/anime-whisper-ct2"))
    rows, last, audio = [], None, None
    lines = (ASR / "cues.tsv").read_text(encoding="utf-8").splitlines()
    keys = set(mine(sorted({line.split("\t")[0] for line in lines})))
    for line in lines:
        key, n, a, b, _ = line.split("\t")
        if key not in keys:
            continue
        if key != last:
            last, audio = key, load_wav_16k(WAV / f"{key}.wav")
        clip = audio[max(0, int((float(a) - 0.15) * 16000)):int((float(b) + 0.1) * 16000)]
        found, _ = model.transcribe(clip, language="ja", beam_size=5, vad_filter=False, without_timestamps=True,
                                    condition_on_previous_text=False, no_repeat_ngram_size=5, max_new_tokens=80,
                                    temperature=0.0, no_speech_threshold=None)     # its "no speech" is wrong over music
        rows.append(f"{key}\t{n}\t{''.join(s.text for s in found).strip()}")
    shard = os.environ.get("RECUE_SHARD", "0/1").replace("/", "of")
    (ASR / f"second.{shard}.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(len(rows), "clips")


def lost(now, old):
    """Lines the first pass heard where this one has (almost) nothing, cut to the free time: a line heard once more over
    loud music is worth the translator's look."""
    out, seen = [], None
    for o in old:
        a, b, text = o["start"], o["end"], o["jp"]
        for r in now:
            if r["start"] < b and r["end"] > a:
                if r["start"] - a >= r["end"] - a or r["start"] - a > b - r["end"]:
                    b = r["start"]
                else:
                    a = r["end"]
        if b - a >= max(0.8, 0.5 * (o["end"] - o["start"])) and text != seen and not any(s in text for s in STOCK):
            out.append({"start": a, "end": min(b, a + 1.5 + len(text) / 4), "jp": text, "second": ""})
        seen = text
    return out


def write():
    alt = {tuple(r[:2]): r[2] for p in ASR.glob("second.*.tsv")
           for r in (x.split("\t") for x in p.read_text(encoding="utf-8").splitlines())}
    grouped = {}
    for line in (ASR / "cues.tsv").read_text(encoding="utf-8").splitlines():
        key, n, a, b, text = line.split("\t")
        grouped.setdefault(key, []).append({"start": float(a), "end": float(b), "jp": text, "second": alt.get((key, n), "")})
    notes = []
    for path in (subs.MOVIES, subs.VOICES):
        if any(r["en"] for r in subs.read_cues(path)):
            sys.exit(f"{path.name} already holds English")
        first = subs.group(subs.read_cues(FIRST / path.name))
        rows, filled = [], 0
        for key, old in first.items():
            mine_ = grouped.get(key, [])
            gaps = lost(mine_, old)
            filled += len(gaps)
            for n, r in enumerate(sorted(mine_ + gaps, key=lambda r: r["start"]), 1):
                near = " / ".join(o["jp"] for o in old if o["start"] < r["end"] and o["end"] > r["start"])
                notes.append(f"{key}:{n}\t{r['second']}\t{near}")
                rows.append(f"{key}:{n}\t{r['start']:.2f}\t{r['end']:.2f}\t{r['jp']}\t\n")
        with path.open("w", encoding="utf-8", newline="\n") as f:
            f.write("\t".join(subs.COLS) + "\n")
            f.writelines(rows)
        print(path.name, len(rows), "cues,", filled, "of them from the first pass")
    (ASR / "alt.tsv").write_text("\n".join(notes) + "\n", encoding="utf-8")


if __name__ == "__main__":
    steps = {"wav": wav, "listen": listen, "mend": mend, "cues": cues, "second": second, "write": write}
    if len(sys.argv) < 2 or sys.argv[1] not in steps:
        sys.exit(__doc__)
    for step in sys.argv[1:]:
        steps[step]()
