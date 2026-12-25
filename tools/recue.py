"""recue.py: second, better speech pass for the subtitle cues (phase 6).

Run with work/whisper-venv/Scripts/python.exe -X utf8 tools/recue.py STEP
    wav      decode every unique movie and XA sound to work/asr/wav/<key>.wav (16 kHz mono)
    listen   large-v3 with word times and the glossary's names as a prompt -> work/asr/words/<key>.json
    cues     cut the words into subtitle-sized cues -> work/asr/cues.tsv (key, n, start, end, text)
    second   anime-whisper on each cue's own clip -> work/asr/second.tsv (the translator's second reading)
    write    script/movies.tsv and script/voices.tsv (refuses to drop English that is already there)
             and work/asr/alt.tsv (id, second reading, first pass)

<key> is the movie name (as tools/subs.py movie_files) or the voice digest. transcribe.py was the first pass."""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import subs  # noqa: E402
from transcribe import add_cuda_dlls, extract_xa_channel_to_wav, load_wav_16k  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ASR = ROOT / "work/asr"
WAV, WORDS = ASR / "wav", ASR / "words"
NAMES = ("宇宙ロボット研究所の呉石博士、ミオ、けいいち、ひとし、りき。ゲッP-X、ゲッP-XX、エックスビーム、チェンジエックス。"
         "宇宙悪魔帝国、ジャーグ将軍、ヒッサー将軍、魔王デービン、宇宙ビースト、メテヲボーグ。")
HARD, SOFT = "。！？!?", "、 　"
MAX_CHARS, MAX_SECONDS, GAP = 30, 6.5, 0.6
LINGER, SHORTEST = 0.4, 1.0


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
        # two temperatures and a length cap: songs and noise otherwise run through six decodes of 448 tokens each
        segments, _ = model.transcribe(load_wav_16k(path), language="ja", beam_size=5, vad_filter=False,
                                       temperature=(0.0, 0.4), max_new_tokens=220,
                                       condition_on_previous_text=False, initial_prompt=NAMES, word_timestamps=True)
        rows = [{"lp": s.avg_logprob, "ns": s.no_speech_prob, "cr": s.compression_ratio,
                 "words": [[w.start, w.end, w.word] for w in s.words or []]} for s in segments]
        out.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        print(path.stem, len(rows), flush=True)


def cut(segments):
    """[(start, end, text)]: a new cue at each segment, sentence end, pause, or when the line gets long."""
    out = []
    for seg in segments:
        cur = []
        for start, end, word in seg["words"]:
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
    cues = [[c[0][0], c[-1][1], "".join(w for _, _, w in c).strip()] for c in out]
    cues = [c for c in cues if c[2].strip(HARD + SOFT + "…・")]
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
            for i, (a, b, text) in enumerate(cut(json.loads(path.read_text(encoding="utf-8"))), 1):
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
        segments, _ = model.transcribe(clip, language="ja", beam_size=5, vad_filter=False, without_timestamps=True,
                                       condition_on_previous_text=False, no_repeat_ngram_size=5, max_new_tokens=80)
        rows.append(f"{key}\t{n}\t{''.join(s.text for s in segments).strip()}")
    shard = os.environ.get("RECUE_SHARD", "0/1").replace("/", "of")
    (ASR / f"second.{shard}.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(len(rows), "clips")


def write():
    alt = {tuple(r[:2]): r[2] for p in ASR.glob("second.*.tsv")
           for r in (x.split("\t") for x in p.read_text(encoding="utf-8").splitlines())}
    grouped = {}
    for line in (ASR / "cues.tsv").read_text(encoding="utf-8").splitlines():
        key, n, a, b, text = line.split("\t")
        grouped.setdefault(key, []).append({"id": f"{key}:{n}", "start": float(a), "end": float(b), "jp": text})
    notes = []
    for path in (subs.MOVIES, subs.VOICES):
        old = subs.read_cues(path)
        if any(r["en"] for r in old):
            sys.exit(f"{path.name} already holds English")
        order = list(dict.fromkeys(r["id"].rsplit(":", 1)[0] for r in old))
        first = subs.group(old)
        rows = [r for key in order for r in grouped.get(key, [])]
        with path.open("w", encoding="utf-8", newline="\n") as f:
            f.write("\t".join(subs.COLS) + "\n")
            f.writelines(f"{r['id']}\t{r['start']:.2f}\t{r['end']:.2f}\t{r['jp']}\t\n" for r in rows)
        for r in rows:
            owner, n = r["id"].rsplit(":", 1)
            near = " / ".join(o["jp"] for o in first[owner] if o["start"] < r["end"] and o["end"] > r["start"])
            notes.append(f"{r['id']}\t{alt.get((owner, n), '')}\t{near}")
        print(path.name, len(rows), "cues", len(old), "before")
    (ASR / "alt.tsv").write_text("\n".join(notes) + "\n", encoding="utf-8")


if __name__ == "__main__":
    steps = {"wav": wav, "listen": listen, "cues": cues, "second": second, "write": write}
    if len(sys.argv) < 2 or sys.argv[1] not in steps:
        sys.exit(__doc__)
    for step in sys.argv[1:]:
        steps[step]()
