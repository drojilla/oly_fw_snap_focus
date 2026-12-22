"""Static stock 3101 census and isolated loads of unmodified sections."""

from bisect import bisect_right
from collections import Counter
import json
import re
from struct import pack, unpack_from

from evidence import BASE, FOCUS, ROOT, STOCK, digest, firmware, summary
from penf_code_space_audit import branch_candidates
from penf_code_space_load_probe import ProbeState, load
from variants.audit import budget, checked, sections

FLASH = 0x403A0020
ALIAS = 0x40000000
RELOCATED = 0x6115DA00
RUNS = re.compile(rb"\xff{16,}|\x00{16,}")


def inputs():
    manifest = json.loads((FOCUS / "firmware-decode-manifest.json").read_bytes())
    if manifest["source_sha256"] != STOCK:
        raise ValueError("Unexpected stock container provenance")
    blocks = {block["kind"]: checked(ROOT / "analysis/penf_3.1" / block["decoded_file"],
                                     block["decoded_sha256"]) for block in manifest["blocks"]}
    if list(blocks) != ["0x100", "0x101", "0x106", "0x102"] or blocks["0x100"] != firmware():
        raise ValueError("Unexpected component set")
    return blocks


def census(data, low=0, high=None):
    """Clip first, including runs that continue past a section boundary."""
    large = {"ff": [], "zero": []}
    small = Counter()
    for match in RUNS.finditer(data, low, len(data) if high is None else high):
        a, b = match.span()
        key = "ff" if data[a] else "zero"
        if b - a >= 256:
            large[key].append((a, b))
        else:
            small[key] += 1
    return {key: dict(count=len(runs), bytes=sum(b - a for a, b in runs),
                      largest=max((b - a for a, b in runs), default=0),
                      shorter_16_to_255=small[key]) for key, runs in large.items()}, large


def osd_census(data):
    stats, runs = census(data)
    # Same directory convention as penf_code_space_reference_audit.resource_rows.
    base = 0x41800020
    first = unpack_from("<I", data)[0] - base
    assert 0 < first < len(data) and first % 16 == 0
    banks = []
    for pos in range(0, first, 16):
        pointer, size, x, y = unpack_from("<4I", data, pos)
        if size:
            start = pointer - base
            assert not (x or y) and first <= start < start + size <= len(data)
            banks.append((start, start + size))
    last = max(end for _, end in banks)
    tail = len(data) - len(data.rstrip(b"\0"))
    return dict(runs=stats, banks=len(banks), last_bank_end=hex(last),
                zero_suffix=tail, after_banks=len(data) - last,
                zeros_touching_banks=sum(any(a < hi and lo < b for lo, hi in banks)
                                         for a, b in runs["zero"]), credited=0)


def stock_load(row, main):
    """Use only the existing callback fixture, with the original logical image."""
    a, b = int(row["destination"], 16), int(row["end"], 16)
    state = ProbeState(0x600421E1, 0, 0, bytes(16), {})
    state.ram("selection", 0x61C583FC, pack("<I", row["section"]) + bytes(8))
    state.ram("section", a, b"\xa5" * (b - a))
    result = load(state, dict(id=row["section"], destination=row["destination"],
                              flash_source=row["source"], end_exclusive=row["end"]), main)
    assert result["exact_section"] and result["stack_restored"] and result["returned"]
    assert state.read(a + ALIAS, b - a) == main[a-BASE:b-BASE]
    return dict(read=result["reads"][0], completion_mask=result["completions"][0]["d1"],
                steps=state.steps, sha256=result["sha256"])


def literal_hits(blocks, ranges):
    """Index disjoint ranges in four representations, including unaligned u32s."""
    spans = []
    for i, (a, b) in enumerate(ranges):
        for delta, kind in ((0, "cpu"), (ALIAS, "uncached"),
                            (FLASH - BASE, "flash"), (FLASH - BASE + ALIAS, "flash_alias")):
            spans.append((a + delta, b + delta, i, kind))
    spans.sort()
    assert all(x[1] <= y[0] for x, y in zip(spans, spans[1:]))
    starts = [a for a, _, _, _ in spans]
    # Prefilter the high byte of every overlapping little-endian word.
    high = {v for a, b, _, _ in spans for v in range(a >> 24, ((b - 1) >> 24) + 1)}
    pattern = re.compile(b"[" + re.escape(bytes(sorted(high))) + b"]")
    hits = [[] for _ in ranges]
    for key, data in blocks.items():
        for match in pattern.finditer(data, 3):
            offset = match.start() - 3
            value = unpack_from("<I", data, offset)[0]
            idx = bisect_right(starts, value) - 1
            if idx >= 0 and value < spans[idx][1]:
                _, _, row, kind = spans[idx]
                hits[row].append((key, kind, offset, value))
    return hits


def references(blocks, candidates):
    main = blocks["0x100"]
    ranges = [(int(r["start"], 16), int(r["end"], 16)) for r in candidates]
    literals = literal_hits(blocks, ranges)
    direct = branch_candidates(main, BASE, ranges)
    pos = RELOCATED - BASE
    relocated = branch_candidates(main[pos:pos+0x1800], 0x47000800, ranges)
    for row, hits, jumps, extra in zip(candidates, literals, direct, relocated, strict=True):
        # Discard surrounding byte strings returned by the existing scanner.
        matches = [(x["site"], x["target"], x["encoding"]) for x in jumps + extra]
        row.update(main_literals=sum(x[0] == "0x100" for x in hits), literals=summary(hits),
                   relative=summary(matches), relocated=len(extra), proven_unused=False)


def survey(blocks):
    main = blocks["0x100"]
    rows = sections(main, [])
    all_runs, _ = census(main)
    gaps, tails, zeros = [], [], []
    cursor = BASE
    for row in rows:
        a, b = int(row["destination"], 16), int(row["end"], 16)
        assert cursor <= a <= b and b % 2048 == 0
        if cursor < a:
            stats, _ = census(main, cursor - BASE, a - BASE)
            gaps.append(dict(start=hex(cursor), end=hex(a), runs=stats))
        cursor = b
        stats, runs = census(main, a - BASE, b - BASE)
        row["runs"] = stats
        if row["budget"]:
            assert runs["ff"] == [(b - BASE - row["suffix_bytes"], b - BASE)]
            tails.append(row["budget"])
            row["load"] = stock_load(row, main)
        else:
            assert a == b and row["section"] == 7
        for start, end in runs["zero"]:
            if end - start >= 2048:
                zeros.append(dict(section=row["section"], raw_start=hex(BASE + start),
                                  raw_end=hex(BASE + end), **budget(BASE + start, BASE + end, [])))
    stats, _ = census(main, cursor - BASE)
    gaps.append(dict(start=hex(cursor), end=hex(BASE + len(main)), runs=stats))
    references(blocks, tails + zeros)
    for row in rows[:6]:
        row["dispatcher"] = dispatcher(row)
    constructors = initializers(rows[2]["budget"])
    return dict(section3_initializers=constructors, sections=rows,
                interior=sum(r["interior"] for r in tails),
                qualified_bytes=0, extra_credited=0, main_runs=all_runs, outside=gaps,
                large_zero_interiors=zeros, osd=osd_census(blocks["0x101"]))


def initializers(tail):
    from unittest.mock import patch
    import penf_diagnostic_lifetime_probe as fixture

    # The upstream helper also writes a verbose report. Keep only its return
    # value in memory. Run neither the diagnostic shell nor other entry points.
    assert tuple(map(hex, fixture.HOLE)) == (tail["start"], tail["end"])
    results = []
    with patch.object(fixture, "save", return_value=None):
        for fill in (0, 0xa5):
            row = fixture.initializers(None, fill)
            assert len(row["constructors"]) == 11 and row["returned"] and row["stack_restored"]
            results.append(dict(fill=fill, instructions=row["instructions"],
                                constructors=summary(row["constructors"])))
    return results


def dispatcher(row):
    """Walk the stock table with calls skipped. Map no constructor or FF suffix."""
    from penf_emulator import image_region
    from penf_probe import CALLER

    section = row["section"]
    state = ProbeState(0x6006DA8C, 0xA0, 12, bytes(16), dict(d0=section))
    state.regions = [r for r in state.regions if r.name != "main"]
    state.regions.append(image_region("dispatcher", 0x6006DA8C, 0x6006DB18))
    tail = int(row["end"], 16) - row["suffix_bytes"]
    # Bound the table window by the largest observed constructor list.
    state.regions.append(image_region("entries", tail - 256, tail, "r"))
    slots = []
    for _ in range(65):
        result = state.run({0x6006DB0B, CALLER + 7}, limit=80)
        if result["status"] != "breakpoint" or result["fault"]:
            raise AssertionError((section, result["status"], result["fault"]))
        if state.regs["pc"] == CALLER + 7:
            break
        slot = state.regs["a2"]
        assert tail - 256 <= slot < tail and slot % 4 == 0
        assert state.regs["a0"] == unpack_from("<I", firmware(), slot - BASE)[0]
        slots.append(slot)
        state.regs["pc"] = 0x6006DB0D  # Model a return with all registers preserved.
    else:
        raise AssertionError("Dispatcher exceeded 64 entries")
    assert state.regs["sp"] == 0x18018000
    if slots:
        assert slots == list(range(slots[0], tail, 4))
    return dict(entries=len(slots), start=hex(slots[0]) if slots else None, steps=state.steps)
