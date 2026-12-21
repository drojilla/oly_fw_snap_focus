"""PEN-F E122 3101 Live View display probes. No camera, GUI queue or pixel I/O."""

import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from struct import pack, pack_into, unpack_from
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "tools")]

from check_focus_a3 import WORKER, u16
from check_focus_display import label
from check_focus_status import capture, checked, evidence, word
from check_focus_transport import saved
from penf_emulator import BASE, ENGINE, MAIN_SHA256, Region, firmware, image_region


REPORT = HERE / "rendering-results.json"
ENGINE_HASH = "12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267"
# Synthetic addresses except for the stock globals and descriptor destinations.
APP, SOURCE, RECORD = 0x18100000, 0x18101000, 0x18102000
ACTOR, VIEW, PANEL, CHILD = 0x18103000, 0x18104000, 0x18105000, 0x18106000
STORE, NODE, OBSERVER = 0x18107000, 0x18107100, 0x18107200
PENDING, CURRENT, RESOURCES = 0x18107300, 0x18107400, 0x18108000
CALLBACKS = 0x6161AE60
TABLE = 0x6160B31C
# Key -> viewer offset, comparison copy, backing RAM, length, stack pointer slot,
# comparison entry, after publication, panel offset, panel notification entry.
ROWS = {
    0x29: (0x5CC, 0x61A921A0, 0x619AC890, 54, 0x54, 0x60CB7FDF, 0x60CB800F, 0x44A, 0x60C4F23A),
    0x30: (0x608, 0x61A921DC, 0x619AD83A, 14, 0x5C, 0x60CB803F, 0x60CB806F, 0x570, 0x60C4F3D4),
}
WINDOWS = {
    "device": (0x60B97431, 0x60B974D3),
    "device table": (0x60DA1E44, 0x60DA1E78),
    "toggle": (0x60BA685A, 0x60BA688A),
    "flag setter": (0x60BA6896, 0x60BA689F),
    "panel choice": (0x60CB8503, 0x60CB888C),
    "panel change": (0x60CB889A, 0x60CB88AE),
    "panel request": (0x60CB83C0, 0x60CB83D4),
    "layout selection": (0x60CD0A1A, 0x60CD0A4E),
    "layout mapping": (0x60CD11B6, 0x60CD11E8),
    "layout table": (0x60F7BAB0, 0x60F7BCB4),
    "viewer factory": (0x60C896BD, 0x60C896DA),
    "factory rows": (0x60F4E518, 0x60F4E580),
    "app flags": (0x60BB598E, 0x60BB59B0),
    "flag getter": (0x60BA688D, 0x60BA6896),
    "app copy": (0x60BB5FA2, 0x60BB5FB0),
    "TFT pointer": (0x60CD0720, 0x60CD0747),
    "LV fields": (0x60CD0D07, 0x60CD0D23),
    "events": (0x60CB60BA, 0x60CB6230),
    "refresh": (0x60CD049B, 0x60CD04D9),
    "viewer vtable": (0x60F73F04, 0x60F73F08),
    "paint dispatch": (0x60BB95BD, 0x60BB9623),
    "dispatch table": (0x60DCDDD0, 0x60DCDED0),
    "paint gate": (0x60BBA86C, 0x60BBA871),
    "paint continuation": (0x60BBA073, 0x60BBA07D),
    "paint": (0x60BC013F, 0x60BC0160),
    "paint method": (0x60DE4230, 0x60DE4234),
    "draw lookup": (0x60BFCDA5, 0x60BFCDD4),
    "viewer copy": (0x60CB794D, 0x60CB795E),
    "snapshot": (0x60CB6233, 0x60CB624B),
    "callbacks": (0x60CB65C3, 0x60CB76EF),
    "dispatch": (0x60CB7DFA, 0x60CB7E34),
    "overlay": (0x60CBC7DF, 0x60CBC8F2),
    "layouts": (0x60F738C4, 0x60F738CC),
    "icon": (0x60CBFB5D, 0x60CBFBA6),
    "number": (0x60CBD058, 0x60CBD0C5),
    "compare": (0x60145EB6, 0x60145ED4),
    "publish flags": (0x60CB7FDF, 0x60CB800F),
    "publish resources": (0x60CB803F, 0x60CB806F),
    "store list": (0x60BBA962, 0x60BBA99E),
    "store wrappers": (0x60BBA9E5, 0x60BBAA1B),
    "store transfers": (0x60BBAAF6, 0x60BBAC75),
    "list head": (0x60BBAE68, 0x60BBAE6D),
    "list next": (0x60BBAE86, 0x60BBAE98),
    "mark and request": (0x60BBB18C, 0x60BBB1EC),
    "message": (0x60BCA663, 0x60BCA68F),
    "screen method": (0x60DCE260, 0x60DCE264),
    "message template": (0x60DCF254, 0x60DCF270),
    "pending bits": (0x60BBB0B9, 0x60BBB100),
    "screen notification": (0x60BBD9F6, 0x60BBDA14),
    "bit test": (0x60BBB083, 0x60BBB0B4),
    "read flags": (0x60C4F23A, 0x60C4F25F),
    "read resources": (0x60C4F3D4, 0x60C4F400),
    "child": (0x60C4EE47, 0x60C4EE5C),
    "icon child": (0x60C4FF18, 0x60C4FF47),
    "bind": (0x60CFCB9F, 0x60CFCBC8),
    "resource": (0x60BCB1EB, 0x60BCB202),
    "child write": (0x60BFD40D, 0x60BFD421),
    "visibility": (0x60CFCB51, 0x60CFCB72),
    "icon vtable": (0x60DE3FF8, 0x60DE4184),
    "visible": (0x60BB9BFB, 0x60BB9C0B),
    "get bit": (0x60BB9DEF, 0x60BB9DFE),
    "format": (0x60C4F51F, 0x60C4F571),
    "copy source": (0x6115E68E, 0x6115E79A),
    "fill source": (0x6115E79A, 0x6115E811),
}
for key in ROWS:
    address = 0x601EA800 + TABLE - 0x615FC540 + key * 16
    WINDOWS[f"descriptor {key}"] = (address, address + 16)


def require(condition, reason):
    if not condition:
        raise AssertionError(reason)


def code(*names):
    tables = {"device table", "layouts", "message template", "icon vtable",
              "layout table", "factory rows"}
    return [image_region(name, *WINDOWS[name], "r" if name in tables else "rx")
            for name in names]


def relocated(name, address):
    return Region(name, address, image_region(name, *WINDOWS[name + " source"]).data, "rx")


def ram(name, address, data):
    return Region(name, address, bytes(data), "rw", True)


def frame(fields=()):
    data = bytearray(0x700)
    for offset, value in fields:
        pack_into("<I", data, 0x200 + offset, value)
    return ram("stack", WORKER - 0x200, data)


def get(data, offset):
    return unpack_from("<I", data, offset)[0]


def run(runs, regions, start, stop, *other, limit=600, **regs):
    result = checked(regions, dict(pc=start, sp=WORKER, **regs), stop,
                     breakpoints=other, limit=limit)
    runs.append(result)
    return result


def resume(runs, regions, start, stop, *other):
    prev = runs[-1]
    result = checked(saved(regions, prev), dict(prev["registers"], pc=start), stop,
                     breakpoints=other, limit=600)
    runs.append(result)
    return result


def row(runs, **fields):
    return dict(**fields, inputs_sha256=evidence(*runs)["inputs_sha256"])


def output(raw, option, expected, name, flag):
    """Model the output service, key 0x1d and the independent GUI flag."""
    runs = []
    regions = [*code("device", "device table"), frame()]
    first = run(runs, regions, 0x60B97431, 0x60B974D3, 0x60B9744F, d0=raw)
    regs = first["registers"]
    if raw == 1:
        require((regs["pc"], regs["d0"]) == (0x60B9744F, 0x1D), "TFT option")
        regs = run(runs, regions, 0x60B97454, 0x60B974D3, d0=option, d3=0)["registers"]
    require(regs["d3"] == expected and f" : {name} : " in label(regs["a1"]), "device class")
    flags = run(runs, [*code("app flags", "flag getter"), frame(),
                       Region("flag", 0x619A8D88, word(flag)),
                       ram("app", APP, bytes(4 + 0x90))],
                0x60BB598E, 0x60BB59B0, d0=regs["d3"], a2=APP + 4)
    app = capture(flags, "app")
    expected_app = bytearray(len(app))
    pack_into("<II", expected_app, 4 + 0x68, int(expected == 3), int(flag != 0))
    require(app == expected_app, "independent flags")
    copy = run(runs, [*code("app copy"), relocated("copy", 0x4700148E),
                      frame([(4, SOURCE)]), Region("app", APP, app),
                      ram("source", SOURCE, bytes(0x90))],
               0x60BB5FA2, 0x60BB5FB0, a3=APP)
    source = capture(copy, "source")
    require(source == app[4:], "app snapshot")
    fields = [(0x94, SOURCE), (0x9C, SOURCE + 0x48), (0xC4, SOURCE + 0x4C),
              (0xDC, SOURCE + 0x44), (0xF4, 0)]
    regions = [*code("TFT pointer", "LV fields"), frame(fields),
               Region("source", SOURCE, source), ram("record", RECORD, bytes(58))]
    pointer = run(runs, regions, 0x60CD0720, 0x60CD0747, a3=RECORD)
    require(get(capture(pointer, "stack"), 0x2BC) == SOURCE + 0x68, "TFT pointer")
    record = capture(resume(runs, regions, 0x60CD0D07, 0x60CD0D23), "record")
    require(record == bytes(28) + source[0x68:0x6A] + bytes(28), "TFT halfword")
    return row(runs, raw=raw, option=option, selector=expected, output=name,
               flag=flag, tft=u16(record, 0x1C))


def toggle(selector, setting, initial):
    runs = []
    regions = [*code("toggle", "flag getter", "flag setter"), frame(),
               ram("flag", 0x619A8D88, word(initial)), ram("target", APP, bytes(36))]
    result = run(runs, regions, 0x60BA685A, 0x60BA688A, 0x60BA685E, a2=APP, d0=selector)
    if selector == 6:
        require(result["registers"]["pc"] == 0x60BA685E, "setting query")
        result = run(runs, regions, 0x60BA6865, 0x60BA688A, a2=APP, d0=setting)
    changed = selector == 6 and setting != 3
    level = int(changed and not initial)
    require(capture(result, "flag") == word(level) and
            capture(result, "target") == bytes(32) + word(0xAE if changed else 0), "flag update")
    return row(runs, selector=selector, setting=setting, initial=initial, flag=level)


def layout(tft, custom):
    runs = []
    source = bytearray(0x90)
    pack_into("<I", source, 0x68, tft)
    pack_into("<I", source, 0x3C, custom)
    regions = [*code("layout selection", "layout mapping", "layout table"),
               frame([(0x94, SOURCE), (0x98, APP), (0xBC, SOURCE + 0x68)]),
               Region("source", SOURCE, bytes(source)), ram("owner", APP, bytes(20))]
    select = run(runs, regions, 0x60CD0A1A, 0x60CD0A4E)
    mapped = run(runs, saved(regions, select), 0x60CD11B6, 0x60CD11E8, d2=APP + 16)
    actuator, viewer, scene = unpack_from("<3I", capture(mapped, "owner"), 8)
    require((actuator, viewer, scene) == ((0, 13, 15) if tft and custom == 1 else (0, 0, 0)),
            "scene selection")
    factory = run(runs, [*code("viewer factory", "factory rows"), frame()],
                  0x60C896BD, 0x60C896D0, a0=ACTOR, d0=viewer)
    regs = factory["registers"]
    require(regs["a0"] == ACTOR and regs["a1"] == (0x60C99A20 if viewer else 0x60CB7925),
            "viewer factory")
    return row(runs, tft=tft, custom=custom, actuator=actuator, scene=scene,
               viewer=viewer, factory=hex(regs["a1"]))


def panel_choice(assist, tft, setting, previous):
    """Supply a viewer snapshot and setting 0x29c, skip two global service calls."""
    runs = []
    view = bytearray(0x808)
    for off, value in ((0x54C, 3), (0x550, 1), (0x56C, assist), (0x574, tft)):
        pack_into("<I", view, off, value)
    fields = [(4, VIEW + 0x804), (8, VIEW + 0x540), (12, VIEW + 0x3D0),
              (16, VIEW + 0x3D8), (20, VIEW + 0x7B8), (24, VIEW + 0x7A8),
              (28, VIEW + 0x3D4), (32, 1), (0x30, setting)]
    regions = [frame(fields), *code("panel choice", "panel change"),
               ram("viewer", VIEW, view), ram("current panel", 0x61619EBC, word(previous))]
    result = run(runs, regions, 0x60CB8503, 0x60CB888C, a3=VIEW, d3=1)
    expanded = int(tft or assist == 1 or setting)
    mode = 0 if tft else 5 if assist == 1 else 9 if setting else 1
    panel = 13 if mode in (5, 9) else 10
    pack_into("<II", view, 0x7A0, expanded, mode)
    require(result["registers"]["d2"] == panel and capture(result, "viewer") == view,
            "viewer panel selection")
    tail = resume(runs, regions, 0x60CB889A, 0x60CB88AE)
    same = tail["registers"]["d0"]
    require(same == int(panel == previous) and capture(tail, "current panel") == word(panel),
            "panel comparison")
    show = run(runs, [*code("panel request"), Region("panel", 0x61619EBC, word(panel))],
               0x60CB83C0, 0x60CB83D4, 0x60CB83CD, a3=same)["registers"]
    require(show["pc"] == (0x60CB83D4 if same else 0x60CB83CD), "panel request")
    if not same:
        require((show["d0"], show["d1"]) == (panel, 1), "panel arguments")
    return row(runs, assist=assist, tft=tft, setting=setting, previous=previous, mode=mode, panel=panel,
               notify=same, show=not same)


def actor(event, arg, initial, disabled, assist, tft, blocked=0):
    """Hold the separate helper at 0x60cb624b outside the event test."""
    runs = []
    record = bytearray(58)
    for off, value in ((0, disabled), (0x16, assist), (0x1C, tft)):
        pack_into("<H", record, off, value)
    actor = bytearray(0xB4)
    pack_into("<I", actor, 0x30, RECORD)
    pack_into("<I", actor, 0xAC, initial)
    regions = [*code("events"), frame(), Region("record", RECORD, bytes(record)),
               ram("actor", ACTOR, actor)]
    first = run(runs, regions, 0x60CB60BA, 0x60CB61A1, a3=ACTOR, d3=event, d2=arg)
    if not disabled:
        pack_into("<I", actor, 0x60, assist)
        pack_into("<I", actor, 0x68, tft)
    require(capture(first, "actor") == actor, "record expansion")
    # Skip the helper, keep the callee-saved event registers. Stop before services.
    event_run = resume(runs, regions, 0x60CB61A7, 0x60CB6223, 0x60CB61C7, 0x60CB620F)
    pc = event_run["registers"]["pc"]
    arm = (event, arg) == (0x971E, 1)
    clear = (event, arg) == (0x971D, 0x1FA)
    require(pc == (0x60CB620F if arm else 0x60CB61C7 if clear else 0x60CB6223),
            "event branch")
    if arm:
        require(event_run["registers"]["d0"] == 0x971D, "refresh cancellation")
        event_run = resume(runs, regions, 0x60CB6216, 0x60CB621C)
        r = event_run["registers"]
        require((r["d0"], r["d1"]) == (0x1FA, 200), "refresh arguments")
    if clear:
        event_run = resume(runs, regions, 0x60CB61CE, 0x60CB6223)
    latch = 1 if arm else 0 if clear else initial
    pack_into("<I", actor, 0xAC, latch)
    require(capture(event_run, "actor") == actor, "overlay latch")
    gate = run(runs, [*code("events"), Region("actor", ACTOR, bytes(actor)),
                      Region("record", RECORD, bytes(record))],
               0x60CB6223, 0x60CB6230, a2=ACTOR + 0x30)
    result = gate["registers"]["d0"]
    require(result == 1 - disabled, "actor result")
    refresh = run(runs, [*code("refresh"), frame(), Region("owner", APP, word(ACTOR) + word(VIEW)),
                         Region("viewer", VIEW, word(0x60F73F04)),
                         image_region("viewer vtable", *WINDOWS["viewer vtable"], "r")],
                  0x60CD049B, 0x60CD04D9, 0x60CB7945, d0=result, d2=event, d3=blocked, a3=APP)
    redraw = not blocked and (not disabled or event == 0x971D)
    require(refresh["registers"]["pc"] == (0x60CB7945 if redraw else 0x60CD04D9),
            "viewer refresh")
    # Independent snapshot control even when the viewer would be skipped.
    view = bytearray(0x808)
    pack_into("<I", view, 0x798, ACTOR)
    copied = run(runs, [*code("viewer copy", "snapshot"), relocated("copy", 0x4700148E),
                        frame([(4, VIEW)]), Region("actor", ACTOR, bytes(actor)),
                        ram("viewer", VIEW, view)], 0x60CB794D, 0x60CB795E, a0=VIEW)
    view[0x540:0x5C0] = actor[0x34:]
    require(capture(copied, "viewer") == view, "viewer snapshot")
    return row(runs, event=event, arg=arg, previous=initial, disabled=disabled,
               assist=assist, tft=tft, viewer_assist=get(view, 0x56C),
               viewer_tft=get(view, 0x574), latch=get(view, 0x5B8), timer=arm,
               blocked=blocked, redraw=redraw)


def callbacks():
    runs = []
    result = run(runs, [*code("callbacks"), frame(), ram("slots", CALLBACKS, bytes(115 * 8))],
                 0x60CB65C9, 0x60CB76E8, limit=2300)
    entries = capture(result, "slots")
    checked_slots = {}
    for index, handler in ((50, 0x60CBC546), (51, 0x60CBC7DF), (57, 0x60CBCFC6)):
        require(unpack_from("<II", entries, index * 8) == (0xFFFFFFFF, handler), "callback")
        checked_slots[index] = hex(handler)
    return entries, row(runs, slots=checked_slots)


def overlay(entries, layout=5, latch=1, option=1, active=1, output=0, style=0, alternate=0,
            inhibit=0):
    """Run callback 51 up to its diagnostic, service and return boundaries."""
    runs = []
    view = bytearray(0x808)
    for off, value in ((0x7A4, layout), (0x5B8, latch), (0x474, active), (0x7D4, output),
                       (0x578, style), (0x3D8, alternate), (0x7B8, inhibit)):
        pack_into("<I", view, off, value)
    view[0x5F8:0x5FD] = bytes([1] * 5)
    pack_into("<H", view, 0x60E, 0xAAB)
    regions = [*code("dispatch", "overlay", "layouts", "icon"),
               relocated("fill", 0x4700159A), frame([(4, VIEW)]),
               Region("slot", CALLBACKS + 51 * 8, entries[51 * 8:52 * 8]),
               ram("viewer", VIEW, view)]
    first = run(runs, regions, 0x60CB7DFA, 0x60CBC88F, a2=CALLBACKS + 51 * 8, d2=51)
    require(first["registers"]["a2"] == VIEW + 0x5B8, "overlay diagnostic")
    gate = resume(runs, regions, 0x60CBC896, 0x60CBC8AA, 0x60CBC89A, 0x60CBC8A7)
    pc = gate["registers"]["pc"]
    require(pc == (0x60CBC89A if not latch else 0x60CBC8A7 if inhibit else 0x60CBC8AA),
            "overlay visibility gate")
    # Model the result of the query for key 0x23a at sp+0x3c.
    final = gate
    if pc == 0x60CBC8AA:
        regions = [frame([(0xC, VIEW), (0x3C, option)]), *code("overlay", "layouts", "icon"),
                   ram("viewer", VIEW, capture(gate, "viewer"))]
        final = run(runs, regions, 0x60CBC8BE, 0x60CBFBA6, 0x60CBC8C3,
                    d2=0, a3=VIEW + 0x540)
        require(final["registers"]["pc"] == (0x60CBFBA6 if option else 0x60CBC8C3),
                "overlay option")
    visible = int(bool(latch and not inhibit and option and active))
    resource = 0xAAB
    if visible:
        if output == 1 or (output == 5 and style in (1, 2)):
            resource = 0xAAA
        elif output != 5 and alternate:
            resource = 0xF9A
    view[0x5F8:0x5FD] = bytes([visible, 0, 0, 0, 0])
    pack_into("<H", view, 0x60E, resource)
    require(capture(final, "viewer") == view, "icon records")
    return row(runs, layout=layout, latch=latch, option=option, active=active,
               output=output, style=style, alternate=alternate, inhibit=inhibit,
               visible=visible, resource=resource)


def number(value, divisor, assist, mode):
    """Model the two numeric inputs, then inspect the wide-format call arguments."""
    runs = []
    view = bytearray(0x808)
    pack_into("<I", view, 0x56C, assist)
    pack_into("<I", view, 0x7A8, mode)
    regs = [(4, VIEW + 0x5E9), (8, VIEW + 0x5F2), (12, VIEW + 0x5F1),
            (16, VIEW + 0x5EA), (20, VIEW + 0x7A8), (24, value), (28, divisor)]
    result = run(runs, [*code("number"), frame(regs), ram("viewer", VIEW, view)],
                 0x60CBD058, 0x60CBD0C5, a3=VIEW)
    whole, remainder = divmod(value, divisor)
    part = 0 if divisor == 100 else remainder * 10 // divisor
    style = 3 if mode and assist != 1 else 2
    view[0x5E9] = style
    pack_into("<H", view, 0x5EA, 100 * whole + part)
    if style == 3:
        view[0x5F1] = int(value != 1400)
        view[0x5F2] = int(value != 300)
    require(capture(result, "viewer") == view, "numeric record")
    panel = bytearray(0x580)
    panel[0x44A:0x480] = view[0x5CC:0x602]
    fmt = run(runs, [*code("format"), frame(), Region("panel", PANEL, bytes(panel))],
              0x60C4F51F, 0x60C4F571, d2=PANEL, a2=PANEL + 0x45E, d3=PANEL + 0x467)
    template, integer, fraction = unpack_from("<III", capture(fmt, "stack"), 0x204)
    require((template, integer, fraction, fmt["registers"]["a0"]) ==
            (0x60EB1578 if part else 0x60EB1570, whole, part, PANEL + 0x440),
            "numeric formatter")
    return row(runs, value=value, divisor=divisor, assist=assist, mode=mode,
               style=style, integer=integer, fraction=fraction, template=hex(template))


def display_store(key, old):
    """One synthetic observer, real descriptor, no mutex or lifecycle callbacks."""
    _, _, dest, size, *_ = ROWS[key]
    descriptor = image_region("descriptor", *WINDOWS[f"descriptor {key}"]).data
    require(unpack_from("<4I", descriptor) == (0, 0, dest, size), "display descriptor")
    return [
        *code("store wrappers", "store transfers", "store list", "list head", "list next",
              "mark and request", "message", "message template", "pending bits", "bit test"),
        relocated("copy", 0x4700148E), relocated("fill", 0x4700159A),
        Region("descriptor", TABLE + key * 16, descriptor),
        Region("instance", 0x6160C068, word(STORE)),
        Region("mutex", 0x6160C15C, bytes(8)),
        Region("store", STORE, pack("<7I", 0, 0, TABLE, 211, NODE, NODE, 1)),
        Region("node", NODE, pack("<3I", STORE + 16, STORE + 16, OBSERVER)),
        Region("observer", OBSERVER, pack("<6I", 0, 0, PANEL, CURRENT, PENDING, 27)),
        ram("pending", PENDING, bytes(27)), ram("current", CURRENT, bytes(27)),
        ram("backing", dest, old),
    ]


def publish(key, change, notify, flags_read=0):
    """Compare, transfer, mark dirty and stop before enqueue. Separately consume."""
    runs = []
    offset, previous, _, size, slot, start, end, target, read_pc = ROWS[key]
    data = bytearray(size)
    if key == 0x29:
        data[0x2C] = 1
    else:
        pack_into("<H", data, 6, 0xAAA)
    old = bytes(size) if change == "different" else bytes(data)
    store = display_store(key, old)
    regions = [
        *store, *code("compare", "publish flags" if key == 0x29 else "publish resources"),
        frame([(slot, VIEW + offset)]), Region("candidate", VIEW + offset, bytes(data)),
        Region("previous", previous, old), Region("force", VIEW + 0x5C8, word(int(change == "force"))),
    ]
    send = run(runs, regions, start, end, 0x60BCA68F, limit=1800, a2=VIEW + 0x5C8,
               a3=notify, d3=int(change == "global"))
    request = change != "equal" and notify == 1
    require(send["registers"]["pc"] == (0x60BCA68F if request else end), "posting boundary")
    if request:
        sp = send["registers"]["sp"] - WORKER + 0x200
        msg, recipient = (get(capture(send, "stack"), sp + n) for n in (0x1C, 0x24))
        require((msg, recipient, send["registers"]["d0"]) == (0x1900, PANEL, 1),
                "update message")
    bits = bytearray(27)
    if change != "equal":
        bits[key // 8] = 1 << (key % 8)
    require(capture(send, "backing") == data and capture(send, "pending") == bits
            and capture(send, "current") == bytes(27), "display store")
    # Independent screen pass even for a suppressed request. No queue delivery.
    regions = [*saved(store, send), *code("screen notification"), frame(),
               Region("screen observer", PANEL + 0x7D8, word(OBSERVER)),
               Region("screen vtable pointer", PANEL, word(0x60DCE0C8)),
               image_region("screen method", *WINDOWS["screen method"], "r")]
    screen = run(runs, regions, 0x60BBD9F6, 0x60BBDA14, a3=PANEL)
    regs = screen["registers"]
    require(capture(screen, "current") == bits and capture(screen, "pending") == bytes(27)
            and (regs["d0"], regs["d1"], regs["a2"]) == (0x1902, OBSERVER, 0x60BBB41D),
            "screen notification")
    # Test a child on its own. Start at the key-specific block of its update method.
    reader = saved(store, screen)
    if key == 0x29:
        # The unaligned copy at 0x47001582 fetches a final aligned word.
        # Supply two synthetic read-only guard bytes only for this reader.
        backing = reader.pop()
        require(backing.name == "backing", "expected store payload")
        reader.append(Region("guarded source", backing.address, backing.data + b"\xa5\x5a"))
    regions = [*reader, *code("read flags", "read resources"),
               frame([(4, flags_read)]), ram("panel", PANEL, bytes(0x580))]
    hit, miss = (0x60C4F25F, 0x60C4F272) if key == 0x29 else (0x60C4F400, 0x60C4F40C)
    panel = run(runs, regions, read_pc, hit, miss, a2=PANEL, a3=OBSERVER)
    expected = bytearray(0x580)
    if any(bits):
        expected[target:target + size] = data
    update = bool(any(bits) or flags_read)
    require(capture(panel, "panel") == expected and
            panel["registers"]["pc"] == (hit if update else miss), "panel reread")
    return row(runs, key=key, change=change, notify=notify, request=request, read=any(bits),
               flags_read=flags_read, update=update, dirty_byte=key // 8, dirty_mask=bits[key // 8])


def widget(flag, resource, current):
    """Check icon and visibility arguments without executing the display setter."""
    runs = []
    panel = bytearray(0x580)
    pack_into("<I", panel, 0x318 + 4 * 0x31, CHILD)
    panel[0x476] = flag
    pack_into("<H", panel, 0x576, resource)
    child = bytearray(0x12C)
    pack_into("<I", child, 0, 0x60DE3FF8)
    pack_into("<I", child, 0x10, current)
    regions = [*code("child", "icon child", "bind", "resource", "child write"), frame(),
               Region("panel", PANEL, bytes(panel)), ram("child RAM", CHILD, child),
               Region("resource table base", 0x61618A70, word(RESOURCES))]
    bind = run(runs, regions, 0x60C4FF18, 0x60C4FF40, 0x60BFD421, a0=PANEL)
    visible = int(bool(flag and resource))
    if visible:
        pack_into("<I", child, 0xAC, RESOURCES + 4 * resource)
    else:
        require(bind["registers"]["d0"] == 0, "hidden request")
    require(capture(bind, "child RAM") == child and bind["registers"]["pc"] ==
            (0x60BFD421 if visible else 0x60C4FF40), "resource slot")
    # In the visible branch, resume after the resource call on a fresh frame.
    regions = [*code("icon child", "visibility", "visible", "get bit", "icon vtable"),
               Region("child RAM", CHILD, bytes(child)), frame()]
    visibility = run(runs, regions, 0x60C4FF3D if visible else 0x60C4FF40,
                     0x60CFCB72, 0x60BB9AF0, a0=CHILD, a3=CHILD, d0=0)
    regs = visibility["registers"]
    require(regs["pc"] == (0x60BB9AF0 if visible != current else 0x60CFCB72),
            "visibility setter")
    if visible != current:
        require((regs["a0"], regs["d0"]) == (CHILD, visible), "visibility argument")
    return row(runs, flag=flag, resource=resource, current=current, visible=visible,
               setter=visible != current)


def paint(mask, override):
    """Split at context checks and resource resolution. Never dereference a bitmap."""
    runs = []
    child = bytearray(0x12C)
    pack_into("<I", child, 0, 0x60DE3FF8)
    pack_into("<I", child, 0x10, mask)
    child[0x82:0x85] = bytes([2, 1, 0])
    pack_into("<I", child, 0x88, SOURCE)
    if override:
        pack_into("<I", child, 0xAC, RESOURCES + 4 * 0xAAA)
    common = [Region("child RAM", CHILD, bytes(child)), *code("icon vtable", "get bit")]
    route = run(runs, [*common, frame(), *code("paint dispatch", "paint gate"),
                       image_region("dispatch table", *WINDOWS["dispatch table"], "r")],
                0x60BB95BD, 0x60BBA038, a0=CHILD, d0=0x1002, d1=APP)
    require((route["registers"]["a0"], route["registers"]["a1"]) == (CHILD, APP),
            "paint arguments")
    draw = run(runs, [*common, frame(), *code("paint continuation", "paint"),
                      image_region("paint method", *WINDOWS["paint method"], "r")],
               0x60BBA073, 0x60BFCC71, 0x60BC0160, a3=CHILD, a2=APP)
    require(draw["registers"]["pc"] == (0x60BC0160 if mask else 0x60BFCC71),
            "paint gate")
    if not mask:
        regions = [*common, *code("draw lookup", "resource"),
                   frame([(0x10, CHILD), (0x20, CHILD + 0x84), (0x24, CHILD + 0x88)]),
                   Region("style", SOURCE, pack("<8H", 0, 0, 0, 0, 0, 0, 0xAAB, 0)),
                   Region("resource table base", 0x61618A70, word(RESOURCES))]
        result = run(runs, regions, 0x60BFCDA5, 0x60BFCDD4, a2=CHILD + 0x82)
        require(result["registers"]["a3"] == RESOURCES + 4 * (0xAAA if override else 0xAAB),
                "draw reference")
    return row(runs, mask=mask, override=override, draw=not mask,
               source=None if mask else "override" if override else "style")


def report():
    require(sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_HASH, "unexpected GNU engine")
    require(BASE == 0x60021020, "unexpected mapping")
    for address, key, name in (
            (0x60FAEBA4, 0x971D, "EVT_REC_REFRESH"),
            (0x60FAEBAC, 0x971E, "EVT_ST_CHANGE_FOCUS_ICON"),
            (0x60FAC0DC, 0x1900, "GM_DB_REQUEST_UPDATE"),
            (0x60FAC0E4, 0x1901, "GM_DB_NOTIFY_UPDATE"),
            (0x60FAC0EC, 0x1902, "GM_DB_SCREEN_NOTIFY_UPDATE"),
            (0x60FAC0F4, 0x1002, "GM_PAINT")):
        actual, pointer = unpack_from("<II", firmware(), address - BASE)
        require(actual == key and label(pointer) == name, "event name")
    entries, registration = callbacks()
    outputs = [(0, None, 1, "DISPLAY_OFF"), (1, 0, 3, "LEGACY_SCP"), (1, 1, 2, "TFT"),
               (2, None, 5, "EVF"), (5, None, 6, "INTERNAL_EVF"), (6, None, 4, "VIDEO"),
               (8, None, 7, "HDMI")]
    events = [(0x971E, 1, 0), (0x971E, 0, 1), (0x971D, 0x1FA, 1), (0x971D, 0x1FB, 1)]
    cases = {
        "registration": [registration],
        "devices": [output(*args, flag=flag) for args, flag in product(outputs, (0, 1))],
        "toggles": [toggle(*args, initial) for args, initial in product(
            ((2, None), (6, 0), (6, 3)), (0, 1))],
        "layouts": [layout(*args) for args in product((0, 1), (0, 1))],
        "panels": [panel_choice(*args) for args in product((0, 1, 2), (0, 1), (0, 1), (10, 13))],
        "events": [actor(*args, disabled, assist, tft)
                   for args, disabled, assist, tft in product(events, (0, 1), (0, 1), (0, 1))]
                  + [actor(*events[0], 0, 0, 0, blocked=1)],
        "overlay": [overlay(entries, layout, output=device, style=style, alternate=alt)
                    for layout, (device, style, alt) in product((5, 9), (
                        (0, 0, 0), (1, 0, 0), (5, 0, 1), (5, 1, 0), (5, 2, 0), (0, 0, 1)))]
                   + [overlay(entries, latch=0), overlay(entries, option=0),
                      overlay(entries, active=0), overlay(entries, inhibit=1)],
        "numbers": [number(value, divisor, assist, mode)
                    for (value, divisor), assist, mode in product(
                        ((300, 100), (1400, 100), (15, 10), (25, 10)), (0, 1), (0, 1))],
        "publication": [publish(*args) for args in product(
            ROWS, ("different", "equal", "force", "global"), (0, 1))]
                       + [publish(0x30, "equal", 1, flags_read=1)],
        "child": [widget(*args) for args in product((0, 1), (0, 0xAAA, 0xAAB, 0xF9A), (0, 1))],
        "paint": [paint(*args) for args in product((0, 0x20), (0, 1))],
    }
    windows = {name: [hex(start), hex(end), sha256(image_region(name, start, end).data).hexdigest()]
               for name, (start, end) in WINDOWS.items()}
    return dict(base=hex(BASE), firmware_sha256=MAIN_SHA256, engine_sha256=ENGINE_HASH,
                windows=windows, cases=cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Compare the saved report read-only")
    args = parser.parse_args()
    result = report()
    encoded = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.compare:
        require(REPORT.read_bytes() == encoded.encode(), "rendering report mismatch")
        print(sum(map(len, result["cases"].values())), "bounded rendering cases matched.")
    else:
        sys.stdout.write(encoded)


if __name__ == "__main__":
    main()
