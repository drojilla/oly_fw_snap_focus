"""Bounded E122 3101 stock value controls. Only synthetic working state."""

import argparse
from copy import copy
from dataclasses import replace
from functools import lru_cache
import json
from pathlib import Path
from struct import pack, pack_into, unpack_from
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "penf_snap_integration"))
from evidence import BASE, ENGINE_SHA256, MAIN_SHA256, digest, firmware, summary, verify_engine
from penf_emulator import Region, execute, image_region
from penf_input_recovery_probe import INITIALIZER_RAM, INITIALIZER_SOURCE
from penf_probe import CALLER

PARENT, CURSOR, KEYS, ENABLED = 0x19006000, 0x19007000, 0x19008000, 0x19009000
CONTROLLER, WRAPPER = 0x1900A000, 0x1900B000
SP, CHILD, FLAGS, VALUES = 0x18018000, 0x19000000, 0x19001000, 0x19002000
PROP, COMMON, MODE = 0x19003000, 0x19004000, 0x19005000
LIVE = 0x61B924CC
OPEN, FACTORY, DISPATCH = 0x60C72F5B, 0x60C7EFF2, 0x60C73065
GET, SET = 0x607359EF, 0x607363B3
CHECK, MATCH = 0x6073567B, 0x602BD2E8
DOWN, UP, OK, MENU = 0x9006, 0x9004, 0x900C, 0x900E
CONDITIONS = (23, 24, 44, 109, 111, 278, 405, 442, 601, 668, 680, 683, 832)
CONTEXTS = {"photo": {}, "ART": {111: 101}, "movie": {44: 1, 442: 0}, "effect": {44: 1}}
BUTTONS = (47, 571)
FOCUS_RING = 0x61B7BD96
TICK = 0x9AC6
RIGHT = 0x900A
REBUILD = ((KEYS+256, 26), (ENABLED+256, 26))
EDITOR = ((CHILD, 140), (FLAGS, 4), (VALUES, 8))
PAGE_36 = ((PARENT, 136), (CURSOR, 92), (ENABLED, 18), (KEYS, 18))
INIT = 0x61619DDC
SOURCE = INITIALIZER_SOURCE + INIT - INITIALIZER_RAM
REGISTRIES = (
    (0x602BB8F1, 0x60372A6C, 0x61884DEC, 64*4 + 460*8),
    (0x602BD565, 0x603A0508, 0x61885D50, 32*4 + 275*8),
    (0x602C6C37, 0x603DFFCC, 0x618872C0, 128*4 + 968*8),
)

# Half-open, CPU space. No other stock instructions are executable.
CODE = (
    (0x60073625, 0x6007363B), (0x600750EE, 0x60075110), (0x600751C5, 0x60075238),
    (0x60075543, 0x6007558B), (0x6007DD80, 0x6007DDC4),
    (0x602B9DA3, 0x602B9F8D), (0x602BAD1C, 0x602BAE0F), (0x602BB0D9, 0x602BB20A),
    (0x602BB63A, 0x602BB6A9), (0x602BB81A, 0x602BB896), (0x602BB8F1, 0x602BBB15), (0x602BBFED, 0x602BC078),
    (0x602BC30E, 0x602BC32F), (0x602BCF7C, 0x602BD5E0),
    (0x602BFCA9, 0x602BFCB7), (0x602C646F, 0x602C683E), (0x602C6BC5, 0x602C6CE4),
    (0x602F024A, 0x602F02FF), (0x602F037B, 0x602F063E), (0x602F073C, 0x602F0786),
    (0x602F0D0F, 0x602F0D18), (0x602F0FA1, 0x602F0FAD), (0x606B6236, 0x606B623F),
    (0x606F5D80, 0x606F5DE0), (0x606F9214, 0x606F9274), (0x607355E9, 0x607356C0),
    (GET, 0x60735A4C), (0x60735C39, 0x60735C90), (SET, 0x607365FF),
    (0x6075F551, 0x6075F57A), (0x6075F622, 0x6075F662), (0x6075F6AD, 0x6075F6F2),
    (0x6075FBED, 0x6075FC62), (0x6075FEDB, 0x6075FF13), (0x6075FF76, 0x60760039),
    (0x60B961B6, 0x60B96298), (0x60B96320, 0x60B964CC), (0x60B98EE3, 0x60B98EFF),
    (0x60B9C98E, 0x60B9C9E1), (0x60BA031B, 0x60BA032D), (0x60BB90D4, 0x60BB90F0),
    (0x60BCA663, 0x60BCA68F), (0x60BBA9E5, 0x60BBA9FD),
    (0x60C72E92, 0x60C72FE0), (DISPATCH, 0x60C735BA),
    (0x60C7362B, 0x60C7364D), (0x60C7657A, 0x60C76583), (0x60C7680D, 0x60C76814),
    (0x60C76F18, 0x60C76F3D), (0x60C7703D, 0x60C7733E), (0x60C774D3, 0x60C782A5), (0x60C78A33, 0x60C78B47),
    (0x60C78D6B, 0x60C78D93), (0x60C7DCBF, 0x60C7E23A), (0x60C7E37D, 0x60C7E486),
    (0x60C7E7D4, 0x60C7E84D), (0x60C7E9B1, 0x60C7EA53),
    (FACTORY, 0x60C7F762), (0x60C80659, 0x60C80D75), (0x60C8244B, 0x60C8252D),
    (0x60C85359, 0x60C8564C), (0x60CCFEF5, 0x60CCFF92), (0x60CD0242, 0x60CD02BB),
)
DATA = (
    (0x6009638C, 0x60096390), (0x60372A6C, 0x60372A6C + 460*60),
    (0x6037D638, 0x6037D69A), (0x6037DD94, 0x60388158 + 99*16), (0x603A0508, 0x603A2190 + 252*12),
    (0x603DEA98, 0x603DEBEA), (0x603DEE04, 0x603DEE06), (0x603DF6CE, 0x603DF766),
    (0x603DFECA, 0x603DFECE), (0x603DFC90, 0x603DFC9A), (0x603DF535, 0x603DF537),
    (0x603DFFCC, 0x603DFFCC + 968*20), (0x603FA158, 0x603FA158 + 1274*4),
    (0x609821A0, 0x609821A0 + 368), (0x60982438, 0x6098243C), (0x609A4660, 0x609A46D0),
    (0x60DA0C88, 0x60DA1008), (0x60DA1E78, 0x60DA27D8), (0x60DCF254, 0x60DCF270),
    (0x60F3B798, 0x60F3B950), (0x60F3B9A0, 0x60F3BA20), (0x60F48714, 0x60F49C48),
    (0x60F3EAFC, 0x60F3EC14), (0x60F3F7FC, 0x60F3F91C), (0x60F40CB4, 0x60F40FD0),
    (0x60F41EE4, 0x60F42004), (0x60F4396C, 0x60F439F0), (0x60F43F24, 0x60F451D0),
    (0x60F45618, 0x60F45660), (0x60F47D30, 0x60F47D42), (0x60F47E98, 0x60F483D8),
    (0x60F484BC, 0x60F48714), (0x60F4BCBC, 0x60F4BD64),
    (0x60F7BCB4, 0x60F7E3CC), (0x60F7FF2C, 0x60F7FFC8),
)
# External direct CALL interfaces. Mask and frame are those of the caller.
MODELS = {
    # Diagnostic and history services, timer, key bookkeeping.
    0x606BC2C2: (0x80, 4), 0x606B49C5: (0xA0, 12), 0x606B951B: (0, 4),
    0x606B973C: (0xF0, 24), 0x606B97D6: (0xF0, 20),
    0x60D1075C: (0x30, 8), 0x60D13BE2: (0x80, 8), 0x60BCABB9: (0xE0, 16),
    0x60D13BBB: (0xC0, 12), 0x60D10726: (0x30, 8), 0x60C76605: (0xF0, 16),
    0x606B4AA6: (0x80, 28), 0x60BCA68F: (0xF0, 24), 0x60950A5A: (0, 4), 0x60950A64: (0, 4),
    0x60B967F8: (0x80, 8), 0x60BB8600: (0, 0), 0x60BB8205: (0x30, 12),
    0x60BB85F6: (0, 4), 0x60BB821A: (0xB0, 16),
    # Predicates computed up front by the consistency pass for other IDs.
    0x6030B984: (0x80, 8), 0x60305BB2: (0x80, 8), 0x60309850: (0x80, 8),
    0x60305BDF: (0x80, 8), 0x6030B12E: (0x80, 8), 0x602F8FE5: (0xE0, 24),
    0x602C2953: (0x80, 8), 0x602C2987: (0x80, 8), 0x602C299B: (0x80, 20),
    # Idle guards, manager synchronization and notification boundaries.
    0x606B6BA1: (0x80, 20), 0x606B6C0B: (0x80, 12), 0x607359E5: (0, 4),
    0x606D9B22: (0x80, 16), 0x606D9B81: (0x80, 16), 0x60760039: (0, 4),
    0x607607A1: (0x30, 48), 0x6075FF3A: (0, 0), 0x603069B1: (0xC0, 24),
}
# Indirect service methods. Row visible, no special common mode, idle status.
METHODS = {0x606F9283: 1, 0x606F7F14: 0, 0x6073588B: 0}


def word(value):
    return pack("<I", value)


def read(address, fmt="I"):
    return unpack_from("<" + fmt, firmware(), address - BASE)


def w(address):
    return read(address)[0]


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def ram(address, data):
    return Region(f"ram {address:x}", address, data, "rw", True)


def model(address, mask, frame, result=0):
    # Synthetic mov immediate to d0 and RET, only in the simulator.
    return Region(f"model {address:x}", address, bytes((0x80, result, 0xDF, mask, frame)), "rx")


@lru_cache(maxsize=1)
def registered():
    verify_engine()
    regions = []
    for pc, source, start, size in REGISTRIES:
        code = next(image_region(hex(a), a, b) for a, b in CODE if a <= pc < b)
        data = next(image_region(hex(a), a, b, "r") for a, b in DATA if a == source)
        _, captures = run([code, data, ram(start, bytes(size))], pc, 0xB0, 12, 100000)
        regions.append(Region(hex(start), start, captures[start]))
    return regions


def run(regions, target, mask, frame, cap, *, trace=32, stops=(), allocations=(), inspect=(), **regs):
    caller = b"\xdd" + pack("<iBB", target - CALLER, mask, frame)
    inputs = [*regions, Region("caller", CALLER, caller, "rx"), ram(SP-4096, bytes(4160))]
    current = dict(pc=CALLER, sp=SP, **regs)
    steps, previous, footprints = 0, [], []
    observations = []
    for allocation in (*allocations, *inspect, None):
        hooks = (0x60950A46, 0x60950A50) if isinstance(allocation, tuple) else (
            (allocation,) if allocation else stops)
        # Keep the first rule traversal and the tail of the remaining picker loop.
        retained = 256 if inspect and allocation is None else trace
        result = execute(inputs, current, CALLER+7, limit=cap-steps,
                         trace_limit=retained, trace_tail=True, breakpoints=hooks)
        out = result["registers"]
        if result["fault"] or result["status"] != ("breakpoint" if hooks else "returned"):
            raise AssertionError((result["status"], hex(out["pc"]), result["fault"],
                                  [hex(t["pc"]) for t in result["trace"][-12:]]))
        steps += result["completed"]
        previous.extend(result["trace"])
        footprints.append(result["inputs"])
        if not allocation:
            break
        for m in result["memory"]:
            i = m["index"]
            inputs[i] = replace(inputs[i], data=bytes.fromhex(m["hex"]))
        if isinstance(allocation, int):
            check(out["pc"] == MATCH, "Expected rule selection")
            stack = inputs[len(regions)+1].data
            rule = unpack_from("<I", stack, out["sp"]-SP+4096+12)[0]
            observations.append(rule)
            current = out
            continue
        dest, size = allocation
        allocator = hooks[0] if dest in (CHILD, CURSOR, CONTROLLER, WRAPPER, PARENT) else hooks[1]
        check((out["pc"], out["d0"]) == (allocator, size), "Allocation")
        check(read(out["mdr"]-2, "BB") == (0, 4), "Allocation frame")
        current = dict(out, pc=CALLER+16, a0=dest)
        if allocation == allocations[0]:
            inputs.append(model(CALLER+16, 0, 4))
        inputs.append(ram(dest, bytes(size)))
    check(out["pc"] in stops if stops else out["pc"] == CALLER+7 and out["sp"] == SP, "Return")
    result.update(rules=observations, completed=steps, trace=previous,
                  inputs_hash=summary(footprints)["sha256"])
    return result, {inputs[m["index"]].address: bytes.fromhex(m["hex"]) for m in result["memory"]}


@lru_cache(maxsize=1)
def mode_objects():
    # Derive packed Mode addresses independently, as in storage/probe.py.
    source, dest = 0x6010C44C, 0x61B7BAC8
    objects = {}
    while source < 0x601286B8:
        key, count = read(source, "HH")
        width = {1: 1, 2: 2, 4: 4, 5: 1}[key & 7]
        dest += -dest % width
        objects[key] = (dest, count, width)
        dest += width*count
        source += 4 + ((width*count + 3) & ~3)
    check(source == 0x601286B8, "Mode layout")
    return objects


def current_cells(settings):
    objects = mode_objects()
    cache, values, live = bytearray(1274*4), {}, bytearray(1275*4)
    for k, v in settings.items():
        key, index = read(0x603FA158+4*k, "HH")
        address, n, width = objects[key]
        check(index < n, k)
        pack_into("<I", cache, 4*k, address)
        pack_into("<I", live, 4*k, v)
        buf = values.setdefault(address, bytearray(n*width))
        buf[index*width:(index+1)*width] = v.to_bytes(width, "little")
    return [Region("cached Mode pointers", 0xA1C58BB4, bytes(cache)),
            *(ram(a, bytes(data)) for a, data in values.items()), ram(LIVE, bytes(live))]


def fixture(settings):
    cells = current_cells(settings)
    regions = [
        *registered(), *(image_region(hex(a), a, b) for a, b in CODE),
        *(image_region(hex(a), a, b, "r") for a, b in DATA),
        *(model(a, *params) for a, params in MODELS.items()),
        *(model(a, 0, 0, result) for a, result in METHODS.items()),
        *cells, *(Region(f"alias {r.address:x}", r.address+0x40000000, r.data, "rw",
                          alias_of=r.name) for r in cells if r.capture),
        Region("CPU0", 0x8050, word(0)), Region("cached", 0xA1C5A69C, bytes(1)),
        Region("observer", 0x615FD38C, pack("<II", 0x6075FEDB, 0)),
        Region("live pointer", 0x61896EDC, word(LIVE)), Region("current", 0x6189A4B0, bytes(1)),
        Region("no remap", 0x6160A854, word(0)),
        Region("no override", 0x6188472E, bytes(2 + 2*76)),
        ram(0x61885D4C, bytes(1)), ram(0x61600980, word(0)),
        Region("property", PROP, pack("<II", 0x609A4660, 0)),
        Region("common", COMMON, word(0x609821A0)), Region("mode", MODE, word(0x60982438)),
        Region("copy", 0x4700148E, image_region("copy", 0x6115E68E, 0x6115E79A).data, "rx"),
        *(Region(f"initial {a:x}", a, image_region("initial", SOURCE+a-INIT, SOURCE+a-INIT+n).data)
          for a, n in [(INIT, 28), (0x61618F00, 28), (0x61619048, 26), (0x6161919E, 10), (0x61619EA0, 28)]),
        ram(0x61618EB4, bytes(4)), ram(0x61618EE8, word(0)), ram(0x61618EFC, word(0)),
        Region("page context", 0x61A8FBA4, bytes(2)),
        ram(0x61618EC0, word(0)), ram(0x61618EAC, word(0)), ram(0x61618EB0, word(0)),
    ]
    for a, v in [(0x61602868, PROP), (0x61602694, COMMON), (0x616026A4, MODE),
                 (0x6160C068, 0), (0x6161AD04, 0)]:
        regions.append(Region(hex(a), a, word(v)))
    return regions


def construct(route, regions):
    wrapped = route == (8, 205)
    allocations = [(CONTROLLER, 180)]
    if wrapped:
        allocations.append((WRAPPER, 88))
    allocations.extend([(CHILD, 140), (FLAGS, 48), (VALUES, 96)])
    return run(regions, 0x60CD0242, 0xF0, 52, 900000, d0=route[0], d1=route[1],
               allocations=allocations, inspect=(MATCH,), trace=40000, stops=(0x60CCFF92,))


def updated(regions, saved):
    # Carry every mutable cell and its alias across event deliveries.
    by_name = {r.name: saved[r.address] for r in regions if r.capture}
    return [replace(r, data=by_name.get(r.alias_of or r.name, r.data)) for r in regions]


class Page:
    def __init__(self, number, settings, route=None):
        self.regions = fixture(settings)
        if route:
            check(number == 36 and route == (14, 33), "Button Function route")
            self.start, self.state = run(
                self.regions, 0x60CD0242, 0xF0, 52, 30000, d0=route[0], d1=route[1],
                allocations=((CONTROLLER, 180), *PAGE_36), stops=(0x60CCFF92,), trace=30000)
            self.regions = updated(self.regions, self.state)
            self.regions.extend(ram(dest, self.state[dest]) for dest, _ in PAGE_36)
        else:
            self.regions.append(ram(PARENT, bytes(136)))
            n = {54: 26, 55: 10}[number]
            self.start = self.invoke(0x60C7703D, 0xA0, 12, number,
                                     ((CURSOR, 92), (KEYS, n), (ENABLED, n)))
        check(field(self.state, PARENT, 76) == number, "Wrong page")

    def invoke(self, pc, mask, frame, key, allocations):
        r, saved = run(self.regions, pc, mask, frame, 30000, a0=PARENT, d0=key,
                       allocations=allocations, trace=30000)
        self.regions = updated(self.regions, saved)
        self.regions.extend(ram(dest, saved[dest]) for dest, size in allocations)
        self.state = saved
        return r

    def send(self, key, allocations=()):
        return self.invoke(DISPATCH, 0, 0, key, allocations)


def field(state, address, offset, fmt="I"):
    return unpack_from("<"+fmt, state[address], offset)[0]


def hits(result, pc, reg="d0"):
    return [t[reg] for t in result["trace"] if t["pc"] == pc]


def ordered(result, *path):
    trace = iter(t["pc"] for t in result["trace"])
    for pc in path:
        check(pc in trace, f"Missing or out-of-order landmark {pc:#x}")


def record(result):
    return [result["completed"], result["inputs_hash"]]


def reset(keys):
    return {i: w(0x603C8BB0 + 4*i) for i in keys}


def scalar_state(page):
    state = page.state
    return dict(depth=field(state, PARENT, 80, "H"), row=field(state, CURSOR, 74, "H"),
                index=field(state, CHILD, 90, "H") if field(state, PARENT, 92) else None,
                live=field(state, LIVE, 38*4), current=state[FOCUS_RING][0],
                gate=field(state, 0x61618EB0, 0), count=field(state, PARENT, 118, "H"))


def scalar_case(draft, branch):
    page = copy(draft)
    if branch == "busy":
        # Negative control. Both take-status word reads would report bit 1.
        page.regions = [model(r.address, 0x80, 20, 2) if r.address == 0x606B6BA1 else r
                        for r in page.regions]
    cancel = branch == "cancel"
    result = page.send(MENU if cancel else OK, REBUILD if cancel else ())
    ordered(result, 0x60C7816D, DISPATCH, 0x60C80911)
    check(result["completed"] == len(result["trace"]), "Incomplete scalar trace")
    check(hits(result, SET) == ([] if cancel else [38]), "Setter calls")
    if cancel:
        ordered(result, 0x60C80913, 0x60C80659)
    else:
        check(hits(result, SET, "a1") == [1] and hits(result, SET, "d1") == [0], "Draft")
    success = branch == "confirm"
    if success:
        ordered(result, SET, 0x6075FBED, 0x602B9DAC, 0x602BADC5, 0x602BB63A,
                0x602BAD1C, 0x602F0762, 0x602F029D, 0x602BBA66, 0x602BFCA9, 0x603069B1,
                0x602BBFED, 0x6075FEDB, 0x607607A1, 0x60D13BBB)
        check(hits(result, 0x606B6236) == [1, 0], "Edit flag")
    if branch == "busy":
        ordered(result, SET, 0x606B4AA6, 0x60D13BBB)
    check(hits(result, 0x600751C5) == ([0x8B54, 0x8481] if success else []), "Mode writes")
    check(hits(result, 0x6075FEDB) == ([38] if success else []), "Observer")
    callbacks = [hex(t["pc"]) for t in result["trace"] if t["pc"] in (
        SET, 0x606B4AA6, 0x602BFCA9, 0x603069B1, 0x6075FEDB, 0x607607A1)]
    runs, states = [record(result)], [scalar_state(page)]
    if not cancel:
        check(hits(result, 0x60D13BBB) == [522] and hits(result, 0x60D13BBB, "d1") == [10],
              "Timer request")
        for _ in range(2):
            result = page.send(TICK)
            check(not hits(result, SET) and not hits(result, 0x600751C5), "Delayed rewrite")
            runs.append(record(result))
            states.append(scalar_state(page))
        check([s["count"] for s in states] == [0, 1, 0], "Deferred exit")
        check([s["gate"] for s in states] == [TICK, TICK, 0], "Event gate")
        ordered(result, 0x60BCA663, 0x60BCA68F, 0x60C735B0)
    else:
        ordered(result, 0x60C7E9B1, 0x60C7E37D)
    ordered(result, 0x60C80659, 0x60950A5A, DISPATCH)
    check(hits(result, 0x60950A64, "a0")[:2] == [FLAGS, VALUES] and
          hits(result, 0x60950A5A, "a0") == [CHILD], "Child release")
    check(0x971D in hits(result, DISPATCH) and states[-1]["depth"] == 1 and
          states[-1]["index"] is None and states[-1]["row"] == 5, "Return to list")
    check(all(s["current"] == s["live"] == int(success) for s in states), "Commit")
    return dict(states=states, calls=callbacks, runs=summary(runs))


def scalar():
    page = Page(54, reset((38, 1044, 906, 478)))
    keys = unpack_from("<13H", page.state[KEYS])
    presentation = [read(0x60F51BDC+36*i, "H")[0] for i in range(14)]
    check(keys == tuple(k for k in presentation if k != 598) and keys[5] == 38, "Group 67")
    check(w(0x60373750+24) == 0x602BFCA9, "Focus Ring callback")
    ordered(page.start, 0x60C7724D, 0x60C7DD0C, 0x60C7E37D, 0x4700148E)
    runs = [record(page.start)]
    for _ in range(5):
        runs.append(record(page.send(DOWN)))
    opened = page.send(OK, EDITOR)
    ordered(opened, 0x60C7816D, 0x60C78A33, 0x60C78206, 0x60C72FA3,
            FACTORY, 0x60C7F039, 0x60C7F19B, CHECK)
    check(field(page.state, CHILD, 84, "H") == 38 and
          unpack_from("<2I", page.state[VALUES]) == (0, 1) and
          page.state[FLAGS] == bytes(4), "Focus Ring")
    initial = scalar_state(page)
    moved = page.send(DOWN)
    ordered(moved, 0x60C77641, DISPATCH, 0x60C807AC)
    for result in (opened, moved):
        check(result["completed"] == len(result["trace"]) and not hits(result, SET) and
              not hits(result, 0x600751C5), "No commit during open or navigation")
        runs.append(record(result))
    draft = scalar_state(page)
    check(initial["index"] == 0 and draft == dict(initial, index=1) and draft["current"] == 0,
          "Highlight only")
    return dict(open=initial, down=draft, runs=summary(runs),
                **{name: scalar_case(page, name) for name in ("confirm", "cancel", "busy")})


def routes():
    # Feed observed route pairs into the controller lookup on fresh stacks.
    b = Page(55, {})
    result = b.send(RIGHT)
    ordered(result, 0x60C778C0, 0x60C78A33, 0x60C72F3A)
    first = unpack_from("<2H", b.state[0x61618EB4])
    check(field(b.state, KEYS, 0, "H") == 2270 and result["registers"]["d0"] == 4
          and first == (14, 33), "Button Function")
    page = Page(36, {}, first)
    ordered(page.start, 0x60CCFEF5, OPEN, 0x60C76F18, 0x60C7703D, 0x60C7718D)
    runs = [record(b.start), record(result), record(page.start)]
    found = {}
    for k, count, target in [(47, 0, 168), (571, 3, 43)]:
        selected = copy(page)
        for _ in range(count):
            runs.append(record(selected.send(DOWN)))
        result = selected.send(RIGHT)
        ordered(result, 0x60C778C0, 0x60C78A33, 0x60C72F3A)
        index = field(selected.state, CURSOR, 74, "H")
        pair = unpack_from("<2H", selected.state[0x61618EB4])
        check(field(selected.state, KEYS, index*2, "H") == k and pair == (8, target) and
              result["registers"]["d0"] == 4, "Assignment route")
        found[k] = pair
        runs.append(record(result))
    return found, dict(button_function=first, targets=found, runs=summary(runs))


def settings(mode):
    return reset((*CONDITIONS, *read(0x60F4989C, "9H"))) | CONTEXTS[mode]


def rule_for(k, values):
    descriptor = {47: 0x603A0C60, 571: 0x603A0C88}[k]
    key, _, rules, n = read(descriptor, "HHII")
    check(key == k, "Rule descriptor")
    for i in range(n):
        row = rules + 16*i
        terms, count, pairs, size = read(row, "4I")
        tests = [read(terms+8*j, "HHI") for j in range(count)]
        check(all(not ptr and key in CONDITIONS for key, value, ptr in tests), "Unexpected term")
        if all(values[key] == value for key, value, _ in tests):
            mapping = dict(read(pairs+4*j, "HH") for j in range(size))
            check(len(mapping) == size, "Repeated rule input")
            return i, row, mapping
    raise AssertionError("Expected a matching rule")


def walk(regions, saved, flags, key):
    # Exercise stock wrap and skips from the real initial index. An ineligible
    # current value can be the starting point but need not recur on a full turn.
    state = saved
    path = [field(state, CHILD, 90, "H")]
    runs = []
    for _ in range(1 + flags.count(0)):
        args = updated(regions, state) + [ram(a, state[a]) for a in (CHILD, FLAGS, VALUES)]
        result, state = run(args, DISPATCH, 0, 0, 2000, a0=CHILD, d0=key, trace=2000)
        ordered(result, 0x60C807AC if key == DOWN else 0x60C80745)
        check(not hits(result, SET), "Navigation write")
        runs.append(record(result))
        step = 1 if key == DOWN else -1
        expected = next((i for distance in range(1, 25)
                         if flags[i := (path[-1]+step*distance) % 24] == 0), path[-1])
        path.append(field(state, CHILD, 90, "H"))
        check(path[-1] == expected, "Unexpected skip")
    if 0 in flags:
        check(set(path[1:]) == {i for i, flag in enumerate(flags) if not flag}, "Incomplete walk")
    return dict(first_step=path[1], indices=summary(path), runs=summary(runs))


def picker(route, k, values, *, walk_both=True):
    regions = fixture(values)
    result, state = construct(route, regions)
    number, row, mapping = rule_for(k, values)
    check(result["rules"] == [row], "First picker rule")
    ordered(result, 0x60CCFEF5, OPEN, FACTORY, 0x60C7F039, 0x60C7F4AC, 0x60C7F639,
            CHECK, 0x6075F6AD, 0x602B9EF3, 0x602BD488, 0x602BCF7C, 0x602BD53B)
    if route == (8, 205):
        ordered(result, 0x60C85359, 0x60C855E6, 0x60C85521, FACTORY)
        check(field(state, WRAPPER, 84) == CHILD, "Type 33 inner control")
    check(field(state, CONTROLLER, 0) == (WRAPPER if route == (8, 205) else CHILD), "Actuator")
    check(field(state, CHILD, 84, "H") == k and field(state, CHILD, 88, "H") == 24 and
          field(state, CHILD, 76) == 0x60C8244B, "Fn editor")
    ordered_values = unpack_from("<24I", state[VALUES])
    flags = unpack_from("<24H", state[FLAGS])
    check(ordered_values == read(0x603DEA98, "24H"), "Conversion list")
    index = field(state, CHILD, 90, "H")
    check(index == (ordered_values.index(values[k]) if values[k] in ordered_values else 0),
          "Initial index")
    duplicate = any(values[j] == 44 for j in read(0x60F4989C, "9H") if j != k)
    expected = tuple(int(v not in mapping.values() or (duplicate and v == 44)) for v in ordered_values)
    check(flags == expected, "Eligibility differs from rule outputs and duplicate-record filter")
    skipped = [v for i, v in enumerate(ordered_values) if flags[i]]
    info = dict(rule=number, record=hex(row), skipped=skipped, start=index,
                instructions=result["completed"], inputs_sha256=result["inputs_hash"])
    if values[k] not in ordered_values:
        # Unknown value in synthetic current RAM. Never let the setter run.
        check(values[k] == 1205 and index == 0, "Injected assignment")
        args = updated(regions, state) + [ram(a, state[a]) for a in (CHILD, FLAGS, VALUES)]
        ok, _ = run(args, DISPATCH, 0, 0, 5000, a0=CHILD, d0=OK, stops=(SET,), trace=5000)
        cancel, _ = run(args, DISPATCH, 0, 0, 5000, a0=CHILD, d0=MENU, trace=5000)
        ordered(ok, 0x60C8244B, GET, 0x60C8249C)
        check(ok["registers"]["d0"] == k and ok["registers"]["a1"] == ordered_values[0],
              "Unknown value OK request")
        check(not hits(cancel, SET) and cancel["registers"]["d0"] == 3, "Unknown value cancel")
        info.update(ok_request=ok["registers"]["a1"], cancel_setter=False,
                    exits=summary([record(ok), record(cancel)]))
    if walk_both:
        info.update(down=walk(regions, state, flags, DOWN), up=walk(regions, state, flags, UP))
    return info


def queries(k, mode, candidates):
    values = settings(mode)
    regions = fixture(values)
    _, row, mapping = rule_for(k, values)
    tests, runs = [], []
    for v in candidates:
        result, _ = run(regions, CHECK, 0, 0, 40000, a0=PROP, d0=k, d1=v, inspect=(MATCH,))
        accepted = result["registers"]["d0"]
        check(result["rules"] == [row] and accepted == int(v in mapping.values()), "Rule check")
        runs.append(record(result))
        # Supply the same value independently to LIVE and current. Stop before
        # the consistency comparison can request an effective replacement.
        supplied = fixture(values | {k: v})
        result, _ = run(supplied, 0x602BD488, 0xE0, 20, 40000, d0=k, d1=1, a0=2000,
                        stops=(0x602BD2AE,), trace=2000)
        ordered(result, 0x602BB81A, 0x602F073C, 0x602BD271, 0x602BAD44)
        before, effective = (result["registers"][r] for r in ("d0", "d1"))
        check(before == v and effective == mapping[v], "LIVE substitution")
        runs.append(record(result))
        tests.append(dict(value=v, accepted=bool(accepted), effective=effective))
    return dict(checks=tests, runs=summary(runs))


def reader(k, v, movie):
    regions = fixture({k: v, 44: movie})
    key = {47: 0x0100002E, 571: 0x01000032}[k]
    result, _ = run(regions, 0x60B961B6, 0xC0, 12, 10000, d0=key, trace=10000)
    ordered(result, 0x60B9620C, 0x60B96320, 0x60B96472, 0x60B9C98E, GET,
            0x60B9647A, GET, 0x60B9624D)
    looked_up = 69 if movie and v == 2000 else v
    check(hits(result, GET) == [k, 44] and hits(result, 0x60B9647A) == [v] and
          hits(result, 0x60B9624D) == [looked_up], "Current setting read")
    action = result["registers"]["d0"]
    check(action == {88: 12, 22: 13, 69: 9, 2000: 0, 1205: 0}[looked_up], "Action lookup")
    return dict(setting=k, movie=movie, value=v, lookup=looked_up, action=action), record(result)


def references():
    """Literal candidates and scoped table checks, not a proof of non-use."""
    data = firmware()
    words, start = [], 0
    while (location := data.find(word(1205), start)) != -1:
        words.append(BASE+location)
        start = location+1
    other = [a for a in words if read(a-2, "B")[0] != 0xDD]
    check(other == [0x60EA327C, 0x60EF8734], "Unexpected full-word reference")
    for a in other:
        check([w(a+i*16) for i in (-2, -1, 0, 1, 2)] == [1204, 1216, 1205, 1206, 1207],
              "Numbered records")
    spans = [(0x602B9D40, 0x602C6CF0), (0x60B94000, 0x60BB8300)]
    for a, b in spans:
        check(pack("<H", 1205) not in data[a-BASE:b-BASE], "Literal in manager or app")
    for a, n in [(0x60DA0DA4, 51), (0x60F94A6C, 34), (0x60F9FECC, 33),
                 (0x60FA0058, 18), (0x60FA0130, 33)]:
        check(all(w(a+12*i) != 1205 for i in range(n)), "Assignment or resource")
    for a in (0x603DEA98, 0x603DF6FE, 0x603DEAC8):
        check(1205 not in read(a, "24H"), "Stock conversion list")
    return dict(word_hits=len(words), possible_call_overlaps=len(words)-len(other),
                other=list(map(hex, other)), no_halfword=[[hex(a), hex(b)] for a, b in spans])


def report():
    verify_engine()
    data = firmware()
    windows = [[hex(a), hex(b), digest(data[a-BASE:b-BASE])] for a, b in CODE+DATA]
    base = dict(main_sha256=MAIN_SHA256, engine_sha256=ENGINE_SHA256, windows=summary(windows),
                physical_tests=False, option_b_qualified=False)
    base["scalar"] = scalar()
    targets, base["routes"] = routes()
    base["contexts"] = {name: settings(name) for name in CONTEXTS}
    base["pickers"] = {}
    controls = (88, 22, 2000)
    for k in BUTTONS:
        for mode in CONTEXTS:
            case = picker(targets[k], k, settings(mode))
            case.update(queries(k, mode, controls))
            base["pickers"][f"{k}/{mode}"] = case
    # Change only the other record assignment. Also check the separate
    # type-33 wrapper from the alternative route to the Fn1 control.
    base["record_unassigned"] = picker(targets[47], 47, settings("photo") | {48: 2000})
    check(read(0x60F41EE4, "5I") == (1, 47, 0, 8, 205), "Alternate Fn1 route")
    base["alternate"] = picker((8, 205), 47, settings("ART"), walk_both=False)
    base["references"] = references()
    base["candidate"] = {f"{k}/{mode}": queries(k, mode, (1205,))
                         for k in BUTTONS for mode in CONTEXTS}
    base["injected"] = {k: picker(targets[k], k, settings("photo") | {k: 1205}, walk_both=False)
                        for k in BUTTONS}
    results, logs = zip(*(reader(k, v, movie) for k in BUTTONS for movie in (0, 1)
                          for v in (*controls, 1205)))
    base["application"] = dict(lookups=results, runs=summary(logs))
    return base


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Compare against the saved evidence")
    args = parser.parse_args()
    output = json.dumps(report(), indent=2, sort_keys=True) + "\n"
    if args.compare:
        check(output == (HERE / "evidence.json").read_text(), "Menu evidence mismatch")
        print("Menu traces matched the saved report. No camera or firmware output.")
    else:
        print(output, end="")
