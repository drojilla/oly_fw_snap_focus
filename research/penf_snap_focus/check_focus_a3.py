"""Bounded PEN-F E122 3101 probes for the synchronous A3 result and retries."""

if __name__ == "__main__":
    raise SystemExit("Usage: sh research/penf_snap_focus/run_focus_checks.sh --compare")

from dataclasses import dataclass, replace
import struct

from check_focus_status import (
    LENS, REPLY, STACK, TRANSPORT, capture, checked, evidence, extract_reply,
    lens_getter, word,
)
from penf_emulator import BASE, Region, firmware, image_region
from snap_focus_model import encode_a3_distance


# Synthetic RAM. Keep the synchronous caller alive on a separate stack.
SOURCE, OWNER, DISPATCH = 0x18001000, 0x18005000, 0x18006000
CALLER = STACK + 0x228
WORKER = STACK - 0x2000
ALLOC = 0x6017E4DC
GATE = 0x60175F48
SEND = 0x60180E67
CALLBACK = 0x60172799
SYNC = 0x6017BB96
RETRY = 0x6184E068


def half(value):
    return struct.pack("<H", value)


def u16(data, offset):
    return struct.unpack_from("<H", data, offset)[0]


def diagnostics_off():
    return Region("diagnostics", 0x6184E044, word(0))


def after_allocation(run, size, address, resume):
    """Model the allocation result and undo its 28-byte call frame."""
    regs = run["registers"]
    if (regs["pc"], regs["d0"], regs["mdr"]) != (ALLOC, size, resume):
        raise AssertionError(regs)
    return dict(pc=resume, sp=regs["sp"] + 28, a0=address,
                a2=regs["a2"], a3=regs["a3"], d2=regs["d2"], d3=regs["d3"])


@dataclass(frozen=True)
class Request:
    source: bytes
    frame: bytes
    caller_d2: int
    owner: bytes
    dispatch: bytes
    transport: bytes
    record: dict


def service_id():
    return image_region("service identifier", 0x60040F36, 0x60040F38, "r")


def caller_wait(queued):
    """Model the queue return and follow the real return frames up to the wait."""
    regs = queued["registers"]
    if regs["mdr"] != 0x6015C580:
        raise AssertionError(regs)
    wait = checked([
        image_region("queue return", 0x6015C580, 0x6015C583),
        image_region("dispatch return", 0x6015C36D, 0x6015C370),
        image_region("builder return", 0x6017BCE7, 0x6017BCEA),
        image_region("wait", 0x6017BB77, 0x6017BB90),
        service_id(),
        Region("caller stack", STACK - 0x100, capture(queued, "caller stack"), "rw", True),
    ], dict(regs, pc=regs["mdr"], sp=regs["sp"] + 0x18), 0x60069138)
    out = wait["registers"]
    if (out["d0"], out["d1"], out["d2"], out["a2"], out["mdr"], out["sp"]) != (
            0x2F, 1, 0x2001, CALLER, 0x6017BB90, STACK - 0x34):
        raise AssertionError(out)
    return wait


def signal_boundary(mode):
    """Inject the return of 0x60039214. Neither kernel service is executed."""
    dest = 0x600690E9 if mode else 0x6006906E
    result = checked([
        image_region("notify caller", 0x6017BC5A, 0x6017BC81),
        service_id(),
        Region("stack", WORKER - 32, bytes(48), "rw"),
    ], dict(pc=0x6017BC5A, d0=mode, sp=WORKER), dest)
    regs = result["registers"]
    if (regs["d0"], regs["d1"]) != (0x2F, 1):
        raise AssertionError(regs)
    return dict(mode=mode, destination=hex(dest), service_id=regs["d0"], mask=regs["d1"],
                **evidence(result))


def request_prefix(mm, initial=0):
    """Run the local selector up to the first allocation with a seeded request word."""
    value = 0xFFFFFFFF if mm is None else mm
    source = bytes(8) + word(4) + word(value) + bytes(44)
    frame = bytearray(0x500)
    struct.pack_into("<I", frame, 0x110, SOURCE)
    struct.pack_into("<I", frame, 0x328, initial)
    start = checked([
        image_region("outer selector", 0x60AB0AF2, 0x60AB0B78),
        image_region("selector table", 0x60D62868, 0x60D628A4, "r"),
        image_region("synchronous call", 0x6017BB6F, 0x6017BB77),
        image_region("focus allocation", 0x6017BC8B, 0x6017BC94),
        Region("caller stack", STACK - 0x100, bytes(frame), "rw", True),
        Region("source", SOURCE, source, "rw", True),
    ], dict(pc=0x60AB0AF2, sp=STACK), ALLOC)
    frame = capture(start, "caller stack")
    regs = start["registers"]
    if (regs["a2"] != CALLER or regs["d2"] != 0x2001
            or frame[0x328:0x338] != bytes(8) + word(3) + word(value)):
        raise AssertionError(regs)
    return start


def build_request(mm, flag):
    """Start at a local selector, stop at each allocator and skip queue service."""
    field = encode_a3_distance(mm)
    start = request_prefix(mm)
    frame = capture(start, "caller stack")
    owner_run = checked([
        image_region("focus builder", 0x6017BC94, 0x6017BCE7),
        image_region("dispatch allocation", 0x6015C32B, 0x6015C529),
        diagnostics_off(),
        Region("channel field", 0x6184D734, bytes(2), "rw"),
        Region("caller stack", STACK - 0x100, frame, "rw", True),
        Region("owner", OWNER, b"\xa5" * 0x94, "rw", True),
    ], after_allocation(start, 0x94, OWNER, 0x6017BC94), ALLOC)
    owner = capture(owner_run, "owner")
    if (owner[:8] != word(CALLER) + word(SYNC) or u16(owner, 12) != 3
            or owner[16:20] != half(3) + half(field)):
        raise AssertionError("Unexpected synchronous focus request")
    queued = checked([
        image_region("dispatch builder", 0x6015C529, 0x6015C580),
        diagnostics_off(),
        Region("caller stack", STACK - 0x100, capture(owner_run, "caller stack"), "rw", True),
        Region("owner", OWNER, owner),
        Region("dispatch", DISPATCH, bytes(24), "rw", True),
    ], after_allocation(owner_run, 24, DISPATCH, 0x6015C529), 0x60170610)
    dispatch = capture(queued, "dispatch")
    kind = u16(dispatch, 10)
    if (queued["registers"]["a0"] != DISPATCH or dispatch[:8] != word(OWNER) + word(0x6015C583)
            or kind != 3 or dispatch[16:20] != word(OWNER + 16)):
        raise AssertionError("Unexpected dispatch descriptor")
    wait = caller_wait(queued)

    desc, alloc, packet, send = build_transport(DISPATCH, dispatch, flag, owner)
    expected = bytes([0xB0 + flag, 0xA3]) + half(field)
    if (send["registers"]["a0"] != TRANSPORT or desc[:4] != word(DISPATCH)
            or desc[8:12] != word(CALLBACK) or desc[18:22] != expected
            or desc[28:32] != word(REPLY) or capture(packet, "available slot") != b"\0"):
        raise AssertionError("Unexpected A3 submission")
    record = dict(mm=mm, outer_selector=4, selector=3, packet=expected.hex(),
                  callback=hex(SYNC), wait=hex(wait["registers"]["pc"]),
                  service_id=wait["registers"]["d0"], mask=wait["registers"]["d1"],
                  **evidence(start, owner_run, queued, wait, alloc, packet, send))
    return Request(capture(start, "source"), capture(wait, "caller stack"), wait["registers"]["d2"],
                   owner, dispatch, desc, record)


def build_transport(address, dispatch, flag, owner=None):
    """Run the type-3 worker on either an A3 or a D1 dispatch object."""
    kind = u16(dispatch, 10)
    entry, = struct.unpack_from("<I", firmware(), 0x601BD2A4 - BASE + 4 * kind)
    if entry != 0x60170D7A:
        raise AssertionError(hex(entry))
    alloc = checked([
        image_region("type 3", entry, 0x60170D82),
        image_region("transport allocation", 0x6017202E, 0x60172040),
        Region("dispatch", address, dispatch),
        Region("worker", WORKER - 256, bytes(288), "rw", True),
    ], dict(pc=entry, a2=address, sp=WORKER), ALLOC)
    packet = checked([
        image_region("packet builder", 0x60172040, 0x6017277A),
        image_region("command table", 0x601BD3D0, 0x601BD5D0, "r"),
        image_region("prefix predicate", 0x601636DB, 0x601636FA),
        image_region("channel flag getter", 0x60161313, 0x60161325),
        image_region("response allocation", 0x601610B0, 0x601610CC),
        diagnostics_off(),
        Region("channel state", 0xA1C492D0, bytes(2)),
        Region("channel flag", 0x6184E01C, bytes([flag])),
        Region("available slot", 0x6184DFCC, b"\x01", "rw", True),
        *([Region("owner", OWNER, owner)] if owner is not None else []),
        Region("dispatch", address, dispatch),
        Region("worker", WORKER - 256, capture(alloc, "worker"), "rw", True),
        Region("transport", TRANSPORT, bytes(44), "rw", True),
    ], after_allocation(alloc, 44, TRANSPORT, 0x60172040), ALLOC,
        limit=200 if owner is not None else 300)
    send = checked([
        image_region("return buffer", 0x601610CC, 0x601610E9),
        image_region("submit packet", 0x6017277A, 0x60172799),
        Region("worker", WORKER - 256, capture(packet, "worker"), "rw"),
        Region("transport", TRANSPORT, capture(packet, "transport"), "rw", True),
    ], after_allocation(packet, 0x2000, REPLY, 0x601610CC), GATE)
    desc = capture(send, "transport")
    return desc, alloc, packet, send


def transport_gate(desc, state):
    """Test the stock gate with presence set and the optional override off."""
    run = checked([
        image_region("submission gate", GATE, 0x60175FEF),
        image_region("override", 0x601805AF, 0x601805B8),
        *lens_getter(),
        Region("override flag", 0x6184E482, bytes(1)),
        Region("state", LENS + 4, word(state)),
        Region("transport", TRANSPORT, desc),
        Region("stack", WORKER - 128, bytes(160), "rw"),
    ], dict(pc=GATE, a0=TRANSPORT, sp=WORKER), SEND, breakpoints=(CALLBACK,))
    regs = run["registers"]
    if (regs["a0"] != TRANSPORT or regs["pc"] != (SEND if state & 0x8000 else CALLBACK)
            or (regs["pc"] == CALLBACK and regs["d0"] != 0x650A)):
        raise AssertionError(regs)
    return run


def process_response(request, desc, buffer, raw, retry, *, enabled=True, rejected=False,
                     delivery=None):
    """Enter via upper transport completion, or a direct local gate rejection."""
    release, empty, exhausted, error = 0x60172B0D, 0x60172B14, 0x60172BDC, 0x60172C41
    frame = capture(delivery, "stack") if delivery is not None else bytes(288)
    regions = [
        image_region("completion", 0x60180F61, 0x6018114B),
        image_region("response", CALLBACK, 0x60172C41),
        image_region("retry predicate", 0x6015C90F, 0x6015C91C),
        diagnostics_off(),
        Region("options", 0x6184E604, word(1) + bytes(16)),
        Region("retry enabled", 0x6184D730, half(int(enabled))),
        Region("counter", RETRY, half(retry), "rw", True),
        Region("stack", WORKER - 256, frame, "rw", True),
        Region("transport", TRANSPORT, desc),
        Region("dispatch", DISPATCH, request.dispatch, "rw", True),
        Region("owner", OWNER, request.owner, "rw", True),
    ]
    if buffer is not None:
        regions.append(Region("reply", REPLY, buffer))
    runs = []
    if delivery is not None:
        if rejected:
            raise AssertionError("Local rejection cannot have an upper delivery")
        regs = delivery["registers"]
    elif rejected:
        gate = transport_gate(desc, 0)
        runs.append(gate)
        regs = gate["registers"]
    else:
        entry = checked(regions, dict(pc=0x60180F61, a0=TRANSPORT, sp=WORKER, d0=raw),
                        CALLBACK, limit=500)
        runs.append(entry)
        regs = entry["registers"]
        regions = [replace(r, data=capture(entry, r.name)) if r.capture else r for r in regions]
    status = regs["d0"]
    expected_status = 0x650A if rejected else {0: 0, 1: 0x6C21, 0x6CF0: 0x6CF0}[raw]
    if (regs["pc"], regs["a0"], status) != (CALLBACK, TRANSPORT, expected_status):
        raise AssertionError("Unexpected A3 callback arguments")
    result = checked(regions, regs, release, limit=500,
                     breakpoints=(empty, exhausted, error, GATE))
    out = result["registers"]
    count = u16(capture(result, "counter"), 0)
    expected = release if buffer is not None else empty
    if status:
        if rejected or not enabled:
            expected = error
        else:
            expected = GATE if retry < 2 else exhausted
    if out["pc"] != expected or count != (retry + 1 if expected == GATE else 0):
        raise AssertionError((out, count, expected))
    if expected == GATE:
        if (out["a0"] != TRANSPORT or out["mdr"] != 0x60172C05
                or out["d2"] != status or capture(result, "owner") != request.owner
                or capture(result, "dispatch") != request.dispatch):
            raise AssertionError("Unexpected retry context")
    else:
        if expected != empty and out["a0"] != REPLY:
            raise AssertionError("Unexpected response buffer at release")
        if u16(capture(result, "dispatch"), 20) != status:
            raise AssertionError("Unexpected callback status")
    raw_field = u16(capture(result, "owner"), 0x60)
    if status and expected != GATE:
        expected_field = 0
    elif expected == release:
        expected_field = u16(buffer, 0)
    else:
        expected_field = u16(request.owner, 0x60)
    if raw_field != expected_field:
        raise AssertionError((raw_field, expected_field))
    runs.append(result)
    row = dict(transport_input=raw, status=status, counter_before=retry, counter_after=count,
               enabled=enabled, callback=hex(regs["pc"]),
               boundary=hex(expected), resubmitted=expected == GATE, **evidence(*runs))
    return result, row


def deliver_result(request, response, *, skip_copy=False):
    """Skip release, follow both callbacks and execute the relocated result copy."""
    regs = response["registers"]
    resume = {0x60172B0D: 0x60172B14, 0x60172B14: 0x60172B14,
              0x60172BDC: 0x60172BE3, 0x60172C41: 0x60172C48}[regs["pc"]]
    owner = capture(response, "owner")
    dispatch = capture(response, "dispatch")
    status = u16(dispatch, 20)
    handoff = checked([
        image_region("response notification", 0x60172B14, 0x60172C4E),
        image_region("dispatch callback", 0x60170C4B, 0x60170CB1),
        image_region("request class", 0x6017615F, 0x601761C1),
        image_region("owner callback", 0x6015C583, 0x6015C60E),
        image_region("synchronous result", SYNC, 0x6017BC46),
        diagnostics_off(),
        Region("callback option", 0x6184D7E2, bytes(1)),
        Region("stack", WORKER - 256, capture(response, "stack"), "rw", True),
        Region("packet", TRANSPORT + 18, request.transport[18:22]),
        Region("dispatch", DISPATCH, dispatch),
        Region("owner", OWNER, owner),
        Region("selector", CALLER + 8, request.frame[0x330:0x332]),
    ], dict(pc=resume, sp=regs["sp"], a2=regs["a2"]), 0x6017BC46)
    out = handoff["registers"]
    raw = u16(owner, 0x60)
    offset = out["sp"] + 12 - (WORKER - 256)
    value, = struct.unpack_from("<i", capture(handoff, "stack"), offset)
    if ((out["a0"], out["a1"], out["d0"], out["a3"]) !=
            (CALLER + 0x38, out["sp"] + 12, 4, CALLER)
            or value != (-1 if raw == 0xFFFF else 5 * raw)):
        raise AssertionError((out, raw, value))

    # Same relocation as tools/penf_color_fixtures.py. Map only the copy
    # routine from the pinned image. The negative control skips its CALL.
    original = image_region("copy source", 0x6115E68E, 0x6115E79A)
    caller = request.frame[0x328:0x388]
    stored = checked([
        image_region("copy and store status", 0x6017BC46, 0x6017BC53),
        Region("relocated copy", 0x4700148E, original.data, "rx"),
        Region("stack", WORKER - 256, capture(handoff, "stack"), "rw"),
        Region("caller", CALLER, caller, "rw", True),
    ], dict(out, pc=0x6017BC4D) if skip_copy else out, 0x6017BC53)
    expected = bytearray(caller)
    expected[10:12] = half(status)
    if not skip_copy:
        struct.pack_into("<i", expected, 0x38, value)
    if capture(stored, "caller") != expected or stored["registers"]["sp"] != out["sp"]:
        raise AssertionError("Unexpected caller write or stack imbalance")
    frame = bytearray(request.frame)
    frame[0x328:0x388] = capture(stored, "caller")
    # Resume in the original caller after the modeled wait, keeping its d2.
    returned = checked([
        image_region("return status", 0x6017BB90, 0x6017BB96),
        image_region("outer result", 0x60AB0B78, 0x60AB0BAD),
        Region("caller stack", STACK - 0x100, bytes(frame), "rw"),
        Region("source", SOURCE, request.source, "rw", True),
    ], dict(pc=0x6017BB90, sp=STACK - 16, a2=CALLER, d2=request.caller_d2), 0x60AB0BAD)
    code, count, result = struct.unpack_from("<HHi", capture(returned, "source"), 0x30)
    if (code, count, result) != (0x2002 if status else 0x2001, 1, 0 if skip_copy else value):
        raise AssertionError((code, count, result))
    return dict(raw_field=raw, converted=value, status=status, copy_executed=not skip_copy,
                outer_code=hex(code), outer_count=count, outer_value=result,
                **evidence(handoff, stored, returned))


def receive_result(request, complete, old, new, count, inhibited, expected,
                   *, skip_copy=False, retry=0):
    """Reuse the actual extractor bytes even when reported and copied counts differ."""
    desc, buffer, reported, copied, binding, extraction, completion = extract_reply(
        request.transport, half(new), half(old), count, inhibited, complete)
    raw = completion["completion_code"]
    response, step = process_response(request, desc, buffer, raw, retry)
    returned = deliver_result(request, response, skip_copy=skip_copy)
    if returned["converted"] != expected or returned["status"] != 0:
        raise AssertionError((expected, returned))
    return dict(packet=desc[18:22].hex(), previous=old, wire=new, register_count=count,
                reported=reported, copied=copied, inhibited=inhibited, response=step,
                result=returned, **evidence(binding, extraction, completion))


def retry_sequence(request, complete, errors, *, enabled=True, reject=False):
    """Carry the counter and unchanged descriptors across modeled service gaps."""
    counter = 0
    steps = []
    for raw in errors:
        response, step = process_response(
            request, request.transport, None, raw, counter, enabled=enabled, rejected=reject)
        steps.append(step)
        if not step["resubmitted"]:
            outcome = deliver_result(request, response)
            if outcome["status"] != step["status"] or outcome["outer_code"] != "0x2002":
                raise AssertionError(outcome)
            break
        # The retry call keeps the same transport pointer. Its request and
        # response descriptors were read-only and the parent fields checked.
        counter = step["counter_after"]
        gate = transport_gate(request.transport, 0x8000)
        step["gate"] = dict(destination=hex(gate["registers"]["pc"]), **evidence(gate))
    else:
        outcome = receive_result(request, complete, 0x1EE, 400, 2, False, 2000, retry=counter)
    if len(steps) != len(errors):
        raise AssertionError("Retry sequence ended before the requested error count")
    return dict(packet=request.record["packet"], local_rejection=reject, steps=steps,
                attempted_errors=len(errors), outcome=outcome)


def run_a3_checks(complete):
    requests, results, retries, nulls = [], [], [], []
    for flag in (0, 1):
        finite = build_request(2000, flag)
        infinite = build_request(None, flag)
        for request in (finite, infinite):
            gate = transport_gate(request.transport, 0x8000)
            requests.append(dict(request.record, gate=evidence(gate)))
        for new, old, count, inhibited, expected in (
                (400, 0x1EE, 2, False, 2000), (125, 0x1EE, 2, False, 625),
                (0xFFFF, 0x1EE, 2, False, -1), (0x290, 0x1EE, 2, False, 3280),
                (0x290, 0x1EE, 1, False, 2000), (0x290, 0x1EE, 0, False, 2470),
                (0x290, 400, 2, True, 2000)):
            results.append(receive_result(finite, complete, old, new, count, inhibited, expected))
        results.append(receive_result(finite, complete, 0, 125, 2, False, 625, skip_copy=True))
        results.append(receive_result(infinite, complete, 0, 125, 2, False, 625))
        results.append(receive_result(infinite, complete, 0, 0xFFFF, 2, False, -1))

        # Inject a null pointer only at completion. The native builder above
        # actually installed REPLY. No response region is mapped for this test.
        desc = finite.transport[:28] + word(0) + finite.transport[32:]
        response, step = process_response(finite, desc, None, 0, 0)
        returned = deliver_result(finite, response)
        if returned["raw_field"] != 0xA5A5 or returned["status"] != 0:
            raise AssertionError(returned)
        nulls.append(dict(packet=finite.record["packet"], response=step, result=returned))

        for errors in ((1,), (1, 0x6CF0), (1, 1, 1), (0x6CF0,) * 3):
            retries.append(retry_sequence(finite, complete, errors))
        retries.append(retry_sequence(finite, complete, (1,), enabled=False))
        retries.append(retry_sequence(finite, complete, (None,), reject=True))
    marker = 0x5AA5A55A
    prefix = request_prefix(2000, marker)
    after, = struct.unpack_from("<I", capture(prefix, "caller stack"), 0x328)
    initialized = dict(before=marker, after=after, destination=hex(prefix["registers"]["pc"]),
                       **evidence(prefix))
    return dict(a3_initialization=[initialized], a3_sync_requests=requests,
                a3_signals=[signal_boundary(m) for m in (0, 1)],
                a3_sync_results=results,
                a3_null_reply=nulls, a3_retries=retries)
