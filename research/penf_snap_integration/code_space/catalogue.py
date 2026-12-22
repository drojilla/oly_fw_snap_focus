"""Count English Snap literals and audit the stock menu font indexes."""

import json

from afl_assignments import languages
from snap_focus_ui import _STATUS_LABELS
from verify import HERE, compare

HEADING = "SNAP"
DISTANCES = ("0.3", "0.5", "1", "2", "3", "5", "INF", "m")
MESSAGES = (*languages.NOTICES["enu"].values(), *(_STATUS_LABELS[key] for key in
            ("pending", "ready", "unavailable", "unsupported", "touch_shutter", "focus_bracketing")))
ERRORS = tuple(_STATUS_LABELS[key] for key in ("transfer_error", "timeout", "out_of_tolerance"))
SD = ("SNAP·TEST", "TEST")


def wide(strings):
    return sum(len(text.encode("utf-16le")) + 2 for text in strings)


def costs():
    return dict(heading=wide([HEADING]), messages=wide(MESSAGES), offsets=2 * len(MESSAGES),
                other_states=wide(ERRORS) + 2 * len(ERRORS), experimental=wide(SD) + 2 * len(SD))


def glyphs():
    stock = languages.inventory()
    saved = json.loads((HERE / "afl_assignments/evidence.json").read_bytes())["languages"]
    compare(stock, saved, "language and font inventory")
    missing = {}
    sd_missing = {}
    modes = []
    for row in stock["rows"]:
        mode = row["mode"]
        if languages.notice_language(mode, row["tag"]) != "enu":
            raise ValueError("Unexpected language mapping")
        _, _, index = languages.glyph_index(languages.bank(row["font_bank"]), row["font_id"])
        for strings, gaps in (((HEADING, *DISTANCES, *MESSAGES, *ERRORS), missing), (SD, sd_missing)):
            absent = set(map(ord, "".join(strings))) - index
            if absent:
                gaps[str(mode)] = sorted(absent)
        modes.append(mode)
    if missing:
        raise ValueError(f"Uncovered English code points in candidate font indexes {missing}")
    return dict(selected={"enu": len(modes)}, notice_modes={"enu": modes},
                notice_bytes={"enu": wide(languages.NOTICES["enu"].values())},
                missing=missing, sd_missing=sd_missing, font_banks=len(modes), new_font_bytes=0)
