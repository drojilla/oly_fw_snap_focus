"""Read-only PEN-F 3101 comparison of HSL ranges, stock padding and Snap windows."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FOCUS = HERE.parents[1] / "penf_snap_focus"
sys.path.insert(0, str(FOCUS))
from check_focus_landmarks import BASE, MAIN_SHA256, verify_preimages

OSD_SHA256 = "e06330df45867f192e708254c996f93f622793583dd52a938ac7414e8cbc076e"
PATCH_SHA256 = "954d4004dfc6f57a3ca938a7e1b6c91c6d41af449c6ede73a9ecdbf5ccd32749"
# Independent ends in tools/penf_preset_startup_audit.py and penf_boot_sd_preparation.py.
ENDS = (0x601CB000, 0x60428000, 0x6069B800, 0x60A50000,
        0x60FDC800, 0x610F2000, 0x61100000, 0x6115B800)
SUPPLEMENTS = (
    FOCUS / "clutch_source/evidence.json",
    FOCUS / "deferred_switches/evidence.json",
    FOCUS / "fn_release/evidence.json",
    FOCUS / "rendering-results.json",
    FOCUS / "storage/evidence.json",
    HERE.parent / "afl_assignments/evidence.json",
    HERE.parent / "coexistence_stock/evidence.json",
)


def checked(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected SHA-256 for {path.name}")
    return data


def intersections(start, end, ranges):
    for lo, hi, name in ranges:
        if lo < end and start < hi:
            yield max(start, lo), min(end, hi), name


def budget(start, end, ranges):
    """Apply the existing code-space audit margins, then subtract whole HSL spans."""
    low, high = (start + 64 + 15) & ~15, (end - 64) & ~15
    if end - start < 256:
        return None
    cursor = low
    gaps = []
    for left, right, _ in intersections(low, high, ranges):
        if left < cursor:
            raise ValueError("Unsorted or overlapping HSL spans")
        gaps.append(left - cursor)
        cursor = right
    gaps.append(high - cursor)
    return dict(start=hex(low), end=hex(high), interior=high - low,
                hsl=high - low - sum(gaps), remaining=sum(gaps), largest=max(gaps))


def sections(main, ranges):
    rows = []
    for index, end in enumerate(ENDS):
        start, source, dest = unpack_from("<3I", main, 0x60026D7C - BASE + 12 * index)
        if start != dest or dest - BASE != source - 0x403A0020 or not BASE <= dest <= end <= BASE + len(main):
            raise ValueError(f"Unexpected section {index + 1} mapping")
        tail = dest + len(main[dest - BASE:end - BASE].rstrip(b"\xff"))
        rows.append(dict(section=index + 1, destination=hex(dest), source=hex(source),
                         end=hex(end), suffix_bytes=end - tail, budget=budget(tail, end, ranges)))
    return rows


def supplements(ranges, main=None):
    """Count records per study, including shared windows. A hit does not imply execution."""
    rows = {}
    for path in SUPPLEMENTS:
        data = json.loads(path.read_bytes())
        if data.get("firmware_sha256", data.get("main_sha256")) != MAIN_SHA256:
            raise ValueError(f"Wrong main image in {path}")
        windows = data["windows"]
        if isinstance(windows, dict):
            windows = [dict(name=k, start=a, end=b, sha256=h) for k, (a, b, h) in windows.items()]
        if main is not None:
            verify_preimages(main, windows)
        hits = []
        for window in windows:
            start, end = int(window["start"], 16), int(window["end"], 16)
            for lo, hi, name in intersections(start, end, ranges):
                hits.append(dict(window=window["name"], field=name, start=hex(lo), end=hex(hi)))
        digest = sha256(json.dumps(windows, sort_keys=True).encode()).hexdigest()
        rows[str(path.relative_to(ROOT / "research"))] = dict(count=len(windows), sha256=digest, hits=hits)
    return rows


def manifest():
    patch = json.loads(checked(ROOT / "patches/hsl/pen-f/patch.json", PATCH_SHA256))
    ranges = []
    for row in patch["main_ranges"]:
        start = int(row["address"], 16)
        ranges.append((start, start + row["bytes"], row["name"]))
    return patch, sorted(ranges)


def report():
    patch, ranges = manifest()
    images = ROOT / "analysis/penf_3.1"
    main = checked(images / "00_0100_403a0020.decoded.bin", MAIN_SHA256)
    osd = checked(images / "01_0101_41800020.decoded.bin", OSD_SHA256)
    verify_preimages(main, [dict(name=r["name"], start=r["address"], sha256=r["before_sha256"],
                                 end=hex(int(r["address"], 16) + r["bytes"]))
                            for r in patch["main_ranges"]])
    bitmap = patch["value_bitmap"]
    start = int(bitmap["offset"], 16)
    end = start + bitmap["size"]
    pointer, size = unpack_from("<II", osd, 69 * 16)
    bank = pointer - 0x41800020
    if not 0 <= bank <= start < end <= bank + size <= len(osd):
        raise ValueError("Value slot outside OSD bank 69")
    if sha256(osd[start:end]).hexdigest() != bitmap["stock_sha256"]:
        raise ValueError("Unexpected stock bitmap")
    return dict(scope="Static only. No placement or hardware qualification.",
                main_sha256=MAIN_SHA256, osd_sha256=OSD_SHA256, patch_sha256=PATCH_SHA256,
                main_ranges=len(ranges), span_bytes=sum(b - a for a, b, _ in ranges),
                stock_getter=hex(unpack_from("<I", main, 0x609A4668 - BASE)[0]),
                osd_slot=dict(bank=69, start=hex(start), end=hex(end)),
                sections=sections(main, ranges), supplements=supplements(ranges, main))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Check the saved report without writing")
    args = parser.parse_args()
    output = json.dumps(report(), indent=2, sort_keys=True) + "\n"
    if args.compare:
        if output.encode() != (HERE / "evidence.json").read_bytes():
            raise SystemExit("Variant audit differs from saved evidence")
        print("Static variant audit matches byte for byte.")
    else:
        sys.stdout.write(output)
