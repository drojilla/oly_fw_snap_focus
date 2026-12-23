"""Measure detached PEN-F 3101 BIN and SD option A with synthetic lens records."""

import argparse
import json

import link_layout as link
from calibration_loading import calibration_file as wire, file_cases, make_sd_profile as sd
from penf_emulator import Region
from probe import FOCUS, HERE, digest, verify

SAVED = HERE / "lens_layouts.json"


def tables():
    """Repeat the existing two overlapping far windows under fixture identities."""
    far = file_cases.FAR_FILES["file-overlap"]
    rows = tuple(pair or wire.ABSENT for pair in wire.select(**far))
    for count in range(1, wire.MAX_LENSES + 1):
        data = file_cases.fixture(*(file_cases.record(key, rows) for key in file_cases.IDS[:count]))
        profiles = sd.read_sd(data, synthetic=True)
        generated, _ = sd.encode(profiles, synthetic=True)
        verify.compare(generated, data, "synthetic lens data")
        yield count, data


def groups(plan, design, data):
    parts = link.parts(plan, design)
    parts["1"]["calibration"] = data
    return parts


def layout(bounds, parts, hybrid, *, native):
    linked = link.assemble(bounds, parts)
    sections = {key: dict(bytes=len(data), slack=bounds[key]["interior"] - len(data),
                          sha256=digest(data)) for key, (_, data) in linked.items()}
    fits = all(row["slack"] >= 0 for row in sections.values())
    result = dict(sections=sections, arithmetic_fit=fits,
                  bytes=sum(row["bytes"] for row in sections.values()),
                  slack=sum(row["slack"] for row in sections.values()))
    if not fits:
        # Keep the overflowing extent in the report, never map or execute it.
        return result
    verify.compare(link.measure(bounds, linked), sections, "section extents")
    if native:
        regions = {k: Region(k, address, data, "rx" if k == "8" else "r", True)
                   for k, (address, data) in linked.items() if data}
        captured, result["steps"] = link.call(regions, sd=hybrid)
        captured.update({k: row for k, row in linked.items() if not row[1]})
        verify.compare(link.measure(bounds, captured), sections, "GNU lens layout capture")
    return result


def report(*, native):
    bounds, plan = link.study()
    if native:
        verify.verify_engine()
    layouts = {}
    for count, data in tables():
        row = dict(table_bytes=len(data), table_sha256=digest(data))
        for design in ("first", "hybrid"):
            row[design] = layout(bounds, groups(plan, design, data), design == "hybrid", native=native)
        layouts[str(count)] = row
    sources = [HERE / name for name in ("lens_layouts.py", "link_layout.py", "binutils_check.py")]
    sources += [FOCUS / "calibration_loading" / name for name in ("file_cases.py", "make_sd_profile.py")]
    return dict(study_sha256=link.STUDY, engine_sha256=verify.ENGINE_SHA256,
                sources=verify.fingerprints(sources), layouts=layouts,
                synthetic=True, qualified=False, physical_tests=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    output = json.dumps(report(native=True), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.compare:
        if output.encode() != SAVED.read_bytes():
            raise SystemExit("Synthetic lens layouts differ from saved evidence")
        print("Synthetic lens layouts match byte for byte.")
    else:
        print(output, end="")
