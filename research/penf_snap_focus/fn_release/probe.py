"""Bounded E122 3101 Fn delivery, forwarding and callback argument probes."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack_from
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "penf_snap_integration"))

from evidence import ENGINE_SHA256, verify_stock
from stock_inputs import key_case, require
from check_focus_a3 import WORKER, half
from check_focus_display import label
from check_focus_landmarks import verify_preimages
from check_focus_status import capture, checked, evidence, word
from check_focus_transport import saved, stack
from penf_emulator import BASE, MAIN_SHA256, Region, firmware, image_region


SOURCES = ((1, 2, "CUSTOM_KEY", 0), (7, 14, "CUSTOM_KEY", 1), (1, 1, "CUSTOM2_KEY", 0))
EVENTS = (
    (0x0200000B, 0x5C, "EV_PRESS_CUSTOM_KEY"),
    (0x0201000B, 0x5D, "EV_RELEASE_CUSTOM_KEY"),
    (0x02001209, 0x60, "EV_PRESS_CUSTOM2_KEY"),
    (0x02011209, 0x61, "EV_RELEASE_CUSTOM2_KEY"),
)
# Synthetic object addresses. The two payload addresses below are instead
# checked results of the native small-block allocators with empty bitmaps.
OBJ, FILTER, MANAGER, ITEMS = 0x18001000, 0x18002000, 0x18003000, 0x18004000
VALUE, DEBUG, LOG, POLICY = 0x18005000, 0x18006000, 0x18007000, 0x18008000
MESSAGE, EVENT = 0xA1221FC0, 0x61173FC0
VTABLE, CALLBACK = 0x609B5574, 0x606FB36D

# Half-open GNU inspection windows. Only the selected group is executable.
HEAP = (
    (0x6002359D, 0x600235D0), (0x60023B28, 0x60023BA2),
)
DELIVERY = (
    (0x6019A2E4, 0x6019A2F0), (0x600424DC, 0x60042546),
    (0x602F024A, 0x602F0298), (0x602F037B, 0x602F0434), (0x602F05B6, 0x602F063E),
    (0x602F0FA1, 0x602F0FAD), (0x600750EE, 0x60075110), (0x60075543, 0x6007558B),
    (0x60073625, 0x6007363B), (0x602EE081, 0x602EE0F4),
    (0x602EDEDE, 0x602EDFBB), (0x602ED05E, 0x602ED091), (0x602ED205, 0x602ED24B),
    (0x602EE182, 0x602EE200), (0x60023459, 0x60023498), (0x60023682, 0x600236BB),
    (0x60069429, 0x60069434), (0x600694AB, 0x600694B1),
    (0x6006BFB5, 0x6006BFBD), (0x60039214, 0x60039230),
)
FORWARD = (
    (0x606BB606, 0x606BB642), (0x6075DD64, 0x6075DE25), (0x6075DFBB, 0x6075E917),
    (0x6074780F, 0x60747819), (0x60747866, 0x6074786F),
    (0x60746FF5, 0x6074700A), (0x607472FC, 0x60747328),
    (0x60950A6E, 0x60950A78), (0x600233BD, 0x600233FC), (0x60023603, 0x60023682),
    (0x606B927A, 0x606B92A6), (0x606B943B, 0x606B9451),
    (0x606B8E7B, 0x606B8E85), (0x606B8ECB, 0x606B8ED4),
    (0x606B8F32, 0x606B8FF1), (0x606B533C, 0x606B53A5),
)
WORK = (
    (0x606B9238, 0x606B9256), (0x606B9344, 0x606B9409),
    (0x606B951B, 0x606B957F), (0x606B95E4, 0x606B9612),
    (0x606B99C6, 0x606B99F6), (0x606BC3FB, 0x606BC456),
    (0x606B4B20, 0x606B4B38), (0x606B4B9D, 0x606B4BAC),
)
REGISTRATION = (
    (0x606FBB08, 0x606FBB1F), (0x606F5D80, 0x606F5DE0), (0x606F60F9, 0x606F6166),
)
SETTER = ((0x606BD5CD, 0x606BD5D9), (0x6075E969, 0x6075E9D3))
API_DATA = ((0x609821A0, 0x609821A4), (0x60986C90, 0x60986C9C))
STATIC = (
    (0x601C9322, 0x601C9334), (0x6075DD11, 0x6075DD55), (0x6075DF7B, 0x6075DFB2),
    (0x606F61C4, 0x606F61D0), (0x606BD5B7, 0x606BD5CD),
    (0x606FB36D, 0x606FB3ED), (0x606B8D77, 0x606B8E39),
    (0x606B4D81, 0x606B4D8E), (0x606B4FDC, 0x606B4FEE), (0x606B9055, 0x606B9115),
)
RAW_DATA = ((0x603FB560, 0x603FB564), (0x6009638C, 0x60096390), (0x600410A6, 0x600410A8))
UI_DATA = ((VTABLE, VTABLE + 36), (0x609B50AC, 0x609B54DC))
WORK_DATA = ((0x60954AD8, 0x60954AEC), (0x60954B00, 0x60954B10))


def regions(bounds, mode="rx"):
    return [image_region(hex(a), a, b, mode) for a, b in bounds]


def preflight():
    verify_stock()
    data = firmware()
    windows = []
    for group, bounds in (("heap", HEAP), ("delivery", DELIVERY), ("forward", FORWARD),
                          ("worker", WORK), ("registration", REGISTRATION + SETTER),
                          ("static", STATIC),
                          ("data", RAW_DATA + UI_DATA + WORK_DATA + API_DATA)):
        for a, b in bounds:
            windows.append(dict(name=f"{group} {a:#x}", start=hex(a), end=hex(b),
                                sha256=sha256(data[a-BASE:b-BASE]).hexdigest()))
    require(sha256(json.dumps(windows, sort_keys=True).encode()).hexdigest() ==
            "290ff0a94a085c11015e1fa5694e47ee54fa1326c35dd11d1fc14dc2ab356af1", "unreviewed Fn windows")
    verify_preimages(data, windows)
    for address, target in ((VTABLE, 0x606BB606), (VTABLE + 12, 0x6075DFBB),
                            (VTABLE + 16, 0x6075E069), (VTABLE + 32, 0x6075DD64),
                            (0x609821A0, 0x606F60F9), (0x60954AD8, 0x606B936B),
                            (0x6009638C, 0x60073625), (0x603FB560, 0xC341),
                            (0x606FBB16, CALLBACK), (0x606B8E2A, 0x606B9055)):
        require(unpack_from("<I", data, address - BASE)[0] == target, hex(address))
    command, name, routine = unpack_from("<III", data, 0x60986C90 - BASE)
    require((label(command), label(name), routine) == ("A01", "initializeApi", 0x606FBB08),
            "A01 table entry")
    for i, (raw, logical, name) in enumerate(EVENTS):
        row = 0x609B5194 + 8 * i
        require(unpack_from("<II", data, row - BASE) == (raw, logical), hex(row))
        key, pointer = unpack_from("<II", data, 0x6095AF80 + 8 * (logical - 0xAF) - BASE)
        require(key == logical and label(pointer) == name, name)
    return windows


class PathRun:
    """Retain the complete registers and every writable region between stops."""

    def __init__(self, memory, **regs):
        self.memory, self.regs, self.runs = memory, dict(sp=WORKER, **regs), []

    def step(self, pc, **expected):
        result = checked(self.memory, self.regs, pc, limit=1800)
        self.runs.append(result)
        self.memory = saved(self.memory, result)
        self.regs = result["registers"].copy()
        require(result["status"] == "returned" and not result["fault"], hex(pc))
        for key, value in expected.items():
            require(self.regs[key] == value, (hex(pc), key, hex(self.regs[key]), hex(value)))

    def service(self, pc, link, frame, result, **args):
        self.step(pc, mdr=link, **args)
        before = self.runs[-1]["before_last_instruction"]
        require(before["sp"] == self.regs["sp"] + frame and
                firmware()[link - BASE - 1] == frame, hex(link))
        self.regs.update(pc=link, sp=before["sp"], d0=result)

    def allocate(self, target, payload):
        # Same four checked exclusion services as penf_processing_job_probe.
        self.service(0x60086C0B, 0x600235A7, 8, 0x2400, d0=1)
        self.service(0x60070BC0, 0x600235B8, 32, 10, d0=0x0A09000A, d1=255)
        self.step(0x600235B9, a2=target)
        self.step(target)
        self.service(0x60070CB1, 0x600235C4, 8, 0, d0=10, a2=payload)
        self.service(0x60086C54, 0x600235CC, 8, 0, d0=0x2400)
        require(capture(self.runs[-1], "bitmap") == word(1), "allocation slot")

    def record(self, **fields):
        return dict(stop=hex(self.regs["pc"]), **fields,
                    inputs_sha256=evidence(*self.runs)["inputs_sha256"])


def heap(bitmap, payload, size):
    return [*regions(HEAP), stack(), Region("CPU selector", 0x8050, word(0)),
            Region("cursor", 0xA1C554C8, word(0xFFFFFFFF), "rw", True),
            Region("bitmap", bitmap, word(0), "rw", True),
            Region("payload", payload, bytes([0xA5]) * size, "rw", True)]


def delivery(raw, gate, callback):
    """Separate caller frame. Stop before an unknown filter or RTOS state."""
    path = PathRun([
        *regions(DELIVERY), *regions(RAW_DATA, "r"), *heap(0xA1C5569C, MESSAGE, 12),
        Region("input gates", 0xA1C588BA, bytes((gate, 0))),
        Region("mapping option", 0xA1C5A69C, bytes(1)),
        Region("setting 1508 pointer", 0xA1C59FBC, word(VALUE)),
        Region("setting 1508", VALUE, bytes(1)),
        Region("filter enable", 0xA1C58BAC, half(callback)),
        Region("filter end", 0xA1C58B14, word(0)),
        Region("mapping end", 0xA1C588BC, word(0)),
    ], pc=0x6019A2E4, a2=raw, d3=0)
    path.step(0x600424DC, d0=raw, d1=0, a0=0, mdr=0x6019A2F0)
    case = dict(raw=hex(raw), gate=gate, filter_enabled=callback)
    if gate == 0:
        path.step(0x6019A2F0, sp=WORKER)
        return path.record(**case)
    path.step(0x602F024A, d0=1508)
    path.step(0x60073636, a1=0x60073625, d0=VALUE)
    path.step(0x602EDEDE, d0=raw)
    if callback:
        path.step(0x602EDEE8, d0=raw, d1=1)
        return path.record(**case)
    path.step(0x602EDEF7, d0=raw, d1=0, a0=0)
    path.allocate(0x60023682, MESSAGE)
    path.step(0x60069429, d0=6, d1=0xFFFFFFFF, mdr=0x602EDF26)
    call = path.runs[-1]
    require(unpack_from("<II", capture(call, "stack"), path.regs["a0"] - (WORKER - 256))
            == (MESSAGE, 12), "message descriptor")
    require(capture(call, "payload") == half(0) + bytes([0xA5] * 2) + word(raw) + word(0),
            "message fields or untouched padding")
    path.step(0x6003921E, a0=0x8FF00004, d0=0)
    return path.record(**case, queue=call["registers"]["d0"], size=12, payload_event=hex(raw))


def worker(path, logical):
    """New single-item frame after the worker's copy. Retain the actual slot and event."""
    ready = path.runs[-1]
    frame = bytearray(stack().data)
    for offset, value in ((12, 1), (20, ITEMS), (24, MANAGER + 820)):
        frame[256 + offset:260 + offset] = word(value)
    path.memory = [
        *regions(WORK), *regions(WORK_DATA, "r"),
        Region("stack", WORKER - 256, bytes(frame), "rw", True),
        Region("item", ITEMS, capture(ready, "items")[:4]),
        Region("event", EVENT, capture(ready, "payload")),
        Region("manager gate", MANAGER + 820, capture(ready, "gate")),
        Region("debug singleton", 0x61600BC0, word(DEBUG)),
        Region("debug", DEBUG, pack("<7I", 0, 0, 0, 4, 1, 0, LOG), "rw", True),
        Region("debug record", LOG, bytes(16), "rw", True),
        Region("diagnostic singleton", 0x61600944, word(POLICY)),
        Region("threshold", POLICY + 24, word(1)),
        Region("debug flag", 0x618D4C77, bytes(1)),
    ]
    path.regs = dict(pc=0x606B9238, sp=WORKER)
    path.step(0x606B9254, a0=EVENT, a1=0x606B936B)
    path.step(0x606B9403, a2=CALLBACK, d0=35, d1=logical, a0=0, a1=0)
    require(unpack_from("<I", capture(path.runs[-1], "debug record"), 4)[0] == logical,
            "debug event")
    return dict(command=path.regs["d0"], status=hex(path.regs["d1"]),
                target=hex(path.regs["a2"]))


def forward(raw, logical, owner):
    """Test the null destination and one statically witnessed registration tuple."""
    registered = bool(unpack_from("<I", owner, 28)[0])
    path = PathRun([
        *regions(FORWARD), *regions(UI_DATA, "r"), *heap(0xA1C554CC, EVENT, 28),
        Region("forwarder", OBJ, owner, "rw", True),
        Region("busy", 0x61600C20, word(0), "rw", True),
        Region("filter singleton", 0x61602B48, word(FILTER)),
        Region("inactive filter rows", 0x618D6E28, bytes(48)),
        Region("manager singleton", 0x61600BBC, word(MANAGER)),
        Region("vector", MANAGER + 4, pack("<III", 0, 20, ITEMS), "rw", True),
        Region("gate", MANAGER + 820, half(0), "rw", True),
        Region("items", ITEMS, bytes(80), "rw", True),
    ], pc=0x606BB606, a0=OBJ, d0=raw, d1=0)
    path.step(0x606BB614, a1=0x6075DFBB)
    path.step(0x6075DDC7, d2=logical, d3=raw)
    path.step(0x6075DFCE, d0=logical)
    if registered:
        path.step(0x607472FC, d0=logical)
        path.step(0x60747005, d0=0)
    path.step(0x606BB62F, a1=0x6075E069, a0=OBJ)
    expected = owner[:4] + word(raw) + owner[8:36] + word(logical)
    require(capture(path.runs[-1], "forwarder") == expected, "forwarder fields")
    case = dict(raw=hex(raw), logical=hex(logical), registered=registered)
    if not registered:
        path.step(0x606BB639, d0=1)
        require(capture(path.runs[-1], "busy") == word(0) and
                capture(path.runs[-1], "vector")[:4] == word(0), "null destination")
        return path.record(**case, queued=0)
    path.step(0x60950A6E, d0=28, mdr=0x6075E7E4)
    path.allocate(0x60023603, EVENT)
    path.step(0x606B8F32, d0=0, a1=EVENT, a0=MANAGER, mdr=0x6075E815)
    require(capture(path.runs[-1], "payload") ==
            pack("<7I", 0x60954AD8, 35, 0, CALLBACK, 0, 0, logical), "callback record")
    # Same uncontended mutex assumption as penf_color_notification_probe.
    path.service(0x606B4D81, 0x606B8F5F, 4, 0, a0=MANAGER + 808)
    path.step(0x606B4FDC, a0=MANAGER + 404, mdr=0x606B8FE7)
    result = path.runs[-1]
    require(capture(result, "vector") == pack("<III", 1, 20, ITEMS) and
            capture(result, "items") == word(EVENT) + bytes(76), "single entry")
    producer_stop = hex(path.regs["pc"])
    arguments = worker(path, logical)
    return path.record(**case, queued=1, producer_stop=producer_stop, **arguments)


def registration():
    """Two slices of the A01 path. No application or API services are synthesized."""
    memory = [
        *regions(REGISTRATION), *regions(API_DATA, "r"), stack(),
        Region("common singleton", 0x61602694, word(OBJ)),
        Region("common", OBJ, word(0x609821A0)),
    ]
    first = PathRun(memory, pc=0x606FBB0D)
    first.step(0x606FBB1D, a1=CALLBACK, a2=0x606F60F9, d0=0)
    first.step(0x606F6102, a3=CALLBACK, d3=0)

    # The static wrapper passes a3 in a1 and d3 in d0. Re-enter at the
    # setter call with those saved values and a fresh zeroed forwarder.
    path = PathRun([
        *regions(SETTER), stack(), Region("forwarder", OBJ, word(VTABLE) + bytes(36), "rw", True),
    ], pc=0x606BD5CD, a0=OBJ, d2=first.regs["a3"], d3=first.regs["d3"])
    path.step(0x6075E969, d0=35, d1=0, a1=CALLBACK)
    path.step(0x606BD5D9, sp=WORKER)
    owner = capture(path.runs[-1], "forwarder")
    require(owner == pack("<10I", VTABLE, 0, 0, 35, 0, 0, 0, CALLBACK, 0, 0), "registration")
    return owner, dict(entry_stop=hex(first.regs["pc"]), setter_stop=hex(path.regs["pc"]),
                       command=35, context=0, callback=hex(CALLBACK),
                       inputs_sha256=evidence(*first.runs, *path.runs)["inputs_sha256"])


def report():
    windows = preflight()
    owner, api = registration()
    snapshots = []
    for variant in (0, 1):
        for group, bit, key, active in SOURCES:
            for up in (0, 1):
                for repeated in (False, True):
                    row = key_case(variant, group, bit, key, up, repeated=repeated)
                    pair = EVENTS[(0 if key == "CUSTOM_KEY" else 2) + up][:2]
                    expected = (None, None) if repeated else pair
                    require((row["raw"], row["logical"]) == expected and row["active"] == active, key)
                    require(row.pop("engine_sha256") == ENGINE_SHA256 and
                            row.pop("firmware_sha256") == MAIN_SHA256, "snapshot inputs")
                    snapshots.append(row)
    deliveries, callbacks = [], []
    for raw, logical, name in EVENTS:
        for gate, enabled in ((0, 0), (119, 1), (119, 0)):
            deliveries.append(delivery(raw, gate, enabled))
        for receiver in (word(VTABLE) + bytes(36), owner):
            callbacks.append(dict(name=name, **forward(raw, logical, receiver)))
    return dict(firmware_sha256=MAIN_SHA256, engine_sha256=ENGINE_SHA256,
                cpu_base=hex(BASE), windows=windows, registration=api, snapshots=snapshots,
                delivery=deliveries, forwarding=callbacks, photo_consumer_verified=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    output = json.dumps(report(), indent=2, sort_keys=True) + "\n"
    if args.compare:
        require(output.encode() == (HERE / "evidence.json").read_bytes(), "Fn evidence mismatch")
        print("Fn registration, 24 snapshots, 12 deliveries and 8 forwarding cases matched.")
    else:
        sys.stdout.write(output)
