"""Measure proposed UI literals and check the active stock font for each menu ID."""

from math import ceil

# Draft translations are test inputs, pending linguistic and physical review.
# A common SNAP heading, five localized messages, three additional errors
# and a separate experimental indicator for the later SD step.
HEADING = "SNAP"
DISTANCES = ("1", "1.5", "2", "2.5", "3.5", "5", "INF", "m")
DRAFTS = {
    "enu": ("Focusing", "Ready", "Unavailable", "AFL blocked", "Button blocked",
            "Focus error", "Timed out", "Out of tolerance", "Experimental"),
    "esp": ("Enfocando", "Listo", "No disponible", "AFL bloqueado", "Botón bloqueado",
            "Error de enfoque", "Tiempo agotado", "Fuera de tolerancia",
            "Experimental"),
    "jpn": ("ピント合わせ中", "準備完了", "使用不可", "AFL無効", "ボタン無効",
            "ピントエラー", "時間切れ", "許容範囲外", "テスト"),
}
COUNTS = {"en": 1, "three": 3, "all_comparison": 34}


def choose(mode):
    # Setting 1509, independent of the two market-specific menu orders.
    return {0: "jpn", 4: "esp"}.get(mode, "enu")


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
    from afl_assignments import languages
    from verify import HERE, compare

    stock = languages.inventory()
    saved = json.loads((HERE / "afl_assignments/evidence.json").read_bytes())["languages"]
    compare(stock, saved, "language and font inventory")
    counts = dict.fromkeys(DRAFTS, 0)
    missing = {}
    for row in stock["rows"]:
        mode = row["mode"]
        tag = choose(mode)
        if mode in (0, 1, 4) and row["tag"] != tag:
            raise ValueError("Unexpected language mapping")
        _, _, index = languages.glyph_index(languages.bank(row["font_bank"]), row["font_id"])
        # English-only must work even in the Spanish and Japanese banks.
        required = (HEADING, *DISTANCES, *DRAFTS[tag], *DRAFTS["enu"])
        absent = set(map(ord, "".join(required))) - index
        if absent:
            missing[str(mode)] = sorted(absent)
        counts[tag] += 1
    if missing:
        raise ValueError(f"Uncovered code points in candidate font indexes {missing}")
    japanese = DRAFTS["jpn"]
    sizes = [len(non_ascii(japanese[:n])) for n in (5, 8, 9)]
    return dict(selected=counts, missing=missing, font_banks=len(stock["rows"]),
                japanese_bank=stock["rows"][0]["font_bank"],
                japanese_non_ascii=sizes, own_glyphs_16=[36 * n for n in sizes],
                own_glyphs_32=[132 * n for n in sizes])
