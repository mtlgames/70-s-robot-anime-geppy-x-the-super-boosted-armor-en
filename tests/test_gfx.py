"""Pictures: every redrawable picture packs back to the same pixels, and only what the entries name changes."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402
import tim  # noqa: E402

pytestmark = pytest.mark.skipif(not (ROOT / "work/ex/d1").is_dir(), reason="needs the extracted discs")


def test_untouched_pictures_keep_their_pixels():
    found = gfx.members()
    names = gfx.ids(found)
    for pid in ("BG_B_601", "BG_B_604", "BG_B_700", "BG_B_801", "EYE_K_012", "EYE_K_101", "TIM_P_200", "BG_B_010"):
        name = names[pid][0]
        data = found[names[pid]][0]
        fresh = gfx.Picture(name, data).pack()
        assert tim.parse(fresh)[1:] == tim.parse(data)[1:], pid


def test_every_entry_names_a_picture_once():
    names = gfx.ids(gfx.members())
    entries = gfx.specs()
    drawn = [i for e in entries.values() for i in [e["id"], *e.get("with", [])]]
    assert len(drawn) == len(set(drawn))
    assert not [i for i in drawn if i not in names]
    for path in gfx.SPECS.glob("*.json"):
        assert "entries" in json.loads(path.read_text(encoding="utf-8")), path


def test_paint_leaves_the_rest_alone():
    found = gfx.members()
    key = gfx.ids(found)["BG_B_700"]
    before, after = (gfx.Picture(key[0], found[key][0]) for _ in range(2))
    gfx.wipe(after, [14, 96, 162, 45, "paint"])
    changed = np.argwhere(before.px != after.px)
    assert len(changed)
    assert changed.min(0).tolist() >= [96, 14] and (changed.max(0) < [141, 176]).all()
