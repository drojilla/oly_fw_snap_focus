"""Bounded stock PEN-F E122 3101 lock and language experiments. Read only."""

import argparse
from itertools import product
import json
from pathlib import Path
from struct import pack, unpack_from
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from coexistence_stock import probe as stock
from check_focus_display import label
from penf_emulator import IMAGE, Region, image_region
from stock_inputs import require
from stock_release import AFL, SHOOTING, shooting
from stock_mode import setup
from languages import inventory, language_cases, LANGUAGE_WINDOWS

AEL, GET, LOG = stock.AEL, stock.GET, stock.LOG
EVENT = 0x1000000
REGISTRY = 0x619A8D24
DIRECT, SECOND, TARGET, OTHER = 0x60BA4EA3, 0x60BA5298, 0x60BADC80, 0x60BAFBF1
# Logical presses. The selector and key tables below independently check each ID.
KEYS = {
    0x5C: 47, 0x60: 571, 0x50: 48, 0x68: 49, 0x80: 573, 0x94: 56,
    0x6C: 49, 0x70: 571, 0x74: 571, 0xFC: None,
    0x34: 50, 0x38: 51, 0x3C: 52, 0x40: 53,
    0x78: 572, 0x7C: 572, 0x8C: 54, 0x90: 55,
}
ARROWS = {50, 51, 52, 53}
FORCED = ARROWS | {54, 55, 572}
CODE = {
    "original edge": (0x60B98C81, 0x60B98C8B),
    "repeat": (0x60B98B09, 0x60B98B89),
    "clear and helpers": (0x60B9BADE, 0x60B9BC27),
    "after lock": (0x60B9BEE0, 0x60B9BEEA),
    "lock flag": (0x60B9E5FF, 0x60B9E608),
    "setting 44": (0x60BA031B, 0x60BA032D),
    "press and release": (DIRECT, 0x60BA53E3),
    "held": (0x60BA54F4, 0x60BA5650),
    "mark": (0x60BA5BEC, 0x60BA5C0D),
    "lock state": (0x60BA5F69, 0x60BA634F),
    "preview": (0x60BA7C60, 0x60BA7D04),
    "target": (TARGET, 0x60BADD33), "other": (OTHER, 0x60BAFC54),
    "reset": (0x60B96AEB, 0x60B96B07),
}
DATA = {
    "clear actions": (0x60DA5658, 0x60DA5680),
    "clear indexes": (0x60DA5E4C, 0x60DA5E60),
    "clear rows": (0x60DA5FC0, 0x60DA6314),
    "dispatch": (0x60DAAD7C, 0x60DAB074),
    "preview query": (0x609A4B78, 0x609A4B7C),
}
EXTRA = {
    "UI raw": (0x609B50AC, 0x609B54DC), "UI names": (0x6095ABA8, 0x6095B1F8),
    "controls": (0x60959200, 0x6095A420),
    "ordinary rows": (0x60DB3894, 0x60DB38B4), "second rows": (0x60DB3D44, 0x60DB3D64),
    "target row": (0x60DB6A74, 0x60DB6A94), "other row": (0x60DB4484, 0x60DB4494),
    "action labels": (0x60DA0310, 0x60DA0320),
    "prepare send": (0x606F1117, 0x606F113E), "sender": (0x606F11D6, 0x606F11E3),
    "sender table": (0x6097F524, 0x6097F548), "service flags": (0x606B74B2, 0x606B74FB),
    "lock labels": (0x60DAB088, 0x60DAB115), "target label": (0x60DAE1E0, 0x60DAE1F4),
    "eligibility": (0x60B9C0C5, 0x60B9C1D5), "third caller": (0x60BA53E3, 0x60BA5464),
    "held diagnostics": (0x60BA56D3, 0x60BA56EF),
}
SHARED = ("base event", "parent event", "key payload", "assignment", "arrow",
          "key index", "original", "assignment tables",
          "keys", "system callback", "logical events", "original keys", "forward", "original payload",
          "focus tuples", "lock tuples", "focus outputs", "lock outputs", "conversions",
          "focus getters", "lock services", "AEL wrapper", "AFL wrapper", "lock constructors")


def windows():
    selected = {k: stock.WINDOWS[k] for k in SHARED}
    selected.update(CODE | DATA | EXTRA | LANGUAGE_WINDOWS)
    for region in stock.services():
        if stock.BASE <= region.address < stock.BASE + len(stock.firmware()):
            selected[region.name] = (region.address, region.address + len(region.data))
    return [dict(name=name, start=hex(a), end=hex(b),
                 sha256=stock.digest(image_region(name, a, b).data))
            for name, (a, b) in selected.items()]


def key_info(logical):
    setting = KEYS[logical]
    row = stock.application(logical)
    key = int(row.get("forward", row)["payload" if "forward" in row else "event"], 16)
    raw = [value for value, code in (stock.read(a, "2I") for a in range(0x609B50AC, 0x609B54DC, 8))
           if code == logical]
    code, pointer = stock.read(0x6095AF80 + 8 * (logical - 0xAF), "2I")
    require(code == logical and len(raw) == int(logical != 0x70), logical)
    pairs = [stock.read(0x60DA1E78 + 20 * i, "3I") for i in range(120)]
    index, = [idx for event, idx, edge in pairs if event == key and edge == 0]
    require((key + 1, index, 1) in pairs, "Release event")
    if setting is None:
        require(stock.read(0x60DA0CB8, "4I") == (key, 7, key + 1, 7), "Fixed action")
    else:
        selectors = [stock.read(0x60DA0CD8 + 12 * i, "3I") for i in range(17)]
        require((index, setting, int(setting not in ARROWS)) in selectors, "Key selector")
    return dict(setting=setting, key=hex(key), raw=list(map(hex, raw)), logical_name=label(pointer)[9:-4],
                forced=setting in FORCED, callback=row)


def context(info, *, release=False, held=bytes(96), remap=0):
    key = int(info["key"], 16) + release
    event, payload, source = ((key, 0, 0xB000000) if info["setting"] in ARROWS
                              else (EVENT + 46 + release, key, 1))
    return [
        *stock.services(), *stock.regions("key payload|assignment|arrow|key index|original",
                                         "assignment tables|keys"),
        *(image_region(name, a, b) for name, (a, b) in CODE.items()),
        *(image_region(name, a, b, "r") for name, (a, b) in DATA.items()),
        stock.ram("input", stock.MESSAGE, pack("<3I", event, payload, source).ljust(128, b"\0")),
        stock.ram("object", stock.OBJ, bytes(128)),
        stock.ram("remap", 0x6160A854, stock.word(remap)),
        stock.ram("registry", REGISTRY, held),
        Region("repeat state", 0x6160A898, stock.word(0)),
        stock.ram("lock", 0x619A8C94, stock.word(0)),
        stock.ram("state", 0x619A8C40, stock.word(0)),
        stock.ram("toggle", 0x6160AA04, stock.word(0)),
        stock.ram("clear keys", 0x619A8DC4, bytes(8)),
        stock.ram("other flag", 0x619A8C08, stock.word(0)),
    ]


def lookup(info, value=2247, mode44=0):
    calls = [(0x60B9626B, 0x60B967F8, None, 0)]
    setting = info["setting"]
    if setting is None:
        return calls
    special = {48: (0x60B96399, 0x60B963C6, 0x60B963F3), 49: (0x60B96420, 0x60B9644A)}
    calls.extend((site, GET, 535, 0) for site in special.get(setting, ()))
    calls.append((0x60B96472, GET, setting, value))
    if setting not in ARROWS:
        calls.append((0x60BA031E, GET, 44, mode44))
    return calls


def classifier(profile, toggle=0):
    calls = [(0x60BA6191, stock.DETAIL, 25, 1), (0x60BA61CE, GET, 68, profile)]
    if profile != 2:
        calls.append((0x60BA61E4, GET, 2113, toggle))
    return calls


def clear(afl):
    # Execute both clear lists with repeat and preview idle. Omit only diagnostics
    # and the preview mode query. Each dispatcher call has a checked return link.
    calls = [(pc, LOG, None, 0) for pc in
             (0x60B9BAF9, 0x60B9BB0C, 0x60B9BB1F, 0x60B962AB, 0x60B962B6, 0x60B9BB3E)]
    calls += [(0x60B9BB78, LOG, None, 0)] * 2
    if afl:
        calls += [(0x60BA7CF3, GET, 679, 0), (0x60B9BB78, LOG, None, 0)]
    calls.extend((pc, LOG, None, 0) for pc in (0x60B9BB94, 0x60B9BBA7, 0x60B9BBBA))
    return calls


def press_frame(info, profile, *, handler=DIRECT, result=0, guard=1, toggle=0, latched=0,
                remap=0, mode44=0, value=2247, registry=bytes(96)):
    """Run through the shooting call and return the complete held-key array."""
    forced_ae = mode44 == 1
    action = 8 if forced_ae else 9 if remap else 7
    afl = action == 9 or (action == 7 and profile == 2)
    latch = not afl and (toggle or forced_ae)
    key = int(info["key"], 16)
    resolve = lookup(info, value, mode44)
    classify = classifier(profile, toggle) if action == 7 else []
    direct = handler == DIRECT
    calls = resolve + [(0x60BA4F67 if direct else 0x60BA52BB, 0x60B9A414, action, 1),
                       (0x60BA4F77 if direct else 0x60BA52CB, 0x60B98BC7, key, 1)]
    if direct and action == 7:
        calls.append((0x60BA4F9B, 0x60B9F829, None, 0))
    calls += classify
    if afl:
        calls.append((0x60BA60A3 if direct or action == 7 else 0x60BA60E8,
                      0x60B9C0C5, None, guard))
    if latch:
        calls += [(0x60BA5FAF, 0x607359EF, 1106, 0), (0x60BA5FC3, 0x607359EF, 1105, 0),
                  *stock.receiver(0x60BB90F7), (0x60BA5FD8, 0x6073AAC5, None, 0),
                  *stock.receiver(0x60BB90F7), (0x60BA6038, 0x607375FC, None, latched),
                  (0x60BA633E, LOG, None, 0)]
    elif guard:
        calls += clear(afl)
    if guard:
        calls += stock.receiver(0x60BB90F7)
        site = 0x60BA628D if afl else 0x60BA6250 if latched else 0x60BA620C
        calls += [(site, AFL if afl else AEL, 1 - latched, result),
                  (0x60BA629D if afl else 0x60BA625F if latched else 0x60BA621C,
                   stock.VALUE_LOG, result, 0)]
        if not result:
            if not latched:
                calls += resolve + classify
            calls.append((0x60BA557E if not latched else 0x60BA55A1, 0x60BA56D3, None, 0))
        if latch and latched:
            calls.append((0x60BA606B, 0x60B9F3B8, None, 0))
        if not afl or (not result and (direct or action == 7)):
            calls.append((0x60BA5BF8, LOG, None, 0))
        if latch:
            calls += clear(False) + [(0x60BA55A1, 0x60BA56D3, 0, 0)]
    end = 0x60BA4FB5 if direct else 0x60BA5305
    row, _, run = stock.path(handler, (end,), context(info, remap=remap, held=registry), calls)
    held = stock.capture(run, "registry")
    slot = (2 if afl else 1) if guard and not result and not latch else None
    expected = bytearray(96)
    if slot:
        expected[slot*8:slot*8+8] = pack("<2I", action, key)
    require(held == expected, "Unexpected held key")
    request = ("AFL" if afl else "AEL") + str(1 - latched) if guard else None
    row.update(handler=hex(handler), action=action, request=request, slot=slot, result=result if guard else None)
    if action == 7:
        row["profile"] = profile
    if mode44:
        row["mode44"] = mode44
    if not guard:
        row["guard"] = guard
    if latch:
        row.update(toggle=toggle, latched=latched)
    if remap:
        row["remapped_from"] = value
    return row, held


def press(info, profile, **options):
    """Test the recorded press on a fresh release stack."""
    row, held = press_frame(info, profile, **options)
    handler = int(row["handler"], 16)
    slot = row["slot"]
    afl = row["action"] == 9 or (row["action"] == 7 and profile == 2)
    resolve = lookup(info, options.get("value", 2247), row.get("mode44", 0))
    classify = classifier(profile, row.get("toggle", 0)) if row["action"] == 7 else []
    if handler == DIRECT and slot and row["action"] == 7 and profile in (0, 2):
        changed = 2 - profile
        row["changed_release"] = dict(profile=changed, **release(
            info, held, resolve, classifier(changed), handler, not afl, slot, changed=True))
    row["release"] = release(info, held, resolve, classify, handler, afl, slot)
    return row


def release(info, held, resolve, classify, handler, afl, slot, *, changed=False):
    direct = handler == DIRECT
    start, early, end = ((0x60BA51D7, 0x60BA51FE, 0x60BA5295) if direct
                         else (0x60BA5364, 0x60BA5388, 0x60BA53E0))
    calls = list(resolve)
    if slot:
        if not direct or info["setting"] in ARROWS:
            calls.append((0x60BA520F if direct else 0x60BA538C, 0x60B98BC7,
                          int(info["key"], 16) + 1, 1))
        calls += classify + stock.receiver(0x60BB90F7)
        calls += [(0x60BA62D0 if afl else 0x60BA6250, AFL if afl else AEL, 0, 0),
                  (0x60BA62DF if afl else 0x60BA625F, stock.VALUE_LOG, 0, 0),
                  (0x60BA55A1, 0x60BA56D3, 0, 0), (0x60BA613B, 0x60B9F3B8, None, 0)]
    row, _, run = stock.path(start, (end if slot else early,),
                             context(info, release=True, held=held, remap=int(afl and not classify)),
                             calls, limit=12000)
    require(stock.capture(run, "registry") == (held if changed else bytes(96)), "Release registry")
    return dict(request=("AFL0" if afl else "AEL0") if slot else None,
                remaining_slot=slot if changed else None, **row)



def alternate(info, handler, profile, value=2247):
    """Two handlers bypass the ordinary guard and clear services."""
    remap = handler == TARGET and info["setting"] not in ARROWS | {None}
    resolve = lookup(info, value)
    calls = []
    if handler == TARGET:
        calls += [(0x60BADCA6, LOG, None, 0), (0x60BA031E, GET, 44, 0)]
    calls += resolve
    if not remap:
        calls += classifier(profile)
    if handler == TARGET and (remap or profile != 2):
        calls += resolve
    request = remap or profile == 2
    if not request:
        end = 0x60BADD16 if handler == TARGET else 0x60BAFC51
    else:
        if handler == OTHER:
            calls.append((0x60B96AF6, LOG, None, 0))
        calls += stock.receiver(0x60BB90F7)
        end = AFL
    row, regs, run = stock.path(handler, (end,), context(info), calls)
    if request:
        require((regs["a0"], regs["d0"], regs["mdr"]) == (SHOOTING, 1, 0x60BA628F), "AFL(1)")
    flag, = unpack_from("<I", stock.capture(run, "remap"))
    require(flag == int(handler == TARGET), "Target AF remap")
    return dict(handler=hex(handler), value=None if info["setting"] is None else value, remap_flag=flag,
                profile=None if remap else profile, request="AFL1" if request else None, **row)


def assignments(logical, values):
    info = key_info(logical)
    rows = [press(info, profile, handler=handler)
            for handler, profile in product((DIRECT, SECOND), range(3))]
    rows += [press(info, 2, guard=0), press(info, 2, result=1), press(info, 0, result=1)]
    if not info["forced"]:
        rows += [press(info, 0, toggle=1, latched=i) for i in (0, 1)]
    setting = info["setting"]
    if setting in values:
        rows += [press(info, 2, mode44=1), press(info, 0, remap=1),
                 press(info, 0, remap=1, handler=SECOND)]
    extra = [alternate(info, OTHER, profile) for profile in (0, 2)]
    if setting in ARROWS | {None}:
        extra += [alternate(info, TARGET, profile) for profile in (0, 2)]
    else:
        extra += [alternate(info, TARGET, None, value) for value in values.get(setting, (2247,))]
    return dict(**info, ordinary=rows, alternate=extra)


def remapped_values():
    # Intersect the actual per-setting enumerations with the alternate action column.
    raw = (IMAGE.parent / "02_0106_42e00020.decoded.bin").read_bytes()[20710368:20710368+272896]
    n, offset, _, enum_base = unpack_from("<4I", raw)
    remaps = {value for value, _, alt in (stock.read(0x60DA0DA4 + i*12, "3I") for i in range(51))
              if alt == 69}
    result = {}
    for i in range(n):
        pos = offset + 72*i
        key, = unpack_from("<H", raw, pos)
        require(key not in {50, 52, 54, 55, 572}, "Unexpected selector in 0106")
        if key in stock.BUTTONS.values():
            start, count = unpack_from("<IH", raw, pos + 56)
            choices = {unpack_from("<I", raw, enum_base + start + 56*j)[0] for j in range(count)}
            require(choices.isdisjoint({46, 69}), "Direct AEL or AFL choice")
            if key in (47, 571):
                # Both Fn settings share an enumeration. Its null choice can
                # still map to AFL in the target-AF context.
                require((start, count) == (4816, 24), "Fn assignment choices")
                for index, value, name in ((0, 2247, b"MODE_AEL_AFL"), (23, 2000, b"MODE_INFO_NULL")):
                    p = enum_base + start + 56 * index
                    require(unpack_from("<I", raw, p) == (value,) and
                            raw[p+4:p+56].split(b"\0")[0] == name, "Fn assignment option")
            result[key] = sorted(choices & remaps)
    require(set(result) == set(stock.BUTTONS.values()), "Missing assignment")
    return result


def tables():
    stock.tables()
    for key_row, selector, event, index, setting in (
            (0x60DA2210, 0x60DA0CD8, 0x0100002E, 15, 47),
            (0x60DA2260, 0x60DA0CE4, 0x01000032, 16, 571)):
        require(stock.read(key_row, "2I") == (event, index), "Fn key index")
        require(stock.read(selector, "3I") == (index, setting, 1), "Fn setting selector")
    require(stock.read(0x60DA0DA4, "3I") == (2000, 0, 69), "Fn null action and target remap")
    for i, (setting, action, name) in enumerate(((2247, 7, "AEL_AFL"), (46, 8, "AEL"), (69, 9, "AFL"))):
        code, kind, ptr = stock.read(0x60DA08C8 + 12*i, "3I")
        require((code, kind, label(ptr)) == (action, 2, name), "Lock action name")
        require(stock.read(0x60DA0DB0 + 12*i, "3I") == (setting, action, 69), "Action lookup")
    for pc, key, handler in ((0x60DB3894, 46, DIRECT), (0x60DB38A4, 47, 0x60BA51D7),
                             (0x60DB3D44, 46, SECOND), (0x60DB3D54, 47, 0x60BA5364),
                             (0x60DB6A74, 46, TARGET), (0x60DB4484, 46, OTHER)):
        require(stock.read(pc, "4I")[::3] == (EVENT + key, handler), "Handler row")
    require(stock.read(0x60DA620C, "6I") == (8, 0x60DA5E4C, 2, 9, 0x60DA5E54, 3)
            and stock.read(0x60DA5E4C, "5I") == (0, 1, 0, 1, 4), "Clear lists")
    require(stock.read(0x609A4904) == (AFL,), "Shooting AFL slot")


def operation(afl, argument):
    """Check the ordinary allocation branch up to send. Omit delivery and the sender token."""
    wrapper, op, service = (AFL, 0x606DABF5, 0x2012B) if afl else (AEL, 0x606DAB2D, 0x2012D)
    log = stock.FRAME_LOG
    calls = [(wrapper + 21, 0x606BC2C2, service, 0), (wrapper + 34, log, 3, 0),
             (wrapper + 41, 0x606B951B, None, 0), (wrapper + 61, 0x606B970E, service, 0),
             (wrapper + 69, 0x60736D9F, None, 0)]
    prefix, regs, _ = stock.path(wrapper, (op,), stock.regions("AEL wrapper|AFL wrapper"),
                                 calls, a0=SHOOTING, d0=argument)
    require(regs["d0"] == argument and regs["mdr"] == wrapper + 82, "Shooting wrapper")
    # Independent operation object. Seed the opposite state to exercise both edges.
    memory = [*stock.regions("lock services|base event|parent event|lock constructors"),
              *(image_region(k, *EXTRA[k]) for k in ("prepare send", "sender", "service flags")),
              image_region("sender table", *EXTRA["sender table"], "r"),
              stock.ram("operation", stock.OBJ, bytes(8) + stock.word(1 - argument)),
              stock.ram("event", stock.MESSAGE, bytes(36)),
              stock.ram("flags", 0x61600A94, bytes(12))]
    if afl:
        calls = [(0x606DAC03, log, 0, 0), (0x606DAC62, log, 0, 0),
                 (0x606DAC69, 0x606B6C74, None, 0), (0x606DAC73, 0x606B6C0B, 6, 0),
                 (0x606DACED, 0x606B6C0B, 5, 0), (0x606DAD4A, 0x606B7154, None, 0),
                 (0x606B74C6, 0x606B4D9E, 5, 0), (0x606B74CB, 0x606B4D81, None, 0),
                 (0x606B74DC, 0x606B4D9E, 5, 0), (0x606B74E1, 0x606B4D91, None, 0),
                 (0x606B74F3, log, 0, 0)]
    else:
        calls = [(0x606DAB39, log, 0, 0), (0x606DAB46, 0x606B7154, None, 0)]
    allocation, regs, run = stock.path(op, (0x60950A6E,), memory, calls, d0=argument)
    require((regs["d0"], regs["mdr"]) == (36, 0x606DAD8C if afl else 0x606DAB76),
            "Event allocation")
    require(stock.capture(run, "flags") == pack("<3I", 0, int(afl), 0)
            and stock.capture(run, "operation")[8:] == stock.word(argument if afl else 1 - argument),
            "Pre-send state")
    memory.append(stock.ram("stack", stock.SP - 1024, bytes(1152)))
    runs = []
    for address, stop, ret in ((stock.MESSAGE, 0x606F1362, 0x606F11E0),
                               (0, 0x606F11E8, 0x606DADAD if afl else 0x606DAB97)):
        size = 0 if runs else 4
        require(regs["sp"] + size == run["before_last_instruction"]["sp"], "Omitted frame")
        memory = stock.saved(memory, run)
        resume = dict(regs, pc=regs["mdr"], a0=address, sp=regs["sp"] + size)
        run = stock.execute(memory, resume, stop, limit=200, breakpoints=stock.WIRE)
        regs = run["registers"]
        require(not run["fault"] and (regs["pc"], regs["mdr"]) == (stop, ret), "Send boundary")
        runs.append(run)
    event = stock.capture(run, "event")
    kind, = unpack_from("<H", event, 4)
    state, = unpack_from("<I", event, 32)
    require((kind, state, regs["a1"]) == (0x4028 + afl, 1 - argument, stock.MESSAGE), "Lock event")
    return dict(wrapper=hex(wrapper), operation=hex(op), argument=argument, kind=hex(kind),
                event_value=state, prefix=prefix, allocation=allocation,
                send=dict(boundary=hex(regs["pc"]), **stock.observed(runs)))


def invalid_profile(profile):
    # The classifier compares with exactly 2. A non-AFL outcome cannot validate bad input.
    row, regs, _ = stock.path(0x60BA618E, (0x60BA61F2,), [image_region("lock state", *CODE["lock state"])],
                              classifier(profile))
    require(regs["d0"] == 2, "Unexpected out-of-range lock class")
    return dict(profile=profile, lock_class=regs["d0"], **row)


def report():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    stock.verify_engine()
    stock.firmware()
    schema = stock.schema()
    tables()
    langs = inventory()
    values = remapped_values()
    return dict(stock_sha256=stock.STOCK, firmware_sha256=stock.MAIN_SHA256,
                engine_sha256=stock.ENGINE_SHA256, resource_image_sha256=stock.RESOURCE,
                schema=schema, windows=windows(), remapped_values=values,
                service_inputs=[setup()[1]["inputs_sha256"], shooting()[1]],
                languages=langs, menu=language_cases(langs),
                operations=[operation(*case) for case in product((False, True), (0, 1))],
                invalid=[invalid_profile(i) for i in (3, 255)],
                assignments=[assignments(k, values) for k in KEYS])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Compare without updating the report")
    args = parser.parse_args()
    if args.compare:
        baseline = (HERE / "evidence.json").read_bytes()
        stock.verify_preimages(stock.firmware(), json.loads(baseline)["windows"])
    output = json.dumps(report(), indent=2, sort_keys=True) + "\n"
    if args.compare:
        require(output.encode() == baseline, "Lock or language evidence changed")
        print("Lock and language evidence matches byte for byte.")
    else:
        sys.stdout.write(output)


if __name__ == "__main__":
    main()
