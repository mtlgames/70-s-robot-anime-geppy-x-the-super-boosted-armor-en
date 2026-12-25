"""The English engine's data: cue packing, movie padding, executable text and the limits that protect each box."""
import re
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import engine  # noqa: E402
import subs  # noqa: E402

pytestmark = pytest.mark.skipif(not subs.EXE.is_file(), reason="work/ex is not extracted (tools/build.py does it)")


def test_cue_files_are_clean():
    assert subs.lint(subs.read_cues(subs.MOVIES)) == []
    assert subs.lint(subs.read_cues(subs.VOICES)) == []


def test_every_track_has_a_transcribed_sound():
    known = subs.slots()
    assert [t for t in subs.tracks() if (t[1], t[2]) not in known] == []


@pytest.mark.parametrize("disc", (1, 2, 3, 4))
def test_voice_blob_reads_back(disc):
    cues = subs.with_markers(subs.read_cues(subs.VOICES), short=True)
    grouped, known = subs.group(cues), subs.slots()
    blob = subs.voice_blob(disc, cues)
    index = struct.unpack_from("<189H", blob)
    pairs = blob[378:378 + 256]
    seen = 0
    for tid, file, channel, _ in subs.tracks():
        at = index[tid]
        if not at:
            continue
        for want in grouped[known[file, channel]]:
            start, end, size = struct.unpack_from("<HHB", blob, at)
            assert subs.unpack_text(blob[at + 5:at + 5 + size], pairs) == subs.text_of(want["en"])
            assert (start, end) == (round(want["start"] * 150), round(want["end"] * 150))
            at += 5 + size
        assert blob[at:at + 2] == b"\xff\xff"
        seen += 1
    assert seen > 30


def test_movie_cues_only_touch_padding():
    cues = subs.group(subs.with_markers(subs.read_cues(subs.MOVIES)))
    files = subs.movie_files((1,))
    key = min((k for k in cues if files.get(k)), key=lambda k: files[k][0].stat().st_size)
    data = files[key][0].read_bytes()
    out, _ = subs.embed(data, cues[key], key)
    assert len(out) == len(data) and out != data
    shown = set()
    for offs in subs.frames(data).values():
        size = struct.unpack_from("<I", data, offs[0] + 20)[0]
        old = b"".join(data[o + 40:o + 40 + subs.PAYLOAD] for o in offs)
        new = b"".join(out[o + 40:o + 40 + subs.PAYLOAD] for o in offs)
        assert old[:size] == new[:size]
        magic, cue = struct.unpack_from("<II", new[size:].ljust(8, b"\0"))
        if magic == subs.MAGIC and cue:
            shown.add(new[size + 8:].split(b"\0")[0])
    assert shown == {subs.text_of(c["en"]) for c in cues[key]}


def patched(entries):
    exe = engine.Exe(subs.EXE.read_bytes())
    engine.patch_text(exe, entries)
    return exe


def test_no_english_changes_nothing():
    exe = patched([dict(e, en="") for e in engine.load_script()])
    assert bytes(exe.data) == exe.orig


def test_messages_are_reached_through_their_pointers():
    entries = engine.markers(engine.load_script())
    exe = patched(entries)
    for e in entries:
        if engine.kind(e) != "card_message":
            continue
        for ref in e["refs"]:
            low = struct.unpack_from("<h", exe.data, int(ref, 16))[0]
            at = 0x80010000 + low - engine.RAM
            assert exe.data[at:exe.data.index(0, at)].decode("ascii") == e["en"] + "\n"


def test_translated_text_leaves_no_japanese_behind():
    entries = engine.markers(engine.load_script())
    exe = patched(entries)
    left = [e["id"] for e in entries if engine.kind(e)
            and exe.data[int(e["offset"], 16):][:e["raw_len"]] == exe.orig[int(e["offset"], 16):][:e["raw_len"]]]
    assert left == []
    assert re.search(rb"(?:[\x81-\x9f][\x40-\xfc]){3}", bytes(exe.data[0x2090:0x2684])) is None


@pytest.mark.parametrize("offset, text, error", [
    (0x2CA4, "x" * (engine.CELLS + 1), "characters, the row holds"),
    (0x2AA4, "x" * (engine.CELLS - 1) + "{ep}x", "cells, the row holds"),
    (0x2AA4, "Episode", "needs the tags"),
    (0x2794, "x" * 40, "a title holds"),
    (0x27D4, "ABC", "copies exactly"),
])
def test_text_that_does_not_fit_is_refused(offset, text, error):
    entries = [dict(e, en=text if int(e["offset"], 16) == offset else "") for e in engine.load_script()]
    with pytest.raises(ValueError, match=error):
        patched(entries)


def test_engine_fits_and_hooks_are_in_place():
    exe, eng = engine.make(1, subs.EXE.read_bytes(), marker=True)
    assert len(eng) <= engine.ENG_END - engine.ENG_BASE
    original = subs.EXE.read_bytes()
    for hook in (0x8001F808, 0x80028A54, 0x80019D0C, 0x8001994C, 0x80015000, 0x8001573C):
        at = hook - engine.RAM
        assert exe[at:at + 12] != original[at:at + 12]
        jumps = [struct.unpack_from("<I", exe, at + n)[0] for n in (0, 4, 8)]
        jumps = [(w & 0x3FFFFFF) << 2 | 0x80000000 for w in jumps if w >> 26 in (2, 3)]
        assert any(engine.ENG_BASE <= j < engine.ENG_END or 0x8001575C <= j < 0x80015A70 for j in jumps), hex(hook)
