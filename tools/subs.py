"""subs.py: subtitle cues for movies (STR) and in-stage voices (XA), drawn at run time by asm/eng.asm.

    python -X utf8 tools/subs.py extract     # script/movies.tsv + script/voices.tsv from work/{str,xa}/transcripts.tsv
    python -X utf8 tools/subs.py check       # every `en` fits: characters, 2 lines, width; every movie's frames have room
                                             # for its cues, and ENG.BIN with the voice cues fits its space on each disc

Cue files: id, start, end (seconds), jp, en. A movie id is <MOVIE>:<n>; a voice id is <digest>:<n>, the digest naming
the unique sound (188 track slots hold 180 sounds). In `en`, `|` splits the two lines and a leading `^` puts the cue at
the top of the screen. `en` empty = nothing is drawn; `-` = left out on purpose (a mishearing, a song in a stage).

Movies: the text travels in the zero padding after each frame's data (every movie has room, docs/re/engine.md): u32 magic,
u32 cue id (0 = clear), text. No frame is re-encoded and no sector moves. A frame without room keeps what is on screen;
the first frame needs none, as the engine forgets the last movie's cue on frames 1-3 (movie_frame in asm/eng.asm)."""
import argparse
import collections
import hashlib
import struct
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import subfont  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "work/ex"
MOVIES = ROOT / "script/movies.tsv"
VOICES = ROOT / "script/voices.tsv"
COLS = ["id", "start", "end", "jp", "en"]
MAGIC = 0x53425547
MAX_WIDTH = 304         # 8 pixels of margin on a 320-pixel screen
MAX_LINES = 2
MAX_DEPTH = 32          # stack bytes of `expand` in asm/eng.asm
FPS = 15
SECTORS_PER_SECOND = 150
SECTOR = 2336           # dumpsxiso's Mode 2 sector: 8-byte subheader, 2048 data, 280 EDC/ECC
PAYLOAD = 2016          # movie data in a sector, after its 32-byte header
EXE = EX / "d1/SLPS_019.95"
NAMES_OFF, NAME_SIZE, NAMES = 0x4BCD4, 21, 29
TRACKS_OFF, TRACKS = 0x4BF38, 188     # u32 file, s16 channel, u8, u8, u16 sectors, u16


# ---------------------------------------------------------------- cue files
def read_cues(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    if lines[0].split("\t") != COLS:
        raise ValueError(f"{path}: header is not {COLS}")
    rows = []
    for n, line in enumerate(lines[1:], 2):
        cols = line.split("\t")
        if len(cols) != len(COLS):
            raise ValueError(f"{path}:{n}: {len(cols)} columns, expected {len(COLS)}")
        row = dict(zip(COLS, cols))
        row["start"], row["end"] = float(row["start"]), float(row["end"])
        rows.append(row)
    return rows


def group(rows):
    out = {}
    for row in rows:
        out.setdefault(row["id"].rsplit(":", 1)[0], []).append(row)
    return out


def text_of(en):
    """The bytes the engine draws, or None for a cue that isn't drawn."""
    if en in ("", "-"):
        return None
    return en.replace("|", "\n").encode("ascii")


def marker(cid):
    """A full-width test line that names its cue; a movie's cues 2 and 3 show every glyph, at the top of the screen."""
    if cid.endswith(".STR:2") or cid.endswith("S:2"):
        return "^!\"#$%&'()*+,-./0123456789:;<=>?@[]^_`{}|ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    if cid.endswith("S:3"):
        return f"^[{cid}]|abcdefghijklmnopqrstuvwxyz"
    return f"[{cid}] The quick brown fox|jumps over the lazy dog 0123456789."


def with_markers(rows, short=False):
    """Every cue names itself. `short`: only a track's first cue is full width (voice cues share 14 KB)."""
    out = []
    for r in rows:
        cid = r["id"].replace(".STR", "")
        out.append(dict(r, en=marker(cid) if not short or cid.endswith(":1") else f"[{cid}]"))
    return out


def lint(rows):
    glyphs = subfont.load()
    errors = []
    last = {}
    for row in rows:
        cid, en = row["id"], row["en"]
        owner = cid.rsplit(":", 1)[0]
        if row["end"] <= row["start"]:
            errors.append(f"{cid}: ends before it starts")
        if row["start"] < last.get(owner, 0) - 1e-6:
            errors.append(f"{cid}: starts before the cue above ends")
        last[owner] = row["end"]
        if en in ("", "-"):
            continue
        body = en[1:] if en.startswith("^") else en
        bad = sorted({c for c in body if not " " <= c <= "~" or c in subfont.BANNED})
        if bad:
            errors.append(f"{cid}: characters the font lacks: {bad}")
            continue
        lines = body.split("|")
        if len(lines) > MAX_LINES:
            errors.append(f"{cid}: {len(lines)} lines, at most {MAX_LINES}")
        for line in lines:
            px = subfont.width(line, glyphs)
            if px > MAX_WIDTH:
                errors.append(f"{cid}: {px} px, at most {MAX_WIDTH}: {line!r}")
    return errors


# ---------------------------------------------------------------- movies
def movie_files(discs=(1, 2, 3, 4)):
    """{movie key: [path, ...]}: the key is the file name, d<discs>_<name> when discs differ (tools/movies.py)."""
    unique = {}
    for disc in (1, 2, 3, 4):
        for path in sorted((EX / f"d{disc}").rglob("*.STR")):
            digest = hashlib.md5(path.read_bytes()).hexdigest()
            entry = unique.setdefault((path.name, digest), [[], ""])
            entry[0].append((disc, path))
            entry[1] += str(disc)
    names = [name for name, _ in unique]
    return {(f"d{on}_{name}" if names.count(name) > 1 else name): [p for d, p in paths if d in discs]
            for (name, _), (paths, on) in unique.items()}


def frames(data):
    """{frame number: [sector offsets in order]}"""
    out = {}
    for off in range(0, len(data), SECTOR):
        magic, kind, chunk, chunks, frame = struct.unpack_from("<HHHHI", data, off + 8)
        if data[off + 2] & 0x04 or magic != 0x160:     # XA audio
            continue
        out.setdefault(frame, []).append((chunk, off))
    return {f: [off for _, off in sorted(v)] for f, v in out.items()}


def embed(data, cues, key):
    """Movie bytes with each frame's padding naming the cue on screen. Returns (bytes, warnings)."""
    out = bytearray(data)
    notes = []
    base = (int(hashlib.md5(key.encode()).hexdigest()[:4], 16) | 1) << 16
    timed = [(base + n + 1, round(c["start"] * FPS) + 1, max(round(c["end"] * FPS), round(c["start"] * FPS) + 1),
              text_of(c["en"])) for n, c in enumerate(cues)]
    timed = [t for t in timed if t[3]]
    shown = {t[0]: 0 for t in timed}
    table = frames(data)
    for frame, offs in sorted(table.items()):
        size = struct.unpack_from("<I", data, offs[0] + 8 + 12)[0]
        if size % 4:
            raise ValueError(f"{key} frame {frame}: {size} bytes used, not a multiple of 4")
        room = len(offs) * PAYLOAD - size
        cue = next((t for t in timed if t[1] <= frame <= t[2]), None)
        tag = struct.pack("<II", MAGIC, cue[0] if cue else 0) + (cue[3] + b"\0" if cue else b"\0\0\0\0")
        if max(len(tag), 12) > room:
            continue
        for n, byte in enumerate(tag):
            at = size + n
            where = offs[at // PAYLOAD] + 40 + at % PAYLOAD
            if data[where]:
                raise ValueError(f"{key} frame {frame}: padding is not empty")
            out[where] = byte
        if cue:
            shown[cue[0]] += 1
    if min(table) > 3:
        notes.append(f"{key}: begins at frame {min(table)}, the engine clears an old cue on frames 1-3")
    for t in timed:
        want = min(t[2], max(table)) - t[1] + 1
        if want > 0 and shown[t[0]] < want * 0.6:
            notes.append(f"{key}: cue {t[0] & 0xFFFF} is carried by {shown[t[0]]} of {want} frames")
    return bytes(out), notes


# ---------------------------------------------------------------- voices
def tracks(exe=None):
    """[(track id, XA file name, channel, sectors)] from the game's own table."""
    data = exe if exe is not None else EXE.read_bytes()
    names = [data[NAMES_OFF + NAME_SIZE * i:NAMES_OFF + NAME_SIZE * (i + 1)].split(b"\0")[0].decode("ascii")
             .split("\\")[-1].split(";")[0] for i in range(NAMES)]
    out = []
    for i in range(TRACKS):
        file, channel, _, _, length, _ = struct.unpack_from("<IhBBHH", data, TRACKS_OFF + 12 * i)
        out.append((i + 1, names[file], channel, length))
    return out


def slots():
    """{(XA file, channel): digest} for every sound that was transcribed."""
    out = {}
    for line in (ROOT / "script/voice_slots.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        file, channel, digest = line.split("\t")
        out[file, int(channel)] = digest
    return out


def pack_texts(texts):
    """Byte-pair compression. Returns (256-byte dictionary, packed texts); 0x80 + n stands for pair n."""
    packed, pairs, depth = [list(t) for t in texts], [], {}
    for code in range(0x80, 0x100):
        count = collections.Counter(p for t in packed for p in zip(t, t[1:]))
        count = {p: n for p, n in count.items() if max(depth.get(b, 0) for b in p) < MAX_DEPTH - 1}
        best = max(count, key=lambda p: (count[p], p), default=None)
        if best is None or count[best] < 4:
            break
        depth[code] = 1 + max(depth.get(b, 0) for b in best)
        pairs.append(best)
        for t in packed:
            i, out = 0, []
            while i < len(t):
                if i + 1 < len(t) and (t[i], t[i + 1]) == best:
                    out.append(code)
                    i += 2
                else:
                    out.append(t[i])
                    i += 1
            t[:] = out
    flat = bytes(b for p in pairs for b in p)
    return flat.ljust(256, b"?"), [bytes(t) for t in packed]


def unpack_text(raw, dictionary):
    """What the engine's `expand` does, for the tests."""
    out, stack, at = bytearray(), [], 0
    while True:
        if stack:
            byte = stack.pop()
        else:
            byte = raw[at]
            at += 1
        while byte >= 0x80:
            first, second = dictionary[2 * (byte - 0x80):][:2]
            stack.append(second)
            if len(stack) > MAX_DEPTH:
                raise ValueError("dictionary nests too deep for the engine")
            byte = first
        if byte == 0:
            return bytes(out)
        out.append(byte)


def voice_blob(disc, cues):
    """Bytes for xa_data: u16 offset per track id (0 = none), the pair dictionary, then each sound's cues. Only for
    the XA files on this disc."""
    on_disc = {p.name for p in (EX / f"d{disc}/XA_1_1").iterdir()}
    by_sound, grouped, lists, users = slots(), group(cues), {}, {}
    for tid, file, channel, _ in tracks():
        digest = by_sound.get((file, channel))
        rows = [c for c in grouped.get(digest, []) if text_of(c["en"])]
        if file in on_disc and rows:
            lists[digest] = rows
            users.setdefault(digest, []).append(tid)
    dictionary, packed = pack_texts([text_of(c["en"]) for rows in lists.values() for c in rows])
    packed = iter(packed)
    index = [0] * (TRACKS + 1)
    head = 2 * len(index) + len(dictionary)
    body = bytearray()
    for digest, rows in lists.items():
        for tid in users[digest]:
            index[tid] = head + len(body)
        for c in rows:
            text = next(packed) + b"\0"
            body += struct.pack("<HHB", round(c["start"] * SECTORS_PER_SECOND),
                                round(c["end"] * SECTORS_PER_SECOND), len(text)) + text
        body += b"\xff\xff"
    return struct.pack(f"<{len(index)}H", *index) + dictionary + bytes(body) + b"\xff" * 4


# ---------------------------------------------------------------- commands
def write_cues(path, rows):
    if path.exists():
        print(f"skip existing {path.relative_to(ROOT)}")
        return
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(COLS) + "\n")
        for r in rows:
            f.write("\t".join([r["id"], f"{r['start']:.2f}", f"{r['end']:.2f}", r["jp"], ""]) + "\n")
    print(f"wrote {path.relative_to(ROOT)} ({len(rows)} cues)")


def table(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    return [dict(zip(head, line.split("\t"))) for line in lines[1:]]


def extract():
    counts, rows = {}, []
    for r in table(ROOT / "work/str/transcripts.tsv"):
        n = counts[r["movie"]] = counts.get(r["movie"], 0) + 1
        rows.append({"id": f"{r['movie']}:{n}", "start": float(r["start"]), "end": float(r["end"]), "jp": r["text"]})
    write_cues(MOVIES, rows)
    counts, rows, where, seen = {}, [], {}, {}
    for r in table(ROOT / "work/xa/transcripts.tsv"):
        slot = r["xa_file"], int(r["ch"])
        where[slot] = r["digest"]
        if seen.setdefault(r["digest"], slot) != slot:
            continue
        n = counts[r["digest"]] = counts.get(r["digest"], 0) + 1
        rows.append({"id": f"{r['digest']}:{n}", "start": float(r["start"]), "end": float(r["end"]), "jp": r["text"]})
    write_cues(VOICES, rows)
    path = ROOT / "script/voice_slots.tsv"
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("xa_file\tch\tdigest\n")
        f.writelines(f"{a}\t{c}\t{d}\n" for (a, c), d in sorted(where.items()))
    print(f"wrote {path.relative_to(ROOT)} ({len(where)} slots)")


def movie_room(job):
    key, path, rows = job
    return embed(path.read_bytes(), rows, key)[1]


def voice_room(engine, disc):
    exe = next((EX / f"d{disc}").glob("SLPS_019.*")).read_bytes()
    size, room = len(engine.make(disc, exe)[1]), engine.ENG_END - engine.ENG_BASE
    return f"disc {disc}: ENG.BIN {size} of {room}", size > room


def space(movies):
    """(errors, report lines) from placing the real cues: every movie's padding, ENG.BIN on every disc."""
    grouped = group(movies)
    jobs = [(key, paths[0], grouped[key]) for key, paths in movie_files().items()
            if any(text_of(r["en"]) for r in grouped.get(key, []))]
    import engine       # imports this module
    with (tempfile.TemporaryDirectory() as work, ThreadPoolExecutor(4) as threads, ProcessPoolExecutor(6) as pool):
        engine.WORK = Path(work)        # a build or the tests may be assembling in the usual place
        engines = threads.map(lambda disc: voice_room(engine, disc), (1, 2, 3, 4))
        errors = [note for notes in pool.map(movie_room, jobs) for note in notes]
        report = [f"{len(jobs)} movies carry their cues"]
        for line, over in engines:
            (errors if over else report).append(line)
    return errors, report


def main():
    ap =argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("extract", "check"))
    a = ap.parse_args()
    if a.cmd == "extract":
        extract()
        return
    movies, voices = read_cues(MOVIES), read_cues(VOICES)
    errors = lint(movies) + lint(voices)
    if not errors:
        errors, report = space(movies)
        print("\n".join(report))
    for e in errors[:40]:
        print("ERROR:", e)
    print(f"{len(movies)} movie cues, {len(voices)} voice cues, {len(errors)} errors")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
