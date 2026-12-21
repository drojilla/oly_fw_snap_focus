"""Follow PEN-F 3101 status callbacks to the stock ring-event decision offline."""

if __name__ == "__main__":
    raise SystemExit("Usage: sh research/penf_snap_focus/run_focus_checks.sh --compare")

from dataclasses import replace
from hashlib import sha256
import struct

from check_focus_status import (
    LENS, OLD_PULSES, PARENT, REPLY, STACK, TRANSPORT, capture, checked, clock,
    evidence, execute_status, lens_getter, response_bytes, status_request,
    stop_decisions, verify_d1_update, word,
)
from penf_emulator import Region, image_region


UPDATE = 0x6015D354
PUBLISH = 0x6015E0E5
RING_EVENT = 0x04060053
RING_BOUNDARIES = tuple(pair for a, b in ((0x7FFF, 0x8000), (0xFFFF, 0), (0xFFFE, 0))
                        for pair in ((a, b), (b, a)))
CACHE = 0x6184D736
FRAME = STACK - 0x310
D1_RELEASE = 0x60172B0D


def ring_event(previous, current):
    """Sign-extend each pulse halfword before subtracting in a wider domain."""
    before, after = struct.unpack("<hh", struct.pack("<HH", previous, current))
    return RING_EVENT if abs(after - before) > 1 else None


def dispatch_regions(present):
    return [
        image_region("parent callback dispatch", 0x60170C4B, 0x60170CB1),
        image_region("request class", 0x6017615F, 0x601761C1),
        Region("diagnostics", 0x6184E044, word(0)),
        *lens_getter(present),
    ]


def lv_handoff(request, reply, *, present=True, enabled=True, injected_status=None, prior=None,
               counter=123):
    """Use the parser's stack and parent. Skip only the buffer release call."""
    parsed, initial = execute_status(request, reply, has_reply=reply is not None,
                                     enabled=enabled, retain_frame=True, prior=prior, counter=counter)
    regs = parsed["registers"]
    if regs["pc"] != (0x60174E57 if reply is not None else 0x60175102):
        raise AssertionError(regs)
    runs = [parsed]
    if reply is not None:
        release = checked([
            image_region("jump after status", 0x60174E57, 0x60174E5A),
            image_region("release argument", 0x601750F8, 0x601750FB),
            Region("response pointer", TRANSPORT + 28, word(REPLY)),
        ], regs, 0x601750FB)
        if release["registers"]["a0"] != REPLY:
            raise AssertionError(release)
        runs.append(release)
    elif capture(parsed, "lens") != initial:
        raise AssertionError("Unexpected update without an LV buffer")
    parent = bytearray(capture(parsed, "parent"))
    # Control cases start at the common handoff with an explicit status. They
    # do not assert that a particular error/retry path reaches this point.
    if injected_status is not None:
        struct.pack_into("<H", parent, 20, injected_status)
    status, = struct.unpack_from("<H", parent, 20)
    if injected_status is None and status != (0 if enabled else 0x6407):
        raise AssertionError(status)
    absent, retained, cleared, other = 0x60180423, 0x60180443, 0x60180453, 0x60180456
    handoff = checked([
        image_region("after release", 0x60175102, 0x60175130),
        image_region("LV notification", 0x601751DD, 0x601751E3),
        image_region("LV callback", 0x60180410, other),
        *dispatch_regions(present),
        Region("stack", FRAME, capture(parsed, "stack"), "rw", True),
        Region("parent", PARENT, bytes(parent)),
        Region("request flag", 0x6184E47C, b"\x01\0", "rw", True),
    ], dict(pc=0x60175102, sp=regs["sp"]) if reply is not None else regs, UPDATE,
        breakpoints=(absent, retained, cleared, other))
    expected = {0: UPDATE if present else absent, 0x6CF0: retained,
                0x6505: cleared, 0x6507: cleared, 0x6A01: cleared}.get(status, other)
    dest = handoff["registers"]["pc"]
    flag, = struct.unpack("<H", capture(handoff, "request flag"))
    if dest != expected or flag != int(expected != cleared):
        raise AssertionError((status, hex(dest), flag))
    if dest == UPDATE and handoff["registers"]["mdr"] != 0x6018042D:
        raise AssertionError(handoff["registers"])
    result = dict(status=status, injected=injected_status is not None, present=present,
                  reply=reply.hex() if reply is not None else None, enabled=enabled,
                  destination=hex(dest), flag=flag, **evidence(*runs, handoff))
    return capture(parsed, "lens"), handoff, result


def d1_parser_code():
    return [
        image_region("D1 response callback", 0x60172799, D1_RELEASE),
        image_region("D1 parser", 0x60162810, 0x60162875),
        image_region("little-endian reader", 0x60188CC7, 0x60188CD4),
        image_region("D1 flag setter", 0x6015E5E2, 0x6015E5EB),
    ]


def d1_handoff(builder, data, reply, *, present=True, transport=None, counter=12, offset=0,
               initial_af=None):
    """Run the D1 callback on the previous LV descriptor with transport status zero."""
    owner = 0x6184E3B8
    address, destination = TRANSPORT + offset, REPLY + offset
    # The stock builder places the D1 parameters at owner+68. Supply RAM up
    # to the last result byte written by the callback (parameters+0x76).
    parent = bytes.fromhex(builder["descriptor"]).ljust(68 + 0x77, b"\0")
    if transport is None:
        transfer = bytearray(44)
        transfer[:4] = word(owner)
        transfer[18:22] = bytes.fromhex("d1ad0000")
        if reply is not None:
            transfer[28:32] = word(destination)
    else:
        transfer = transport
        if (transfer[:4] != word(owner) or transfer[8:12] != word(0x60172799)
                or transfer[18:22] != bytes.fromhex("d1ad0000")
                or transfer[28:32] != word(destination) or reply is None):
            raise AssertionError("Unexpected D1 delivery")
    notify = 0x60172B14
    if initial_af is None:
        initial_af = 1 - (reply[3] & 1) if reply is not None else 0
    parsed = checked([
        *d1_parser_code(),
        *clock(counter),
        Region("diagnostics", 0x6184E044, word(0)),
        Region("retry counter", 0x6184E068, b"\xa5\xa5", "rw"),
        Region("stack", FRAME, bytes(0x330), "rw", True),
        Region("transport", address, bytes(transfer)),
        Region("parent", owner, parent, "rw", True),
        *([Region("reply", destination, reply)] if reply is not None else []),
        Region("lens pointer", 0xA1C40090, word(LENS)),
        Region("lens", LENS, data, "rw", True),
        Region("D1 flag", 0xA1C3FE00, struct.pack("<H", initial_af), "rw", True),
    ], dict(pc=0x60172799, sp=STACK, a0=address, d0=0),
        D1_RELEASE if reply is not None else notify, limit=450)
    regs = parsed["registers"]
    updated = capture(parsed, "lens")
    saved = capture(parsed, "parent")
    af_level, = struct.unpack("<H", capture(parsed, "D1 flag"))
    if reply is None:
        if updated != data or saved[68:] != parent[68:] or af_level != initial_af:
            raise AssertionError("Unexpected update without a D1 buffer")
    else:
        verify_d1_update(data, reply, updated, counter=counter)
        if (regs["a0"] != destination or saved[68 + 80:68 + 84] != reply
                or af_level != reply[3] & 1):
            raise AssertionError("Unexpected D1 output at buffer release")
        regs = dict(pc=notify, sp=regs["sp"])
    end = 0x601805AC
    result = checked([
        image_region("after D1 release", notify, 0x60172B78),
        image_region("D1 callback", 0x60180591, 0x601805AF),
        *dispatch_regions(present),
        Region("stack", FRAME, capture(parsed, "stack"), "rw", True),
        Region("transport", address, bytes(transfer)),
        Region("D1 parent", owner, saved),
    ], regs, UPDATE, breakpoints=(end,))
    if result["registers"]["pc"] != (UPDATE if present else end):
        raise AssertionError(result)
    if present and result["registers"]["mdr"] != end:
        raise AssertionError(result["registers"])
    return updated, result, dict(present=present, destination=hex(result["registers"]["pc"]),
                                 reply=reply.hex() if reply is not None else None,
                                 af_before=initial_af, af_level=af_level,
                                 **evidence(builder, parsed, result))


def update_regions(handoff, data, previous, *, selected=1, inhibit=0, gate=0, mode=0, mf=0,
                   prior_cache=None):
    """Keep the caller frame and descriptor. Model one intervening queue call."""
    if handoff["registers"]["pc"] != UPDATE:
        raise AssertionError(handoff)
    if prior_cache is None:
        cache = bytearray(0x2C)
        struct.pack_into("<HH", cache, 0, selected, inhibit)
        cache[0x0A] = 1  # Avoid the alternate service at 0x6015d1ac.
        struct.pack_into("<H", cache, 0x0C, gate)
        struct.pack_into("<HHH", cache, 0x12, data[8], 0, previous)
        struct.pack_into("<H", cache, 0x22, mf)
    else:
        cache = prior_cache
        if len(cache) != 0x2C or struct.unpack_from("<H", cache, 0x16)[0] != previous:
            raise AssertionError("Unexpected ring cache size or reference")
    return [
        image_region("state update", UPDATE, 0x6015D523),
        image_region("descriptor getter", 0x60161037, 0x60161059),
        image_region("update gate", 0x6015D195, 0x6015D1D9),
        image_region("state predicates", 0x6015E5EB, 0x6015E723),
        image_region("channel predicate", 0x601636DB, 0x60163711),
        image_region("channel presence", 0x60158FE1, 0x60158FEE),
        image_region("variant check", 0x6015D834, 0x6015D844),
        image_region("variant getter", 0x601637F2, 0x60163801),
        Region("stack", FRAME, capture(handoff, "stack"), "rw", True),
        Region("lens pointer", 0xA1C40090, word(LENS)),
        Region("lens", LENS, data),
        Region("variant index", LENS + 0x855E, bytes(1)),
        Region("presence", 0xA1C3FDEC, word(1)),
        Region("mode", LENS + 0x240, word(mode)),
        Region("channel state", 0xA1C492D0, word(0)),
        Region("cache", CACHE, bytes(cache), "rw", True),
        Region("switch", 0xA1C3FE02, bytes(2), "rw", True),
    ]


def ring_prefix(handoff, data, previous, **options):
    """Preserve the update frame up to a ring publication or the next state checks."""
    regions = update_regions(handoff, data, previous, **options)
    first = checked(regions, handoff["registers"], 0x6015D425, limit=250)
    regs = first["registers"]
    if regs["a3"] != LENS + 4 or regs["a0"] != 0x6015E09C:
        raise AssertionError(regs)
    # Skip 0x6017c7b0 with no modeled change to the descriptor or cache.
    regions = [replace(r, data=capture(first, r.name)) if r.capture else r for r in regions]
    load = checked(regions, dict(regs, pc=0x6015D42C), 0x6015D43C)
    regs = load["registers"]
    current, = struct.unpack_from("<H", data, 0x26)
    if (regs["a0"], regs["a2"], regs["d2"]) != (LENS + 0x26, previous, current):
        raise AssertionError(regs)
    regions = [replace(r, data=capture(load, r.name)) if r.capture else r for r in regions]
    decision = checked(regions, regs, 0x6015D523, breakpoints=(PUBLISH,))
    return regions, first, load, decision


def ring_update(handoff, data, previous, expected_event=..., *, selected=1, inhibit=0, gate=0):
    _, first, load, decision = ring_prefix(
        handoff, data, previous, selected=selected, inhibit=inhibit, gate=gate)
    current = load["registers"]["d2"]
    regs = decision["registers"]
    event = regs["d0"] if regs["pc"] == PUBLISH else None
    predicted = ring_event(previous, current) if selected and not (inhibit or gate) else None
    if event != predicted or (expected_event is not ... and event != expected_event):
        raise AssertionError((previous, current, predicted, expected_event, event))
    record = dict(selected=selected, inhibit=inhibit, gate=gate, previous=previous,
                  destination=hex(regs["pc"]),
                  current=current, valid=data[0x24], event=event,
                  **evidence(first, load, decision))
    if event is None:
        updated = capture(decision, "cache")
        selection, inhibition = struct.unpack_from("<HH", updated)
        retained, = struct.unpack_from("<H", updated, 12)
        baseline, = struct.unpack_from("<H", updated, 22)
        if ((selection, inhibition) != (selected, 0)
                or retained != (0 if gate == 2 else gate) or baseline != current):
            raise AssertionError(updated.hex())
        record.update(next_selected=selection, next_gate=retained, next_baseline=baseline,
                      next_inhibit=inhibition)
    return record


def ring_history_step(result, cache, expected, counter):
    """Keep the entire captured cache between consecutive non-dispatch decisions."""
    data, handoff, parser = result
    previous = 102 if cache is None else struct.unpack_from("<H", cache, 0x16)[0]
    _, first, load, decision = ring_prefix(handoff, data, previous, prior_cache=cache)
    stop = stop_decisions(data)
    current = load["registers"]["d2"]
    stamp, = struct.unpack_from("<I", data, 0x228)
    distance, = struct.unpack_from("<i", data, 12)
    if (distance != 2000 or current != expected or stop["slots"] != (expected, 110) or stop["valid"] != 1
            or stop["state"] != 0x100 or stop["return_values"] != [0, 0]
            or stamp != 0x3FFFFFFF - counter):
        raise AssertionError(stop)
    regs = decision["registers"]
    dispatched = regs["pc"] == PUBLISH
    event = regs["d0"] if dispatched else None
    if event != ring_event(previous, current):
        raise AssertionError((previous, current, regs))
    record = dict(pulse=current, reference=previous, state_time=stamp, returns=stop["return_values"],
                  distance=distance, event=event, descriptor_sha256=sha256(data).hexdigest(),
                  parser=parser["inputs_sha256"], checks=stop["inputs_sha256"],
                  ring=evidence(first, load, decision)["inputs_sha256"])
    if dispatched:
        # Stop at entry to the dispatcher. Its effect on the cache is unknown.
        return data, None, record
    updated = capture(decision, "cache")
    reference, = struct.unpack_from("<H", updated, 0x16)
    if reference != current:
        raise AssertionError((reference, current))
    record.update(next_reference=reference, cache_sha256=sha256(updated).hexdigest())
    return data, updated, record


def ring_selection(mode, initial):
    """Resume in the MF service with a synthetic parameter object at a2."""
    end = 0x6017BEA9
    result = checked([
        image_region("MF mode dispatch", 0x6017BE89, end),
        image_region("ring selection", 0x6015CF73, 0x6015CF94),
        Region("stack", STACK - 32, bytes(48), "rw"),
        Region("mode", TRANSPORT + 8, struct.pack("<H", mode)),
        Region("selection", CACHE, struct.pack("<HH", initial, 0), "rw", True),
    ], dict(pc=0x6017BE89, sp=STACK, a2=TRANSPORT), end)
    selected, inhibit = struct.unpack("<HH", capture(result, "selection"))
    if (selected, inhibit) != (int(mode != 2), int(mode != 2 and initial == 0)):
        raise AssertionError((mode, initial, selected, inhibit))
    return dict(mode=mode, initial=initial, selected=selected, inhibit=inhibit,
                **evidence(result))


def ring_gate(start, end, expected):
    """Start at a stock argument load and stop at queue entry or after return."""
    dest = 0x6017C7B0 if expected == 1 else end
    regions = [
        image_region("gate argument", start, end),
        image_region("gate setter", 0x6015ECF9, 0x6015ED82),
        Region("stack", STACK - 64, bytes(80), "rw", True),
        Region("gate", CACHE + 12, bytes(2), "rw", True),
    ]
    entry = checked(regions, dict(pc=start, sp=STACK, d0=0xA5), 0x6015ECF9)
    argument = entry["registers"]["d0"]
    if argument != expected - 1:
        raise AssertionError((start, argument))
    regions = [replace(r, data=capture(entry, r.name)) if r.capture else r for r in regions]
    result = checked(regions, entry["registers"], dest)
    gate, = struct.unpack("<H", capture(result, "gate"))
    if gate != expected or (gate == 1 and result["registers"]["a0"] != 0x6015DD6C):
        raise AssertionError((gate, result["registers"]))
    return dict(start=hex(start), destination=hex(dest), argument=argument, gate=gate,
                **evidence(entry, result))


def check_d1_gate(build_d1, lv, success):
    # Model normal return from UPDATE. Test the D1 builder at each boundary
    # separately, without assuming when or whether the timer actually runs.
    resumed = checked([
        image_region("LV after update", 0x6018042D, 0x60180453),
        Region("request flag", 0x6184E47C, capture(lv, "request flag"), "rw", True),
    ], dict(pc=lv["registers"]["mdr"]), 0x60180453)
    after, = struct.unpack("<H", capture(resumed, "request flag"))
    if after != 0:
        raise AssertionError(after)
    builder = build_d1(success["flag"])
    disabled = build_d1(after)
    interval = dict(before=builder["enabled"], after=disabled["enabled"],
                    **evidence(builder, resumed, disabled))
    return builder, interval


def check_lv_events(single, pair):
    lv_events = []
    for pulses, previous, control, expected in (
            ((98,), 100, 0, RING_EVENT), ((99,), 100, 0, None),
            ((100,), 100, 0, None), ((101,), 100, 0, None), ((102,), 100, 0, RING_EVENT),
            ((100,), 100, 555, None), ((102,), 100, 100, RING_EVENT),
            ((100, 102), 100, 0, None), ((102, 100), 100, 0, RING_EVENT),
            ((0x8000,), 100, 0, RING_EVENT), ((0x8000,), OLD_PULSES[0], 0, None),
            ((0x8000, 102), 100, 0, RING_EVENT), ((0x8000, 102), OLD_PULSES[0], 0, None)):
        payload = bytearray(response_bytes(0x102, pulses))
        struct.pack_into("<H", payload, 26, control)
        request = single if len(pulses) == 1 else pair
        data, handoff, source = lv_handoff(request, bytes(payload))
        expected_first = OLD_PULSES[0] if pulses[0] == 0x8000 else pulses[0]
        fields = struct.unpack_from("<HBxH", data, 0x22)
        if fields != (control, sum(p != 0x8000 for p in pulses), expected_first):
            raise AssertionError((pulses, fields))
        lv_events.append(dict(source=source, control=control,
                              **ring_update(handoff, data, previous, expected)))
    return lv_events


def check_ring_controls(single):
    # Carry the two controls and the baseline between updates. The intervening
    # LV requests, timing, other cache fields and service calls are modeled.
    data1, handoff1, _ = lv_handoff(single, response_bytes(0x102, (102,)))
    data2, handoff2, _ = lv_handoff(single, response_bytes(0x102, (104,)))
    sequences = []
    for setup in (
            *(ring_selection(mode, initial) for mode in (1, 2, 3) for initial in (0, 1)),
            ring_gate(0x6015B8A3, 0x6015B8A9, 1),
            ring_gate(0x6015BCCE, 0x6015BCD5, 2),
            ring_gate(0x6015C0DF, 0x6015C0E6, 2)):
        select = setup.get("selected", 1)
        inhibit = setup.get("inhibit", 0)
        gate = setup.get("gate", 0)
        step = ring_update(handoff1, data1, 100, selected=select, inhibit=inhibit, gate=gate)
        row = dict(setup=setup, first=step)
        if step["event"] is None:
            row["second"] = ring_update(handoff2, data2, step["next_baseline"],
                                        selected=step["next_selected"],
                                        inhibit=step["next_inhibit"], gate=step["next_gate"])
        sequences.append(row)
    return sequences


def check_d1_events(builder, baseline, receive_copy):
    rows = []
    for inhibited in (False, True):
        for old, new in ((100, 102), (102, 100)):
            initial = struct.pack("<HBB", old, 0x47, 0x81)
            wire = struct.pack("<HBB", new, 0x47, 0x81)
            received = initial if inhibited else wire
            extraction = receive_copy(inhibited, received.hex(), initial=initial, wire=wire)
            reply = bytes.fromhex(extraction["reply"])
            updated, handoff, source = d1_handoff(builder, baseline, reply)
            rows.append(dict(old=old, wire=new, copied=extraction["copied_count"],
                             extraction=evidence(extraction), source=source,
                             **ring_update(handoff, updated, 100)))
    return rows


def check_ring_boundaries(builder, baseline):
    """D1 can carry 0x8000 through the descriptor without Live View filtering."""
    rows = []
    for previous, pulse in RING_BOUNDARIES:
        reply = struct.pack("<HBB", pulse, 0x47, 0)
        data, handoff, source = d1_handoff(builder, baseline, reply)
        step = ring_update(handoff, data, previous)
        if step["current"] != pulse:
            raise AssertionError((pulse, step))
        rows.append(dict(source=source, **step))
    return rows


def run_callback_checks(build_d1, receive_copy):
    # Check the target of the skipped long relative CALL independently.
    call = image_region("queue call", 0x6015D425, 0x6015D42C)
    displacement, = struct.unpack_from("<i", call.data, 1)
    if call.data[0] != 0xDD or call.address + displacement != 0x6017C7B0:
        raise AssertionError("Unexpected ring service target")
    single, _ = status_request(1)
    pair, _ = status_request(0)
    reply = response_bytes(0x102, (100,))
    baseline, lv, success = lv_handoff(single, reply)
    callbacks = [success]
    for options in (dict(present=False), dict(enabled=False),
                    *(dict(injected_status=s) for s in (0x6505, 0x6507, 0x6A01, 0x6CF0))):
        callbacks.append(lv_handoff(single, reply, **options)[2])
    builder, interval = check_d1_gate(build_d1, lv, success)
    d1_callbacks = [d1_handoff(builder, baseline, bytes.fromhex("66004781"), present=p)[2]
                    for p in (False, True)]
    empty = []
    for packet, (data, handoff, source) in (
            ("c180", lv_handoff(single, None, prior=baseline)),
            ("d1ad", d1_handoff(builder, baseline, None))):
        for previous, expected in ((98, RING_EVENT), (100, None)):
            empty.append(dict(packet=packet, source=source,
                              **ring_update(handoff, data, previous, expected)))
    return dict(lv_callbacks=callbacks, lv_d1_gate=[interval], d1_callbacks=d1_callbacks,
                ring_null_reply=empty, lv_ring_events=check_lv_events(single, pair),
                ring_controls=check_ring_controls(single),
                d1_ring_boundaries=check_ring_boundaries(builder, baseline),
                d1_ring_events=check_d1_events(builder, baseline, receive_copy))
