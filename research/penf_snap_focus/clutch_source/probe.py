"""Bounded stock PEN-F E122 3101 MF sources, loss and UI publications."""

import argparse
from dataclasses import replace
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent), str(ROOT / "tools"), str(HERE.parents[1] / "penf_snap_integration")]

from check_focus_a3 import WORKER, half, u16
from check_focus_callbacks import CACHE, PUBLISH, d1_handoff, lv_handoff, update_regions
from check_focus_display import label
from check_focus_landmarks import verify_preimages
from check_focus_signals import MF, MF_LEVEL, QUEUE
from check_focus_status import (ARGS, LENS, PARENT, REPLY, TRANSPORT, capture, checked, clock,
                                evidence, response_bytes, status_request, word)
from check_focus_transport import callback_input, stack
from check_focus_wait import gate_regions
from deferred_switches.probe import (CONSUMER, MF_HANDLER, PRODUCER, SwitchPath, code,
                                     digest, memory, require, state)
from penf_emulator import BASE, ENGINE, MAIN_SHA256, Region, execute, firmware, image_region
from stock_inputs import (ENTER, GUARD, LEAVE, MASK, PENDING, RING, SAVED, UI,
                          Snapshot, stock_regions)
from stock_lens import d1_fixture
from evidence import STOCK, verify_stock


PRESENCE, CHANNEL = 0xA1C3FDEC, 0xA1C492D0
LENS_EVENT, LENS_HANDLER = 0x04060000, 0x6015CA83
MESSAGE = 0x18001000  # Synthetic allocation, separate from the descriptor.
WINDOWS = {
    "lens task": (0x60155DC3, 0x60155FEB),
    "loss cleanup": (0x601566D8, 0x6015678D),
    "setup": (0x60156BDA, 0x60156CD4),
    "loss message": (0x60157062, 0x60157092),
    "presence": (0x60158FE1, 0x60159013),
    "initial MF": (0x6015C224, 0x6015C32B),
    "lens events": (0x6015C90F, 0x6015CB23),
    "error": (0x6015CD79, 0x6015CF73),
    "selection": (0x6015CF94, 0x6015CF9D),
    "MF writers": (0x6015CFDC, 0x6015D3B1),
    "trouble worker": (0x6015DDC0, 0x6015DE0F),
    "worker": (MF_HANDLER, 0x6015DF89),
    "switch reset and predicate": (0x6015E57B, 0x6015E723),
    "option reset": (0x6015ED82, 0x6015ED8B),
    "template source": (0x601B4E84, 0x601B5110),
    "template initialization": (0x60160F4E, 0x60160F92),
    "descriptor": (0x60161037, 0x601610A7),
    "setup parser": (0x60161172, 0x601612A4),
    "state reset": (0x601612A4, 0x601612BE),
    "identity": (0x60161325, 0x6016135D),
    "identity reset": (0x601615F3, 0x6016162E),
    "channel parser": (0x601627B5, 0x601627D1),
    "private reset": (0x60162C13, 0x60162C4A),
    "channel and ID": (0x601636DB, 0x6016372C),
    "variant": (0x601637F2, 0x60163801),
    "private state": (0x601638A7, 0x60163910),
    "ID predicate": (0x601639E1, 0x601639F9),
    "ID diagnostic": (0x60168285, 0x601682EC),
    "clutch setting": (0x6016CD19, 0x6016CDD3),
    "response": (0x60174D81, 0x60174F03),
    "body callback": (0x6017C863, 0x6017C9F7),
    "request reset": (0x601805B8, 0x601805C2),
    "error callback": (0x60180664, 0x601806B1),
    "cleanup reentry": (0x601806B1, 0x601806BF),
    "word reader": (0x60188CC7, 0x60188CD4),
    "registration": (0x6019934C, 0x601993E0),
    "body filter": (0x601994B0, 0x601996F5),
    "board input": (0x6019BFF6, 0x6019C059),
    "IRQ registration": (0x6007D339, 0x6007D34A),
    "IRQ entry": (0x6007D6D0, 0x6007D712),
    "board registration": (0x6019BFD0, 0x6019BFDD),
    "board list": (0x6007D3CF, 0x6007D43C),
    "board read": (0x6007D43C, 0x6007D48E),
    "generic snapshot": (0x60199039, 0x60199208),
    "saved byte": (0x60199DEE, 0x60199EAA),
    "snapshot init": (0x6019B99B, 0x6019BA31),
    "pending byte": (0x6019BA34, 0x6019BAFA),
    "initial key pointers": (0x601EAEE0, 0x601EAEF0),
    "initial key defaults": (0x601C3DF4, 0x601C3E6C),
    "fill source": (0x6115E79A, 0x6115E811),
    "getter": (0x60314FAF, 0x603150EF),
    "filter keys": (0x602EDFBB, 0x602EDFFE),
    "filter events": (0x602EE182, 0x602EE200),
    "state read": (0x60198E64, 0x60198F57),
    "input producer": (0x6019A477, 0x6019A572),
    "event rows": (0x609B50B4, 0x609B50CC),
    "event names": (0x6095AAB8, 0x6095AAD0),
}


def window(name, mode="rx"):
    return image_region(name, *WINDOWS[name], mode)


def ram(name, address, data):
    return Region(name, address, data, "rw", True)


def inputs(*runs):
    return evidence(*runs)["inputs_sha256"]


def references():
    """Unaligned literal and relative branch candidates, including adjacent bytes."""
    data = firmware()
    literals = {}
    for address in (MF_LEVEL, PENDING, SAVED):
        for delta in range(-3, 2):
            target = address + delta
            literals[hex(target)] = [hex(BASE + m.start()) for m in
                                     re.finditer(re.escape(word(target)), data)]
    for target in (0xA1C3FE02, 0x601C3E6C, PRESENCE, CHANNEL, 0x6184D746, MF, MF_HANDLER):
        literals[hex(target)] = [hex(BASE + m.start()) for m in
                                  re.finditer(re.escape(word(target)), data)]
    targets = (0x6015C224, 0x6015CFDC, 0x6015D1D9, 0x6015D354, 0x6015E632,
               0x60159005, 0x60158FEE, 0x601566D8, 0x60157062, 0x6015C968,
               0x6019B99B, 0x6019BA34, 0x6019A477, 0x6019A482, 0x60199DEE, 0x60199039,
               0x60161325, 0x601627B5, 0x6015E5EB, 0x601615F3, 0x601612A4)
    branches = {a: [] for a in targets}
    for match in re.finditer(rb"[\xcc\xcd\xdc\xdd]|[\xfa\xfc]\xff", data):
        pos = match.start()
        start = match.end()
        size = 2 if data[pos] in (0xCC, 0xCD, 0xFA) else 4
        if start + size > len(data):
            continue
        target = BASE + pos + int.from_bytes(data[start:start + size], "little", signed=True)
        if target in branches:
            branches[target].append(hex(BASE + pos))
    require(len(literals[hex(MF_LEVEL)]) == 9 and not literals[hex(MF_LEVEL + 1)],
            "Unexpected MF references")
    # Match the decoded register clear and absolute halfword store at the first
    # inline reset. Neither the instruction bytes nor any image slice is exported.
    pattern = data[0x60156330 - BASE:0x60156337 - BASE]
    clears = [hex(BASE + m.start() + 1) for m in re.finditer(re.escape(pattern), data)]
    require(len(clears) == 56, "inline presence clears")
    # Manually traced enclosing entries in ascending call-site order.
    entries = (
        0x601562C3, 0x60156368, 0x6015654C, 0x601565D7, 0x601566A3, 0x601567C0,
        0x601568B4, 0x6015698A, 0x60156A66, 0x60156C41, 0x60156DE6, 0x60157062,
        0x6015710F, 0x601571F2, 0x601572AC, 0x60157350, 0x601574BA, 0x60157597,
        0x60157639, 0x601576C4, 0x601577BE, 0x60157878, 0x6015791C, 0x60157A81,
        0x60157B57, 0x60157C4A, 0x60157CF5, 0x60157DEF, 0x60157EF3, 0x60158016,
        0x601580FF, 0x60158207, 0x601582F3, 0x60158403, 0x60158523, 0x6015863C,
        0x60158740, 0x6015884C, 0x601588F5, 0x601589BA, 0x60158B70, 0x60158C8B,
        0x60158D84,
    )
    sites = branches[0x601566D8]
    require(len(entries) == len(sites) and all(a <= int(pc, 16) < b for a, pc, b in
            zip(entries, sites, entries[1:] + (0x60158FE1,))), "cleanup callers")
    return dict(literals=literals, relative={hex(k): v for k, v in branches.items()},
                inline_presence_clears=clears, cleanup_calls=dict(zip(map(hex, entries), sites)))


def initialize(variant):
    """Run real fill calls and both initialization loops with nonzero seeds."""
    s = Snapshot(variant, 1, 1, 0)
    s.regions.extend([window("snapshot init"),
                      Region("defaults", 0x615FCC20, window("initial key pointers").data),
                      ram("tables", 0x61850598, bytes(8)),
                      Region("fill", 0x4700159A, window("fill source").data, "rx")])
    s.run(s.start(0x6019B99B), 0x6019BA2E)
    init = s.runs[-1]
    require(capture(init, "tables") == word(0x601C3DF4) + word(0x601C3D7C), "key tables")
    require(capture(init, "saved") == capture(init, "pending") == half(0), "initial bits")
    logical = s.translate(MF)
    require(logical == 0xE8, "initial getter")
    return dict(variant=variant, saved=0, pending=0, logical=logical, inputs=inputs(*s.runs))


def generic(level, variant):
    """A synthetic key request bypasses the MF worker and pending group."""
    s = Snapshot(variant, 1 - level, 1, 0)
    s.regions.append(window("generic snapshot"))
    regs = s.lock_pair(s.start(0x60199039, d0=MF, d1=1 - level), 0x6019A492, 0x6019A4E3)
    s.run(regs, 0x60039214)
    put = s.runs[-1]
    pending, new = (half(GUARD | flag * MASK) for flag in (1 - level, level))
    require(capture(put, "pending") == capture(put, "saved") == pending, "premature key change")
    require(capture(put, "queue") == new + bytes((0, 0, 2, 7)) + bytes(54)
            + word(RING + 6) + word(RING), "generic group 7")
    early = s.translate(MF)
    raw = s.consume(level, True)
    late = s.translate(raw)
    require((early, late) == (0xE7 + level, 0xE8 - level)
            and capture(s.runs[-1], "pending") == pending, "generic getter")
    return dict(variant=variant, level=level, pending=1 - level,
                before=early, after=late, inputs=inputs(*s.runs))


@lru_cache(maxsize=None)
def metadata(selector, value):
    """Synthetic type-5 callback through the ID, channel or setup state store."""
    if selector == 0x20:
        name, stop = "id", 0x6016135D
        reply = half(0) + word(value) + half(0x5678)
        expected = reply[2:]
    elif selector == 0x21:
        name, stop = "state", 0x60174E57
        reply = half(value) + bytes(7)
        expected = word(value | 0x8000)
    else:
        require(selector == 1, "channel selector")
        name, stop = "channel", 0x601627D1
        expected = reply = half(value)
    regions = [
        window("response"), window("identity"), window("channel parser"),
        window("setup parser"), window("lens events"), Region("enabled", 0x6184D730, word(1)),
        ram("state", LENS + 4, bytes(0x22C)), *clock(), Region("log", 0x6184E044, word(0)),
        window("word reader"), Region("diagnostics", 0x6184E068, half(0), "rw"),
        Region("reply", REPLY, reply), Region("selector", ARGS, half(selector)),
        Region("transport", TRANSPORT, word(PARENT) + bytes(24) + word(REPLY)),
        ram("parent", PARENT, bytes(16) + word(ARGS) + half(0xFFFF)),
        Region("pointer", 0xA1C40090, word(LENS)),
        ram("id", LENS + 0x240, bytes(6)), ram("channel", CHANNEL, half(0xFFFF)),
        Region("tag", LENS, half(0), "rw"), Region("ref", LENS + 0x23C, word(0), "rw"),
        Region("stack", WORKER - 512, bytes(544), "rw"),
    ]
    run = checked(regions, dict(pc=0x60174D81, sp=WORKER, a0=TRANSPORT, d0=0), stop, limit=400)
    result = capture(run, name)
    require(result[:len(expected)] == expected and capture(run, "parent")[20:] == half(0),
            "metadata parser")
    return result, inputs(run)


def publish_ui(queue, level, before, read=0):
    """Read the actual queue head on a fresh worker, then reuse the SF-013 fixture."""
    require(read < u16(queue, 0), "unoccupied MF slot")
    queue = queue[:2] + half(read) + queue[4:]
    run = checked([code("switch callbacks"), code("switch queue"), stack(),
                   Region("work", QUEUE, queue), Region("level", MF_LEVEL, half(level)),
                   Region("diagnostics", 0x6184E044, word(0))],
                  dict(pc=CONSUMER, sp=WORKER), 0x6019BA34, breakpoints=(0x6015DF86,))
    regs = run["registers"]
    require(regs["a0"] == MF_LEVEL, "worker pointer")
    if level not in (0, 1):
        require(regs["pc"] == 0x6015DF86, "unexpected worker publication")
        return dict(argument=None, inputs=inputs(run))
    require((regs["pc"], regs["d0"], regs["d1"]) == (0x6019BA34, MF, 1 - level), "worker")
    s = Snapshot(0, before, 1, 0)
    s.put(regs["d1"])
    early = s.translate(MF)
    raw = s.consume(level, before != level)
    late = s.translate(MF if raw is None else raw)
    require((early, late) == (0xE8 - before, 0xE8 - level), "getter")
    return dict(argument=regs["d1"], delivered=raw, before=early, after=late,
                inputs=inputs(run, *s.runs))


def dispatch_regions():
    return [code("event dispatcher"), code("event tables", "r"), *gate_regions(0),
            code("switch queue"), code("wake ID", "r"), memory(state()),
            ram("work", QUEUE, bytes(260))]


def enqueue(path, handler, address, resume):
    """Check stock insertion and model lock, context and wake results."""
    path.step(PRODUCER)
    path.require_args(a0=handler, a1=address, mdr=resume)
    expected = bytearray(path.data("work"))
    index = u16(expected, 0)
    require(index < 31 and u16(expected, 2) == 0, "queue outside fixture")
    struct.pack_into("<II", expected, 4 + index * 8, handler, address)
    struct.pack_into("<H", expected, 0, index + 1)
    for service, link, value in ((ENTER, 0x6017C7BB, 0x55), (LEAVE, 0x6017C800, 0),
                                 (0x60039214, 0x6017C807, 0), (0x6006906E, 0x6017C836, 0)):
        path.step(service)
        path.require_args(mdr=link)
        if service == LEAVE:
            path.require_args(d0=0x55)
        if service == 0x6006906E:
            path.require_args(d0=0x2B, d1=1)
        path.skip(value)
    path.step(resume)
    require(path.data("work") == expected, "wrong work queue")


def dispatch(path, link):
    path.require_args(pc=PUBLISH, mdr=link, d0=MF)
    path.check_gate(0, 0x6015E0ED)
    enqueue(path, MF_HANDLER, MF_LEVEL, 0x6015E42E)
    path.step(link)


@lru_cache(maxsize=None)
def status(source, flags, inhibit):
    """Preserve the actual transfer output. A D1 sample follows a Live View baseline."""
    if source == "lv":
        request, setup = status_request(1)
        buffer = response_bytes(flags, (100,))
        desc = request[2][:28] + word(REPLY) + request[2][32:]
        updated, reply, transfer = callback_input(desc, response_bytes(flags ^ 1, (100,)),
                                                  buffer, inhibit=inhibit)
        data, handoff, record = lv_handoff((*request[:2], updated), reply)
        stages = [setup["inputs_sha256"]]
    else:
        builder, desc, baseline, stages = d1_fixture()
        buffer = struct.pack("<HBB", 100, 0x47, flags)
        old = struct.pack("<HBB", 100, 0x47, flags ^ 1)
        updated, reply, transfer = callback_input(desc, old, buffer, inhibit=inhibit)
        data, handoff, record = d1_handoff(builder, baseline, reply, transport=updated)
    count = len(buffer)
    require(transfer["copied"] == (0 if inhibit else count) and
            transfer["upper_count"] == count and transfer["status"] == 0, "bad transfer")
    observed, = struct.unpack_from("<I", data, 4)
    require(observed == ((flags ^ inhibit) | (0x100 if source == "d1" else 0)), "wrong state")
    return data, handoff, observed, transfer["copied"], digest([stages, transfer, record["inputs_sha256"]])


def update(source, flags, channel, identity, previous, *, inhibit=False, disabled=False, high=0):
    data, handoff, observed, copied, received = status(source, flags, inhibit)
    channel_data, ch = metadata(1, channel)
    id_data, ident = metadata(0x20, identity)
    regs = handoff["registers"]
    regions = update_regions(handoff, data, 100, mf=previous | (high << 8))
    regions = [image_region(r.name, 0x601636DB, 0x60163712) if r.name == "channel predicate" else r
               for r in regions]
    # The cache is already configured. Keep d740 set to skip the parameter service.
    cache = bytearray(next(r.data for r in regions if r.name == "cache"))
    cache[0x0B] = int(disabled)
    changed = {"cache": bytes(cache), "mode": id_data, "channel state": channel_data}
    path = SwitchPath([replace(r, data=changed[r.name]) if r.name in changed else r
                       for r in regions] + dispatch_regions(), regs, [])
    dest = path.step(0x6015D3B1, PUBLISH)
    level = path.data("cache")[0x22]
    private = u16(path.data("switch"), 0)
    special = channel != 0x0B0A and bool(channel & 10)
    expected_private = int(special and channel >= 0x110A and not disabled and bool(observed & (1 << 28)))
    if special:
        expected = expected_private or int(identity in (0x10010006, 0x10110002))
    else:
        matches = (identity == 0x01080000 or
                   (identity & 0xFFFF == 1 and identity >> 16 not in (1, 2, 4, 5, 19)))
        expected = int(matches and bool(observed & 1))
    cache[0x22] = expected
    require(path.data("cache") == cache and private == expected_private and level == expected,
            "MF predicate or guard byte")
    require((dest == PUBLISH) == (expected != previous), "unexpected edge")
    ui = None
    if dest == PUBLISH:
        dispatch(path, 0x6015D3B1)
        ui = publish_ui(path.data("work"), u16(path.data("cache"), 0x22), previous)
    else:
        require(path.data("work") == bytes(260), "stable publication")
    return dict(source=source, offered=flags, inhibited=inhibit, copies=copied, observed=observed,
                channel=channel, identity=identity, disabled=disabled, previous=previous,
                high=high, private=private, level=level, ui=ui,
                inputs=digest([ch, ident, received, inputs(*path.runs)]))


def updates():
    cases = []
    for source, bit, inhibit, before in product(("lv", "d1"), (0, 1), (False, True), (0, 1)):
        flags = bit | (0x100 if source == "lv" else 0x80)
        cases.append(update(source, flags, 0, 1, before, inhibit=inhibit))
    for identity in (0, 0x01080000, 0x01080001, 0x00010001, 0x00020001, 0x00040001,
                     0x00050001, 0x00130001, 0x01010001, 0x00030001, 0x101):
        cases.append(update("lv", 0x101, 0, identity, 0))
    for channel, flags, disabled in product((0x0B0A, 0x100A, 0x110A), (0x101, 0x10000100),
                                             (False, True)):
        cases.append(update("lv", flags, channel, 1, 0, disabled=disabled))
    for identity in (0x10010006, 0x10110002, 0x10010002):
        cases.append(update("lv", 0x100, 0x110A, identity, 0))
    cases.append(update("lv", 0x101, 0, 1, 0, high=0xA5))
    return cases


def skip(path, service, resume, value=0, **kwargs):
    path.step(service)
    path.require_args(mdr=resume, **kwargs)
    path.skip(value)


def board_boundary():
    """Stop at both unknown loads. The callback loop is a separate entry."""
    path = SwitchPath([
        window("IRQ registration"), window("IRQ entry"), window("board registration"),
        window("board list"), window("board input"), window("board read"), stack(),
        ram("list", 0xA1C38ABC, bytes(13)),
    ], dict(pc=0x6007D339, sp=WORKER), [])
    path.step(0x60086C9C)
    path.require_args(a0=0x6007D6D0, d0=0x75, d1=5, mdr=0x6007D34A)
    irq = path.regs["a0"]
    path.regs = dict(pc=0x6019BFD0, sp=WORKER)
    skip(path, ENTER, 0x6007D3D8, 0x55)
    skip(path, 0x60070BC0, 0x6007D3E9, 1)
    skip(path, 0x60070CB1, 0x6007D431)
    skip(path, LEAVE, 0x6007D439, d0=0x55)
    path.step(0x6019BFDD)
    require(path.data("list") == word(0x6019BFF6) + bytes(8) + bytes((1,)), "board list")
    stops = []
    for start, pc, address in ((irq, 0x6007D6DB, 0x98E00050), (0x6007D6EE, 0x6007D43C, 0x98E00058)):
        path.replace_data("stack", stack().data)
        run = execute(path.regions, dict(pc=start, sp=WORKER), 0x6007D70F, limit=40)
        fault = run["fault"]
        require(fault and (fault["pc"], fault["address"], fault["size"], fault["access"]) ==
                (pc, address, 4, "read"), "unexpected board boundary")
        path.runs.append(run)
        stops.append(dict(pc=hex(pc), first_unmapped=hex(address)))
    return dict(irq=0x75, stops=stops, inputs=inputs(*path.runs))


def board(variant, bit):
    """Register the body callback and inject a separate post-sampling input."""
    regions = [r for r in stock_regions() if r.name in ("key lookup", "key definitions", "key pointers")]
    pointers = next(r.data for r in regions if r.name == "key pointers")
    table = struct.unpack_from("<I", pointers, 4 * variant)[0]
    require(table in (0x601C3674, 0x601C369C), "board mapping")
    path = SwitchPath([
        *regions, window("body callback"), window("registration"), window("body filter"),
        window("board input"), stack(), Region("board variant", 0xA1C57FD8, word(variant)),
        Region("CPU", 0x8050, word(0)), Region("debug", 0x615FCC30, bytes(1)),
        Region("log", 0x6184E044, word(0)), Region("board gate", 0x6184E338, half(0)),
        Region("board table", 0x618505CC, word(table)), ram("counts", 0xA1C583D4, word(0)),
        ram("callbacks", 0xA1C58230, bytes(20)),
    ], dict(pc=0x6017C88A, sp=WORKER), [])
    for service, link in ((0x600316CB, 0x60199388), (0x6006BE0F, 0x60199395),
                          (0x600317B3, 0x601993CF), (0x6006BE0F, 0x601993DC)):
        skip(path, service, link)
    path.step(0x6017C89C)
    require(path.data("counts") == word(1) and path.data("callbacks") ==
            struct.pack("<I4BIII", 0x121C, 0, 3, 3, 0, 0x6017C8B4, 0, 0), "body registration")
    frame = bytearray(stack().data)
    offset = WORKER - stack().address + 4
    frame[offset:offset + 2] = bytes((bit << 3, 8))
    path.replace_data("stack", bytes(frame))
    path.regs = dict(pc=0x6019C02E, sp=WORKER)
    path.step(0x6017C8B4)
    path.require_args(d0=bit, mdr=0x60199636)
    path.step(0x60080530)
    path.require_args(a0=0x6017C9E2 if bit else 0x6017C909, a1=0, d0=0)
    queued = path.regs["a0"]
    # Re-enter the selected function on a new stack, without claiming scheduling.
    path.replace_data("stack", stack().data)
    path.regs = dict(pc=queued, sp=WORKER)
    path.step(0x6008593A)
    path.require_args(a0=0x6017C9F7 if bit else 0x6017C91E, a1=0)
    return dict(variant=variant, bit=bit, queued=hex(queued), selected=hex(path.regs["a0"]),
                inputs=inputs(*path.runs))


def initial_mf():
    run = checked([window("initial MF"), ram("level", MF_LEVEL, half(0xA501))],
                  dict(pc=0x6015C2AB), 0x6015C2B4)
    require(capture(run, "level") == half(0xA5FF), "initial MF width")
    return dict(low=255, high=165, inputs=inputs(run))


def body_clear():
    """Supply the selected callback on a fresh stack with both channels present."""
    path = SwitchPath([
        window("body callback"), window("lens events"), window("presence"), window("descriptor"),
        window("MF writers"), *dispatch_regions(), stack(), ram("channels", CHANNEL, word(0)),
        ram("settings", 0x6184E018, bytes(12)), ram("timing", 0x6184DFD0, bytes(8)),
        ram("enabled", 0x6184D730, word(0x10001)), ram("present", PRESENCE, word(0x10001)),
        ram("level", MF_LEVEL, half(0)), Region("diagnostics", 0x6184E044, word(0)),
        window("switch reset and predicate"), ram("board sense", 0x6184E33A, half(1)),
    ], dict(pc=0x6017C91E, sp=WORKER), [])
    skip(path, ENTER, 0x6017C92C, 0x55, d0=5)
    skip(path, 0x6018082C, 0x6017C959)
    enqueue(path, 0x6015DDC0, 0, 0x6015E5AD)
    require(path.data("present") == word(0x10001) and path.data("level") == half(0),
            "trouble must precede presence and MF changes")
    skip(path, 0x6018114E, 0x6017C986, d0=0)
    skip(path, 0x6015F040, 0x6017C98D)
    for _ in range(2):
        skip(path, 0x60181B63, 0x6016107E, d0=500)
    path.step(0x6017C9A2)
    require(path.data("enabled") == word(0) and path.data("channels") == half(0xB0A) * 2 and
            path.data("present") == word(0x10001), "channel reset")
    path.step(0x6017C9A9)
    require(path.data("present") == word(0) and path.data("level") == half(0), "presence clear")
    enqueue(path, MF_HANDLER, MF_LEVEL, 0x6015D021)
    require(path.data("level") == half(1), "body reset")
    work = path.data("work")
    return dict(presence=[1, 0], mf=[0, 1], trouble=event_ui(work, 0, 0x04060060),
                ui=publish_ui(work, u16(path.data("level"), 0), 0, read=1), inputs=inputs(*path.runs))


def lens_event(path, mounting):
    """Continue the common change notifier. Omit parameter access to key 0xac81."""
    enqueue(path, LENS_HANDLER, 0, 0x6015C989)
    require(u16(path.data("present"), 0) == 0, "presence before lens notification")
    if mounting:
        path.step(0x600750C4)
        path.require_args(mdr=0x6015C9AD, d0=0xAC81)
        # Skip the entire parameter loop, resuming where registers are reloaded.
        path.regs = dict(path.regs, pc=0x6015CA68, sp=path.runs[-1]["before_last_instruction"]["sp"])
    else:
        skip(path, 0x600754C2, 0x6015CA68, d0=0xAC81)
    enqueue(path, 0x6015CAD2, 0, 0x6015CA77)
    path.step(0x60156C92 if mounting else 0x6015674A)
    require(u16(path.data("cache"), 0x10) == int(mounting), "lens notification cache")


def recompute(path, resume, expected):
    before = path.data("cache")[0x22]
    enqueue(path, 0x6015E09C, 0, 0x6015D25A)
    dest = path.step(0x6015D2F1, PUBLISH)
    require(path.data("cache")[0x22:0x24] == half(expected)
            and (dest == PUBLISH) == (expected != before), "setup MF predicate")
    if dest == PUBLISH:
        dispatch(path, 0x6015D2F1)
    for service, link in ((0x6015A895, 0x6015D339), (0x6015A90B, 0x6015D33E),
                          (0x60187555, 0x6015D345)):
        skip(path, service, link)
    path.step(resume)
    return dest == PUBLISH


def lifecycle(previous, remount):
    """Carry one descriptor, cache and actual work queue from loss into setup."""
    names = ("loss cleanup", "setup", "loss message", "presence", "lens events", "error",
             "selection", "MF writers", "switch reset and predicate", "option reset",
             "template initialization", "descriptor", "state reset", "identity reset",
             "private reset", "channel and ID", "variant", "private state", "ID predicate",
             "request reset", "error callback")
    identity, id_hash = metadata(0x20, 1)
    old, _, _, _, old_hash = status("lv", 0x100 | previous, False)
    lens = old + bytes(0x10) + identity + bytes(0x290 - 0x246)
    cache = bytearray(0x2C)
    cache[0x10:0x12] = half(1)
    cache[0x22] = previous
    path = SwitchPath([
        *(window(name) for name in names), window("template source", "r"), *dispatch_regions(),
        stack(), Region("log", 0x6184E044, word(0)), Region("pointer", 0xA1C40090, word(LENS)),
        ram("templates", 0xA1C3FE04, bytes(0x28C)), ram("lens", LENS, lens),
        ram("present", PRESENCE, word(1)), ram("enabled", 0x6184D730, word(1)),
        ram("cache", CACHE, bytes(cache)), ram("switch", 0xA1C3FE02, half(0)),
        ram("message", MESSAGE, bytes(16)), ram("busy", 0x6184E484, half(2)),
        Region("outer", TRANSPORT + 0x40, word(TRANSPORT) + word(0x60180664) + half(1)),
        Region("error object", TRANSPORT, word(PARENT) + word(0x6015CE5E) + half(1)),
        Region("setup object", PARENT, word(MESSAGE)), Region("channel", CHANNEL, half(0)),
        Region("callback gate", 0x6184D762, bytes(1)), Region("flags", LENS + 0x2114, bytes(1)),
        Region("variant index", LENS + 0x855E, bytes(1)),
        Region("private count", LENS + 0x856C, bytes(1)),
        ram("private", 0x6184DFD9, bytes(3)), ram("option", 0x6184D81C, bytes(1)),
        ram("state option", 0x6184D818, bytes(1)), ram("variant cache", 0x6184D80E, half(0)),
        Region("notify", 0x6184D864, word(0)), Region("optional", 0x6184D870, word(0)),
        ram("request", 0x6184E482, bytes(1)),
    ], dict(pc=0x60160F4E, sp=WORKER), [])
    path.step(0x60160F64)
    path.step(0x60160F92)
    templates = path.data("templates")
    require(templates == path.data("template source"), "template initialization")
    path.regs = dict(pc=0x60180664, sp=WORKER, d0=1, a0=TRANSPORT + 0x40)
    path.step(0x6015CE5E)
    path.require_args(a0=TRANSPORT, d0=1, mdr=0x601806A8)
    require(path.data("busy") == half(0), "completion state")
    path.step(0x6015CEA1)
    require(path.data("cache") == cache and path.data("enabled") == path.data("present") == word(0),
            "presence must fall before MF")
    skip(path, 0x6017E4DC, 0x6015706B, d0=16)
    path.regs["a0"] = MESSAGE
    path.step(0x601566F0)
    require(path.data("message") == word(0x60157085) + bytes(12)
            and path.data("lens") == lens[:0x23C] + templates[0x238:]
            and path.data("cache") == cache, "identity reset before forced level")
    for service, link in ((0x60187640, 0x601566F7), (0x6015ABD7, 0x601566FC),
                          (0x6015AB6C, 0x60156701), (0x601875F5, 0x60156708)):
        skip(path, service, link)
    enqueue(path, MF_HANDLER, MF_LEVEL, 0x6015D021)
    require(path.data("cache")[0x22:0x24] == half(1) and path.data("lens")[4:8] == lens[4:8],
            "force before status reset")
    forced_work = path.data("work")
    path.step(0x601612A4)
    path.step(0x6015673A)
    require(path.data("lens") == lens[:4] + templates and path.data("present") == word(0),
            "status reset")
    loss_edge = recompute(path, 0x6015673F, 1)
    lens_event(path, False)
    down = path.data("work")
    require(u16(down, 0) == 4 and down[4:12] == forced_work[4:12], "loss work order")
    early = publish_ui(down, u16(path.data("cache"), 0x22), previous)
    # Another schedule runs just the first worker before setup. Hold its snapshot.
    delayed = Snapshot(0, previous, 1, 0)
    delayed.put(early["argument"])
    # Independent callback after a modeled successful reacquisition. Keep the work
    # ring undrained for the late-worker control.
    new, new_hash = metadata(0x21, remount)
    descriptor = bytearray(path.data("lens"))
    descriptor[4:4 + len(new)] = new
    descriptor[0x240:0x246] = identity
    path.replace_data("lens", bytes(descriptor))
    path.replace_data("enabled", word(1))
    path.replace_data("stack", stack().data)
    path.replace_data("message", word(0x60157085) + word(0) + half(1) + bytes(6))
    path.regs = dict(pc=0x60156C41, sp=WORKER, a0=PARENT, d0=0)
    lens_event(path, True)
    path.step(0x60156CCD)
    require(path.data("present") == word(1) and path.data("cache")[0x22] == 1,
            "old MF level at setup callback")
    path.regs = dict(path.regs, pc=0x60156CCF)  # Omit the indirect message callback.
    edge = recompute(path, 0x60156CD4, remount)
    work = path.data("work")
    require(work[4:36] == down[4:36] and u16(work, 0) == 7 + edge, "late queue")
    handlers = [hex(struct.unpack_from("<I", work, 4 + 8 * i)[0]) for i in range(u16(work, 0))]
    late = publish_ui(work, u16(path.data("cache"), 0x22), previous)
    # The saved snapshot is a value, unlike the worker's pointer.
    before = delayed.translate(MF)
    raw = delayed.consume(1, previous != 1)
    after = delayed.translate(raw if raw is not None else MF)
    require(before == 0xE8 - previous and after == 0xE7, "delayed UI snapshot")
    return dict(previous=previous, remount=remount, setup_state=u16(new, 0), presence=[1, 0, 1],
                delayed_snapshot=dict(before=before, after=after, inputs=inputs(*delayed.runs)),
                levels=[previous, previous, 1, 1, 1, remount], loss_edge=loss_edge,
                setup_edge=edge, handlers=handlers, early=early, late=late,
                loss_notice=event_ui(work, 2, LENS_EVENT), setup_notice=event_ui(work, 4, LENS_EVENT),
                inputs=digest([id_hash, old_hash, new_hash, inputs(*path.runs)]))


def event_ui(work, slot, event):
    """Select a saved slot, trap publication and inject its value in the UI translator."""
    require(slot < u16(work, 0), "unoccupied work slot")
    queue = work[:2] + half(slot) + work[4:]
    run = checked([code("switch queue"), window("lens events"), window("trouble worker"),
                   stack(), Region("work", QUEUE, queue)],
                  dict(pc=CONSUMER, sp=WORKER), 0x600424CF)
    r = run["registers"]
    expected = 0x16 if event == LENS_EVENT else 0x18
    require((r["d0"], r["d1"]) == (event, 0), "lens worker")
    s = Snapshot(0, 0, 1, 0)
    out = s.run(s.start(UI, d0=r["d0"]), 0x6075DDC7)
    require(out["d2"] == expected, "lens translation")
    return dict(slot=slot, raw=hex(event), logical=out["d2"], inputs=inputs(run, *s.runs))


def setting(parameter, initial_disabled):
    """Start at the setup capability checks. Model the setting read and omit its command."""
    data, _, _, _, source = status("lv", 0x10000100, False)
    identity, ident = metadata(0x20, 0)
    channel, version = metadata(1, 0x110A)
    capability = 1 << 29
    path = SwitchPath([
        window("MF writers"), window("descriptor"), window("switch reset and predicate"), window("presence"),
        window("channel and ID"), window("ID predicate"), window("private state"),
        Region("pointer", 0xA1C40090, word(LENS)), Region("lens", LENS, data),
        Region("identity", LENS + 0x240, identity), Region("channel", CHANNEL, channel),
        Region("present", PRESENCE, word(1)), ram("cache", CACHE, bytes(0x2C)),
        ram("switch", 0xA1C3FE02, half(0)), Region("private count", LENS + 0x856C, bytes(1)),
        Region("capability", LENS + 0x8574, word(capability)),
        Region("current", LENS + 0x85BC, word(capability * initial_disabled)), stack(),
    ], dict(pc=0x6015D261, sp=WORKER, a2=LENS + 4, a3=LENS), [])
    skip(path, 0x600750EE, 0x6015D1B3, parameter, d0=0xF8C1, d1=0)
    require(path.data("cache")[10:12] == bytes((0, initial_disabled)), "initial gate")
    change = initial_disabled == parameter
    if change:
        skip(path, 0x6015D0B5, 0x6015D1D6, d0=1 - parameter)
    end = path.step(0x6015D2F1, PUBLISH)
    require(path.data("cache")[11] == 1 - parameter and path.data("switch") == half(parameter)
            and path.data("cache")[0x22:0x24] == half(parameter)
            and (end == PUBLISH) == bool(parameter), "clutch setting")
    if parameter:
        path.require_args(d0=MF, mdr=0x6015D2F1)
    return dict(parameter=parameter, initial_disabled=initial_disabled, change=change,
                level=parameter, published=end == PUBLISH,
                inputs=digest([ident, version, source, inputs(*path.runs)]))


def filtered(source, level):
    """Check both early returns that can mask a saved MF-on indication."""
    s = Snapshot(0, level, 1, 0)
    if source == "key":
        name, data = "filter count", word(MF & 0xFFFF) + word(0)
    else:
        name, data = "mapping end", word(MF) + word(0xFFFF)
    s.regions = [replace(r, data=data) if r.name == name else r for r in s.regions]
    regs = s.run(s.start(UI, d0=MF), 0x60315022)
    result = s.run(regs, 0x6075DDC7)
    require(result["d2"] == 0xE8 and capture(s.runs[-1], "saved") == half(GUARD | level * MASK),
            "filtered MF getter")
    return dict(source=source, saved=level, logical=result["d2"], inputs=inputs(*s.runs))


def check_tables():
    rows = struct.unpack("<6I", window("event rows").data)
    require(rows == (LENS_EVENT, 0x16, LENS_EVENT, 0x17, 0x04060060, 0x18), "lens event rows")
    names = struct.iter_unpack("<II", window("event names").data)
    for (number, ptr), key, expected in zip(names, rows[1::2],
                                             ("EV_LENS_DOWN", "EV_SETUP_LENS", "EV_TROUBLE_LENS")):
        require(number == key and label(ptr) == expected, "lens event label")
    for address, prefix in ((0x601BAF4E, "LENS_INFO_CHARACTER"), (0x601BAF78, "id "),
                            (0x601BCCA1, "MF CLUTCH DISABLE ON"),
                            (0x601BCCB7, "MF CLUTCH DISABLE OFF"),
                            (0x601BCCCE, "PRM_MODE_MF_CLUTCH")):
        require(label(address).startswith(prefix), hex(address))


def report():
    verified = verify_stock()
    require(verified["engine_sha256"] == sha256(ENGINE.read_bytes()).hexdigest(), "GNU engine")
    check_tables()
    windows = [dict(name=name, start=hex(start), end=hex(end),
                    sha256=sha256(window(name).data).hexdigest())
               for name, (start, end) in WINDOWS.items()]
    return dict(container_sha256=STOCK, firmware_sha256=MAIN_SHA256,
                engine_sha256=verified["engine_sha256"], base=hex(BASE), windows=windows,
                references=references(), initial_mf=initial_mf(), board_boundary=board_boundary(),
                initial_ui=[initialize(v) for v in (0, 1)],
                generic=[generic(level, v) for level, v in product((0, 1), repeat=2)],
                board=[board(v, bit) for v, bit in product((0, 1), repeat=2)],
                filtered=[filtered(src, b) for src, b in product(("key", "event"), (0, 1))],
                body_clear=body_clear(), updates=updates(),
                settings=[setting(p, d) for p, d in product((0, 1), repeat=2)],
                lifecycle=[lifecycle(old, new) for old, new in product((0, 1), repeat=2)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Compare without writing any files")
    args = parser.parse_args()
    if args.compare:
        baseline = (HERE / "evidence.json").read_bytes()
        verify_preimages(firmware(), json.loads(baseline)["windows"])
    output = json.dumps(report(), sort_keys=True, indent=2) + "\n"
    if args.compare:
        require(output.encode() == baseline, "MF source evidence mismatch")
        print("MF source evidence matches the saved report byte for byte.")
    else:
        sys.stdout.write(output)


if __name__ == "__main__":
    main()
