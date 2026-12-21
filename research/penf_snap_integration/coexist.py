"""SF-017. Stock COLOR, bank and capture probes, separate from the Snap controller."""

from itertools import product
import json
from struct import iter_unpack, pack, unpack_from

from evidence import BASE, HSL, STOCK, digest, firmware, summary
from lab_paths import FOCUS, HERE
from stock_inputs import require
from stock_mode import CODE, DATA, REGISTRIES, SET_MODE, mode_matrix

import stock_release as release
import penf_capture_transition_probe as capture
import penf_color_controls_probe as color

STRIDE = color.WORDS * 8
COLOR = range(931, 967)


def mode_windows():
    bounds = list(CODE + DATA + release.CODE + release.DATA)
    bounds.extend(((0x60736A26, 0x60736A2B), (0x60736A4A, 0x60736A58),
                   (0x601F04B0, 0x601F04B4), (release.SOURCE, release.SOURCE + 4),
                   (release.CTRL + 23, release.CTRL + 27), (release.AFL + 17, release.AFL + 21),
                   (release.MOVIE, release.MOVIE + 6)))
    for start, end, table, count, stride, *_ in REGISTRIES:
        bounds.extend(((start, end), (table, table + count * stride)))
    bounds.extend(((0x606F61C4, 0x606F61D0), (0x60735649, 0x60735655),
                   (0x601EEEF4, 0x601F04B0), (SET_MODE + 17, SET_MODE + 21)))
    return bounds


def schema_fields(blob):
    _, _, table, count, stride, *_ = REGISTRIES[0]
    fields = {}
    for address in range(table, table + count * stride, stride):
        key = unpack_from("<H", blob, address - BASE)[0]
        if key in COLOR:
            fields[f"range_schema_{key}_pointer"] = (address + 4, 4)
            fields[f"range_schema_{key}_length"] = (address + 12, 2)
    require(len(fields) == len(COLOR) * 2, "Incomplete conversion registry")
    return fields


def static_checks():
    blob = firmware()
    patch = json.loads((HSL / "patch.json").read_text())
    require((patch["model"], patch["firmware"], patch["stock_sha256"]) ==
            ("PEN-F", "3.1 build 3101", STOCK), "Unexpected HSL release")
    bounds = mode_windows() + list(capture.WINDOWS.values())
    result = {"mode_and_capture_windows": summary([
        (hex(a), hex(b), digest(blob[a-BASE:b-BASE])) for a, b in bounds
    ])}
    for path in (FOCUS / "focus-preimages.json", HERE / "input-windows.json"):
        bounds.extend((int(row["start"], 16), int(row["end"], 16))
                      for row in json.loads(path.read_text()))
    fields = schema_fields(blob)
    schema = []
    for group in ("main_ranges", "data_edits"):
        remaining = dict(fields)
        hashes = []
        for row in patch[group]:
            lo = int(row["address"], 16)
            if group == "main_ranges":
                size, expected = row["bytes"], row["before_sha256"]
            else:
                data = bytes.fromhex(row["before"])
                size, expected = len(data), digest(data)
            hi = lo + size
            require(BASE <= lo < hi <= BASE + len(blob), "Invalid patch interval")
            actual = digest(blob[lo-BASE:hi-BASE])
            require(actual == expected, row["name"])
            overlaps = [(a, b) for a, b in bounds if a < hi and lo < b]
            if overlaps:
                require(overlaps == [(0x603DFFCC, 0x603E4B6C)] and
                        remaining.pop(row["name"], None) == (lo, size), (group, row["name"]))
                if group == "data_edits":
                    after = bytes.fromhex(row["after"])
                    require(len(after) == size, "Descriptor field size")
                    schema.append((lo, after))
            hashes.append((row["name"], hex(lo), size, actual))
        require(not remaining, "Expected all COLOR schema fields in both manifests")
        result[group] = summary(hashes)
    result["shared_color_fields"] = summary(fields)
    return result, tuple(schema)


def mode_filters():
    blob = firmware()
    rows = []
    for offset in range(0, 100 * 12, 12):
        mode, sub, table, count, _ = unpack_from("<HHIHH", blob, 0x603C891C - BASE + offset)
        if mode == 0:
            require(rows, "No mode filters")
            return rows
        records = blob[table-BASE:table-BASE+count*4]
        require(len(records) == 4 * count, "Truncated mode filter")
        parts = sorted(row for row in iter_unpack("<HBB", records) if row[0] in COLOR)
        require(parts == [(i, 0, 0) for i in COLOR], (mode, sub))
        rows.append((mode, sub, count, digest(records)))
    raise AssertionError("Unterminated mode filters")


def bank_fixture(bank):
    """Use distinct saturation witnesses and all 225 legal signed H/L pairs across banks."""
    words = [0x81000000 | bank << 16 | i for i in range(2 * color.WORDS)]
    for index, key in enumerate(COLOR):
        pair = (bank * len(COLOR) + index) % 225
        hue, lightness = pair % 15 - 7, pair // 15 - 7
        axes = (hue & 15) | ((lightness & 15) << 4)
        words[key] = (key + bank) % 11
        words[color.WORDS + key] = 0x48310000 | ((axes ^ 255) << 8) | axes
    return pack(f"<{len(words)}I", *words)


def bulk(bank, banks, active, save):
    """Use only the two RAM copy helpers from the stock COLOR probe."""
    target = 0x602F067A if save else 0x602F063E
    state = color.ProbeState(target, 0xC0, 12, bytes(16), dict(d0=bank))
    state.ram("pointers", 0x61896ED4, pack("<2I", color.BANKS, color.ACTIVE))
    state.ram("banks", color.BANKS, banks)
    state.ram("active", color.ACTIVE, active)
    state.register(0x8050, "r", 0)
    color.until(state, {color.CALLER + 7}, limit=1000000)
    color.returned(state)
    return state.read(color.BANKS, len(banks)), state.read(color.ACTIVE, STRIDE), state.steps


def roundtrips():
    banks = b"\xA5" * (9 * STRIDE)
    fixtures = [bank_fixture(bank) for bank in range(9)]
    records = []
    for bank, active in enumerate(fixtures):
        before = banks
        banks, source, steps = bulk(bank, banks, active, True)
        expected = before[:bank*STRIDE] + active + before[(bank+1)*STRIDE:]
        require(banks == expected and source == active, ("store", bank))
        records.append(dict(bank=bank, store=steps, active_sha256=digest(active)))
    from isolation import protected_preferences
    banks, guarded = protected_preferences(banks)
    for bank in reversed(range(9)):
        after, active, steps = bulk(bank, banks, b"\x5A" * STRIDE, False)
        require(banks == after and active == fixtures[bank], ("load", bank))
        records[bank]["recall"] = steps
    return records, guarded


def editor():
    rows = []
    for name, event in color.EVENTS.items():
        local = color.local_route(name, event)
        expected = name in ("up", "down", "left", "right", "OK", "MENU", "INFO")
        require((local["result"] == "local editor handler") == expected, name)
        rows.append((local, color.global_press(name, event)))
    return rows


def capture_checks():
    cases = []
    for fill in (0, 0xA5):
        for first, second in ((0, 0), (0x8000, 0), (0x04000000, 0),
                              (0x04008000, 0), (0, 0x04008000), (0xFBFF7FFF, 0xFFFFFFFF)):
            row = capture.case(fill, first, second)
            require(row["blocked"] == bool(first & 0x04008000), "Capture mask")
            cases.append(row)
        for order in ((0x12, 0x2B), (0x2B, 0x12)):
            cases.append(capture.commands(fill, order))
    return cases


def regressions():
    """Run after verify_stock(). No HSL package construction or persistent settings write."""
    blob = firmware()
    static, schema = static_checks()
    yield from static.items()
    mode = mode_matrix()
    require(sum(row["setter"] is not None for row in mode) == 16, "MF setter coverage")
    yield "mf_mode", summary(mode)
    color_mode = mode_matrix(schema)
    for stock, modified in zip(mode, color_mode, strict=True):
        # The inputs include changed descriptor data. All decisions must agree.
        for key in ("setup", "inputs_sha256"):
            require(stock[key] != modified[key], "Missing schema substitution")
        require(all(stock[k] == modified[k] for k in stock if k not in ("setup", "inputs_sha256")),
                "COLOR changed the mode decision")
    yield "mf_mode_color_schema", summary(color_mode)
    yield "release_service", summary(release.release_matrix())
    yield "capture", summary(capture_checks())
    yield "color_routing", summary(editor())
    yield "color_arrows", summary([
        color.arrow_route(key, event, target, blob)
        for key in (0x13B2, 0x13B3, 0x13B4)
        for event, target in ((0x9004, 0x60CB0684), (0x9006, 0x60CB08E5),
                              (0x9008, 0x60CB0BBB), (0x900A, 0x60CB0FEB))
    ])
    yield "color_properties", summary([color.property_identity(i) for i in COLOR])
    yield "color_filters", summary(mode_filters())
    yield "bank_selection", summary([color.bank_selection(blob, mode, selector)
                                     for mode, selector in product((1, 2, 3, 4, 53, 54, 55, 56), (1, 2))])
    yield "bank_pairs", summary([color.save_pair(blob, mode) for mode in range(53, 57)])
    from isolation import faults
    yield "strict_memory", summary(faults())
    banks, guarded = roundtrips()
    yield "two_part_banks", summary(banks)
    yield "guarded_preferences", summary(guarded)
    yield "stock_filter_roundtrips", summary([color.filter_roundtrip(i) for i in range(9)])
