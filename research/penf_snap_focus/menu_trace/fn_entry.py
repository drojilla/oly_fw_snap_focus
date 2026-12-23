"""PEN-F 3101 Fn delivery, direct UI and synthetic choices. Offline only."""

import argparse
from dataclasses import replace
import json
from struct import pack, pack_into, unpack_from

import overlay as ui
import probe as p
from probe import check, field, hits, ordered, ram, read, w, word
from snap_focus_calibration import PRESETS_MM
from snap_focus_ui import DEFAULT_DISTANCE_MM, DISTANCE_UNIT, STRIP_LABELS

# Test addresses and tokens belong exclusively to the emulator.
EVENT, MACHINE, SERVICE = 0x19010000, 0x19011000, 0x19012000
DIRECT, HELD = 0x619A8DA8, 0x619A8D24
STILL, SELECT = 0x5100, 0x5800
LOGICAL = {47: 0x5C, 571: 0x60}
KEY = {47: 0x0100002E, 571: 0x01000032}
ORDINARY, RELEASE = 0x60BA4EA3, 0x60BA51D7
SECOND, UP = 0x60BACFE3, 0x60BACC28
ASSIGN = {47: 2346, 571: 2347}
GUARDS = (6, 14, 33, 45, 48, 49, 50, 52, 56, 60, 61, 62, 63)
CLEANUP = (0, 1, 2, 3, 4, 27, 29)

APP_CODE = (
    (0x60B954BE, 0x60B9564F), (0x60BB0795, 0x60BB0813), (0x60BB8B11, 0x60BB8B59),
    (0x60BB3E48, 0x60BB3ED5), (0x60BB6195, 0x60BB61AA),
    (0x60B96298, 0x60B962C8), (0x60B96B4C, 0x60B96B55), (0x60B9892D, 0x60B9894E),
    (0x60B98C5B, 0x60B98C8B), (0x60B990D4, 0x60B99211),
    (0x60B99272, 0x60B9930C), (0x60B995D4, 0x60B995DD), (0x60B9960A, 0x60B99613),
    (0x60B99F7E, 0x60B99F87), (0x60B99F99, 0x60B99FE1), (0x60B9A414, 0x60B9A6B6),
    (0x60B9A73E, 0x60B9A756), (0x60B9A80C, 0x60B9A821), (0x60B9AA26, 0x60B9AA3C),
    (0x60B9AC71, 0x60B9AC8C), (0x60B9ACC7, 0x60B9AD0E), (0x60B9AD76, 0x60B9AD8A),
    (0x60B9ADEC, 0x60B9AE00), (0x60B9AE4E, 0x60B9AEA0), (0x60B9AED2, 0x60B9AF2C),
    (0x60B9BADE, 0x60B9BBE5), (0x60B9DDCC, 0x60B9DDDE), (0x60B9E2FC, 0x60B9E396),
    (0x60B9E611, 0x60B9E61A), (0x60B9F33D, 0x60B9F36C), (0x60B9F829, 0x60B9F850),
    (0x60B9F96C, 0x60B9F98D), (0x60BA000D, 0x60BA003F), (0x60BA296C, 0x60BA2975),
    (ORDINARY, 0x60BA4EFF), (RELEASE, 0x60BA5298), (0x60BA54F4, 0x60BA5562),
    (0x60BA55E8, 0x60BA5650), (0x60BA56A0, 0x60BA56B1), (0x60BA8F1B, 0x60BA8F24),
    (0x60BAC7E0, 0x60BAC931), (UP, 0x60BACC7F), (SECOND, 0x60BAD0C1),
    (0x60BAD136, 0x60BAD1A0), (0x60BAD354, 0x60BAD377),
    (0x60BB0824, 0x60BB08C6), (0x60BB08D5, 0x60BB09FC), (0x60BB36F0, 0x60BB38DC),
    (0x60BB3EDA, 0x60BB40DE), (0x60BB41FC, 0x60BB4447), (0x60BB5033, 0x60BB5062),
    (0x60BB5434, 0x60BB6136), (0x60BB6521, 0x60BB668A), (0x60BB9080, 0x60BB909C),
)
APP_DATA = (
    (0x603DF212, 0x603DF215), (0x603DF218, 0x603DF21A), (0x603DFA8C, 0x603DFA8E),
    (0x60DA0874, 0x60DA0C88), (0x60DA283C, 0x60DA286C), (0x60DA3504, 0x60DA3704),
    (0x60DA3744, 0x60DA3754), (0x60DA3F84, 0x60DA3FEC), (0x60DA46EC, 0x60DA4E3C),
    (0x60DA5658, 0x60DA5748), (0x60DA5ED4, 0x60DA5F0C), (0x60DA5FC0, 0x60DA6314),
    (0x60DAAF74, 0x60DAB074), (0x60DADB50, 0x60DADC20), (0x60DB3804, 0x60DB3D34),
    (0x60DB52C4, 0x60DB5360), (0x60DB8488, 0x60DB87B8), (0x60DB9488, 0x60DB95E4),
    (0x60DC1DB4, 0x60DC1EB4), (0x60DC1F34, 0x60DC2034), (0x60DC3550, 0x60DC3AB0), (0x60DC2234, 0x60DC225C),
    (0x60DC3B04, 0x60DC41EC), (0x60DC420C, 0x60DC428C),
)
# Peripherals and unrelated application services stay outside the run.
SERVICES = {
    0x60B9603B: (0x80, 12, 1), 0x60BA1D29: (0x20, 12), 0x60BB40E3: (0xB0, 16),
    0x60BA048F: (0x80, 4), 0x60BAD6CF: (0, 4), 0x60B9DA6D: (0xE0, 36),
    0x606F9DB8: (0xC0, 28), 0x606F9E33: (0x80, 20), 0x606FA3C7: (0x80, 20),
    0x60BA8C50: (0, 0), 0x60BA3A3C: (0, 0), 0x60B9F486: (0, 4),
    0x60BA688D: (0, 0), 0x60B9E608: (0, 0), 0x60BA7BFB: (0xA0, 20),
    0x60BA025C: (0, 0), 0x60B9C249: (0x80, 8),
    0x60BB8231: (0xB0, 148), 0x60BB85B4: (0, 0), 0x60B9739D: (0x80, 8),
    0x60BA0649: (0x80, 8), 0x60BA06E2: (0xE0, 16), 0x60BA07A6: (0x20, 12),
    0x60BB44B1: (0x80, 4), 0x60BB44F3: (0xC0, 12), 0x60BAC3B5: (0, 0, 1),
    0x60BAF130: (0, 0), 0x60B9D03A: (0x80, 8), 0x60BADE00: (0, 4),
    0x60BAA27E: (0, 8), 0x60BAD96E: (0, 8), 0x60BA04FE: (0x80, 8),
    0x60B9CBEB: (0x80, 8), 0x60BA0603: (0x80, 8), 0x60B98692: (0x80, 8),
    0x60B98B09: (0, 8), 0x60B98B49: (0, 8),
}


def run(regions, target, *, cap=24000, frame=(0, 0), **kwargs):
    result, saved = p.run(regions, target, *frame, cap, trace=cap, **kwargs)
    check(result["completed"] == len(result["trace"]), "Incomplete trace")
    check(not hits(result, 0x600751C5), "Unexpected Mode write")
    return result, saved


def application(assignments, *, enabled=1, preview=False, zoom=0, changing=0, unlock=0):
    settings = p.reset((44, 158, 267, 829)) | assignments
    held = bytearray(96)
    if preview:
        pack_into("<II", held, 3*8, 27, KEY[47])
    # CAN EXECUTE returns 1 in the base fixture. Supply the IS ENABLED reply.
    return [
        *p.fixture(settings), *ui.windows(APP_CODE, APP_DATA),
        *(p.model(a, *args) for a, args in SERVICES.items()),
        *(p.model(w(0x60DA5658+8*i), 0, 0) for i in CLEANUP),
        p.model(w(0x609A4660+20), 0, 0, enabled),
        p.model(0x60BA88CA, 0x80, 16, unlock),
        p.Region("context", 0x6160ABA4, word(SERVICE)),
        ram(SERVICE, word(0x60DC3A5C)+bytes(188)),
        ram(HELD, bytes(held)), ram(DIRECT, bytes(12)), ram(0x6160AB80, bytes(8)),
        ram(0x619A8C80, bytes(16)), ram(0x619A8C18, bytes(8)),
        *(ram(a, word(0)) for a in (0x6160A880, 0x6160A914, 0x6160A8C4, 0x6160A8C8,
                                   0x6160A8CC, 0x6160A8D0, 0x6160A8DC, 0x6160A8F0, 0x619A8D04)),
        ram(0x6160A8F8, word(int(bool(unlock)))), ram(0x6160AB54, word(zoom)),
        ram(0x619A8C04, word(changing)),
    ]


def logical_edges():
    """Only carry initialized words over the two independent event boundaries."""
    regions = application(ASSIGN)
    edges = {}
    for k in p.BUTTONS:
        for up in (0, 1):
            logical = LOGICAL[k] + up
            result, saved = run(regions, 0x60BB6521, d1=logical, a1=0, stops=(0x60BB8E2D,))
            source = unpack_from("<3I", saved[p.SP-4096], result["registers"]["a1"]-p.SP+4096)
            check(source == (0x0100006F+up, KEY[k]+up, 0x0B000000), "Original event")
            msg = pack("<3I", *source).ljust(128, b"\0")
            forward, saved = run(regions+[ram(EVENT, msg)], 0x60B990D4, a1=EVENT)
            edge = unpack_from("<3I", saved[EVENT], 80)
            check(edge == (KEY[47]+up, KEY[k]+up, 1), "Forwarded event")
            edges[logical] = dict(source=source, forwarded=edge,
                                  runs=[p.record(result), p.record(forward)])
    return edges


def dispatch(regions, edge, state=STILL, child=4):
    # Reconstitute the live frame at 60b954be from 60b95165..60b9520f.
    machine, outer = bytearray(96), bytearray(96)
    pack_into("<I", machine, 0, 0x60DC2234)
    pack_into("<II", machine, 76, state, child)
    pack_into("<I", outer, 28, SERVICE)
    pack_into("<I", outer, 76, MACHINE)
    stack = bytearray(4096+376)
    for offset, pointer in ((28, EVENT+76), (32, EVENT), (40, p.SP+200), (52, p.SP+280),
                            (108, p.SP+284), (112, p.SP+312), (128, p.SP+368)):
        pack_into("<I", stack, 4096+offset, pointer)
    pack_into("<3I", stack, 4096+200, *edge)
    args = regions + [ram(MACHINE, bytes(machine)), ram(EVENT, bytes(outer)), ram(p.SP-4096, bytes(stack))]
    result = p.execute(args, dict(pc=0x60B954BE, sp=p.SP, a3=p.SP+176), p.CALLER,
                       limit=24000, trace_limit=24000, breakpoints=(0x60B9564F,))
    regs = result["registers"]
    check(not result["fault"] and result["status"] == "breakpoint" and
          (regs["pc"], regs["sp"]) == (0x60B9564F, p.SP),
          (result["status"], hex(regs["pc"]), result["fault"]))
    check(result["completed"] == len(result["trace"]) and not hits(result, 0x600751C5),
          "Unexpected write or incomplete trace")
    ordered(result, 0x60BB0795, 0x60B954F2, 0x60BB36F0, 0x60BB4262, 0x60BB0898,
            0x60BB3EDA, 0x60BB0824, 0x60BB08D5, 0x60B9564D, 0x60BB5FD0)
    saved = {args[m["index"]].address: bytes.fromhex(m["hex"]) for m in result["memory"]}
    result["inputs_hash"] = p.summary([result["inputs"]])["sha256"]
    return result, saved, p.updated(regions, saved)


GUI_CODE = (
    (0x60CEFA1D, 0x60CEFC3F), (0x60CF029E, 0x60CF04B2), (0x60CD0342, 0x60CD03CC),
    (0x60CD00C5, 0x60CD0163), (0x60CFA737, 0x60CFAE5C),
)
GUI_DATA = ((0x60F89534, 0x60F89826), (0x60F7F6BC, 0x60F7F6D4), (0x60F8BCB0, 0x60F8BD6C))


def gui_services():
    return [p.model(a, 0, frame) for a, frame in
            ((0x60BD2D43, 4), (0x60BD5D89, 4), (0x60D2F9AD, 4), (0x60D2FCE1, 0))]


def open_pair(result, regions, saved, k):
    """Apply the captured transition. Replay the request in the separate UI context."""
    action = ASSIGN[k]-2306
    ordered(result, 0x60BB08D5, 0x60B955D6, 0x60B9563D, 0x60BB5434,
            0x60BB5A6F, 0x60BB5A83, 0x60BAC7F6, 0x60BB5B30)
    check(field(saved, MACHINE, 76) == SELECT and field(saved, MACHINE, 12) == 157, "State transition")
    selector = field(saved, SERVICE, 4+112)
    check(selector == action-11, "Direct selector")
    context = regions + [
        *ui.windows(GUI_CODE, GUI_DATA), ram(ui.REQUEST, bytes(144)),
        ram(ui.SELECTED, bytes(8)), ram(0x6161B810, bytes(4)),
        *gui_services(),
    ]
    entry, state = run(context, 0x60CF029E, a1=0, stops=(0x60D13765,))
    ordered(entry, 0x60CF02C8, 0x60BB5F66, 0x60CF02E9, 0x60CF0315, 0x60CF04A1)
    key = field(state, ui.SELECTED, 0, "H")
    check(key == ASSIGN[k] and state[ui.REQUEST] == saved[SERVICE][4:148] and
          entry["registers"]["d0"] == 0xA309, "Direct request")
    opening, state = run(p.updated(context, state), 0x60CEFA1D, stops=(0x60CAFECC,),
                         allocations=((p.CONTROLLER, 180), (p.WRAPPER, 120), (p.KEYS, 4)))
    ordered(opening, 0x60CEFBD9, 0x60CD0342, 0x60CD00C5, p.OPEN, 0x60CFA737,
            0x60CFA7FD, 0x60CFA90B, 0x60C72FA3)
    children = unpack_from("<HH", state[p.KEYS])
    check(children == ((6, 9) if action == 40 else (9, 6)) and
          opening["registers"]["a0"] == p.KEYS, "First direct child")
    return dict(selector=selector, key=key, children=children, event=hex(entry["registers"]["d0"]),
                runs=[p.record(r) for r in (entry, opening)])


# Private test property. Ordinals have no meaning in any stock setting.
STRIP, TABLE, VALUE = 0x7003, 0x19013000, 0x19013100
WRITE, GET, COUNT, AT, ALLOWED = (TABLE+offset for offset in (512, 544, 576, 608, 640))
DISTANCES = STRIP_LABELS
INITIAL = PRESETS_MM.index(DEFAULT_DISTANCE_MM)
STRIP_ALLOCATIONS = ((p.CONTROLLER, 180), (p.PARENT, 188), (p.CHILD, 140),
                     (p.FLAGS, 2*len(DISTANCES)), (p.VALUES, 4*len(DISTANCES)))


def substitute(regions, replacements):
    """Replace data in simulator inputs only. Never edit a stock instruction."""
    result = []
    pending = dict(replacements)
    for r in regions:
        buf = bytearray(r.data)
        for a, contents in list(pending.items()):
            if r.address <= a < r.address+len(buf):
                offset = a-r.address
                check("x" not in r.permissions and offset+len(contents) <= len(buf), "Fixture bounds")
                buf[offset:offset+len(contents)] = contents
                del pending[a]
        result.append(replace(r, data=bytes(buf)))
    check(not pending, "Missing data region")
    return result


def strip_fixture():
    # Simulator-only method bodies. Limit this mock service to this isolated GUI.
    # Return current ordinal through *a1 for STRIP, zero for ancillary reads.
    success = bytes.fromhex("8000 df0000")
    get = (bytes.fromhex("fac8")+pack("<H", STRIP)+bytes.fromhex("c90a fca4")
           + word(VALUE)+bytes.fromhex("ca04 8000"))
    methods = bytearray(108)
    for offset, target in ((0, WRITE), (8, GET), (24, COUNT), (28, AT), (36, ALLOWED),
                           (104, w(0x609A4660+104))):
        pack_into("<I", methods, offset, target)
    # Single synthetic selector and group instead of the full lookup sets.
    request = bytearray(144)
    pack_into("<I", request, 112, 0x7004)
    regions = substitute(ui.base({})+ui.windows(GUI_CODE, GUI_DATA), {
        p.PROP: word(TABLE), 0x60F7FF78: pack("<II", p.KEYS, 1),
        0x60F89534: pack("<III", 0x7004, STRIP, 0),
    })
    return regions + [
        *gui_services(), p.Region("methods", TABLE, bytes(methods)),
        p.Region("record a1", WRITE, bytes.fromhex("fc84")+word(VALUE)+success, "rx"),
        p.Region("read ordinal", GET, get+bytes.fromhex("61")+success, "rx"),
        p.model(COUNT, 0, 0, len(DISTANCES)),
        p.Region("ordinal from d1", AT, bytes.fromhex("84 df0000"), "rx"),
        p.model(ALLOWED, 0, 0, 1), ram(VALUE, word(INITIAL)),
        p.Region("direct item", p.KEYS, pack("<6I", STRIP, 27, STRIP, 62, 0, 0)),
        p.Region("defaults", 0x6161AD08, p.image_region("source", 0x60208FC8, 0x60208FF4).data),
        ram(ui.REQUEST, bytes(request)), ram(ui.SELECTED, bytes(8)), ram(0x6161B810, bytes(4)),
    ]


def strip_open():
    regions = strip_fixture()
    request, state = run(regions, 0x60CF029E, a1=0, stops=(0x60D13765,))
    check(field(state, ui.SELECTED, 0, "H") == STRIP and request["registers"]["d0"] == 0xA308,
          "Single control request")
    regions = p.updated(regions, state)
    opened, state = run(regions, 0x60CEFA1D, stops=(0x60CCFF92,), allocations=STRIP_ALLOCATIONS)
    ordered(opened, 0x60CEFC0F, 0x60CD0242, 0x60CCFEF5, p.OPEN, 0x60CAFECC, 0x60CAFFC9,
            0x60CB00CD, 0x60C72FA3, p.FACTORY, 0x60C7F19B, COUNT, AT, ALLOWED)
    return request, opened, state, p.updated(regions, state)+[ram(a, state[a]) for a, _ in STRIP_ALLOCATIONS]


def display(regions):
    # Viewer 62 mapper, real child index and value methods, synthetic output codes.
    desc, out = TABLE+1024, TABLE+1280
    count = len(DISTANCES)
    data = pack("<II", count, desc+8) + b"".join(pack("<4I", i, 20+i, 0, 0) for i in range(count))
    args = regions + [
        *ui.windows([(0x60C8E578, 0x60C8E61A)]),
        p.Region("actuator", ui.INFO+128+4, word(p.PARENT)),
        p.Region("value method and map", ui.INFO+128+0x1E70, pack("<III", 0x60C8E5F5, 0, desc)),
        p.Region("map", desc, data), ram(out, b"\xff"),
    ]
    r, state = run(args, 0x60C8E578, a1=ui.INFO+128, d0=out, d1=out, frame=(0xF0, 36))
    ordered(r, 0x60C8E5F5, 0x60C8E60C, 0x60C8E615, 0x60C8E5E6)
    return state[out][0], p.record(r)


def strip():
    request, r, state, initial = strip_open()
    order = list(range(len(DISTANCES)))
    check(hits(r, GET) == [1044, 906, STRIP] and hits(r, COUNT) == [STRIP] and
          hits(r, AT, "d1") == hits(r, ALLOWED, "d1") == order and
          list(unpack_from(f"<{len(order)}I", state[p.VALUES])) == order and
          state[p.FLAGS] == bytes(2*len(order)) and field(state, p.CHILD, 90, "H") == INITIAL and
          not hits(r, WRITE), "Strip initialization")
    check(field(state, p.CHILD, 76) == 0x60C80911, "Default commit method")
    report = dict(choices=DISTANCES, initial=INITIAL, event=hex(request["registers"]["d0"]),
                  request=p.record(request), opening=p.record(r), turns={}, exits={})
    for dial, direction in ((ui.SUB, 1), (ui.MAIN, -1)):
        regions, path, outputs, records = initial, [], [], []
        for n in range(1, len(order)+1):
            step, state = run(regions, p.DISPATCH, a0=p.PARENT, d0=dial, d1=1)
            index = (INITIAL+n*direction) % len(order)
            ordered(step, p.DISPATCH, 0x60C80911, GET, 0x60C80B07, WRITE)
            check(hits(step, p.DISPATCH)[-1] == p.OK and hits(step, WRITE) == [STRIP] and
                  hits(step, WRITE, "d1") == [0] and hits(step, WRITE, "a1") == [index] and
                  field(state, VALUE, 0) == field(state, p.CHILD, 90, "H") == index and
                  not hits(step, p.SET), "Dial commit")
            regions = p.updated(regions, state)
            code, mapping = display(regions)
            check(code == index+20, "Presentation index")
            path.append(index)
            outputs.append(code)
            records.extend([p.record(step), mapping])
            if n == 1 and dial == ui.SUB:
                for event, expected in ((p.MENU, 3), (p.OK, 2), (ui.END, 2), (ui.HALF, 0)):
                    exit_run, after = run(regions, p.DISPATCH, a0=p.PARENT, d0=event, d1=0)
                    status = exit_run["registers"]["d0"]
                    check(status == expected and field(after, VALUE, 0) == index and
                          not hits(exit_run, WRITE), "Unexpected exit commit")
                    report["exits"][hex(event)] = dict(status=status, run=p.record(exit_run))
        report["turns"][hex(dial)] = dict(indices=path, display=outputs, runs=p.summary(records))

    # Isolate the per-instance confirm method. This stand-in only acknowledges
    # OK with the status returned by the stock method in the successful turn.
    callback = TABLE+768
    next_index = (INITIAL+1) % len(order)
    private = substitute(initial, {p.CHILD+76: word(callback)}) + [p.model(callback, 0, 0, 3)]
    step, state = run(private, p.DISPATCH, a0=p.PARENT, d0=ui.SUB, d1=1)
    ordered(step, 0x60CB0EB4, 0x60CB0F22, 0x60C80740, callback, 0x60C80742)
    check(hits(step, callback) == [p.OK] and hits(step, callback, "a0") == [p.CHILD] and
          field(state, p.CHILD, 90, "H") == next_index and not hits(step, 0x60C80911)
          and not hits(step, GET) and not hits(step, WRITE) and field(state, VALUE, 0) == INITIAL,
          "Instance callback")
    report["instance"] = dict(event=p.OK, index=next_index, writes=0, run=p.record(step))

    # A rejected callback writes nothing. The cursor can still advance.
    denied = [p.model(WRITE, 0, 0, 1) if r.address == WRITE else r for r in initial]
    step, state = run(denied, p.DISPATCH, a0=p.PARENT, d0=ui.SUB, d1=1)
    check(hits(step, WRITE, "a1") == [next_index] and field(state, VALUE, 0) == INITIAL and
          field(state, p.CHILD, 90, "H") == next_index and step["registers"]["d0"] == 1, "Rejected turn")
    report["rejected"] = dict(cursor=next_index, actual=INITIAL, status=1, run=p.record(step))
    return report


def command(r, state, expected, pending, handler):
    active = [t["pc"] for t in r["trace"] if t["pc"] in (ORDINARY, RELEASE, UP, SECOND)]
    check(active == ([handler] if handler else []), "Wrong handler")
    cmd, wait = field(state, MACHINE, 12), field(state, DIRECT, 8)
    check((cmd, wait) == (expected, pending), "Unexpected command or release latch")
    return dict(command=cmd, pending=wait, handler=hex(handler), run=p.record(r))


def delivery(edges, k):
    key, other = LOGICAL[k], LOGICAL[571 if k == 47 else 47]
    down = edges[key]["forwarded"]
    r, state, active = dispatch(application(ASSIGN), down)
    ordered(r, ORDINARY, 0x60B99139, 0x60B961B6, 0x60B96320, p.GET, 0x60B9647A,
            0x60B9624D, 0x60B961F0, 0x60BAC7FF, 0x60BAD354, 0x60B9A414, 0x60B9A5C2,
            0x60B9A62D, 0x60B9E2FC, 0x60B9BADE, 0x60BAC893, 0x60BAC8D8)
    check(hits(r, 0x60B9624D) == [ASSIGN[k]] and hits(r, 0x60B9A62D) == [6 if k == 47 else 9] and
          hits(r, 0x60B9A50A, "a1") == [w(0x60DA3504+8*i) for i in GUARDS] and
          hits(r, 0x60B9BB71, "a1") == [w(0x60DA5658+8*i) for i in CLEANUP], "Action lists")
    check(unpack_from("<III", state[DIRECT]) == (ASSIGN[k]-2306, KEY[k], 1) and
          state[HELD] == bytes(96), "Direct state")
    report = dict(press=command(r, state, 157, 1, ORDINARY), ui=open_pair(r, active, state, k))
    unknown, state, _ = dispatch(application(ASSIGN | {k: TOKENS[p.BUTTONS.index(k)]}), down)
    check(hits(unknown, 0x60B961F0) == [0] and not hits(unknown, 0x60BAC7FF) and
          not hits(unknown, 0x60BA4F4F), "Unexpected action for test token")
    report["unmapped"] = command(unknown, state, 1, 0, ORDINARY)
    cases = {}
    for name, options, count in (
            ("disabled", dict(enabled=0), 0), ("preview", dict(preview=True), 3),
            ("zoom", dict(zoom=3), 4), ("changing", dict(changing=1), 11),
            ("unlock", dict(unlock=1), 13)):
        denied, state, _ = dispatch(application(ASSIGN, **options), down)
        check(len(hits(denied, 0x60B9A50A)) == count and not hits(denied, 0x60B9BADE)
              and not hits(denied, 0x60BB5434) and field(state, MACHINE, 76) == STILL, "Guard")
        if not count:
            check(hits(denied, 0x60B9A62D) == ([6, 9] if k == 47 else [9, 6]), "Choice fallback")
        cases[name] = dict(predicates=count, **command(denied, state, 1, 0, ORDINARY))
    report["denials"] = cases

    def send(name, regions, logical, cmd, pending, handler, mode=SELECT, child=4):
        trace, saved, after = dispatch(regions, edges[logical]["forwarded"], mode, child)
        report[name] = command(trace, saved, cmd, pending, handler)
        check(not hits(trace, 0x60BAC7FF), "Reopened through normal handler")
        if handler == UP:
            check(k not in hits(trace, p.GET), "Direct up consulted current assignment")
        if handler == RELEASE:
            ordered(trace, 0x60BA55E8, 0x60B961B6, 0x60BA51FE)
        if child != 4:
            check(not hits(trace, 0x60BB382D) and not hits(trace, 0x60BB3861),
                  "Child match fell through")
        return after

    waiting = send("other_down", active, other, 1, 1, SECOND)
    waiting = send("other_up", waiting, other+1, 1, 1, UP)
    waiting = send("same_down_pending", waiting, key, 1, 1, SECOND)
    released = send("matching_up", waiting, key+1, 173, 0, UP)
    send("second_up", released, key+1, 1, 0, UP)
    send("same_down_released", released, key, 158, 0, SECOND)
    send("different_action", released, other, 1, 0, SECOND)
    send("back_to_still", active, key+1, 1, 1, RELEASE, STILL)
    send("null_down", active, key, 1, 1, 0, STILL, 0x5807)
    send("null_child", active, key+1, 1, 1, 0, STILL, 0x5807)
    send("direct_child", active, key+1, 173, 0, UP, STILL, SELECT)
    send("unpaired_up", application(ASSIGN), key+1, 1, 0, RELEASE, STILL)

    # Rebuild current and LIVE from changed assignments, carrying direct state only.
    def changed(regions, assignments):
        latch = next(r for r in regions if r.address == DIRECT)
        return substitute(application(assignments), {DIRECT: latch.data})

    send("changed_assignment", changed(active, ASSIGN | {k: 2000}), key+1, 173, 0, UP)
    send("same_action_other_key", changed(released, ASSIGN | {571 if k == 47 else 47: ASSIGN[k]}),
         other, 158, 0, SECOND)
    return report



TOKENS = (0x7001, 0x7002)
LIST, RULES, MAPS = 0x19020000, 0x19021000, 0x19022000
RECORD = {47: 0x603E0C4C, 571: 0x603E2E34}
DESCRIPTOR = {47: 0x603A0C60, 571: 0x603A0C88}
ROUTE = {47: 168, 571: 43}


def extend(k, values):
    """Clone every map, retaining the original terms, priority and shared readers."""
    setting, flags, src, out, length, stride, tail = read(RECORD[k], "HHIIHHI")
    check((setting, flags, out, length, stride, tail) == (k, 128, 0, 48, 2, 1280)
          and w(RECORD[k]+24) == src+length, "Packed conversion records")
    choices = read(src, "24H")
    check(choices == read(0x603DEA98, "24H") and choices[-1] == 2000, "Conversion order")
    choices = choices[:-1]+TOKENS+(2000,)
    key, fallback, start, count = read(DESCRIPTOR[k], "HHII")
    check((key, fallback, count) == (k, 2000, 100 if k == 47 else 99), "Resolver header")
    stream = bytearray(p.image_region("rules", start, start+count*16).data)
    clones, maps = {}, bytearray()
    for i in range(count):
        address, n = unpack_from("<II", stream, i*16+8)
        if address not in clones:
            mapping = dict(read(address+j*4, "HH") for j in range(n))
            check(len(mapping) == n == (25 if k == 47 else 26) and
                  mapping[88] in (88, 2000, 2344) and not set(TOKENS).intersection(mapping),
                  "Unexpected map domain")
            clones[address] = MAPS+len(maps)
            maps.extend(p.image_region("map", address, address+n*4).data)
            for x in TOKENS:
                maps.extend(pack("<HH", x, x if mapping[88] == 88 else mapping[88]))
        pack_into("<II", stream, i*16+8, clones[address], n+2)
    check(len(clones) == (34 if k == 47 else 33), "Map count")
    regions = substitute(p.fixture(values), {
        RECORD[k]+4: word(LIST), RECORD[k]+12: pack("<H", len(choices)*2), DESCRIPTOR[k]+4: word(RULES),
    })
    regions.extend([p.Region("choices", LIST, pack("<26H", *choices)),
                    p.Region("extended rules", RULES, bytes(stream)),
                    p.Region("extended maps", MAPS, bytes(maps))])
    return regions, choices


def picker(k, mode):
    values = p.settings(mode) | {k: 2000}
    regions, choices = extend(k, values)
    number, _, mapping = p.rule_for(k, values)
    eligible = mode in ("photo", "ART")
    check((mapping[88] == 88) == eligible, "Unexpected reference eligibility")
    result, state = p.run(regions, 0x60CD0242, 0xF0, 52, 900000, d0=8, d1=ROUTE[k],
                          allocations=((p.CONTROLLER, 180), (p.CHILD, 140), (p.FLAGS, 52), (p.VALUES, 104)),
                          inspect=(p.MATCH,), trace=40000, stops=(0x60CCFF92,))
    ordered(result, p.OPEN, p.FACTORY, 0x60C7F4AC, 0x60C7F4C9, 0x60C7F608, 0x60C7F639, p.CHECK)
    check(result["rules"] == [RULES+16*number] and field(state, p.CHILD, 76) == 0x60C8244B and
          field(state, p.CHILD, 88, "H") == len(choices) and
          unpack_from("<26I", state[p.VALUES]) == choices, "Cloned picker")
    duplicate = any(values[j] == 44 for j in read(0x60F4989C, "9H") if j != k)
    allowed = set(mapping.values()) | (set(TOKENS) if eligible else set())
    flags = unpack_from("<26H", state[p.FLAGS])
    check(flags == tuple(int(v not in allowed or (v == 44 and duplicate)) for v in choices)
          and field(state, p.CHILD, 90, "H") == 25, "Picker flags or initial cursor")
    info = dict(rule=number, flags=flags[23:25], build=p.record(result))
    effective, runs = [], []
    for token in TOKENS:
        supplied, _ = extend(k, values | {k: token})
        rule, _ = p.run(supplied, 0x602BD488, 0xE0, 20, 40000, d0=k, d1=1, a0=2000,
                        stops=(0x602BD2AE,), trace=2000)
        ordered(rule, 0x602BB81A, 0x602F073C, 0x602BD271, 0x602BAD44)
        check(rule["registers"]["d0"] == token and
              rule["registers"]["d1"] == (token if eligible else mapping[88]), "Effective value")
        effective.append(rule["registers"]["d1"])
        runs.append(p.record(rule))
    info.update(effective=effective, resolution=p.summary(runs))
    return info, regions, state


LABELS = ("Snap", "Snap distance")
HELP = ("Turn Snap on or off", "Choose distance while Snap is on")
VIEW_CODE = ((0x60D0A003, 0x60D0A07D), (0x60C8972A, 0x60C897D0),
             (0x60C8982F, 0x60C89849), (0x60145FED, 0x60146003))


def strings(items):
    return b"".join(item.encode("ascii")+b"\0" for item in items)


def view(k, regions, token):
    # Reuse the shared icon table with no matching icon, like ISO/WB.
    desc, names, help_rows, text = 0x19024000, 0x19024100, 0x19024300, 0x19024500
    original = {47: 0x60FA0324, 571: 0x60FA0308}[k]
    selector, n, icons, nh, title, labels, symbols, help_ptr, tail = read(original, "4H5I")
    check((selector, n, icons, nh, labels, symbols, help_ptr) ==
          (6 if k == 47 else 1, 33, 18, 33, 0x60F9FECC, 0x60FA0058, 0x60FA0130), "Viewer")
    viewer = bytearray(0x570)
    pack_into("<I", viewer, 0x488, p.CHILD)
    pack_into("<I", viewer, 0x56C, desc)
    record = pack("<4H5I", selector, n+2, icons, nh+2, title, names, symbols, help_rows, tail)
    pool = bytearray()
    inputs = []
    for address, dest, items in ((labels, names, LABELS), (help_ptr, help_rows, HELP)):
        data = bytearray(p.image_region("table", address, address+33*12).data)
        for key, item in zip(TOKENS, items):
            check(len(item) <= 32, "Text length")
            data.extend(pack("<IHHI", key, 5, 0, text+len(pool)))
            pool.extend(strings([item]))
        inputs.append(p.Region(hex(dest), dest, bytes(data)))
    args = regions + [
        *inputs, *ui.windows(VIEW_CODE), ram(p.WRAPPER, bytes(viewer)), p.Region("description", desc, record),
        p.image_region("icons", symbols, symbols+icons*12, "r"), p.Region("ASCII", text, bytes(pool)),
        p.Region("clear", 0x4700159A, p.image_region("source", 0x6115E79A, 0x6115E811).data, "rx"),
    ]
    r, state = run(args, 0x60D0A003, a0=p.WRAPPER)
    check(hits(r, 0x60C8972A) == [token]*3 and len(hits(r, 0x60C8982F)) == 2, "Presentation lookups")
    for offset, items in ((74, LABELS), (150, HELP)):
        start = 0x48C+offset
        expected = items[TOKENS.index(token)].encode("utf-16le").ljust(66, b"\0")
        check(field(state, p.WRAPPER, start, "H") == 5 and
              state[p.WRAPPER][start+8:start+74] == expected, "Name or help staging")
    return p.record(r)


def choices(k, mode):
    info, regions, state = picker(k, mode)
    steps = []
    for _ in range(2 if mode in ("ART", "photo") else 1):
        inputs = p.updated(regions, state)+[ram(a, state[a]) for a in (p.CHILD, p.FLAGS, p.VALUES)]
        move, state = run(inputs, p.DISPATCH, a0=p.CHILD, d0=p.UP, cap=3000)
        index = field(state, p.CHILD, 90, "H")
        forced = k == 571 and mode == "effect"
        check(not hits(move, p.SET), "Unexpected navigation write")
        if forced:
            check(index == 25 and unpack_from("<26H", state[p.FLAGS]) == (1,)*26, "No choices")
        else:
            check(field(state, p.FLAGS, 2*index, "H") == 0, "Skip")
        step = dict(index=index, move=p.record(move))
        if mode in ("photo", "ART"):
            check(index == 24-len(steps), "Expected new item")
            token = TOKENS[index-23]
            args = p.updated(inputs, state)
            step["viewer"] = view(k, args, token)
            ok, _ = run(args, p.DISPATCH, a0=p.CHILD, d0=p.OK, stops=(p.SET,), cap=5000)
            ordered(ok, 0x60C8244B, p.GET, 0x60C8249C)
            check((ok["registers"]["d0"], ok["registers"]["a1"]) == (k, token), "Fn request")
            step.update(ok=p.record(ok), requested=token)
        elif not forced:
            check(index == 22, "Movie failed to skip synthetic tokens")
        steps.append(step)
    return dict(info, up=steps)


def inventory():
    """Cross-check fixed references and row counts outside the executed paths."""
    for address, expected in {
        0x60F4E5D0: (30, 0x60D09EB8), 0x60F894F4: (0x60CF029E, 0x60CEFA1D),
        0x60F7FF74: (18, 0x60F7E714, 166), 0x60F7FF8C: (21, 0x60F7F6BC, 1),
        0x60DC223C: (0x60BB36F0,), 0x60DC3A84: (0x60BB5434, 0x60BB5F66, 0x60BB5FD0),
        0x60DB52C4: (STILL, 0x60DB3804, 83), 0x60DB9578: (SELECT, 0x60DB8488, 51),
        0x60DB95CC: (0x5807, 0x60DB9488, 15), 0x60DA0E1C: (88, 12, 69),
        0x60DA0904: (12, 2), 0x60B96252: (0x60DA0DA4,), 0x60B964B4: (0x60DA0DA4,),
        0x60B961F5: (0x60DA0874,), 0x60B9629C: (0x60DA0874,),
        0x60B9A5C6: (0x60DA46EC,), 0x60B9BBC8: (0x60DA5FC0,), 0x60BAC85D: (0x60DADB50,),
        0x60BA4F93: (0x60DAAD7C,), 0x60BA52E7: (0x60DAAEFC,),
        0x60BB5A9D: (0x60DC357C,), 0x60CF02FA: (0x60F89534,),
    }.items():
        check(read(address, f"{len(expected)}I") == expected, hex(address))
    for base, first, pair in ((0x60DB13C0, 0x0100006F, (0x60B990D4,)*2),
                              (0x60DB2AD8, 0x0100006F, (0x60B990D4,)*2),
                              (0x60DB2ED8, 0x0100006F, (0x60B990D4,)*2),
                              (0x60DB3894, KEY[47], (ORDINARY, RELEASE)),
                              (0x60DB3D44, KEY[47], (0x60BA5298, 0x60BA5364)),
                              (0x60DB85F8, KEY[47], (SECOND, UP)),
                              (0x60DB94F8, KEY[47], (0, 0))):
        for edge, callback in enumerate(pair):
            check(read(base+16*edge, "4I") == (first+edge, 1, 1, callback), "Event row")
    for i, k in enumerate(p.BUTTONS):
        row = 0x60F977CC+108*i
        check(w(row) == k and read(row+12, "II") == (0x60F94A6C, 34), "List 19")
        check(read(0x603FA158+4*k, "HH") == (0xECC2, 4*i), "Mode key")
        check(read(0x60DA0F54+12*i, "3I") == (ASSIGN[k], 40+i, 2000) and
              read(0x60DA0A6C+12*i, "II") == (40+i, 1), "Action lookup")
        check(read(0x60DA4A64+24*i, "6I") == (40+i, 2000, 0x60DA3744+8*i, 2, 0x60DA3F84+52*i, 13)
              and read(0x60DA3F84+52*i, "13I") == GUARDS, "Guards")
        check(read(0x60DA6260+12*i, "3I") == (40+i, 0x60DA5ED4+28*i, 7)
              and read(0x60DA5ED4+28*i, "7I") == CLEANUP, "Cleanup")
        check(read(0x60DADBC0+8*i, "II") == (40+i, SELECT) and
              read(0x60F89618+12*i, "3I") == (29+i, ASSIGN[k], 0), "Direct selector")
        order = (6, 9) if i == 0 else (9, 6)
        check(read(0x60F89780+16*i, "4HII") == (ASSIGN[k], *order, 0, 0, 0) and
              read(0x60DA3744+8*i, "II") == order, "Child IDs")
    for item in (0x603A0C9C, 0x603A0CB0):
        check(read(item, "HHII")[1:] == (2000, 0x6038666C, 100), "Shared rule stream")


def estimate():
    # Alternative cost scenarios in bytes. No placement or overwrite implied.
    shared = dict(conversion=26*2, viewer62=8+len(DISTANCES)*16,
                  english=len(strings(LABELS+HELP)), distances=len(strings((*DISTANCES, DISTANCE_UNIT))))
    marginal = dict(shared, presentation=6*12, maps=(34+33)*2*4,
                    dispatch=2*(12+12+24+12)+8, selector=12, group=24)
    copies = dict(shared, presentation=(36+35+35)*12, maps=(34*27+33*28)*4,
                  rules=(100+99)*16, dispatch=53*12+89*12+80*24+73*12+27*8,
                  selector=41*12, group=167*24)
    return dict(marginal=marginal, copies=copies,
                controller_allocations=sum(size for _, size in STRIP_ALLOCATIONS))


def report():
    p.verify_engine()
    data = p.firmware()
    inventory()
    spans = p.CODE+p.DATA+APP_CODE+APP_DATA+GUI_CODE+GUI_DATA+VIEW_CODE
    windows = [[hex(a), hex(b), p.digest(data[a-p.BASE:b-p.BASE])] for a, b in spans]
    edges = logical_edges()
    return dict(main_sha256=p.MAIN_SHA256, engine_sha256=p.ENGINE_SHA256, windows=p.summary(windows),
                physical_tests=False, binding_qualified=False, ready=False,
                edges=edges, delivery={k: delivery(edges, k) for k in p.BUTTONS},
                strip=strip(), tokens=TOKENS, labels=LABELS, help=HELP, estimate=estimate(),
                pickers={f"{k}/{mode}": choices(k, mode) for k in p.BUTTONS for mode in p.CONTEXTS})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Compare against the saved evidence")
    args = parser.parse_args()
    output = json.dumps(report(), indent=2, sort_keys=True) + "\n"
    if args.compare:
        check(output.encode() == (p.HERE / "fn-entry.json").read_bytes(), "Fn entry evidence mismatch")
        print("Fn entry traces matched the saved report. No camera or firmware output.")
    else:
        print(output, end="")
