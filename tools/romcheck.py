"""romcheck.py: did the build write only where it may? Compares each built disc with its dump, file by file.

    python -X utf8 tools/romcheck.py [--disc N]... [--build DIR]     # exit 1 on any write outside the list below

What a translated disc may differ in:
- the executable: the card message pool, the strings of script/*.json, the constants that place numbers in them, the
  hooks of asm/eng.asm (HOOKS)
- movies (.STR): zero padding after a video frame's data, where the build puts the cue on screen
- files holding pictures: only the pictures the build redraws, byte for byte as gfx.py staged them
- ENG.BIN, new, taken out of the zero filler CDEND.DAT (which shrinks; nothing else moves)
- the file system's own sectors (volume descriptor, path tables, directories), which name the two above
Everything else, every sector of it, is the dump's."""
import argparse
import mmap
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import arc  # noqa: E402
import engine  # noqa: E402
import gfx  # noqa: E402
import subs  # noqa: E402
from check_rom import listed  # noqa: E402

RAW, SKIP, DATA = 2352, 16, 2048        # raw sector; sync and header before the subheader; a data sector's bytes
XA = 2336                               # subheader + data + EDC/ECC, as dumpsxiso keeps movies (subs.SECTOR)
STAGE = ROOT / "work/en"
# (address, bytes) of the code asm/eng.asm writes into the executable
HOOKS = [(0x8001F808, 4), (0x80028A54, 8), (0x80019D0C, 20), (0x8001994C, 4), (0x80015000, 4), (0x8001573C, 4),
         (0x8001575C, 0x80015A70 - 0x8001575C)]


def files(image):
    """{path: (first sector, size)} and the sectors of the directories."""
    def data(lba):
        return image[lba * RAW + 24:lba * RAW + 24 + DATA]

    out, dirs = {}, set()

    def walk(lba, size, prefix):
        for n in range(size // DATA):
            dirs.add(lba + n)
            block, at = data(lba + n), 0
            while at < DATA and block[at]:
                length, name_len = block[at], block[at + 32]
                child, child_size = struct.unpack_from("<I", block, at + 2)[0], struct.unpack_from("<I", block, at + 10)[0]
                name = block[at + 33:at + 33 + name_len]
                if name not in (b"\0", b"\1"):
                    name = name.decode("ascii").split(";")[0]
                    if block[at + 25] & 2:
                        walk(child, child_size, f"{prefix}{name}/")
                    else:
                        out[prefix + name] = (child, child_size)
                at += length

    root = data(16)[156:190]
    walk(struct.unpack_from("<I", root, 2)[0], struct.unpack_from("<I", root, 10)[0], "")
    return out, dirs


def sectors(size):
    return -(-size // DATA)


def raw(image, lba, count):
    return image[lba * RAW:(lba + count) * RAW]


def payload(blob):
    """A data file's bytes out of its raw sectors."""
    return b"".join(blob[i + 24:i + 24 + DATA] for i in range(0, len(blob), RAW))


def spans(a, b):
    """[start, end) runs where two equal-length byte strings differ."""
    out = []
    for base in range(0, len(a), 4096):
        if a[base:base + 4096] != b[base:base + 4096]:
            for i in range(base, min(base + 4096, len(a))):
                if a[i] != b[i]:
                    if out and out[-1][1] == i:
                        out[-1][1] = i + 1
                    else:
                        out.append([i, i + 1])
    return out


def exe_allowed():
    """Set of executable file offsets the build may change."""
    out = set()

    def add(start, length):
        out.update(range(start, start + length))

    for start, end in engine.POOL:
        add(start, end - start)
    for address, length in HOOKS:
        add(address - engine.RAM, length)
    for entry in engine.load_script():
        kind, off = engine.kind(entry), int(entry["offset"], 16)
        if not kind or not entry["en"]:
            continue
        if kind == "card_message":
            for ref in entry["refs"]:
                add(int(ref, 16), 2)
        elif kind == "save_row":
            add(off, 32)
        elif kind == "card_title":
            add(off, 2 * engine.TITLE_CHARS + 1)
        else:
            add(off, entry["raw_len"])
    for table in (engine.ROWS, engine.TITLES):
        for tags in table.values():
            for sites in tags.values():
                for site in sites:
                    add(site, 2)
    add(engine.LIB_AT, 2)
    return out


def movie_errors(old, new):
    """Differences in a movie (2336-byte sectors) that aren't cue bytes in a frame's padding."""
    table = subs.frames(old)
    room = set()
    for offs in table.values():
        size = struct.unpack_from("<I", old, offs[0] + 8 + 12)[0]
        for at in range(size, len(offs) * subs.PAYLOAD):
            room.add(offs[at // subs.PAYLOAD] + 40 + at % subs.PAYLOAD)
    bad, touched = [], set()
    for start, end in spans(old, new):
        for i in range(start, end):
            sector, off = divmod(i, XA)
            if off >= 8 + DATA:         # EDC/ECC: fine where the sector's data changed
                continue
            if i in room and not old[i]:
                touched.add(sector)
            else:
                bad.append(i)
    edc = [s for s in range(len(old) // XA)
           if s not in touched and old[s * XA + 8 + DATA:(s + 1) * XA] != new[s * XA + 8 + DATA:(s + 1) * XA]]
    out = [f"{len(bad)} bytes outside frame padding, first at {bad[0]:#x}"] if bad else []
    if edc:
        out.append(f"{len(edc)} untouched sectors with a new checksum, first {edc[0]}")
    return out


def redrawn():
    """{disc: {path: {archive member name: new bytes}}}: the pictures the script draws now."""
    found = gfx.members()
    new, _, errors = gfx.make(found=found)
    if errors:
        raise RuntimeError("pictures:\n" + "\n".join(errors[:20]))
    out = {disc: {} for disc in (1, 2, 3, 4)}
    for key, data in new.items():
        for disc, rel in found[key][1]:
            out[disc].setdefault(rel, {})[f"..\\{key[0]}"] = data
    return out


def check(disc, build, pictures):
    sha, rel = listed()[disc - 1]
    errors, counts = [], {"movies": 0, "picture files": 0}
    with open(ROOT / rel, "rb") as fa, open(Path(build) / f"geppyx_en_disc{disc}.bin", "rb") as fb, \
            mmap.mmap(fa.fileno(), 0, access=mmap.ACCESS_READ) as a, mmap.mmap(fb.fileno(), 0, access=mmap.ACCESS_READ) as b:
        if len(a) != len(b):
            return disc, [f"image is {len(b)} bytes, {len(a)} before"], counts
        old, old_dirs = files(a)
        new, new_dirs = files(b)
        exe = next(p for p in old if p.startswith("SLPS_019."))
        if set(new) - set(old) != {"ENG.BIN"} or set(old) - set(new):
            errors.append(f"files added {sorted(set(new) - set(old))}, gone {sorted(set(old) - set(new))}")
            return disc, errors, counts
        eng_lba, eng_size = new["ENG.BIN"]
        filler_lba, filler_size = old["CDEND.DAT"]
        shrunk = (eng_lba + sectors(eng_size), filler_size - sectors(eng_size) * DATA)
        if eng_lba != filler_lba or new["CDEND.DAT"] != shrunk:
            errors.append("ENG.BIN and CDEND.DAT don't fill the old filler's place")
        if any(payload(raw(b, *((new["CDEND.DAT"][0]), sectors(new["CDEND.DAT"][1]))))):
            errors.append("CDEND.DAT is not all zero")
        if payload(raw(b, eng_lba, sectors(eng_size))) != (STAGE / f"d{disc}" / "ENG.BIN").read_bytes():
            errors.append("ENG.BIN is not the staged one")
        allowed_exe = exe_allowed()
        for path, (lba, size) in old.items():
            if path == "CDEND.DAT":
                continue
            grown = new[path][1]        # a packed archive may outgrow the dump's inside its own sectors
            if new[path][0] != lba or sectors(grown) != sectors(size) or (grown != size and path not in pictures):
                errors.append(f"{path}: moved or resized: {(lba, size)} -> {new[path]}")
                continue
            was, now = raw(a, lba, sectors(size)), raw(b, lba, sectors(size))
            if was == now:
                if path == exe or path in pictures:
                    errors.append(f"{path}: not written")
                continue
            if path.endswith(".STR"):
                counts["movies"] += 1
                two = [b"".join(x[i + SKIP:i + RAW] for i in range(0, len(x), RAW)) for x in (was, now)]
                errors += [f"{path}: {e}" for e in movie_errors(*two)]
                continue
            if any(was[i:i + 24] != now[i:i + 24] for i in range(0, len(was), RAW)):
                errors.append(f"{path}: sector headers changed")
            one, two = payload(was)[:size], payload(now)[:grown]
            if path == exe:
                bad = [i for s, e in spans(one, two) for i in range(s, e) if i not in allowed_exe]
                if bad:
                    errors.append(f"{path}: {len(bad)} bytes outside the allowed ranges, first at {bad[0]:#x}")
            elif path in pictures:
                counts["picture files"] += 1
                drawn = pictures[path]
                if arc.entries(one):
                    was_in, now_in = arc.unpack(one), arc.unpack(two)
                    if [n for n, _ in was_in] != [n for n, _ in now_in]:
                        errors.append(f"{path}: archive members changed")
                        continue
                    wrong = [n for (n, x), (_, y) in zip(was_in, now_in) if y != drawn.get(n, x)]
                    if wrong:
                        errors.append(f"{path}: members that aren't what the script draws: {wrong[:5]}")
                else:
                    fresh = next(iter(drawn.values()))
                    if two != fresh.ljust(size, b"\0"):
                        errors.append(f"{path}: not the picture the script draws")
            else:
                errors.append(f"{path}: changed, and the build has no reason to")
        # sectors in no file: the system area, what follows the last file, and the file system's own
        used = set()
        for listing in (old, new):
            for lba, size in listing.values():
                used.update(range(lba, lba + sectors(size)))
        first = min(lba for lba, _ in old.values())
        for lba in range(len(a) // RAW):
            if lba not in used and raw(a, lba, 1) != raw(b, lba, 1):
                if not (16 <= lba < first or lba in old_dirs | new_dirs):
                    errors.append(f"sector {lba}, in no file, changed")
                    break
    return disc, errors, counts


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--disc", type=int, action="append", choices=(1, 2, 3, 4))
    ap.add_argument("--build", type=Path, default=ROOT / "build")
    args = ap.parse_args()
    discs = args.disc or [1, 2, 3, 4]
    failed = False
    with ProcessPoolExecutor(len(discs)) as pool:
        drawn = redrawn()
        for disc, errors, counts in pool.map(check, discs, [args.build] * len(discs), [drawn[d] for d in discs]):
            failed |= bool(errors)
            print(f"disc {disc}: {'ok' if not errors else 'FAIL'}; {counts['movies']} movies and "
                  f"{counts['picture files']} picture files changed")
            for error in errors[:20]:
                print("   ", error)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
