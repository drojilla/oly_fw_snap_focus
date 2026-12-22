"""Measure proposed UI literals and check the active stock font for each menu ID."""

from math import ceil

from afl_assignments import languages

# Draft translations are test inputs, pending linguistic and physical review.
# A common SNAP heading, five localized messages, three additional errors
# and a separate experimental indicator for the later SD step.
HEADING = "SNAP"
DISTANCES = ("1", "1.5", "2", "2.5", "3.5", "5", "INF", "m")
DRAFTS = {
    "enu": ("Focusing", "Ready", "Unavailable", *languages.NOTICES["enu"].values(),
            "Focus error", "Timed out", "Out of tolerance", "Experimental"),
    "esp": ("Enfocando", "Listo", "No disponible", *languages.NOTICES["esp"].values(),
            "Error de enfoque", "Tiempo agotado", "Fuera de tolerancia",
            "Experimental"),
    "jpn": ("ピント合わせ中", "準備完了", "使用不可", *languages.NOTICES["jpn"].values(),
            "ピントエラー", "時間切れ", "許容範囲外", "テスト"),
}
COUNTS = {"en": 1, "three": 3, "all_comparison": 34}


def wide(strings):
    return sum(len(text.encode("utf-16le")) + 2 for text in strings)


def costs(option):
    count = COUNTS[option]

    def pool(start, stop):
        # The 34-language comparison extrapolates the mean of the three drafts.
        strings = list(DRAFTS.values())[:count]
        size = sum(wide(row[start:stop]) for row in strings)
        return 2 * ceil(count * size / (2 * len(strings)))

    return dict(heading=wide([HEADING]), messages=pool(0, 5), offsets=5 * count * 2,
                other_states=pool(5, 8) + 3 * count * 2, experimental=pool(8, 9) + count * 2)


def non_ascii(strings):
    return {ord(c) for s in strings for c in s if ord(c) > 127}


def glyphs():
    import json
    from verify import HERE, compare

    stock = languages.inventory()
    saved = json.loads((HERE / "afl_assignments/evidence.json").read_bytes())["languages"]
    compare(stock, saved, "language and font inventory")
    modes = {tag: [] for tag in DRAFTS}
    japanese = DRAFTS["jpn"]
    verified = None
    missing = {}
    for row in stock["rows"]:
        mode = row["mode"]
        tag = languages.notice_language(mode, row["tag"])
        if tag is None:
            raise ValueError("Unexpected language mapping")
        _, _, index = languages.glyph_index(languages.bank(row["font_bank"]), row["font_id"])
        # Also check English in the active bank if Japanese has to be dropped.
        required = (HEADING, *DISTANCES, *DRAFTS[tag], *DRAFTS["enu"])
        absent = set(map(ord, "".join(required))) - index
        if absent:
            missing[str(mode)] = sorted(absent)
        if tag == "jpn":
            verified = languages.check_glyphs(japanese, index)
        modes[tag].append(mode)
    if missing or not verified:
        raise ValueError(f"Uncovered code points in candidate font indexes {missing}")
    sizes = [len(non_ascii(japanese[:n])) for n in (5, 8, 9)]
    return dict(selected={tag: len(ids) for tag, ids in modes.items()}, notice_modes=modes,
                notice_bytes={tag: wide(pair.values()) for tag, pair in languages.NOTICES.items()},
                missing=missing, font_banks=len(stock["rows"]), new_font_bytes=0,
                verified_japanese=verified,
                japanese_bank=stock["rows"][0]["font_bank"],
                japanese_non_ascii=sizes, own_glyphs_16=[36 * n for n in sizes],
                own_glyphs_32=[132 * n for n in sizes])
