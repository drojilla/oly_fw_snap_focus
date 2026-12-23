"""Generate or verify camera labels in both pages and the SF-011 replay."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("engine", type=Path, help="Trusted directory containing snap_focus_session.py")
parser.add_argument("--update", action="store_true", help="Refresh the preview fixture")
args = parser.parse_args()
engine = args.engine.resolve()
files = ["snap_focus_" + name + ".py" for name in
         ("session", "calibration", "model", "controller", "ui", "locks", "notices")]


def hashes():
    return {name: hashlib.sha256((engine / name).read_bytes()).hexdigest() for name in files}


sources = hashes()
sys.path.insert(0, str(engine))
from snap_focus_controller import SafetySnapshot
from snap_focus_calibration import Calibration, LensProfile, PRESETS_MM
from snap_focus_session import FN1_PRESS, FN1_RELEASE, FN2_PRESS, FN2_RELEASE, SnapFocusSession
from snap_focus_ui import DISTANCE_UNIT, STRIP_LABELS, distance_label


FIXTURE = (LensProfile("fixture", tuple(Calibration("fixture", mm, 100, 0) for mm in PRESETS_MM)),)

session = SnapFocusSession("S-AF", assigned=True)
controller = session.controller
frames = []


def frame(now, event, expected, bank=None):
    view = session.display(now)
    status = view.status if view else "Off"
    if status != expected or bool(view and view.confirmed) != (expected == "Ready"):
        raise ValueError(f"Unexpected result at {event}: {view}")
    frames.append(dict(tick=now, event=event, mode=session.mode, mm=session.distance,
                       status=status, label=view.label if view else "", bank=bank,
                       available=session.availability, source=session.source))


def key(code, now, distance):
    generation = now - 1 if code in (FN1_RELEASE, FN2_RELEASE) else now
    return session.key_event(code, now=now, sequence=now, generation=generation, deadline=1000,
                             calibration=Calibration("fixture", distance, 100, 0), tolerance=0)


identity = session.observe_lens("fixture", FIXTURE)
session.controller.safety(0)
session.manual_switch(identity, 1, False)
frame(1, "Lens attached. Snap is off.", "Off")
_, first = key(FN1_PRESS, 2, 2000)
key(FN1_RELEASE, 3, 2000)
frame(3, "Fn1 requests 2 m. The model switches to MF.", "Focusing")
controller.complete_a3(first, 0, 4, now=4)
frame(4, "A3 returned success. Position is still unconfirmed.", "Focusing")
stop = first.motion_stopped(5)
query = controller.activate_query(first, 6, now=6)
copy = query.response_copied(7, 4, 100)
controller.complete_query(query, 0, copy, stop=stop, sequence=8, now=8)
frame(8, "Synthetic stop and copied position match the first request.", "Ready")
_, second = key(FN2_PRESS, 9, 3000)
key(FN2_RELEASE, 10, 3000)
frame(10, "Fn2 selects 3 m and clears confirmation.", "Focusing")
controller.complete_query(query, 0, copy, stop=stop, sequence=11, now=11)
frame(11, "The old 2 m result arrives again. It cannot confirm 3 m.", "Focusing")
controller.complete_a3(second, 0, 12, now=12)
second_stop = second.motion_stopped(13)
second_query = controller.activate_query(second, 14, now=14)
second_copy = second_query.response_copied(15, 4, 100)
controller.complete_query(second_query, 0, second_copy, stop=second_stop, sequence=16, now=16)
frame(16, "The new request has its own stop and position evidence.", "Ready")
session.observe_lens(None)
frame(17, "Lens removed. S-AF restored and confirmation cleared.", "Unavailable")
session.observe_lens("fixture", FIXTURE)
frame(18, "Lens reattached. A new request is required.", "Off")
scenarios = {"Distance change": frames}
for name in ("Transfer error", "Timeout", "Position mismatch", "Retry"):
    frames = scenarios[name] = []
    session = SnapFocusSession("S-AF", assigned=True)
    controller = session.controller
    identity = session.observe_lens("fixture", FIXTURE)
    session.controller.safety(0)
    session.manual_switch(identity, 1, False)
    _, target = key(FN1_PRESS, 2, 2000)
    key(FN1_RELEASE, 3, 2000)
    frame(3, "Fn1 requests 2 m. The deadline is tick 1000.", "Focusing")
    if name == "Transfer error":
        controller.complete_a3(target, 1, 4, now=4)
        frame(4, "A3 returns a synthetic nonzero status.", "Focus error")
        controller.complete_a3(target, 0, 5, now=5)
        frame(5, "A late success cannot replace the first terminal error.", "Focus error")
    elif name == "Timeout":
        controller.complete_a3(target, 0, 4, now=4)
        frame(999, "A3 succeeded. Position evidence is still missing.", "Focusing")
        frame(1000, "The original deadline expires without confirmation.", "Timed out")
        if controller.activate_query(target, 1001, now=1001) is not None:
            raise ValueError("Expired request accepted a new query")
        frame(1001, "The expired request rejects a late position query.", "Timed out")
    else:
        retry = name == "Retry"
        if retry:
            old = target
            target = controller.observe_a3_retry(old, 4, now=4)
            if target is None or target.deadline != old.deadline:
                raise ValueError("Retry missing or deadline changed")
            frame(4, "Retry observed. The deadline stays at tick 1000.", "Focusing")
            controller.complete_a3(old, 1, 5, now=5)
            frame(5, "An error from the superseded attempt is ignored.", "Focusing")
        controller.complete_a3(target, 0, 6, now=6)
        frame(6, "A3 succeeds. Stop and position checks are still required.", "Focusing")
        stop = target.motion_stopped(7)
        query = controller.activate_query(target, 8, now=8)
        copy = query.response_copied(9, 4, 101 if retry else 102)
        controller.complete_query(query, 0, copy, stop=stop, sequence=10, now=10)
        if retry:
            frame(10, "The retry has its own stop. 101 is within one pulse of 100.", "Ready")
        else:
            frame(10, "102 pulses measured in the model. Expected 100 within one pulse.",
                  "Out of tolerance")

# C2 is an illustrative name. The model accepts the incoming focus mode.
frames = scenarios["Bank change"] = []
session = SnapFocusSession("S-AF", assigned=True)
controller = session.controller
identity = session.observe_lens("fixture", FIXTURE)
session.controller.safety(0)
session.manual_switch(identity, 1, False)
_, target = key(FN1_PRESS, 2, 2000)
key(FN1_RELEASE, 3, 2000)
controller.complete_a3(target, 0, 4, now=4)
stop = target.motion_stopped(5)
query = controller.activate_query(target, 6, now=6)
copy = query.response_copied(7, 4, 100)
frame(7, "The 2 m query has a matching sample. Its callback is pending.", "Focusing")
session.external_mode("C-AF")
frame(8, "Example bank C2 selects C-AF and cancels Snap.", "Off", "C2")
controller.complete_query(query, 0, copy, stop=stop, sequence=9, now=9)
frame(9, "The old callback arrives. C-AF remains in control.", "Off", "C2")
session.manual_switch(identity, 9, False)
key(FN1_PRESS, 10, 2000)
key(FN1_RELEASE, 11, 2000)
frame(11, "Fn1 starts a fresh request under C2.", "Focusing", "C2")
key(FN1_PRESS, 12, 2000)
frame(12, "Disabling Snap restores C-AF from C2.", "Off", "C2")
if [item["mode"] for item in frames] != ["MF", "C-AF", "C-AF", "MF", "C-AF"]:
    raise ValueError("Unexpected focus mode after bank change")

frames = scenarios["Shared position update"] = []
session = SnapFocusSession("S-AF", assigned=True)
controller = session.controller
identity = session.observe_lens("fixture", FIXTURE)
session.controller.safety(0)
session.manual_switch(identity, 1, False)
_, target = key(FN1_PRESS, 2, 2000)
key(FN1_RELEASE, 3, 2000)
controller.complete_a3(target, 0, 4, now=4)
frame(4, "A3 succeeded. Position is pending.", "Focusing")
stop = target.motion_stopped(5)
query = controller.activate_query(target, 6, now=6)
copy = query.response_copied(7, 4, 100)
controller.complete_query(query, 0, copy, stop=stop, sequence=8, now=8)
frame(8, "The confirmed sample contains 100 pulses.", "Ready")
controller.observe_slot_write(query, 9, 100, now=9)
frame(9, "Writing the same value preserves confirmation.", "Ready")
controller.observe_slot_write(query, 10, 101, now=10)
frame(10, "A write of 101 replaces the shared position. Confirmation is withdrawn.", "Focusing")
controller.observe_slot_write(query, 11, 100, now=11)
frame(11, "Restoring 100 alone cannot confirm the position again.", "Focusing")

# Only these scenarios supply queue observations. Keep the sequence of
# each observation separate from the time at which we inspect the display.
for name, attempts, callback, accepted in (
    ("D1 · Retry accepted", [(8, 1), (9, 0)], True, True),
    ("D1 · Queue full", [(8, 1)], True, False),
    ("D1 · Early insertion", [(7, 0)], True, False),
    ("D1 · No callback", [(8, 0)], False, False),
):
    frames = scenarios[name] = []
    session = SnapFocusSession("S-AF", assigned=True)
    controller = session.controller
    identity = session.observe_lens("fixture", FIXTURE)
    session.controller.safety(0)
    session.manual_switch(identity, 1, False)
    _, target = key(FN1_PRESS, 2, 2000)
    key(FN1_RELEASE, 3, 2000)
    controller.complete_a3(target, 0, 4, now=4)
    stop = target.motion_stopped(5)
    query = controller.activate_query(target, 6, now=6)
    frame(6, "D1 query active. A3 success and stop alone cannot confirm position.", "Focusing")
    history = []
    frames[-1]["history"] = []
    copy_tick = 8 if attempts[0][0] == 7 else 7
    for tick in sorted([copy_tick, *(seq for seq, _ in attempts)]):
        if tick == copy_tick:
            copy = query.response_copied(tick, 4, 100)
            history.append(f"{tick} · Copy")
            event = "Four bytes copied. The sample matches the target of 100 pulses."
        else:
            status = dict(attempts)[tick]
            if not controller.observe_enqueue(query, tick, status, now=tick):
                raise ValueError(f"Invalid producer observation at {tick}")
            history.append(f"{tick} · " + ("Full" if status else "Accepted"))
            event = ("The queue is full. This attempt did not insert the result." if status
                     else "The queue accepted an insertion. This alone cannot confirm delivery.")
        frame(tick, event, "Focusing")
        frames[-1]["history"] = history.copy()
    if callback:
        controller.complete_query(query, 0, copy, stop=stop, sequence=10, now=10)
        history.append("10 · Callback")
        event = ("An accepted insertion links the copy and callback. Position confirmed."
                 if accepted else "No accepted insertion between copy and callback. Still waiting.")
        frame(10, event, "Ready" if accepted else "Focusing")
        frames[-1]["history"] = history.copy()
    else:
        frame(999, "The insertion succeeded but no callback arrived.", "Focusing")
        frames[-1]["history"] = history.copy()
    if not accepted:
        frame(1000, "The deadline expires without a verified position.", "Timed out")
        frames[-1]["history"] = history.copy()

frames = []
session = SnapFocusSession("S-AF", assigned=True)
sd = LensProfile("fixture", tuple(row for row in FIXTURE[0].rows if row.preset_mm != 3000), source="SD")
identity = session.observe_lens("fixture", (*FIXTURE, sd))
session.controller.safety(0)
session.manual_switch(identity, 1, False)
key(FN1_PRESS, 2, 2000)
key(FN1_RELEASE, 3, 2000)
frame(3, "The SD profile replaces the 17 mm table. The missing 3 m slot stays grey.", "Focusing")
session.live_strip = True
key(FN2_PRESS, 4, 2000)
key(FN2_RELEASE, 5, 2000)
frame(5, "The TEST mark follows the active SD profile into the strip.", "Focusing")
frames[-1].update(picker="strip", cursor=session.picker.distance)
levels = (1, 0, 0)
session.observe_safety(SafetySnapshot(identity, levels, levels, 0, True, True, True), sequence=6)
frame(6, "Touch shutter became active. Snap withdraws without changing that setting.", "Turn off touch shutter")
levels = (0, 0, 1)
session.observe_safety(SafetySnapshot(identity, levels, levels, 0, True, True, True), sequence=7)
frame(7, "Focus bracketing still blocks Snap even with its master off.", "Turn off focus bracketing")
levels = (0, 0, 0)
session.observe_safety(SafetySnapshot(identity, levels, levels, 0, True, True, True), sequence=8)
frame(8, "The last setting is off. The warning clears automatically.", "Off")
session.manual_switch(identity, 9, False)
key(FN1_PRESS, 10, 2000)
key(FN1_RELEASE, 11, 2000)
frame(11, "After fresh clearance, one Fn1 press starts Snap.", "Focusing")
session.disable()
session.observe_lens("unknown", (*FIXTURE, LensProfile("unknown", (), source="SD")))
session.observe_safety(SafetySnapshot(session.session, levels, levels, 0, True, True, True), sequence=12)
key(FN1_PRESS, 13, 2000)
frame(13, "The SD record is empty and this lens has no built-in profile.", "Lens not supported")
key(FN1_RELEASE, 14, 2000)
empty = LensProfile("fixture", (), source="SD")
identity = session.observe_lens("fixture", (*FIXTURE, empty), input_sequence=15)
frame(15, "The 17 mm has an empty SD record. Its seven built-in rows remain available.", "Off")
session.observe_safety(SafetySnapshot(identity, levels, levels, 0, False, True, True), sequence=16)
frame(16, "Coverage is missing. Snap stays off and requires another check.", "Off")
session.observe_safety(SafetySnapshot(identity, levels, levels, 0, True, True, True), sequence=17)
session.manual_switch(identity, 18, False)
key(FN1_PRESS, 19, 2000)
frame(19, "After a fresh sample and manual clearance, Fn1 starts from BIN with plain SNAP.", "Focusing")
scenarios["SD profile and shooting settings"] = frames

if sources != hashes():
    raise SystemExit("Engine sources changed during replay")


def embed(html, name, data):
    prefix = f"const {name}="
    before, marker, tail = html.partition(prefix)
    if not marker or prefix in tail:
        raise SystemExit(f"Expected one embedded {name}")
    _, rest = tail.split("\n", 1)
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    return before + marker + payload + ";\n" + rest


labels = dict(mm=PRESETS_MM, status=[distance_label(mm) for mm in PRESETS_MM],
              strip=STRIP_LABELS, unit=DISTANCE_UNIT)
for name in ("index.html", "snap-flow.html"):
    page = Path(__file__).with_name(name)
    old = page.read_text()
    html = embed(old, "cameraLabels", labels)
    if name == "index.html":
        html = embed(html, "replayData", dict(sources=sources, scenarios=scenarios))
    if args.update:
        page.write_text(html)
    elif html != old:
        raise SystemExit(f"Camera labels, sources or replay changed in {name}. Review before updating.")
print(sum(map(len, scenarios.values())), "synthetic session frames verified")
