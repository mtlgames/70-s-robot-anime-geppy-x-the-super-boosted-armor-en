"""Transcribe Geppy-X STR movies (and optionally inspect XA voice tracks) using faster-whisper.

Run with work/whisper-venv/Scripts/python.exe -X utf8 tools/transcribe.py [options]
    --model NAME    Whisper model (default: large-v3-turbo; downloads once to HF cache)
    --only PAT      Only process files whose name contains PAT (case-insensitive)
    --xa-sample     Decode & transcribe sample XA channels (DISK1_A..D, EXTRA*, BDBA, DISK4_E)
    --force         Re-transcribe existing TSVs

VAD is intentionally OFF (platform-ps1.md §FMV): with VAD on, short shouts over music go missing.
Each row stores avg_logprob and no_speech_prob so hallucinations in silence can be reviewed/dropped.
"""
import argparse
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import wave


def add_cuda_dlls():
    sp = pathlib.Path(sys.prefix) / "Lib/site-packages/nvidia"
    if sp.exists():
        for bin_dir in sp.glob("*/bin"):
            os.add_dll_directory(str(bin_dir))
            os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ["PATH"]


ROOT = pathlib.Path(__file__).resolve().parents[1]
STR_DIR = ROOT / "work/str"
OUT_DIR = STR_DIR / "transcripts"
XA_OUT_DIR = ROOT / "work/xa/transcripts"


def extract_xa_channel_to_wav(xa_path: pathlib.Path, target_ch: int, wav_path: pathlib.Path) -> float:
    """Filter a single XA channel from a 2336-byte sector .XA file, wrap to 2352-byte sync+header, decode to WAV."""
    sync = bytes([0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x00])
    sectors = 0
    with tempfile.NamedTemporaryFile(suffix=".str", delete=False) as tf:
        tmp_str = pathlib.Path(tf.name)
        with xa_path.open("rb") as f:
            while (sec := f.read(2336)) and len(sec) == 2336:
                if (sec[2] & 0x04) and sec[1] == target_ch:
                    # Keep subheader at offset 16..24, clear channel to 0 for clean single-stream decode
                    patched = sec[:1] + b"\x00" + sec[2:]
                    m, s, fr = (sectors // 75) // 60, (sectors // 75) % 60, sectors % 75
                    hdr = bytes([((m // 10) << 4) | (m % 10), ((s // 10) << 4) | (s % 10),
                                 ((fr // 10) << 4) | (fr % 10), 2])
                    tf.write(sync + hdr + patched)
                    sectors += 1
    try:
        if sectors == 0:
            return 0.0
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(tmp_str), "-ac", "1", "-ar", "16000", str(wav_path)],
            stdin=subprocess.DEVNULL, check=True,
        )
    finally:
        tmp_str.unlink(missing_ok=True)
    return sectors * 2016 / 37800


def write_tsv(path: pathlib.Path, rows: list[tuple]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("start\tend\tavg_logprob\tno_speech_prob\ttext\n")
        for start, end, lp, nsp, text in rows:
            clean = text.replace("\t", " ").replace("\n", " ").strip()
            f.write(f"{start:.2f}\t{end:.2f}\t{lp:.3f}\t{nsp:.3f}\t{clean}\n")


def load_wav_16k(wav_path: pathlib.Path):
    import numpy as np

    with wave.open(str(wav_path), "rb") as wf:
        assert wf.getnchannels() == 1 and wf.getframerate() == 16000 and wf.getsampwidth() == 2
        frames = wf.readframes(wf.getnframes())
    return np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0


def transcribe_file(model, audio_path: pathlib.Path) -> list[tuple]:
    audio = load_wav_16k(audio_path)
    if audio.size == 0:
        return []
    segments, _ = model.transcribe(
        audio,
        language="ja",
        vad_filter=False,
        beam_size=5,
        condition_on_previous_text=False,
    )
    return [(s.start, s.end, s.avg_logprob, s.no_speech_prob, s.text) for s in segments]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="large-v3-turbo")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--compute-type", default="float16")
    ap.add_argument("--only", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--xa-sample", action="store_true", help="Inspect sample XA channels across _A.._D and extras")
    ap.add_argument("--xa-all", action="store_true", help="Transcribe all unique XA channels (deduped by md5)")
    a = ap.parse_args()

    add_cuda_dlls()
    from faster_whisper import WhisperModel

    t0 = time.time()
    print(f"Loading faster-whisper model={a.model} device={a.device} compute_type={a.compute_type}...")
    model = WhisperModel(a.model, device=a.device, compute_type=a.compute_type)
    print(f"Model loaded in {time.time() - t0:.1f}s")

    if a.xa_sample or a.xa_all:
        XA_OUT_DIR.mkdir(parents=True, exist_ok=True)
        if a.xa_sample:
            samples = [
                ("d1", "DISK1_A.XA", 0), ("d1", "DISK1_A.XA", 2),
                ("d1", "DISK1_B.XA", 0), ("d1", "DISK1_B.XA", 4),
                ("d1", "DISK1_C.XA", 0), ("d1", "DISK1_C.XA", 4),
                ("d1", "DISK1_D.XA", 0), ("d1", "DISK1_D.XA", 3), ("d1", "DISK1_D.XA", 6),
                ("d2", "BDBA.XA", 0),
                ("d4", "DISK4_E.XA", 0),
                ("d1", "EXTRA1_D.XA", 0), ("d1", "EXTRA1_D.XA", 6),
                ("d2", "EXTRA5_B.XA", 0),
            ]
            for disc, name, ch in samples:
                xa = ROOT / f"work/ex/{disc}/XA_1_1/{name}"
                wav = XA_OUT_DIR / f"{name}_ch{ch}.wav"
                dur = extract_xa_channel_to_wav(xa, ch, wav)
                try:
                    rows = transcribe_file(model, wav)
                    write_tsv(XA_OUT_DIR / f"{name}_ch{ch}.tsv", rows)
                    preview = " / ".join(r[4].strip() for r in rows[:3])
                    print(f"  {name} ch{ch} ({dur:5.1f}s): {len(rows):2d} segs | {preview[:90]}", flush=True)
                finally:
                    wav.unlink(missing_ok=True)
            return

        # Deduplicate all (xa_file, ch) tracks across discs 1-4 by md5 of audio payload.
        import hashlib
        from collections import defaultdict
        seen_xa = set()
        tracks = {}
        mapping = []
        for disc in range(1, 5):
            for xa in sorted((ROOT / f"work/ex/d{disc}/XA_1_1").glob("*.XA")):
                if xa.name in seen_xa:
                    continue
                seen_xa.add(xa.name)
                bufs = defaultdict(hashlib.md5)
                cnts = defaultdict(int)
                with xa.open("rb") as f:
                    while (sec := f.read(2336)) and len(sec) == 2336:
                        if sec[2] & 0x04:
                            k = sec[1]
                            bufs[k].update(sec[4:])
                            cnts[k] += 1
                for ch, h in sorted(bufs.items()):
                    digest = h.hexdigest()[:12]
                    dur = cnts[ch] * 2016 / 37800
                    tracks.setdefault(digest, (disc, xa.name, ch, dur))
                    mapping.append((xa.name, ch, dur, digest))
        print(f"Transcribing {len(tracks)} unique XA tracks ({len(mapping)} file:ch slots)...", flush=True)
        t_all = time.time()
        for idx, (digest, (disc, name, ch, dur)) in enumerate(sorted(tracks.items()), 1):
            out_tsv = XA_OUT_DIR / f"{digest}.tsv"
            if out_tsv.exists() and not a.force:
                continue
            xa = ROOT / f"work/ex/d{disc}/XA_1_1/{name}"
            wav = XA_OUT_DIR / f"{digest}.wav"
            try:
                extract_xa_channel_to_wav(xa, ch, wav)
                rows = transcribe_file(model, wav)
                write_tsv(out_tsv, rows)
                if idx % 20 == 0 or idx == len(tracks):
                    print(f"[{idx:3d}/{len(tracks)}] {name} ch{ch} ({dur:5.1f}s) {len(rows):2d} segs", flush=True)
            finally:
                wav.unlink(missing_ok=True)
        # Write combined XA index + transcripts.
        combined = ROOT / "work/xa/transcripts.tsv"
        with combined.open("w", encoding="utf-8", newline="\n") as f:
            f.write("xa_file\tch\tduration\tdigest\tstart\tend\tavg_logprob\tno_speech_prob\ttext\n")
            for name, ch, dur, digest in mapping:
                tsv = XA_OUT_DIR / f"{digest}.tsv"
                if not tsv.exists():
                    continue
                lines = tsv.read_text(encoding="utf-8").splitlines()[1:]
                for line in lines:
                    f.write(f"{name}\t{ch}\t{dur:.2f}\t{digest}\t{line}\n")
        print(f"Wrote {combined.relative_to(ROOT)} in {time.time() - t_all:.1f}s")
        return

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    str_files = sorted(STR_DIR.glob("*.STR"))
    if a.only:
        str_files = [p for p in str_files if a.only.lower() in p.name.lower()]
    print(f"Transcribing {len(str_files)} movie(s)...")

    all_rows = []
    t_all = time.time()
    for idx, p in enumerate(str_files, 1):
        out_tsv = OUT_DIR / f"{p.stem}.tsv"
        if out_tsv.exists() and not a.force:
            continue
        wav = OUT_DIR / f"{p.stem}.wav"
        t1 = time.time()
        try:
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(p), "-ac", "1", "-ar", "16000", str(wav)],
                stdin=subprocess.DEVNULL, check=True,
            )
            rows = transcribe_file(model, wav)
            write_tsv(out_tsv, rows)
            dt = time.time() - t1
            preview = " / ".join(r[4].strip() for r in rows[:2])
            print(f"[{idx:3d}/{len(str_files)}] {p.name:16s} {len(rows):2d} segs ({dt:.1f}s) | {preview[:80]}", flush=True)
        finally:
            wav.unlink(missing_ok=True)

    # Rebuild combined TSV whenever we process the full set.
    if not a.only:
        combined = STR_DIR / "transcripts.tsv"
        with combined.open("w", encoding="utf-8", newline="\n") as f:
            f.write("movie\tstart\tend\tavg_logprob\tno_speech_prob\ttext\n")
            for tsv in sorted(OUT_DIR.glob("*.tsv")):
                for line in tsv.read_text(encoding="utf-8").splitlines()[1:]:
                    f.write(f"{tsv.stem}.STR\t{line}\n")
        print(f"Wrote {combined.relative_to(ROOT)} in {time.time() - t_all:.1f}s")


if __name__ == "__main__":
    main()
