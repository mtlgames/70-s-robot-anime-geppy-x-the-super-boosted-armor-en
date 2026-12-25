"""Graphics-text survey: one labelled contact sheet per page of every unique TIM/TIZ in the four unpacked discs.

    python -X utf8 tools/survey.py      (after dumpsxiso into work/ex/d1..d4) -> work/survey/*.png, index.tsv
"""
import hashlib
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from arc import entries  # noqa: E402
from tim import image  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work/survey"


def members():
    """Unique image members: (name, md5) -> (bytes, [containers])."""
    found = {}
    for disc in range(1, 5):
        base = ROOT / f"work/ex/d{disc}"
        for path in sorted(p for p in base.rglob("*") if p.suffix.upper() in (".BIN", ".TIZ")):
            blob = path.read_bytes()
            rel = f"d{disc}/{path.relative_to(base).as_posix()}"
            listing = entries(blob) or ([(path.name, 0, len(blob))] if path.suffix.upper() == ".TIZ" else [])
            for name, offset, size in listing:
                if not name.upper().endswith((".TIM", ".TIZ")):
                    continue
                data = blob[offset:offset + size]
                key = (name.replace("..\\", ""), hashlib.md5(data).hexdigest()[:8])
                found.setdefault(key, (data, []))[1].append(rel)
    return found


def sheets(items, prefix, cell=(320, 256), cols=4, rows=5):
    per = cols * rows
    for page in range(0, len(items), per):
        sheet = Image.new("RGB", (cols * cell[0], rows * (cell[1] + 14)), (64, 0, 64))
        draw = ImageDraw.Draw(sheet)
        for i, (label, img) in enumerate(items[page:page + per]):
            x, y = i % cols * cell[0], i // cols * (cell[1] + 14)
            thumb = img.copy()
            thumb.thumbnail(cell)
            sheet.paste(thumb, (x, y + 14))
            draw.text((x + 2, y + 1), label, fill=(255, 255, 0))
        sheet.save(OUT / f"{prefix}_{page // per:02d}.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    groups, index, failed = {}, [], []
    for number, ((name, digest), (data, where)) in enumerate(sorted(members().items())):
        try:
            img = image(data)
        except Exception as error:  # reported below, never silently dropped
            failed.append(f"{name}\t{digest}\t{where[0]}\t{error}")
            continue
        folder = name.split("\\")[0] if "\\" in name else "NOW"
        label = f"#{number} {name} {img.width}x{img.height}"
        groups.setdefault(folder, []).append((label, img))
        index.append(f"{number}\t{name}\t{digest}\t{img.width}x{img.height}\t{len(where)}\t{where[0]}")
    for folder, items in groups.items():
        sheets(items, folder)
    (OUT / "index.tsv").write_text("\n".join(index) + "\n", encoding="utf-8")
    (OUT / "failed.tsv").write_text("\n".join(failed) + "\n", encoding="utf-8")
    print({k: len(v) for k, v in groups.items()}, "failed", len(failed))


if __name__ == "__main__":
    main()
