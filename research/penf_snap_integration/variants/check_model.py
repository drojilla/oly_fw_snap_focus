"""Replay the PEN-F Snap model with Python reads of HSL inputs forbidden."""

import json
import os
from pathlib import Path
import sys

LAB = Path(__file__).resolve().parents[1]
HSL = LAB.parents[1] / "patches/hsl"
REPRODUCTION = LAB.parent / "penf_snap_focus/hsl-reproduction.json"


def guard(event, args):
    if event == "subprocess.Popen":
        raise RuntimeError("The model check must stay in this process")
    if event == "open" and not isinstance(args[0], int):
        path = Path(os.fsdecode(args[0])).resolve()
        if path.is_relative_to(HSL) or path == REPRODUCTION:
            raise RuntimeError(f"Unexpected HSL dependency on {path.name}")


def main():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    sys.addaudithook(guard)
    sys.path.insert(0, str(LAB))
    import verify
    from body import Body
    from protocol import Op
    from snap_focus_calibration import PRESETS_MM
    from workflow import acknowledge, fixture, query, tap

    expected = json.loads(verify.BASELINE.read_bytes())["offline"]
    traces = verify.check_controller(False)
    verify.compare(traces, expected["traces"], "model")
    verify.compare(verify.check_routing(False), expected["routing"], "routing")
    verify.compare(verify.demonstration(False), expected["demo"], "demo")
    frames = verify.all_scenarios(False)
    verify.compare(verify.summary(frames), expected["display"]["scenarios"], "frames")
    verify.compare(verify.digest(verify.controller()), expected["controller"]["sha256"], "controller")

    # Compare restart with the same virtual record against a fully fresh body.
    for distance in PRESETS_MM:
        body = fixture(False)
        body.select(distance)
        tap(body, "CUSTOM_KEY")
        acknowledge(body, 0, False)
        body.observe(Op.STOP, value=1)
        query(body)
        assert body.status == "ready" and body.distance == distance
        body.restart()
        assert (body.status, body.assigned, body.distance, body.lens) == ("off", False, distance, None)
        fresh = Body()
        assert (fresh.status, fresh.assigned, fresh.distance, fresh.lens) == ("off", False, 2000, None)
    print(f"With HSL reads blocked, {traces['scenarios']} scenarios, {traces['events']} events, "
          f"{sum(map(len, frames.values()))} frames and {len(PRESETS_MM)} restart pairs passed.")


if __name__ == "__main__":
    main()
