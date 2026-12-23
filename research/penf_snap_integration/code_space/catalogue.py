"""Count English Snap literals and audit the stock menu font indexes."""

import json

from afl_assignments import languages
from snap_focus_calibration import PRESETS_MM
from snap_focus_ui import (DISTANCE_UNIT, HEADING, SD_HEADING, STRIP_LABELS, TEST_MARK,
                           _STATUS_LABELS, distance_label)
from verify import HERE, compare

# Store each exact terminated fragment once. Both views use the same INF.
STATUS_DISTANCES = tuple(distance_label(mm) for mm in PRESETS_MM)
DISTANCES = tuple(dict.fromkeys((*STATUS_DISTANCES, *STRIP_LABELS, DISTANCE_UNIT)))
MESSAGES = (*languages.NOTICES["enu"].values(), *(_STATUS_LABELS[key] for key in
            ("pending", "ready", "unavailable", "unsupported", "touch_shutter", "focus_bracketing")))
ERRORS = tuple(_STATUS_LABELS[key] for key in ("transfer_error", "timeout", "out_of_tolerance"))
SD = (SD_HEADING, TEST_MARK)


def wide(strings):
    return sum(len(text.encode("utf-16le")) + 2 for text in strings)


def costs():
    return dict(heading=wide([HEADING]), messages=wide(MESSAGES), offsets=2 * len(MESSAGES),
                other_states=wide(ERRORS) + 2 * len(ERRORS), experimental=wide(SD) + 2 * len(SD))


def glyphs():
    stock = languages.inventory()
    saved = json.loads((HERE / "afl_assignments/evidence.json").read_bytes())["languages"]
    compare(stock, saved, "language and font inventory")
    required = set(map(ord, "".join((HEADING, *DISTANCES, *MESSAGES, *ERRORS))))
    sd_required = set(map(ord, "".join(SD)))
    missing = {}
    sd_missing = {}
    modes = []
    infinity_missing = []
    for row in stock["rows"]:
        mode = row["mode"]
        if languages.notice_language(mode, row["tag"]) != "enu":
            raise ValueError("Unexpected language mapping")
        _, _, index = languages.glyph_index(languages.bank(row["font_bank"]), row["font_id"])
        compare(0x221E in index, row["infinity"], f"U+221E in mode {mode}")
        if not row["infinity"]:
            infinity_missing.append(mode)
        for points, gaps in ((required, missing), (sd_required, sd_missing)):
            absent = points - index
            if absent:
                gaps[str(mode)] = sorted(absent)
        modes.append(mode)
    if missing:
        raise ValueError(f"Uncovered English code points in candidate font indexes {missing}")
    if sd_missing:
        raise ValueError(f"Uncovered SD code points in candidate font indexes {sd_missing}")
    return dict(selected={"enu": len(modes)}, notice_modes={"enu": modes},
                notice_bytes={"enu": wide(languages.NOTICES["enu"].values())},
                distance_fragments=list(DISTANCES), infinity_missing_modes=infinity_missing,
                required=sorted(required), sd_required=sorted(sd_required),
                missing=missing, sd_missing=sd_missing, font_banks=len(modes), new_font_bytes=0)
