"""Strict offline PEN-F E122 3101 coexistence experiments. No hardware model."""

import argparse
from itertools import product
import json
from pathlib import Path
from struct import iter_unpack, pack, pack_into, unpack_from
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from evidence import BASE, ENGINE_SHA256, MAIN_SHA256, STOCK, digest, firmware, verify_engine
from check_focus_landmarks import verify_preimages
from check_focus_status import capture, evidence, word
from check_focus_transport import saved
from penf_color_controls_probe import ACTIVE, BANKS, LIVE, WORDS
from penf_emulator import IMAGE, Region, call_function, execute, image_region
from stock_inputs import require
from stock_mode import MODE_OBJECT, SWITCH_OBJECT, setup
from stock_release import AFL, CTRL, FLAG, SHOOTING, SLOT, shooting

RESOURCE = "be3c04d34297eeeb1ad84d8e186d8549e131080a65889e9ebbade77b6fcc078d"
# Synthetic addresses, unrelated to camera storage.
OBJ, MESSAGE, SP, CELLS = 0x19001000, 0x19002000, 0x19010000, 0x19020000
SEQ = 0x609F7350
GET, DETAIL = 0x60B9C98E, 0x60B9C9E1
AEL, CHANGE, SLEEP, WAKE = 0x60737728, 0x607356C0, 0x606F6338, 0x606F63F4
LOG, VALUE_LOG, FRAME_LOG = 0x60BB8205, 0x60BB821A, 0x606B49C5
WIRE = (0x6017BB6F, 0x6017BC8B, 0x6015C32B, 0x60170D7A, 0x6017202E, 0x60172268, 0x60175F48)
WINDOWS = {
    "assignment": (0x60B961B6, 0x60B964CC), "arrow": (0x60B967AB, 0x60B967D2),
    "key index": (0x60B98EE3, 0x60B98EFF), "key payload": (0x60B99139, 0x60B9916F),
    "direct": (0x60BA4EA3, 0x60BA4FB8), "locks": (0x60BA5F69, 0x60BA62D2),
    "assignment tables": (0x60DA0874, 0x60DA1008), "keys": (0x60DA1E78, 0x60DA27D8),
    "jump": (0x60DAAD7C, 0x60DAAD7C + 96 * 4),
    "still": (0x60BAFFBA, 0x60BAFFEC), "full": (0x60BA4D2A, 0x60BA4D4C),
    "remember": (0x60B9E536, 0x60B9E553), "start release": (0x60B9E1A1, 0x60B9E2B8),
    "end release": (0x60B9E2FC, 0x60B9E396), "unlock": (0x60BA88CA, 0x60BA88CF),
    "current substate": (0x60817E03, 0x60817E0C), "precedence": (0x60835CAC, 0x60835E9A),
    "take transition": (0x60828A25, 0x60828B7C), "bits": (0x60828C09, 0x60828C57),
    "take enable": (0x60835874, 0x608358CF), "sequence table": (SEQ, SEQ + 0x11D0),
    "shooting flags": (0x608144DE, 0x60814527), "focus class": (0x6082BB64, 0x6082BBC8),
    "notify predicate": (0x6082BC9C, 0x6082BCDC), "callback mask": (0x6082C768, 0x6082C797),
    "start focus": (0x6082EAED, 0x6082EB6F), "still caller": (0x60815532, 0x6081553A),
    "movie caller": (0x6082DB24, 0x6082DB2A), "priority": (0x6082CD09, 0x6082CD74),
    "movie gate": (0x6082D828, 0x6082D86B), "movie UI": (0x60BAD41E, 0x60BAD54C),
    "sleep": (0x60BB0FFD, 0x60BB1060), "play": (0x60BA3023, 0x60BA3115),
    "exit play": (0x60BB2B37, 0x60BB2BBC), "display state": (0x60B9752B, 0x60B9753E),
    "display": (0x60B9876C, 0x60B987F0), "direct Myset": (0x60BA6B63, 0x60BA6C3B),
    "mode select": (0x602B9FCE, 0x602BA24D), "dial map": (0x601EB5AC, 0x601EB636),
    "dial": (0x602BD5F0, 0x602BD8A7), "temporary": (0x602BDA17, 0x602BDAA5),
    "temporary staging": (0x602BCD16, 0x602BCD94), "reset": (0x602BF2BF, 0x602BF2C9),
    "dial masks": (0x602C28E6, 0x602C2933), "defaults": (0x603A3CE0, 0x603B445C),
    "preset": (0x602C6232, 0x602C628C), "base filter": (0x602C5D4A, 0x602C5DAF),
    "bank class": (0x602BC29F, 0x602BC2B8), "apply filter": (0x602C5E7B, 0x602C5F5D),
    "filters": (0x603B445C, 0x603C8BA6), "lists": (0x603CB3DC, 0x603CC13A),
    "mode access": (0x602F024A, 0x602F0FAD), "mapping": (0x603FA158, 0x603FB540),
    "scalar get": (0x600750EE, 0x60075110), "scalar read": (0x60075543, 0x6007558B),
    "scalar set": (0x600751C5, 0x60075238), "alias": (0x6007DD80, 0x6007DDC4),
    "lock selection": (0x602C317A, 0x602C320C), "dispatch": (0x602BC3CA, 0x602BC413),
    "accessors": (0x6037D500, 0x6037D538), "conversions": (0x603E0148, 0x603E024C),
    "scalar address": (0x60073625, 0x6007363B), "mask": (0x6009638C, 0x60096390),
    "shift flag": (0x60180855, 0x6018085F), "shift word": (0x6017CAD6, 0x6017CAE1),
    "shift log": (0x60182564, 0x60182592), "reset option": (0x60155F48, 0x60155F95),
    "lens split": (0x60155FCC, 0x60156160),
    "extra flags": (0x60814527, 0x60814570),
    "base event": (0x6094EF8E, 0x6094EFAD), "parent event": (0x606B8B1C, 0x606B8B3A),
    "lock constructors": (0x606BF9BE, 0x606BFA1C), "release constructor": (0x606BFC85, 0x606BFCD6),
    "lock types": (0x60966790, 0x609667E4), "release type": (0x60966C58, 0x60966C64),
    "match AEL": (0x60808A9A, 0x60808AA8), "match AFL": (0x60808BCF, 0x60808BE0),
    "match release": (0x607E99E9, 0x607E99F6),
    "lock services": (0x606DAB2D, 0x606DADDA), "release service": (0x606D34AA, 0x606D36BF),
    "AEL wrapper": (0x60737728, 0x60737794), "AFL wrapper": (0x60737115, 0x60737181),
    "release wrapper": (0x607383C7, 0x6073845D),
    "system callback": (0x60BB6521, 0x60BB668A), "logical events": (0x60DC3B04, 0x60DC428C),
    "original": (0x60B99272, 0x60B9930C), "key state": (0x60B98C5B, 0x60B98C81),
    "original keys": (0x60DA27D8, 0x60DA286C), "forward": (0x60B990D4, 0x60B99139),
    "original payload": (0x60B991CF, 0x60B99212), "mode flag": (0x60B9C71E, 0x60B9C729),
    "mode event": (0x60B9C7FD, 0x60B9C81E), "dial flag": (0x60B9C891, 0x60B9C89A),
    "jog handler": (0x60BA2975, 0x60BA29A0), "jog": (0x60B98C10, 0x60B98C5B),
    "mode event row": (0x60DAF5B0, 0x60DAF5C0), "jog event row": (0x60DB38F4, 0x60DB3904),
    "original row": (0x60DB13C0, 0x60DB13D0),
    # Additional static anchors. These windows grant no execution by themselves.
    "focus tuples": (0x603D0638, 0x603D09F8), "lock tuples": (0x603D5438, 0x603D56B8),
    "focus outputs": (0x603CCAD0, 0x603CCB0C), "lock outputs": (0x603CCFB0, 0x603CCFD8),
    "still events": (0x60DB3804, 0x60DB38A4), "full A": (0x60DB3240, 0x60DB3250),
    "full B": (0x60DB7A88, 0x60DB7A98), "sleep events": (0x60DAFC38, 0x60DAFC68),
    "sequence start": (0x60815490, 0x60815532), "movie record": (0x6082DB00, 0x6082DB24),
    "take request": (0x6082FBA0, 0x6082FD80), "mode callbacks": (0x602BD508, 0x602BD5F0),
    "sleep sender": (0x6016680E, 0x60166876), "sleep receiver": (0x60155DD4, 0x60155F48),
    "state targets": (0x60DA9490, 0x60DA94F0), "display callers": (0x60B97188, 0x60B971C9),
    "focus getters": (0x60B9C98E, 0x60B9CA23), "setting table": (0x609A4660, 0x609A46D0),
    "shooting table": (0x609A48B8, 0x609A49A0), "common table": (0x609821A0, 0x609822A8),
}


def read(address, fmt="I"):
    return unpack_from("<" + fmt, firmware(), address - BASE)


def regions(code="", data=""):
    return [image_region(k, *WINDOWS[k], access) for keys, access in ((code, "rx"), (data, "r"))
            for k in keys.split("|") if k]


def ram(name, address, data):
    return Region(name, address, data, "rw", True)


def observed(runs):
    return dict(inputs_sha256=evidence(*runs)["inputs_sha256"],
                instructions=sum(r["completed"] for r in runs))


def path(start, ends, memory, models=(), *, limit=2000, **registers):
    """Run through a fixed sequence of omitted calls. Check site, target and ABI."""
    regs = dict(pc=start, sp=SP, a0=OBJ, a1=MESSAGE)
    regs.update(registers)
    memory = [*memory, ram("stack", SP - 1024, bytes(1152))]
    runs = []
    for site, target, arg, value in models:
        result = execute(memory, regs, target, limit=limit, breakpoints=(*ends, *WIRE))
        out = result["registers"]
        require(not result["fault"] and out["pc"] == target, (hex(site), hex(out["pc"]), result["fault"]))
        op, = read(site, "B")
        size = {0xCD: 5, 0xDD: 7, 0xF0: 2}[op]
        ret = site + size
        frame = 0 if size == 2 else read(ret - 1, "B")[0]
        require(out["mdr"] == ret and result["before_last_instruction"]["pc"] == site
                and out["sp"] + frame == result["before_last_instruction"]["sp"], hex(site))
        require(arg is None or out["d0"] == arg, (hex(site), arg, out["d0"]))
        runs.append(result)
        memory = saved(memory, result)
        regs = dict(out, sp=out["sp"] + frame, pc=ret, d0=value)
    result = execute(memory, regs, ends[0], limit=limit, breakpoints=(*ends[1:], *WIRE))
    out = result["registers"]
    require(not result["fault"] and out["pc"] in ends, (hex(start), hex(out["pc"]), result["fault"]))
    runs.append(result)
    return dict(boundary=hex(out["pc"]), **observed(runs)), out, result


def services():
    """Use constructor outputs and singleton pointers from the existing SF-017 probes."""
    mode, _ = setup()
    release, _ = shooting()
    addresses = (SWITCH_OBJECT, MODE_OBJECT, SHOOTING, 0x61602694, 0x61602868, 0x6160286C)
    shared = [r for r in mode + release if r.address in addresses]
    require(len(shared) == 6, "Service receiver fixtures")
    for pc, end in ((0x606F5D80, 0x606F5DE0), (0x607355E9, 0x60735649),
                    (0x607369EA, 0x60736A4A), (0x60BB8FA0, 0x60BB8FBC),
                    (0x60BB90D4, 0x60BB910C)):
        shared.append(image_region(hex(pc), pc, end))
    for base, size in ((0x609821A0, 0x108), (0x609A4660, 0x70), (0x609A48B8, 0xE8)):
        shared.append(image_region(hex(base), base, base + size, "r"))
    return shared


def receiver(site):
    # The helper's first two calls are diagnostics. Its last call resolves the singleton.
    return [(site, LOG, None, 0), (site + 6, 0x60BB85F6, None, 0)]


def application(logical):
    """The callback, then one selected application handler on a new stack."""
    mem = regions("system callback|original|key state", "logical events|keys|original keys")
    calls = [(0x60BB6537, VALUE_LOG, logical, 0), (0x60BB667B, 0x60BB85B4, None, 0)]
    row, out, run = path(0x60BB6521, (0x60BB8E2D,), mem, calls, limit=5000, d1=logical, a1=0)
    event, payload, source = unpack_from("<3I", capture(run, "stack"), out["a1"] - SP + 1024)
    require(source == 0xB000000, "System event origin")
    row.update(logical=hex(logical), event=hex(event), payload=hex(payload))
    # Only the three initialized words cross this boundary.
    obj = ram("context", MESSAGE, pack("<3I", event, payload, source).ljust(128, b"\0"))
    if event == 0x100006F:
        mem = [obj, *regions("forward|original payload|key payload")]
        follow, _, run = path(0x60B990D4, (0x60B99136,), mem)
        forwarded = unpack_from("<3I", capture(run, "context"), 0x50)
        require(forwarded == (0x100002E, payload, 1), "Forwarded custom key")
        row["forward"] = dict(event=hex(forwarded[0]), payload=hex(forwarded[1]), **follow)
    elif event == 0x1010000:
        mem = [obj, *regions("mode flag|mode event|dial flag"),
               ram("changed", 0x619A8C54, word(0)), ram("pending", 0x6160A8F4, word(0))]
        follow, _, run = path(0x60B9C7FD, (0x60B9C81B,), mem)
        forwarded = unpack_from("<3I", capture(run, "context"), 0x50)
        require(forwarded == (0x900001E, 0, 1)
                and capture(run, "changed") == capture(run, "pending") == word(1), "Dial flags")
        row["forward"] = dict(event=hex(forwarded[0]), changed=1, pending=1, **follow)
    elif event == 0x1010001:
        mem = [obj, *services(), *regions("jog handler|key payload|jog|original", "original keys")]
        follow, regs, _ = path(0x60BA2975, (0x606F64C2,), mem, receiver(0x60BB8FA7))
        require((regs["a0"], regs["d0"]) == (SWITCH_OBJECT, logical - 0xAD), "Jog dial")
        row["jog"] = dict(argument=regs["d0"], **follow)
    return row


def assignments(key, setting, mode, lock, *, arrow=False):
    """Start at a still-state handler, with the key carried in an application record."""
    event = 0x0100002E if not arrow else key
    mem = regions("direct|key payload|assignment|arrow|key index|locks", "assignment tables|keys|jump")
    mem += [*services(), Region("input", MESSAGE, pack("<6I", event, 0 if arrow else key, 0xB000000 if arrow else 1, 0, 0, 0)),
            Region("context", OBJ, bytes(128)), Region("override", 0x6160A854, word(0))]
    calls = [(0x60B9626B, 0x60B967F8, None, 0)]
    selectors = {48: (0x60B96399, 0x60B963C6, 0x60B963F3), 49: (0x60B96420, 0x60B9644A)}
    calls.extend((site, GET, 535, 0) for site in selectors.get(setting, ()))
    calls.append((0x60B96472, GET, setting, 2247))
    if not arrow:
        calls.append((0x60B9647C, 0x60BA031B, None, 0))
    calls += [(0x60BA4F67, 0x60B9A414, 7, 1), (0x60BA4F77, 0x60B98BC7, key, 1),
              (0x60BA4F9B, 0x60B9F829, None, 0), (0x60BA6191, DETAIL, 25, mode),
              ({0: 0x60BA61A7, 1: 0x60BA61CE, 2: 0x60BA61B8}[mode], GET,
               {0: 66, 1: 68, 2: 67}[mode], lock)]
    afl = lock >= 2
    if afl:
        calls += [(0x60BA60A3, 0x60B9C0C5, None, 1), (0x60BA60B3, 0x60B9BADE, 9, 0)]
    else:
        calls += [(0x60BA61E4, GET, 2113, 0), (0x60BA608B, 0x60B9BADE, 8, 0)]
    calls += receiver(0x60BB90F7)
    row, out, _ = path(0x60BA4EA3, (AFL, AEL), mem, calls)
    require((out["pc"], out["d0"], out["a0"]) == (AFL if afl else AEL, 1, SHOOTING), row)
    return dict(key=hex(key), setting=setting, mode=mode, lock=lock, **row)


def scalar():
    return [*regions("scalar get|scalar read|scalar address|alias|scalar set", "mask"),
            Region("CPU", 0x8050, word(0))]


def current(values):
    mem = [*scalar(), *regions("mode access", "mapping"),
           Region("mapping option", 0xA1C5A69C, bytes(1))]
    for key, value in values.items():
        address = CELLS + 4 * key
        require(read(0x603FA158 + 4 * key, "HH")[1] == 0, "Expected index zero")
        mem += [Region(f"pointer {key}", 0xA1C58BB4 + 4 * key, word(address)),
                Region(f"value {key}", address, bytes([value]))]
    return mem


def focus_notice(movie, mode, lock, inhibit=0, saf_mf=0):
    """Test the StartFocus notification gate, separate from a motor command."""
    start, end = (0x6082DB24, 0x6082DB2A) if movie else (0x60815532, 0x6081553A)
    mem = regions("still caller|movie caller|start focus|callback mask|notify predicate|"
                  "shooting flags|focus class", "sequence table")
    mem += [*current({25: mode, 78: saf_mf}), Region("sequence", OBJ, word(SEQ)),
            Region("callback inhibit", 0x61604834, word(inhibit)),
            Region("shooting state", 0x61604838, word(0))]
    calls = [(0x6082C77D, FRAME_LOG, 0, 0)]
    if not inhibit:
        calls.append((0x6082BC9D, 0x6030697D, None, 1))
        if mode != 1:
            calls.append((0x6082BB82 if mode == 0 else 0x6082BB9F, 0x602B9F84,
                          66 if mode == 0 else 67, lock))
    row, out, _ = path(start, (end, 0x60950A6E), mem, calls, a2=OBJ)
    allocate = out["pc"] != end
    require(allocate == (not inhibit and mode != 1 and lock < 2), row)
    if allocate:
        require(out["d0"] == 28 and out["mdr"] == 0x6082EB1D, "StartFocus allocation")
    return dict(movie=movie, mode=mode, saf_mf=saf_mf, lock=lock, inhibit=inhibit, allocation=allocate, **row)


def movie_gate(mode, priority, bracket=0):
    mem = regions("priority|movie gate")
    mem += [*current({25: mode, 79: priority, 80: priority, 140: bracket}),
            Region("sequence", OBJ, bytes(0xE0))]
    calls = [(0x6082CD1A, 0x606B6C6B, None, 0)]
    passed = not bracket and (mode == 1 or priority == 1)
    if passed:
        calls.append((0x6082D843, 0x6082BD19, None, 0))
    row, out, _ = path(0x6082D828, (0x6082D832, 0x6082DB2D), mem, calls)
    require(out["pc"] == (0x6082DB2D if passed else 0x6082D832), row)
    return dict(mode=mode, priority=priority, bracket=bracket, **row)


def precedence(full, state, inhibit=0):
    """Separate precedenceEndWait frames. Do not model delivery between frames."""
    obj = bytearray(0x2F4)
    for offset, value in ((0, SEQ), (0xCC, inhibit), (0xE4, 1), (0x1C0, 0x400000),
                          (0x27C, OBJ), (0x2A8, OBJ)):
        pack_into("<I", obj, offset, value)
    mem = regions("current substate|precedence|take transition|bits|take enable|take request|"
                  "shooting flags|extra flags", "sequence table")
    mem += [ram("sequence", OBJ, bytes(obj)), Region("substate", 0x6160480C, word(state)),
            Region("shooting flags RAM", 0x61604838, bytes(8))]
    calls = []
    if full:
        start, stop = 0x60835E3E, 0x60835E97
        if state == 6 and not inhibit:
            calls = [(0x608358A8, 0x6082CE78, None, 1), (0x60835E88, 0x608366F6, 4, 0)]
            stop = 0x6082FBA0
        elif state == 6:
            calls = [(0x608358C2, 0x608366F6, 6, 0)]
    else:
        start, stop = 0x60835CF9, 0x60835EF8
        if state == 2:
            calls = [(0x60835D1D, 0x608366F6, 4, 0)]
            stop = 0x6082FBA0
    row, out, result = path(start, (stop,), mem, calls, d0=0)
    if stop == 0x6082FBA0:
        arg, = unpack_from("<I", capture(result, "stack"), out["a1"] - SP + 1024)
        require((out["a0"], out["d0"], arg) == (OBJ, 1, 2), "Take arguments")
        row["requested_state"] = out["d2"]
        require(out["d2"] == (1 if full else 6), "Transition target")
        # Repeat from the same entry with a successful modeled exclusive lock.
        calls += [(0x6082FBAE, 0x6082D75F, None, 0), (0x6082FBB8, 0x60838775, None, 0),
                  (0x6082FC15, 0x6079FDF2, 0, 0), (0x6082FC34, 0x6079FD9F, 0, 1),
                  (0x6082FC41, 0x606B7608, 1, 0), (0x6082FC9B, 0x608148B7, None, 0)]
        request, regs, _ = path(start, (0x6079D78C,), mem, calls, d0=0)
        require((regs["mdr"], regs["d0"], regs["d1"]) == (0x6082FCB3, 4095, 1), request)
        row["take_ready"] = request
    return dict(full=full, state=state, inhibit=inhibit, **row)


def messages():
    """Run isolated constructors and then hand only their output to type tests."""
    result = []
    for service, start, end, vtable, kind, site, stop in (
            (AEL, 0x606BF9BE, 0x606BF9D4, 0x60966790, 0x4028, 0x60808A9A, 0x60808AA8),
            (AFL, 0x606BF9ED, 0x606BFA03, 0x609667D8, 0x4029, 0x60808BCF, 0x60808E17),
            (CTRL, 0x606BFC85, 0x606BFCBD, 0x60966C58, 0x4039, 0x607E99E9, 0x607E99F6)):
        for arg in (0, 1):
            other = 1 - arg if service == CTRL else 0
            mem = regions("base event|parent event|lock constructors|release constructor")
            ctor, _, run = path(start, (end,), [*mem, ram("object", OBJ, bytes(64))], d0=arg, d1=other)
            data = capture(run, "object")
            require(unpack_from("<IH", data) == (vtable, kind)
                    and unpack_from("<II", data, 32) == (arg, other), ctor)
            mem = regions("match AEL|match AFL|match release|lock constructors|release constructor",
                          "lock types|release type")
            test, out, _ = path(site, (stop,), [*mem, Region("event", OBJ, data)], d2=0)
            require(out["d0"] == 1, "Event type match")
            result.append(dict(service=hex(service), argument=arg, other=other,
                               kind=hex(kind), constructor=ctor, match=test))
    return result


def shutter():
    rows = []
    for state in (0, 0x5A05, 0x5A06, 0x5A07):
        mem = [*regions("still"), Region("still state", MESSAGE, bytes(100) + word(state))]
        row, out, _ = path(0x60BAFFBA, (0x60BAB501, 0x60BAFFE9), mem,
                           [(0x60BAFFCC, LOG, None, 0)])
        require((out["pc"] == 0x60BAB501) == (state in (0x5A05, 0x5A07)), row)
        rows.append(dict(state=state, **row))
    for handler in (0x60BA4D2A, 0x60BA4D3B):
        mem = [*regions("full|remember"), ram("event", SLOT + 8, bytes(4))]
        result, _, run = path(handler, (handler + 14,), mem, [(0x60B9E543, VALUE_LOG, 0x1000004, 0)])
        event = capture(run, "event")
        require(event == word(0x1000004), "Second release event")
        for key in (0, 1):
            # Fresh frame, saved event only. Ordinary still branch, no movie key.
            mem = [*regions("start release"), *services(), Region("event", SLOT + 8, event)]
            calls = [(0x60B9E1A5, 0x60B9AED2, None, 0), (0x60B9E1B1, 0x60BA031B, None, 0),
                     (0x60B9E1F1, LOG, None, 0), (0x60B9E1F8, 0x60B9E64F, None, key),
                     *receiver(0x60BB8FA7), (0x60B9E254, 0x606F760A, None, 1),
                     (0x60B9E27D, VALUE_LOG, 1 - key, 0), (0x60B9E290, VALUE_LOG, 0, 0),
                     *receiver(0x60BB90F7)]
            row, out, _ = path(0x60B9E1A1, (CTRL,), mem, calls, d2=9, d3=0)
            require((out["a0"], out["d0"], out["d1"]) == (SHOOTING, 0, 1 - key), row)
            rows.append(dict(handler=hex(handler), event=hex(0x1000004), prefix=result,
                             key_check=key, take_picture=out["d1"], **row))
    return rows


def takeover(myset, release, flag):
    """Selected, registered Myset, or the ordinary startPlay branch."""
    mem = [*services(), *regions("direct Myset|play|end release|unlock|locks"),
           ram("release", SLOT, word(release) + word(123)), Region("flag", FLAG, word(flag)),
           Region("custom", 0x6160AA14, word(0))]
    if myset:
        calls = [(0x60BA6BAF, LOG, None, 0), *receiver(0x60BB90DB),
                 (0x60BA6BF8, 0x6073581D, myset - 3, 1)]
        start, stop = 0x60BA6B63, CHANGE
    else:
        calls = [(0x60BA3030, LOG, None, 0), (0x60BA3038, 0x60B9CB91, None, 0),
                 (0x60BA3069, 0x60B9C3C3, None, 0)]
        start, stop = 0x60BA3023, 0x60BA0BB8
    calls.append((0x60B9E30E, VALUE_LOG, release, 0))
    if release or flag:
        calls += receiver(0x60BB90F7)
        stop = CTRL if release else AFL
    elif myset:
        calls += [(0x60BA6C11, 0x60B9BADE, myset, 0), (0x60BA6C18, 0x60B9D618, None, 0),
                  (0x60BA6C21, 0x60BA296C, 1, 0), *receiver(0x60BB90DB)]
    else:
        calls += [(0x60BA307D, GET, 267, 0), (0x60BA30A6, 0x60B9DA6D, None, 0)]
    row, out, _ = path(start, (stop,), mem, calls, d0=myset)
    expected = 1 if release else 0 if flag else myset + 12 if myset else 24
    require(out["d0"] == expected, (hex(stop), out["d0"]))
    if stop in (CTRL, AFL):
        require((out["a0"], out["d1"]) == (SHOOTING, 1 - release), "Release arguments")
        row["d1"] = out["d1"]
    return dict(myset=myset, release=release, flag=flag, argument=out["d0"], **row)


def transitions():
    rows = []
    for start, stop, site in ((0x60BB0FFD, SLEEP, 0x60BB100B),
                              (0x60BB1025, WAKE, 0x60BB103A),
                              (0x60BAD522, AFL, 0x60BAD534)):
        mem = [*services(), *regions("sleep|movie UI|locks")]
        calls = [(site, LOG, None, 0), *receiver(0x60BB90F7 if stop == AFL else 0x60BB8FA7)]
        row, out, _ = path(start, (stop,), mem, calls)
        require(out["a0"] == (SHOOTING if stop == AFL else SWITCH_OBJECT), "Receiver")
        if stop == AFL:
            require(out["d0"] == 0, "Movie stop lock request")
            row["argument"] = out["d0"]
        rows.append(dict(start=hex(start), **row))
    for mode in (0, 1, 2, 3, 5):
        row, out, _ = path(0x60BAD41E, (0x60BA8F1B, 0x60BAB586), regions("movie UI"),
                           [(0x60BAD430, LOG, None, 0), (0x60BAD439, GET, 25, mode),
                            (0x60BAD441, 0x60B9F486, None, 0)])
        require((out["pc"] == 0x60BAB586) == (mode == 5), row)
        rows.append(dict(start=hex(0x60BAD41E), composite=mode, **row))
    for start, setting, toggle in ((0x60B9876C, 0x60B98797, 4), (0x60B987AE, 0x60B987D9, 8)):
        for old in (1, toggle):
            mem = [*regions("display|display state"), ram("previous", 0x619A8C00, word(0))]
            calls = [(start + 11, LOG, None, 0), (setting - 14, 0x60B971C9, None, 0),
                     (setting, GET, 42, old)]
            row, out, _ = path(start, (0x60B9C927,), mem, calls)
            require((out["d0"], out["d1"]) == (42, toggle if old == 1 else 1), row)
            rows.append(dict(start=hex(start), old=old, requested=out["d1"], **row))
    mem = [*regions("exit play"), Region("info", MESSAGE, word(0))]
    row, out, _ = path(0x60BB2B37, (0x60BA0BB8,), mem,
                       [(0x60BB2B9B, 0x60B985DA, 1, 0), (0x60BB2BAB, 0x60B98A08, 1, 0)],
                       a2=MESSAGE, a3=OBJ)
    require(out["d0"] == 19, "Play exit request")
    rows.append(dict(start=hex(0x60BB2B37), requested=out["d0"], **row))
    return rows


def lens_power(command, reset):
    """Separate lens task after allocation. No inferred connection to UI sleep."""
    mem = [*regions("reset option|lens split|shift flag|shift word|shift log"),
           Region("received", MESSAGE, pack("<IIH", 0, 0, command)),
           ram("request", OBJ, bytes(16)), ram("busy", 0x6184D6B2, bytes(1)),
           ram("enabled", 0x6184E488, bytes([1])), ram("state", 0x6184E338, bytes(2)),
           Region("debug", 0x6184E044, word(0))]
    row, _, result = path(0x60155F52, (0x60182592, 0x6015C224), mem,
                          [(0x60155F73, 0x600750EE, 0x8E11, reset)], a3=MESSAGE)
    callback, source, op, option = unpack_from("<4I", capture(result, "request"))
    require((callback, source, op, option) == (0x60155EED, MESSAGE, command, 0xFFFFFFFF * reset), row)
    require(row["boundary"] == hex(0x60182592 if command == 3 else 0x6015C224), row)
    require(capture(result, "state") == pack("<H", command == 3)
            and capture(result, "enabled") == bytes([command == 4])
            and capture(result, "busy") == bytes([command == 4]), row)
    return dict(command=command, reset=reset, option=option, **row)


KEYS = (25, 47, 48, 49, 56, 65, 66, 67, 68, 69, 78, 79, 80, 81, 98, 290, 291, 571, 573, 599,
        1043, 1152, 1153, 1154, 1155, 1244, 1247, 1248, 1251, 1252, 1253)
EXCLUDED = (81, 599, 1244)


def cells(data):
    return [unpack_from("<I", data, 4 * key)[0] for key in KEYS]


def bank(route, number):
    # The source bank and each of the two destination parts have distinct markers.
    stride = WORDS * 8
    target = number + (0 if route == "temporary" else 4)
    banks = bytearray(stride * 9)
    for index in range(9):
        for k, v in ((24, 4), (26, 4), (43, 4), (109, 0)):
            pack_into("<I", banks, stride * index + 4 * k, v)
        for part, key in product((0, 1), KEYS):
            pack_into("<I", banks, stride * index + 4 * (part * WORDS + key),
                      0x10000 * (index + 1) + part * 0x1000 + key)
    mem = current({26: 3, 41: 1, 109: 0, 459: 0})
    mem += regions("mode select|dial|dial masks|temporary|temporary staging|reset|bank class|"
                   "apply filter|preset|base filter", "defaults|filters|lists")
    mem += [Region("dial mapping", 0x615FD2EC, image_region("source", *WINDOWS["dial map"]).data),
            ram("transition", 0x61887290, bytes(32)), ram("inhibit", 0x6189A4B0, bytes(1)),
            Region("pointers", 0x61896ED4, pack("<3I", BANKS, ACTIVE, LIVE)),
            Region("banks", BANKS, bytes(banks)), ram("active", ACTIVE, bytes(stride)),
            ram("live", LIVE, bytes([0xA5]) * (4 * WORDS))]
    mem += [Region(r.name + " alias", r.address + 0x40000000, r.data, "rw", True, alias_of=r.name)
            for r in mem if r.name in ("active", "live")]
    start = {"dial": 0x602BA07B, "shortcut": 0x602BA0FB, "temporary": 0x602BA1BD}[route]
    if route == "dial":
        calls = [(p, 0x602BF22D, 4, 4) for p in (0x602BD65C, 0x602BD6A8)]
    elif route == "shortcut":
        calls = [(p, 0x602BF22D, 4, 4) for p in (0x602BDA3D, 0x602BDA7F)]
    else:
        calls = []
    end = 0x602BE6F4 if route == "temporary" else 0x602F0A2C
    row, _, result = path(start, (end,), mem, calls, d0=52 + number, limit=10000000)
    active, live = capture(result, "active"), capture(result, "live")
    require(active == banks[target * stride:(target + 1) * stride], "Unexpected ACTIVE")
    require(capture(result, "inhibit") == bytes([route != "temporary"]), "Inhibit")
    expected = [0xA5A5A5A5 if route == "temporary" or k in EXCLUDED else v
                for k, v in zip(KEYS, cells(active))]
    require(cells(live) == expected, (route, cells(live)))
    return dict(route=route, number=number, bank=target, active=cells(active), live=cells(live), **row)



def ordinary(selector):
    mem = [image_region("selector", 0x602B9FCE, 0x602B9FF9),
           Region("dial", 0x615FD2EC, image_region("map", *WINDOWS["dial map"]).data),
           ram("out", OBJ, bytes(4))]
    result = call_function(0x602B9FF9, 0x602BA047, 0xE0, 16, mem,
                           dict(d0=selector, d1=2, a0=OBJ))
    data = capture(result, "out")
    require(result["status"] == "returned" and not result["fault"]
            and data == bytes([0, selector + 2, 0, 0]), "Normal mode selection")
    return dict(selector=selector, bank=data[0], mode=data[1], **observed([result]))


def select_locks(mode):
    # Independent context-1 callback. Distinct markers identify the two source IDs.
    data = bytearray(4 * WORDS)
    for key in (25, 66, 67, 68, 1153, 1154, 1155):
        pack_into("<I", data, 4 * key, mode if key == 25 else key + 100)
    mem = [*regions("lock selection|dispatch|mode access", "accessors"),
           Region("staged", 0x61896EE0, bytes(data))]
    calls, rows = [], []
    for dest, source in ((65, (66, 68, 67)[mode]), (1152, (1153, 1155, 1154)[mode])):
        row, out, _ = path(0x602C317A, (0x602BB244,), mem, calls, d0=1)
        require((out["mdr"], out["d0"], out["d1"]) == (0x602BC40F, dest, source + 100), row)
        rows.append(dict(destination=dest, source=source, **row))
        calls.append((0x602BC40D, 0x602BB244, dest, 0))
    return dict(mode=mode, writes=rows)


def publication():
    # A separate commit. Supply one synthetic record per ID, with no sharing.
    data = bytearray(4 * WORDS)
    for key in KEYS:
        pack_into("<I", data, 4 * key, 1)
    pointers = pack(f"<{WORDS}I", *(CELLS + i * 144 for i in range(WORDS)))
    mem = [*scalar(), *regions("mode access", "mapping"),
           Region("mapping option", 0xA1C5A69C, bytes(1)), Region("cached", 0xA1C58BB4, pointers),
           ram("records", CELLS, bytes(144 * WORDS)), Region("staged", 0x61896EE0, bytes(data)),
           ram("changes", OBJ, bytes(2 * WORDS))]
    row, _, run = path(0x602F0B80, (0x602F0BC0,), mem, limit=500000)
    require(capture(run, "changes") == pack(f"<{len(KEYS)}H", *KEYS).ljust(2 * WORDS, b"\0"),
            "Unexpected change list")
    return dict(changed=list(KEYS), **row)


def filters():
    tables = []
    for i in range(54):
        _, _, ptr, n, _ = read(0x603C891C + 12 * i, "HHIHH")
        raw = firmware()[ptr - BASE:ptr - BASE + 4 * n]
        table = {k: part for k, part, _ in iter_unpack("<HBB", raw)}
        require(len(table) == n == 866 and (not tables or list(table) == list(tables[0])),
                "Filter keys")
        tables.append(table)
    result = []
    for key in KEYS:
        parts = [table.get(key) for table in tables]
        require(all(p is None if key in EXCLUDED else p in (0, 1) for p in parts), key)
        code, index = read(0x603FA158 + 4 * key, "HH")
        result.append(dict(key=key, code=hex(code), index=index,
                           part0=parts.count(0), part1=parts.count(1)))
    return result


BUTTONS = {0x2E: 47, 0x22: 48, 0x36: 49, 0x5A: 56, 0x32: 571, 0x4E: 573}
ARROWS = {6: 50, 10: 51, 14: 52, 18: 53}


def schema():
    # Same 0106 parameter resource and row layout as tools/penf_settings_backup_probe.py.
    source = (IMAGE.parent / "02_0106_42e00020.decoded.bin").read_bytes()
    require(digest(source) == RESOURCE, "Unexpected 0106 image")
    raw = source[20710368:20710368 + 272896]
    n, offset, enums, enum_offset = unpack_from("<4I", raw)
    require((n, enums) == (1116, 3301), "Schema header")
    names, assignable = {}, []
    for i in range(n):
        pos = offset + i * 72
        key, kind = unpack_from("<HB", raw, pos)
        names[key] = raw[pos + 4:pos + 56].split(b"\0")[0].decode("ascii")
        if kind == 1:
            start, count = unpack_from("<IH", raw, pos + 56)
            for j in range(count):
                p = enum_offset + start + 56 * j
                if raw[p + 4:p + 56].split(b"\0")[0] == b"MODE_AEL_AFL":
                    require(unpack_from("<i", raw, p) == (2247,), "Button assignment")
                    assignable.append(key)
    require(set(assignable) == set(BUTTONS.values()), assignable)
    for k, expected in ((25, "FOCUS"), (78, "SAF_MF"), (81, "LENS_RESET"),
                        (290, "FOCUS_STILL"), (291, "FOCUS_MOVIE"), (1043, "MF_CLUTCH"),
                        (1152, "AE_RELESE"), (1244, "AF_MF_STATE_FLAG"), (1251, "AF_TRACKING")):
        require(names[k] == "MODE_" + expected, k)
    return dict(resource_sha256=digest(raw), ael_afl=sorted(assignable),
                absent=sorted(set(KEYS + tuple(ARROWS.values())) - names.keys()))


def tables():
    for table, event, handler in ((0x60DB13C0, 0x100006F, 0x60B990D4),
                                  (0x60DB3894, 0x100002E, 0x60BA4EA3),
                                  (0x60DAF5B0, 0x1010000, 0x60B9C7FD),
                                  (0x60DB38F4, 0x1010001, 0x60BA2975),
                                  (0x60DB3804, 0x1000002, 0x60BAFFBA),
                                  (0x60DB3240, 0x1000004, 0x60BA4D3B),
                                  (0x60DB7A88, 0x1000004, 0x60BA4D2A),
                                  (0x60DAFC58, 0x3000055, 0x60BB0FFD),
                                  (0x60DAFC38, 0x108000C, 0x60BB1025)):
        require(read(table, "4I")[::3] == (event, handler), hex(table))
    require(read(0x60DA0DB0, "3I") == (2247, 7, 69) and read(0x60DAAD7C + 24) == (0x60BA4F9B,),
            "Assignment dispatch")
    for addr, value in ((SEQ + 0x1110, 0x6082BB64), (SEQ + 0x11CC, 0x60835874),
                        (0x609A48B8 + 0x54, AEL), (0x609A4660 + 0x10, 0x60735A93)):
        require(read(addr) == (value,), hex(addr))
    for base, keys, sizes in ((0x603E0148, (25, 290, 291), (5, 5, 5)),
                              (0x603E0210, (66, 67, 68), (3, 4, 3))):
        for i, (key, count) in enumerate(zip(keys, sizes)):
            k, _, inputs, outputs, size, _, _ = read(base + 20 * i, "HHIIHHI")
            require((k, size) == (key, 64 * count), key)
            if count == 5:
                expected = [(0, 0, 0), (2, 0, 0), (1, 0, 0), (0, 1, 0), (2, 0, 1)]
                require([read(inputs + 64 * j, "3I") for j in range(count)] == expected
                        and read(outputs, "5I") == (0, 1, 2, 3, 5), key)
            else:
                require([read(inputs + 64 * j, "2I") for j in range(count)] ==
                        [(j // 2, j % 2) for j in range(count)]
                        and read(outputs, f"{count}I") == tuple(range(count)), key)


def override(key):
    row, out, _ = path(0x60B961B6, (0x60B961EC,), regions("assignment|arrow"),
                       [(0x60B9626B, 0x60B967F8, None, 1)], d0=key)
    require(out["d2"] == 33, "Arrow override")
    return dict(key=hex(key), action=out["d2"], **row)


def report():
    if not __debug__:
        raise RuntimeError("Run without Python optimization")
    verify_engine()
    stock = firmware()
    windows = [dict(name=name, start=hex(start), end=hex(end),
                    sha256=digest(stock[start - BASE:end - BASE]))
               for name, (start, end) in WINDOWS.items()]
    tables()
    locks = [(mode, lock) for mode, count in enumerate((3, 3, 4)) for lock in range(count)]
    modes = [(0, 0, lock) for lock in range(3)] + [(0, 1, lock) for lock in range(3)]
    modes += [(1, 0, None)] + [(2, 0, lock) for lock in range(4)]
    return dict(
        stock_sha256=STOCK, firmware_sha256=MAIN_SHA256, engine_sha256=ENGINE_SHA256,
        resource_image_sha256=RESOURCE, windows=windows, schema=schema(), filters=filters(),
        service_inputs=[setup()[1]["inputs_sha256"], shooting()[1]],
        application=[application(k) for k in (0x2C, 0x30, 0x34, 0x38, 0x3C, 0x40, 0x50, 0x5C,
                                               0x60, 0x68, 0x80, 0x94, 0xAC, 0xAD, 0xAE)],
        shutter=shutter(), messages=messages(),
        precedence=[precedence(full, state) for full, state in product((False, True), (2, 6))]
                   + [precedence(True, 6, 0x800000)],
        assignments=[assignments(0x1000000 + k, v, mode, lock)
                     for (k, v), (mode, lock) in product(BUTTONS.items(), locks)],
        hypothetical=[assignments(0x1000000 + k, v, 1, 2, arrow=True) for k, v in ARROWS.items()],
        override=[override(0x1000000 + key) for key in ARROWS],
        notify=[focus_notice(movie, mode, lock, saf_mf=both)
                for movie, (mode, both, lock) in product((False, True), modes)]
               + [focus_notice(movie, 0, None, 128) for movie in (False, True)],
        movie_gate=[movie_gate(*case) for case in product(range(3), range(2), range(2))],
        takeover=[takeover(*case) for case in product((0, 3, 4, 5, 6), range(2), range(2))],
        transitions=transitions(),
        lens_power=[lens_power(*case) for case in product((3, 4), (0, 1))],
        ordinary=[ordinary(i) for i in range(1, 5)],
        selection=[select_locks(i) for i in range(3)], publication=publication(),
        banks=[bank(route, i) for route, i in product(("dial", "shortcut", "temporary"), range(1, 5))])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Compare without writing any files")
    args = parser.parse_args()
    if args.compare:
        baseline = (HERE / "evidence.json").read_bytes()
        verify_preimages(firmware(), json.loads(baseline)["windows"])
    output = json.dumps(report(), sort_keys=True, indent=2) + "\n"
    if args.compare:
        require(output.encode() == baseline, "Stock coexistence evidence mismatch")
        print("Stock coexistence evidence matches byte for byte.")
    else:
        sys.stdout.write(output)


if __name__ == "__main__":
    main()
