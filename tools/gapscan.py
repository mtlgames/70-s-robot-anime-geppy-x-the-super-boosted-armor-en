"""gapscan.py: speech between the subtitle cues. Every stretch of 2.5 s and more without a cue is heard on its own, by
large-v3 and by anime-whisper -> work/asr/gaps.tsv (key, start, end, log probability, large-v3, anime-whisper).

    work/whisper-venv/Scripts/python.exe -X utf8 tools/gapscan.py [KEY ...]     default: every movie and voice

A cue left out with "-" counts as no cue, unless the sound is nothing but left-out cues (songs). Both models invent text
over noise: a stretch is worth a look when the two agree or large-v3 is sure of it (above -0.5)."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import recue  # noqa: E402
import subs  # noqa: E402

LONG, PIECE = 2.5, 14.0


def gaps(cues, length):
    out, at = [], 0.0
    for c in [*sorted((c for c in cues if c["en"] != "-"), key=lambda c: c["start"]), {"start": length, "end": length}]:
        while c["start"] - at >= LONG:
            end = min(c["start"], at + PIECE)
            out.append((at, end))
            at = end
        at = max(at, c["end"])
    return out


def main():
    want = set(sys.argv[1:])
    cues = {**subs.group(subs.read_cues(subs.MOVIES)), **subs.group(subs.read_cues(subs.VOICES))}
    jobs = []
    for key, rows in cues.items():
        if want and key not in want or not want and all(r["en"] == "-" for r in rows):
            continue
        audio = recue.load_wav_16k(recue.WAV / f"{key}.wav")
        jobs += [(key, a, b, audio[int(a * 16000):int(b * 16000)]) for a, b in gaps(rows, len(audio) / 16000)]
    heard = []
    for name in ("large-v3", str(recue.ROOT / "work/anime-whisper-ct2")):
        model, texts = recue.load(name), []
        for _, _, _, clip in jobs:
            found, _ = model.transcribe(clip, language="ja", beam_size=5, vad_filter=False, temperature=0.0,
                                        without_timestamps=True, condition_on_previous_text=False, max_new_tokens=100,
                                        no_repeat_ngram_size=5)
            found = list(found)
            text = "".join(s.text for s in found).strip()
            texts.append((round(found[0].avg_logprob, 2) if found else -9, "" if any(s in text for s in recue.STOCK) else text))
        heard.append(texts)
        del model
    with (recue.ASR / "gaps.tsv").open("w", encoding="utf-8", newline="\n") as f:
        for (key, a, b, _), (sure, one), (_, two) in zip(jobs, *heard):
            if one or two:
                f.write(f"{key}\t{a:.1f}\t{b:.1f}\t{sure}\t{one}\t{two}\n")
    print(len(jobs), "gaps heard")


if __name__ == "__main__":
    main()
