"""tour.py: the phase 8 tour. Shows every subtitle, library page and scene of the built discs in the game itself.

    python -X utf8 tools/tour.py [movies] [voices] [library] ... [--original] [--jobs 6] [--only NAME,NAME]
    python -X utf8 tools/tour.py strings       # work/qa/cover/strings.tsv: the id and number each cue logs when it is drawn

Groups (default: all):
    movies    every movie, a shot of every cue        tools/debug/movieview.lua
    voices    every in-stage voice cue                tools/debug/voiceview.lua
    library   every library entry, every text page    tools/debug/libview.lua
    stages    every stage, crawl to next stage        tools/debug/autoplay.lua (minutes; resumes where it stopped)
Runs (log.txt, shots): work/qa/cover/<group>_<disc>_<n>/. Contact sheets: work/qa/tour/<group>/. With --original the same
moments are shot on the dumps, into work/qa/cover_jp and work/qa/tour_jp under the same names (run the English one first).
Exit 1 if a run fails or a cue, page or scene is not reached. Coverage: textcover.py over work/qa/cover."""
import argparse
import functools
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import engine  # noqa: E402
import subs  # noqa: E402
from check_rom import listed  # noqa: E402
from skill import SKILL  # noqa: E402

QA = ROOT / "work/qa"
DEBUG = ROOT / "tools/debug"
MOVIE_TABLE, MOVIES = 0x8005AD2C - 0x8000F800, 0x88         # {name, length} pairs in the executable
STAGE = {1: "stage_1_1", 2: "stage_5_1", 3: "stage_7_1", 4: "stage_8_1"}     # where the voice cues are shown
VOICES_PER_RUN, MOVIE_BYTES_PER_RUN, ENTRIES_PER_RUN = 100, 90_000_000, 28
ENTRIES = 164


# ---------------------------------------------------------------- runs
def image(disc, original):
    if original:
        return ROOT / Path(listed()[disc - 1][1]).with_suffix(".cue")
    return ROOT / f"build/geppyx_en_disc{disc}.cue"


def emu(name, disc, frames, scripts, variables, original=False):
    """One cold boot. Returns (run folder, log text); raises on any emulator or Lua error."""
    out = QA / ("cover_jp" if original else "cover") / name
    shutil.rmtree(out, ignore_errors=True)
    cmd = [sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/emu.py"), str(image(disc, original)), "--out",
           str(out), "--frames", str(frames)]
    for script in scripts:
        cmd += ["--script", str(DEBUG / script)]
    for key, value in variables.items():
        cmd += ["--var", f"{key}={value}" if isinstance(value, int) else f"{key}='{value}'"]
    r = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    log = out / "log.txt"
    if r.returncode or not log.is_file():
        raise RuntimeError(f"{name}: exit {r.returncode}\n{(r.stdout + r.stderr)[-600:]}")
    return out, log.read_text(encoding="utf-8", errors="replace")


def sheet(name, shots, original, cols=4, rows=3):
    """Contact sheets of at most cols x rows full-size frames: <group>/<name>.png, <name>_2.png .."""
    target = QA / ("tour_jp" if original else "tour") / f"{name}.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    for old in target.parent.glob(f"{target.stem}*.png"):
        if re.fullmatch(re.escape(target.stem) + r"(_\d+)?", old.stem):
            old.unlink()
    if shots:
        subprocess.run([sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/sheet.py"), *map(str, shots), "--cols",
                        str(cols), "--div", "1", "--max", str(cols * rows), "--out", str(target)], cwd=ROOT, check=True,
                       stdin=subprocess.DEVNULL, capture_output=True)


def chunks(items, size):
    return [items[i:i + size] for i in range(0, len(items), size)]


# ---------------------------------------------------------------- what there is to show
def movie_numbers():
    """{file name: movie number} from the player's table."""
    exe = subs.EXE.read_bytes()
    out = {}
    for n in range(MOVIES):
        at = struct.unpack_from("<I", exe, MOVIE_TABLE + 8 * n)[0] - 0x8000F800
        name = exe[at:at + 40].split(b"\0")[0].decode("ascii").split("\\")[-1].split(";")[0]
        out.setdefault(name, n)
    return out


@functools.cache
def movie_files():
    """[(key, first path, bytes)], kept in work/qa/movie_files.json until a file changes (hashing 5 GB takes a minute)."""
    files = [p for d in (1, 2, 3, 4) for p in sorted((subs.EX / f"d{d}").rglob("*.STR"))]
    stamp = hashlib.md5(repr([(str(p), p.stat().st_size, p.stat().st_mtime_ns) for p in files]).encode()).hexdigest()
    cache = QA / "movie_files.json"
    known = json.loads(cache.read_text(encoding="utf-8")) if cache.is_file() else {}
    if known.get("stamp") != stamp:
        found = {key: paths[0] for key, paths in subs.movie_files().items() if paths}
        known = {"stamp": stamp, "files": {k: p.relative_to(ROOT).as_posix() for k, p in found.items()}}
        cache.write_text(json.dumps(known), encoding="utf-8")
    return [(k, ROOT / p, (ROOT / p).stat().st_size) for k, p in known["files"].items()]


def movie_plan():
    """[(disc, movie number, key, cues, bytes)]: every different movie once, on the first disc that has it."""
    numbers, cues = movie_numbers(), subs.group(subs.read_cues(subs.MOVIES))
    plan = []
    for key, path, size in movie_files():
        disc = int(path.relative_to(subs.EX).parts[0][1:])
        if path.name not in numbers:
            raise RuntimeError(f"{key}: the game's movie table does not name it")
        plan.append((disc, numbers[path.name], key, cues.get(key, []), size))
    return sorted(plan, key=lambda p: p[:3])


def movie_runs(plan):
    """[(run name, disc, movies)]: about equally long runs, the longest movies dealt out first."""
    out = []
    for disc in (1, 2, 3, 4):
        mine = sorted((p for p in plan if p[0] == disc), key=lambda p: -p[4])
        bins = [[] for _ in range(max(1, round(sum(p[4] for p in mine) / MOVIE_BYTES_PER_RUN)))]
        for p in mine:
            min(bins, key=lambda b: sum(q[4] for q in b)).append(p)
        out += [(f"movies_d{disc}_{n:02d}", disc, sorted(b, key=lambda p: p[1])) for n, b in enumerate(bins) if b]
    return out


def voice_plan(disc):
    """[(track, start sector, cue id)] of the sounds on a disc, each sound once."""
    on_disc = {p.name for p in (subs.EX / f"d{disc}/XA_1_1").iterdir()}
    by_sound, cues, out, done = subs.slots(), subs.group(subs.read_cues(subs.VOICES)), [], set()
    for track, file, channel, _ in subs.tracks():
        digest = by_sound.get((file, channel))
        if file not in on_disc or digest in done:
            continue
        done.add(digest)
        out += [(track, round(c["start"] * subs.SECTORS_PER_SECOND), c["id"]) for c in cues.get(digest, [])
                if subs.text_of(c["en"])]
    return out


def voice_addresses(disc):
    """{cue id: RAM address of its record}, walking the blob the way the engine does (asm/eng.asm xa_data)."""
    symbols = (ROOT / f"work/en/asm/d{disc}/eng.sym").read_text(encoding="utf-8")
    base = int(re.search(r"^(\S+) xa_data$", symbols, re.M | re.I)[1], 16)
    blob = (ROOT / f"work/en/d{disc}/ENG.BIN").read_bytes()[base - engine.ENG_BASE:]       # the file on the disc
    cues, by_sound, out = subs.group(subs.read_cues(subs.VOICES)), subs.slots(), {}
    for track, file, channel, _ in subs.tracks():
        at = struct.unpack_from("<H", blob, 2 * track)[0]
        rows = [c for c in cues.get(by_sound.get((file, channel)), []) if subs.text_of(c["en"])]
        if not at:
            continue
        for c in rows:
            start, _, size = struct.unpack_from("<HHB", blob, at)
            if start != round(c["start"] * subs.SECTORS_PER_SECOND):
                raise RuntimeError(f"disc {disc}: {c['id']}: the built ENG.BIN is not from this script; build first")
            out[c["id"]] = base + at
            at += 5 + size
    return out


def movie_cue_ids(key, rows):
    base = (int(hashlib.md5(key.encode()).hexdigest()[:4], 16) | 1) << 16        # as in subs.embed
    return {c["id"]: base + n + 1 for n, c in enumerate(rows) if subs.text_of(c["en"])}


def write_strings():
    """One table a disc: an address means another cue on another disc. Every log is read with the table beside it."""
    everything = {}
    for _, _, key, rows, _ in movie_plan():
        everything |= movie_cue_ids(key, rows)
    voices = {disc: voice_addresses(disc) for disc in (1, 2, 3, 4)}
    (QA / "cover").mkdir(parents=True, exist_ok=True)

    def table(path, rows):
        path.write_text("".join(f"{i}\t{n:X}\n" for i, n in sorted(rows.items())), encoding="utf-8")

    for disc in voices:
        table(QA / f"cover/strings_d{disc}.tsv", everything | voices[disc])
    # the list of ids textcover.py wants shown; the numbers in it are only used for logs without a table of their own
    union = dict(everything)
    for disc in voices:
        union |= voices[disc]
    table(QA / "cover/strings.tsv", union)
    return union


# ---------------------------------------------------------------- groups: each returns a list of problems
def movies(a, pool):
    plan = [p for p in movie_plan() if not a.only or p[2].split(".")[0] in a.only]
    jobs = [(name + ("_only" if a.only else ""), disc, part) for name, disc, part in movie_runs(plan)]

    def one(job):
        name, disc, part = job
        variables = {"MOVIES": ",".join(str(p[1]) for p in part)}
        if a.original:
            english = (QA / "cover" / name / "shots.txt")
            variables["AT"] = english.as_posix()       # the emulator runs in its own folder
        out, log = emu(name, disc, 90000, ["movieview.lua"], variables, a.original)
        problems, taken = [], []
        lengths = {int(m): int(n) for m, n in re.findall(r"ENDED movie=(\d+) length=(\d+)", log)}
        for _, number, key, rows, _ in part:
            if lengths.get(number, 0) < 30:
                problems.append(f"{key}: did not play")
            shots = sorted(out.glob(f"m{number:03d}_*.png"))
            taken += [f"{number} {int(p.stem.split('_')[1])}" for p in shots]
            sheet(f"movies/{key.split('.')[0]}", shots, a.original)
            if not a.original:
                shown = {int(x, 16) for x in re.findall(r"^TEXT (\S+)", log, re.M)}
                problems += [f"{i}: never drawn" for i, n in movie_cue_ids(key, rows).items() if n not in shown]
        if not a.original:
            (out / "shots.txt").write_text("\n".join(taken) + "\n", encoding="utf-8")
            shutil.copy(QA / f"cover/strings_d{disc}.tsv", out / "strings.tsv")
        return problems

    return [p for ps in pool.map(one, jobs) for p in ps]


def voices(a, pool):
    if a.original:
        return []           # the original draws nothing here
    jobs = []
    for disc in (1, 2, 3, 4):
        plan = [p for p in voice_plan(disc) if not a.only or p[2].split(":")[0] in a.only]
        for n, part in enumerate(chunks(plan, VOICES_PER_RUN)):
            jobs.append((f"voices_d{disc}_{n:02d}" + ("_only" if a.only else ""), disc, part))
    listing = QA / "cover/cues"
    listing.mkdir(parents=True, exist_ok=True)

    def one(job):
        name, disc, part = job
        cues = listing / f"{name}.txt"
        cues.write_text("".join(f"{t} {s} {i.replace(':', '_')}\n" for t, s, i in part), encoding="utf-8")
        out, log = emu(name, disc, 14000 + 45 * len(part), ["warp.lua", "voiceview.lua"],
                       {"SCENE": STAGE[disc], "CUES": cues.as_posix()})
        shutil.copy(QA / f"cover/strings_d{disc}.tsv", out / "strings.tsv")
        shots = [out / f"{i.replace(':', '_')}.png" for _, _, i in part]
        sheet(f"voices/{name[7:]}", [s for s in shots if s.is_file()], False, 4, 5)
        address = voice_addresses(disc)
        drawn = {int(x, 16) for x in re.findall(r"^TEXT (\S+)", log, re.M)}
        return [f"{i} (disc {disc}): never drawn" for _, _, i in part if address[i] not in drawn] + \
            [f"{s.stem} (disc {disc}): no shot" for s in shots if not s.is_file()]

    return [p for ps in pool.map(one, jobs) for p in ps]


def library(a, pool):
    def one(part):
        name = f"library_d1_{part[0]:03d}"
        out, log = emu(name, 1, 40000, ["warp.lua", "libview.lua"],
                       {"SCENE": "library_entry", "FIRST": part[0], "LAST": part[-1]}, a.original)
        shown = {int(e) for e in re.findall(r"^ENTRY (\d+)", log, re.M)}
        for few in chunks(part, 4):
            shots = [p for e in few for p in sorted(out.glob(f"l{e:03d}_*.png"))]
            sheet(f"library/l{few[0]:03d}", shots, a.original, 3, 4)
        return [f"library entry {e}: not reached" for e in part if e not in shown]

    def notice(job):
        """What a page says instead: of an entry not met yet, and of a movie that is on another disc."""
        kind, options, wanted = job
        out, _ = emu(f"library_d1_{kind}", 1, 9000, ["warp.lua", "libview.lua"],
                     {"SCENE": "library_entry", **options}, a.original)
        shots = sorted([*out.glob("l*.png"), *out.glob("s*.png")])
        kept = [p for i, p in enumerate(shots) if not i or p.read_bytes() != shots[i - 1].read_bytes()]
        sheet(f"library/{kind}", kept, a.original)
        return [] if len(kept) >= wanted else [f"library {kind}: only {len(kept)} different pictures"]

    notices = [("locked", {"FIRST": 3, "LAST": 5, "LOCKED": 1}, 1),
               ("movie", {"FIRST": 138, "LAST": 138, "MOVIE": 1}, 3)]
    futures = [pool.submit(notice, job) for job in notices]
    parts = pool.map(one, chunks(range(ENTRIES), ENTRIES_PER_RUN))
    return [p for ps in [*parts, *(f.result() for f in futures)] for p in ps]


# Runs without a spoken line: voicelog.lua showed only the background songs (cues "-") and the 3 s jingle being played.
QUIET = {"ex_pilot2_1_1", "ex_pilot3_1_1", "ex_6_1", "usa_1_1"}


def stage_scenes():
    """[(scene, disc)] for the first stage of every chapter of every mode, from the scene lists; the second follows.
    American mode is one run from its start: its later stages take robot and background from the stage before."""
    out = []
    for disc in (1, 2, 3, 4):
        text = (DEBUG / f"scenes_d{disc}.tsv").read_text(encoding="utf-8")
        out += [(s, disc) for s in re.findall(r"^((?:stage|ex|r64|usa|ex_pilot\d)_\d_1)\t", text, re.M)]
    out = [(s, d) for s, d in out if not s.startswith("usa") or s == "usa_1_1"]
    chapters = [(int(s[6]), s, d) for s, d in out if s.startswith("stage")]
    # chapters 5-8 once for each pilot who may have died (without one they have no story scenes), and The Star Geppys
    return ([(s, d) for s, d in out if not re.match(r"stage_[5-8]", s)]
            + [(f"lost{p}_{n}_1", d) for n, _, d in chapters if n > 4 for p in (0, 1, 2)]
            + [(f"star_{n}_1", d) for n, _, d in chapters])


def stages(a, pool):
    """Every stage from its crawl to the start of the next, played by autoplay.lua. Only runs older than the disc or the
    scripts are done again. tools/pictures.py makes the sheets from the shots."""
    sources = [DEBUG / "warp.lua", DEBUG / "autoplay.lua"]

    def one(scene, disc):
        name = f"stages_d{disc}_{scene}"
        log = QA / ("cover_jp" if a.original else "cover") / name / "log.txt"
        newest = max(p.stat().st_mtime for p in [image(disc, a.original), *sources])
        if a.redo or not (log.is_file() and log.stat().st_mtime > newest and "final frame" in log.read_text("utf-8", "replace")):
            usa = scene.startswith("usa")
            # chapter 8's first boss has to be fought: Atlanger (ex) takes twice as long over it
            last = a.frames * 2 if usa or scene == "ex_8_1" else a.frames * 5 // 4 if scene.endswith("_8_1") else a.frames   # 8: staff roll too
            out, _ = emu(name, disc, last, ["warp.lua", "autoplay.lua"],
                         {"SCENE": scene, "NOSKIP": 1} | ({"GO_ON": 1} if usa else {}), a.original)
            if not a.original:
                shutil.copy(QA / f"cover/strings_d{disc}.tsv", out / "strings.tsv")
        if not a.original:
            sheet(f"stages/{scene}", sorted(log.parent.glob("c*.png")), False)      # every subtitle where it belongs
        text = log.read_text(encoding="utf-8", errors="replace")
        done =re.search(r"^(NEXT STAGE|STAGE LEFT).*", text, re.M)
        print(f"{scene}: {done[0] if done else 'still in the stage at the last frame'}", flush=True)
        if not a.original and scene not in QUIET and not re.search(r"^TEXT ", text, re.M):      # stuck on a boss? --redo
            return [f"{scene}: no subtitle was drawn"]
        return [] if done or scene.endswith("_8_1") else [f"{scene}: the chapter was not finished"]

    jobs = [(s, d) for s, d in stage_scenes() if not a.only or s in a.only]
    return [p for ps in pool.map(lambda j: one(*j), jobs) for p in ps]


# scene of warp.lua: (disc, first frame shot, last frame, a shot every N frames)
SCREENS = {
    **{s: (1, 1920, 4800, 120) for s in ("press_start", "main_menu", "load_menu", "data_load", "option", "controller",
                                         "extra_menu", "library_grid")},
    "now_loading": (1, 3180, 4200, 30), "card_write": (1, 9000, 30000, 300), "game_over": (1, 9000, 45000, 300), "ending_usa": (3, 9000, 60000, 300),
    "ending_stage": (4, 9000, 60000, 300), "ending_ex": (4, 9000, 60000, 300), "ending_r64": (4, 9000, 60000, 300),
}


def screens(a, pool):
    """Every screen that is not a stage: the title's menus, saving, game over, the end of every mode."""
    def one(scene):
        disc, first, last, every = SCREENS[scene]
        out, _ = emu(f"screens_{scene}", disc, last, ["warp.lua", "shots.lua"],
                     {"SCENE": scene, "FROM": first, "EVERY": every}, a.original)
        if not a.original:
            shutil.copy(QA / f"cover/strings_d{disc}.tsv", out / "strings.tsv")
        shots = sorted(out.glob("s*.png"))
        kept = [p for i, p in enumerate(shots) if not i or p.read_bytes() != shots[i - 1].read_bytes()]
        sheet(f"screens/{scene}", kept, a.original)
        return [] if len(kept) > 1 else [f"{scene}: only {len(kept)} different pictures"]
    return [p for ps in pool.map(one, [s for s in SCREENS if not a.only or s in a.only]) for p in ps]


def cards(a, pool):
    """Every memory card message and every kind of save in the list (tools/debug/cards.py), on the English discs."""
    if a.original:
        return []
    r = subprocess.run([sys.executable, "-X", "utf8", str(DEBUG / "cards.py"), "--dir", "build", "--jobs", str(a.jobs)],
                       cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        return [f"cards: {(r.stdout + r.stderr)[-400:]}"]
    sheet("cards/cards", sorted((QA / "cards").glob("*.png")), False)
    return []


GROUPS = {"movies": movies, "voices": voices, "library": library, "stages": stages, "screens": screens, "cards": cards}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("groups", nargs="*", choices=[*GROUPS, "strings", []])
    ap.add_argument("--original", action="store_true")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--only", type=lambda s: set(s.split(",")),
                    help="movies: file names; voices: sound digests; stages: scene names")
    ap.add_argument("--frames", type=int, default=100000, help="stages: give up after this many")
    ap.add_argument("--redo", action="store_true", help="stages: also run those that are up to date")
    a = ap.parse_args()
    if not a.original:
        print(f"{len(write_strings())} cues to show")
    if a.groups == ["strings"]:
        return
    problems = []
    for name in a.groups or GROUPS:
        with ThreadPoolExecutor(a.jobs) as pool:
            found = GROUPS[name](a, pool)
        print(f"{name}: {len(found)} problems", flush=True)
        problems += found
    print("\n".join(problems[:60]))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
