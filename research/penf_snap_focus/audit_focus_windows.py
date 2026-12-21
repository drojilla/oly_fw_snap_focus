"""Audit selected 3101 preimages against image_region requests in both native suites.

A mapping may contain data or instructions a run never reaches. Direct reads of
firmware() do not pass through image_region and are outside this comparison.
"""

from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch


HERE = Path(__file__).resolve().parent


def require_supplement(directory):
    for name in ("probe.py", "test_evidence.py", "evidence.json"):
        if not (directory / name).is_file():
            raise FileNotFoundError(directory / name)


def merged(intervals):
    result = []
    for start, end in sorted(intervals):
        if start >= end:
            raise ValueError("Expected a nonempty half-open interval")
        if result and start <= result[-1][1]:
            left, right = result[-1]
            result[-1] = (left, max(right, end))
        else:
            result.append((start, end))
    return result


def uncovered(requests, pins):
    """Return unique requested ranges outside the selected preimages."""
    selected = merged(pins)
    gaps = []
    for start, end in merged(requests):
        for left, right in selected:
            if right <= start:
                continue
            if left >= end:
                break
            if left > start:
                gaps.append((start, left))
            start = right
        if start < end:
            gaps.append((start, end))
    return gaps


def replay(path, windows, *, supplement=False):
    from penf_emulator import image_region

    requests = set()
    code = image_region.__code__

    def observe(frame, event, result):
        # Track the actual helper even when another module imports it by name.
        if event == "return" and frame.f_code is code and result is not None:
            requests.add((result.address, result.address + len(result.data)))

    argv = [str(path)] + (["--compare"] if supplement else [])
    output = StringIO()
    previous = sys.getprofile()
    try:
        sys.setprofile(observe)
        with patch.object(sys, "argv", argv), redirect_stdout(output):
            runpy.run_path(str(path), run_name="__main__")
    finally:
        sys.setprofile(previous)
    report = path.with_name("evidence.json" if supplement else "focus-native-results.json").read_bytes()
    # The supplement performs its own exact comparison and marked rotation checks.
    if not supplement and output.getvalue().encode() != report:
        raise AssertionError("Main probe report mismatch")
    if not requests:
        raise AssertionError("No image mappings observed")
    pins = [(int(w["start"], 16), int(w["end"], 16)) for w in windows]
    gaps = uncovered(requests, pins)
    return dict(report_sha256=sha256(report).hexdigest(), windows=len(windows),
                requested_bytes=sum(b - a for a, b in merged(requests)),
                outside_bytes=sum(b - a for a, b in gaps),
                outside_ranges=[[hex(a), hex(b)] for a, b in gaps])


def audit():
    supplement = HERE / "deferred_switches"
    require_supplement(supplement)
    sys.path.insert(0, str(HERE.parents[1] / "tools"))
    from check_focus_landmarks import check, verify_preimages
    from penf_emulator import ENGINE, MAIN_SHA256, firmware

    engine = sha256(ENGINE.read_bytes()).hexdigest()
    provenance = json.loads((HERE / "penf-build-verified.json").read_bytes())
    if engine != provenance["sha256"][str(ENGINE.relative_to(HERE.parents[1]))]:
        raise ValueError("Unexpected GNU engine")
    core = json.loads((HERE / "focus-preimages.json").read_bytes())
    extra = json.loads((supplement / "evidence.json").read_bytes())["windows"]
    with redirect_stdout(StringIO()):
        check(firmware())
    verify_preimages(firmware(), extra)
    return dict(engine_sha256=engine, firmware_sha256=MAIN_SHA256,
                main=replay(HERE / "check_focus_native.py", core),
                supplement=replay(supplement / "probe.py", core + extra, supplement=True))


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True, indent=2))
