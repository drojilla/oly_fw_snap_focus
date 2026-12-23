"""Replay the remaining finite phase 4 tokens in the PEN-F 3101 parser windows."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from check_focus_native import run_lens_focus_arguments
from penf_emulator import ENGINE, MAIN_SHA256

CASES = (("000003E8", 1000, 0x00C8), ("00000BB8", 3000, 0x0258),
         ("000001F4", 500, 0x0064), ("00001388", 5000, 0x03E8))


def report():
    build = json.loads((HERE / "penf-build-verified.json").read_bytes())
    engine = build["sha256"]["toolchains/mn103-gnu-build/penf-mn103"]
    if sha256(ENGINE.read_bytes()).hexdigest() != engine:
        raise ValueError("Unexpected GNU MN10300 engine")
    rows = []
    for token, mm, field in CASES:
        row = run_lens_focus_arguments("0003", token, 3, mm, field)
        if row["engine_sha256"] != engine:
            raise ValueError("GNU MN10300 engine changed during replay")
        # Both input manifests are already saved in each matching A3 preset.
        inputs = json.dumps(row.pop("inputs"), sort_keys=True, separators=(",", ":"))
        row["inputs_sha256"] = sha256(inputs.encode()).hexdigest()
        rows.append(row)
    return dict(firmware_sha256=MAIN_SHA256, lens_focus_arguments=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    output = json.dumps(report(), indent=2) + "\n"
    if args.compare:
        if output.encode() != (HERE / "phase4-arguments.json").read_bytes():
            raise SystemExit("Phase 4 parser results differ from saved evidence")
        print(f"{len(CASES)} phase 4 parser cases match the saved supplement byte for byte.")
    else:
        print(output, end="")
