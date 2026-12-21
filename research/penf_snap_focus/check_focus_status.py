"""Bounded PEN-F 3101 Live View status and stop probes. No physical I/O."""

if __name__ == "__main__":
    raise SystemExit("Usage: sh research/penf_snap_focus/run_focus_checks.sh --compare")

from hashlib import sha256
import json
import struct

from penf_emulator import (BASE, MAIN_SHA256, Region, call_function, execute,
                           firmware, image_region)


# Synthetic objects and stack. Only PARENT and ARGS below use stock RAM addresses.
CONTEXT, TRANSPORT, REPLY, LENS, STACK = (
    0x18001000, 0x18002000, 0x18003000, 0x18004000, 0x18010000
)
PARENT, ARGS = 0x6184E3A0, 0x6184E3E8
OLD_PULSES = (0x7654, 0x3456)


def word(value):
    return struct.pack("<I", value)


def capture(result, name):
    return bytes.fromhex(next(row["hex"] for row in result["memory"] if row["name"] == name))


def checked(regions, registers, stop, *, limit=200, breakpoints=()):
    result = execute(regions, registers, stop, limit=limit, breakpoints=breakpoints)
    pc = result["registers"]["pc"]
    reason = "returned" if pc == stop else "breakpoint"
    if result["fault"] or pc not in (stop, *breakpoints) or result["status"] != reason:
        raise AssertionError(result)
    return result


def evidence(*runs):
    # Keep repeated region manifests compact. Hash the complete ordered inputs
    # (including all code and RAM hashes, registers, stop addresses and limits).
    if len({r["engine_sha256"] for r in runs}) != 1:
        raise AssertionError("Inconsistent simulator identities")
    manifest = json.dumps([r["inputs"] for r in runs], sort_keys=True, separators=(",", ":"))
    return dict(engine_sha256=runs[0]["engine_sha256"], firmware_sha256=MAIN_SHA256,
                inputs_sha256=sha256(manifest.encode()).hexdigest())


def lens_getter(present=True, pointer=LENS):
    return [
        image_region("lens getter", 0x60160FB1, 0x60160FDF),
        image_region("channel presence", 0x60158FE1, 0x60158FEE),
        Region("channel table", 0xA1C3FDEC, word(int(present))),
        Region("lens pointer", 0xA1C40090, word(pointer)),
    ]


def clock(counter=123):
    return [
        image_region("clock reader", 0x60022EE7, 0x60022F00),
        Region("modeled clock", 0x98900074, word(counter)),
    ]


def lens_mode():
    return [
        image_region("mode predicate", 0x60163A11, 0x60163A2D),
        image_region("mode pointer", 0x6016371F, 0x6016372C),
        Region("mode byte", LENS + 0x240, bytes(1)),
    ]


def status_request(argument):
    """Use one synthetic channel configuration to reach status selector 0x45."""
    request = checked([
        image_region("LV request", 0x601802CD, 0x601803F9),
        image_region("status variant", 0x6016372C, 0x6016374F),
        image_region("private data predicate", 0x601638A7, 0x601638BD),
        image_region("option getter", 0x6015EA2C, 0x6015EA35),
        image_region("lens option getter", 0x601637F2, 0x60163801),
        image_region("request gate", 0x60180841, 0x6018084A),
        *lens_mode(), *lens_getter(),
        Region("stack", STACK - 128, bytes(160), "rw"),
        Region("request flag", 0x6184E47C, bytes(2), "rw", True),
        Region("gate", 0x6184E486, bytes(2)),
        Region("option", 0x6184D7E0, bytes(1)),
        Region("lens option", LENS + 0x855E, bytes(1)),
        Region("private count", LENS + 0x856C, bytes(1)),
        Region("parent", PARENT, bytes(24), "rw", True),
        Region("arguments", ARGS, bytes(4), "rw", True),
    ], dict(pc=0x601802CD, sp=STACK, d0=argument), 0x60170610)
    parent = capture(request, "parent")
    args = capture(request, "arguments")
    selector, parameter = struct.unpack("<HH", args)
    kind = struct.unpack_from("<H", parent, 10)[0]
    if (request["registers"]["a0"] != PARENT or capture(request, "request flag") != b"\x01\0"
            or parent[4:8] != word(0x60180410) or parent[16:20] != word(ARGS)
            or (kind, selector, parameter) != (5, 0x45, 0x600 if argument else 0x602)):
        raise AssertionError((parent.hex(), args.hex()))

    # Skip queue scheduling. Resume at the type-5 table entry and intercept allocation.
    dispatch = struct.unpack_from("<I", firmware(), 0x601BD2A4 - BASE + 4 * kind)[0]
    if dispatch != 0x60170D8A:
        raise AssertionError(hex(dispatch))
    before = checked([
        image_region("type 5 dispatch", dispatch, 0x60170D90),
        image_region("request setup", 0x60174952, 0x60174960),
        Region("parent", PARENT, parent),
        Region("frame", STACK - 128, bytes(160), "rw", True),
    ], dict(pc=dispatch, sp=STACK, a2=PARENT), 0x60174960)
    regs = before["registers"]
    if regs["d0"] != 44:
        raise AssertionError(regs)
    builder = checked([
        image_region("status descriptor builder", 0x60174967, 0x60174D2E),
        image_region("selector table", 0x601BD688, 0x601BD818, "r"),
        image_region("channel predicate", 0x601636DB, 0x601636FA),
        image_region("channel getter", 0x60161313, 0x60161325),
        Region("channel state", 0xA1C492D0, bytes(2)),
        Region("channel flag", 0x6184E01C, bytes(1)),
        Region("frame", STACK - 128, capture(before, "frame"), "rw"),
        Region("arguments", ARGS, args),
        Region("transport", TRANSPORT, bytes(44), "rw", True),
    ], dict(pc=0x60174967, sp=regs["sp"], a2=regs["a2"], d3=regs["d3"], a0=TRANSPORT),
        0x60174D2E)
    desc = capture(builder, "transport")
    packet = desc[18:22]
    if (desc[:4] != word(PARENT) or desc[8:12] != word(0x60174D81)
            or packet != b"\xc1\x80" + args[2:]):
        raise AssertionError(desc.hex())
    record = dict(argument=argument, selector=selector, parameter=parameter,
                  packet=packet.hex(), **evidence(request, before, builder))
    return (parent, args, desc), record


def response_bytes(flags, pulses, raw_distance=400):
    return (struct.pack("<IBBH", flags, 0x47, 0x23, raw_distance) + bytes(20)
            + struct.pack(f"<{len(pulses)}H", *pulses))


def status_reply(request, flags, pulses, *, raw_distance=400, **options):
    return parse_status(request, response_bytes(flags, pulses, raw_distance), **options)


def execute_status(request, reply, *, status=0, has_reply=True, enabled=True,
                   retain_frame=False, prior=None, counter=123):
    """Run the stock LV parser and optionally keep its caller frame for follow-up."""
    parent, args, desc = request
    initial = bytearray(0x230)
    struct.pack_into("<I", initial, 4, 0xAA558183)
    struct.pack_into("<B", initial, 0x24, 2)
    struct.pack_into("<HH", initial, 0x26, *OLD_PULSES)
    struct.pack_into("<II", initial, 0x228, 17, 0xBAADF00D)
    if prior is not None:
        initial = prior
    entry, = struct.unpack_from("<I", desc, 8)
    desc = desc[:28] + word(REPLY if has_reply else 0) + desc[32:]
    # Stop on the error/empty-buffer paths or just after parser return.
    parsed, error, empty = 0x60174E57, 0x60175130, 0x60175102
    result = checked([
        image_region("status callback", entry, parsed),
        image_region("status parser", 0x601651C7, 0x6016549C),
        image_region("parser gate", 0x6015C90F, 0x6015C91C),
        image_region("little-endian readers", 0x60188CC7, 0x60188CFC),
        image_region("status flag update", 0x60165775, 0x601657A7),
        image_region("override getter", 0x6015F57A, 0x6015F583),
        *lens_mode(), *clock(counter),
        Region("parser enabled", 0x6184D730, struct.pack("<H", int(enabled))),
        Region("callback global", 0x6184E068, bytes(2), "rw"),
        Region("status override", 0x6184D81A, bytes(1)),
        Region("diagnostics", 0x6184E044, bytes(4)),
        Region("stack", STACK - 0x310, bytes(0x330), "rw", retain_frame),
        Region("transport", TRANSPORT, desc),
        Region("parent", PARENT, parent, "rw", True),
        Region("arguments", ARGS, args),
        *([Region("reply", REPLY, reply)] if reply is not None else []),
        Region("lens pointer", 0xA1C40090, word(LENS)),
        Region("lens", LENS, bytes(initial), "rw", True),
        Region("lens flags", LENS + 0x2114, bytes(1), "rw"),
    ], dict(pc=entry, a0=TRANSPORT, d0=status, sp=STACK), parsed, limit=600,
        breakpoints=(error, empty))
    return result, initial


def parse_status(request, reply, *, status=0, has_reply=True, enabled=True):
    """Resume at the selected callback with the synthetic response already buffered."""
    parent, args, desc = request
    count = {0x600: 1, 0x602: 2}[struct.unpack_from("<H", args, 2)[0]]
    flags, zoom, focus, raw_distance = struct.unpack_from("<IBBH", reply)
    pulses = struct.unpack(f"<{count}H", reply[28:])
    result, initial = execute_status(request, reply, status=status, has_reply=has_reply,
                                     enabled=enabled)
    parsed, error, empty = 0x60174E57, 0x60175130, 0x60175102
    end = result["registers"]["pc"]
    data = capture(result, "lens")
    if end != (error if status else empty if not has_reply else parsed):
        raise AssertionError(hex(end))
    record = dict(packet=desc[18:22].hex(), reply=reply.hex(), status=status,
                  has_reply=has_reply, enabled=enabled,
                  destination=hex(end), **evidence(result))
    if end == parsed:
        parser_status, = struct.unpack_from("<H", capture(result, "parent"), 20)
        if parser_status != (0 if enabled else 0x6407):
            raise AssertionError(hex(parser_status))
        record["parser_status"] = parser_status
    if end != parsed or not enabled:
        if data != initial:
            raise AssertionError("Unexpected descriptor update")
        return None, record

    actual = dict(state=struct.unpack_from("<I", data, 4)[0], zoom=data[8], focus=data[9],
                  distance=struct.unpack_from("<i", data, 12)[0], valid=data[0x24],
                  slots=struct.unpack_from("<HH", data, 0x26),
                  state_time=struct.unpack_from("<I", data, 0x228)[0],
                  status_private=struct.unpack_from("<I", data, 0x22C)[0])
    slots = list(OLD_PULSES)
    for index, value in enumerate(pulses):
        if value != 0x8000:
            slots[index] = value
    expected = dict(state=flags, zoom=zoom, focus=focus,
                    distance=-1 if raw_distance == 0xFFFF else raw_distance * 5,
                    valid=sum(v != 0x8000 for v in pulses), slots=tuple(slots),
                    state_time=0x3FFFFFFF - 123, status_private=0)
    if actual != expected:
        raise AssertionError((actual, expected))
    return data, dict(record, **actual)


def extract_reply(desc, wire, previous, register_count, inhibited, complete):
    """Run the same bounded receive path for C1/80 and B0/B1 A3."""
    packet = desc[18:22]
    if packet[:2] == b"\xc1\x80":
        reported = register_count - 1
        argument = Region("stack argument", STACK + 16, word(TRANSPORT))
    elif packet[:2] in (b"\xb0\xa3", b"\xb1\xa3"):
        reported = register_count
        argument = Region("stack argument", STACK + 12, word(TRANSPORT + 19) + word(TRANSPORT))
    else:
        raise ValueError("Unsupported receive probe")
    if not 0 <= reported <= len(wire) <= len(previous):
        raise ValueError("Invalid receive fixture")
    active = 0x18008000
    binding = checked([
        image_region("reply pointer setup", 0x601813B0, 0x6018140F),
        argument,
        Region("transport", TRANSPORT, desc),
        Region("active", active, bytes(52), "rw", True),
    ], dict(pc=0x601813B0, sp=STACK, a3=active, d3=TRANSPORT + 18), 0x6018140F)
    low = bytearray(capture(binding, "active"))
    if low[40:44] != word(REPLY):
        raise AssertionError(low.hex())
    low[10:14] = packet
    controller = 0x01100000 if inhibited else 0x00100000
    registers = [Region("receive registers", 0x9BB000D8, wire[:reported])] if reported else []
    extraction = checked([
        image_region("receive dispatch", 0x6017D0E3, 0x6017D165),
        image_region("receive extractor", 0x6017DD81, 0x6017DE8A),
        Region("stack", STACK - 128, bytes(160), "rw"),
        Region("active pointer", 0x6184E33C, word(active)),
        Region("active", active, bytes(low), "rw", True),
        Region("diagnostics", 0x6184E044, bytes(4)),
        Region("controller state", 0x9BB00014, bytes(4)),
        Region("modeled count", 0x9BB0003C, word(register_count)),
        *registers,
        Region("buffer", REPLY, previous + b"\xa5", "rw", True),
    ], dict(pc=0x6017D0E3, sp=STACK, d0=controller), 0x6017DE8A, limit=800)
    count, = struct.unpack_from("<H", capture(extraction, "active"), 36)
    copied = extraction["registers"]["a3"]
    buffer = capture(extraction, "buffer")
    if (count != reported or copied != (0 if inhibited else reported)
            or buffer != wire[:copied] + previous[copied:] + b"\xa5"):
        raise AssertionError((count, copied, buffer.hex()))

    # Resume at the post-extraction decision and model the transfer of count
    # to the upper descriptor across the intervening callback and queue.
    completion = complete(controller, 0, 0, True, packet=packet)
    desc = desc[:24] + struct.pack("<H", count) + desc[26:]
    return desc, buffer[:-1], count, copied, binding, extraction, completion


def receive_status(request, slots, short, inhibited, complete):
    """Track actual copy length independently of the transport's reported count."""
    parent, args, desc = request
    packet = desc[18:22]
    desc = desc[:28] + word(REPLY) + desc[32:]
    wire = response_bytes(0x102, (0x1234,) * slots)
    previous = response_bytes(0x100, (0x5678,) * slots)
    register_count = len(wire) - int(short) + 1
    desc, buffer, count, copied, binding, extraction, completion = extract_reply(
        desc, wire, previous, register_count, inhibited, complete)
    upper = checked([
        image_region("upper completion", 0x60180F61, 0x6018114B),
        Region("stack", STACK - 96, bytes(128), "rw"),
        Region("transport", TRANSPORT, desc),
        Region("diagnostics", 0x6184E044, bytes(4)),
        Region("completion options", 0x6184E604, word(1) + bytes(16)),
    ], dict(pc=0x60180F61, sp=STACK, a0=TRANSPORT, d0=completion["completion_code"]),
        0x60174D81)
    regs = upper["registers"]
    if regs["a0"] != TRANSPORT or regs["d0"] != 0:
        raise AssertionError(regs)
    _, parsed = parse_status((parent, args, desc), buffer, status=regs["d0"])
    return dict(controller=hex(completion["status"]), register_count=register_count,
                reported=count, copied=copied, parsed=parsed,
                **evidence(binding, extraction, completion, upper))


def bind_lens_context():
    """Execute the stock context assignment, with distinct synthetic channel pointers."""
    alternate = LENS + 0x1000
    result = checked([
        image_region("context setup", 0x60472F28, 0x60472F40),
        image_region("bind primary", 0x6046AB61, 0x6046AB70),
        image_region("getter wrappers", 0x6015C8FD, 0x6015C90F),
        image_region("direct getter", 0x60161037, 0x60161059),
        image_region("presence getter", 0x60160FB1, 0x60160FDF),
        image_region("channel presence", 0x60158FE1, 0x60158FEE),
        Region("stack", STACK - 64, bytes(80), "rw"),
        Region("context pointers", CONTEXT + 28, b"\xa5" * 8, "rw", True),
        Region("both channels present", 0xA1C3FDEC, struct.pack("<HH", 1, 1)),
        Region("primary pointer", 0xA1C40090, word(LENS)),
        Region("alternate pointer", 0xA1C492D4, word(alternate)),
    ], dict(pc=0x60472F28, a2=CONTEXT, sp=STACK), 0x60472F40, limit=80)
    if capture(result, "context pointers") != word(LENS) + word(alternate):
        raise AssertionError(result)
    return result


def stop_decisions(data, *, present=True, code=0x600, replace_pointer=False):
    """Keep the context across the modeled gap between binding and checking."""
    binding = bind_lens_context()
    pointer = LENS + 0x2000 if replace_pointer else LENS
    state, = struct.unpack_from("<I", data, 4)
    regions = [
        *lens_getter(present, pointer), *clock(),
        image_region("presence wrapper", 0x6015C8FD, 0x6015C906),
        image_region("diagnostic pointer", 0x60478BBE, 0x60478BC7),
        Region("diagnostics", 0x618A36A0, bytes(4)),
        Region("stack", STACK - 128, bytes(384), "rw"),
        Region("context info", CONTEXT + 28, capture(binding, "context pointers")),
        Region("context code pointer", CONTEXT + 12, word(CONTEXT + 0x100)),
        Region("context code", CONTEXT + 0x104, struct.pack("<H", code)),
        Region("lens", LENS, data),
    ]
    if replace_pointer:
        # Distinguish the old context from a new global by opposing bit 1.
        regions.append(Region("different lens", pointer + 4, word(state ^ 2) + data[8:9]))
    # End before RET or the next service call. No waiting or motor simulation.
    first_ret, second_ret = 0x6046DB53, 0x6046E026
    first = checked([
        image_region("check lens stop", 0x6046D52C, first_ret), *regions,
    ], dict(pc=0x6046D52C, sp=STACK, a0=CONTEXT), first_ret,
        breakpoints=(0x6046D6DE,))
    second = checked([
        image_region("check lens stop 2", 0x6046DB56, second_ret), *regions,
    ], dict(pc=0x6046DB56, sp=STACK, a0=CONTEXT, d2=0xA5), second_ret,
        breakpoints=(0x6046DD22, 0x6046DDA9))
    destinations = (first["registers"]["pc"], second["registers"]["pc"])
    if present and state & 2:
        special = (code & 0xFFF) == 0x500 or state & 0x100
        expected = (0x6046D6DE, 0x6046DDA9 if special else 0x6046DD22)
    else:
        expected = (first_ret, second_ret)
        for run in (first, second):
            if run["registers"]["d0"] != int(not present):
                raise AssertionError(run["registers"])
    if destinations != expected:
        raise AssertionError((destinations, expected))
    return dict(state=state, present=present, code=code, valid=data[0x24],
                replaced_pointer=replace_pointer,
                slots=struct.unpack_from("<HH", data, 0x26),
                destinations=[hex(pc) for pc in destinations],
                return_values=[run["registers"]["d0"] if pc == ret else None
                               for run, pc, ret in zip((first, second), destinations,
                                                       (first_ret, second_ret))],
                **evidence(binding, first, second))


def diagnostic_fields():
    """Check stock dump arguments at printer boundaries, without running a printer."""
    setup = checked([
        image_region("dump setup", 0x601680A3, 0x601680C4), *lens_getter(),
        Region("stack", STACK - 128, bytes(160), "rw"),
    ], dict(pc=0x601680A3, sp=STACK), 0x600230A7)
    base = setup["registers"]["a2"]
    if base != LENS + 4:
        raise AssertionError(hex(base))
    # Each fresh window maps only the claimed field. A different offset,
    # even with identical bytes, or a wider read must fault.
    runs = [setup]
    fields, labels, widths = {}, {}, {}
    for start, end, offset, size, label, address in (
            (0x601680C4, 0x601680D2, 4, 4, "state", 0x601BADE1),
            (0x601680D2, 0x601680E3, 8, 1, "zm_enc", 0x601BADF5),
            (0x601680E3, 0x601680F4, 9, 1, "fc_enc", 0x601BAE09),
            (0x601680F4, 0x60168104, 12, 4, "obj_dst", 0x601BAE1D),
            (0x601681CA, 0x601681DB, 0x228, 4, "state_time", 0x601BAECF),
            (0x601681DB, 0x601681EC, 0x22C, 4, "status_private", 0x601BAEE3)):
        field = word(0x12345A00 | offset)[:size]
        result = checked([
            image_region("dump field", start, end),
            Region("stack", STACK - 160, bytes(164) + word(base) + bytes(16), "rw"),
            Region("lens", LENS + offset, field),
        ], dict(pc=start, sp=STACK, a2=base, d0=0xA5A5), 0x6016C18D, limit=15)
        regs = result["registers"]
        pos = regs["a0"] - BASE
        name = firmware()[pos:pos + 20].split(b"=", 1)[0].rstrip()
        if (regs["a0"] != address or name != label.encode() or regs["mdr"] != end
                or regs["d0"] != int.from_bytes(field, "little")):
            raise AssertionError((label, regs))
        runs.append(result)
        fields[label] = hex(offset)
        labels[label] = hex(regs["a0"])
        widths[label] = len(field)
    return dict(offsets=fields, labels=labels, mapped_bytes=widths, **evidence(*runs))


def apply_d1_reply(data, extraction):
    """Reuse the LV descriptor. The D1 parser gets the actual extractor output."""
    reply = bytes.fromhex(extraction["reply"])
    result = call_function(0x60162810, 0x60162875, 0x80, 8, [
        image_region("little-endian reader", 0x60188CC7, 0x60188CD4),
        *clock(12),
        Region("response", REPLY, reply),
        Region("lens pointer", 0xA1C40090, word(LENS)),
        Region("lens", LENS, data, "rw", True),
    ], {"d0": REPLY}, limit=150)
    if result["fault"] or result["status"] != "returned":
        raise AssertionError(result)
    updated = capture(result, "lens")
    verify_d1_update(data, reply, updated)
    return updated, result


def verify_d1_update(data, reply, updated, *, counter=12):
    pulse, marker, flags = struct.unpack("<HBB", reply)
    expected = bytearray(data)
    expected[4], expected[8], expected[0x24] = flags, marker, 1
    struct.pack_into("<H", expected, 0x26, pulse)
    struct.pack_into("<I", expected, 0x228, 0x3FFFFFFF - counter)
    if updated != expected:
        raise AssertionError("Unexpected D1 update after LV")


def recheck_after_d1(data, extraction):
    updated, result = apply_d1_reply(data, extraction)
    return dict(prior_state=struct.unpack_from("<I", data, 4)[0],
                copied=extraction["copied_count"], reply=extraction["reply"],
                state_time=struct.unpack_from("<I", updated, 0x228)[0],
                parser=evidence(extraction, result), decisions=stop_decisions(updated))


def run_status_checks(receive_copy, complete):
    single, one = status_request(1)
    pair, two = status_request(0)
    replies, decisions, forced = [], [], []
    for state, pulses in (
            (0, (100,)), (2, (100,)), (0x100, (100,)), (0x102, (100,)),
            (0, (0x8000,)), (0, (100, 125)), (0, (0x8000, 125)),
            (0, (100, 0x8000)), (0, (0x8000, 0x8000))):
        data, reply = status_reply(single if len(pulses) == 1 else pair, state, pulses)
        replies.append(reply)
        decisions.append(stop_decisions(data))
        if state == 2:
            decisions.append(stop_decisions(data, code=0x500))
            decisions.append(stop_decisions(data, present=False))
            decisions.extend(stop_decisions(data, code=(high << 12) | low)
                             for high in range(1, 16) for low in (0x500, 0x600))
        if pulses == (0x8000, 0x8000):
            prior = decisions[-1]
            if prior["valid"] or prior["slots"] != OLD_PULSES:
                raise AssertionError(prior)
            # Contrast the retained slots with a separate, imposed RAM image.
            altered = bytearray(data)
            struct.pack_into("<HH", altered, 0x26, *pulses)
            forced.append(dict(prior_slots=prior["slots"], **stop_decisions(bytes(altered))))
    for options in (dict(raw_distance=0xFFFF), dict(status=0x6CF0),
                    dict(has_reply=False), dict(enabled=False)):
        _, reply = status_reply(single, 0, (0xFFFF,), **options)
        replies.append(reply)
    replaced = []
    for state in (0, 2):
        data, _ = status_reply(single, state, (100,))
        replaced.append(stop_decisions(data, replace_pointer=True))
    prior, initial = status_reply(single, 0x102, (150,))
    previous = bytes.fromhex("64004781")
    histories = []
    for inhibited, wire in ((False, "64004783"), (True, "64004783"),
                            (False, "64004781"), (False, "00804781")):
        extraction = receive_copy(inhibited, previous.hex() if inhibited else wire,
                                  initial=previous, wire=bytes.fromhex(wire))
        histories.append(dict(lv=initial, wire=wire, **recheck_after_d1(prior, extraction)))
    received = [receive_status(request, slots, short, inhibited, complete)
                for request, slots in ((single, 1), (pair, 2))
                for short, inhibited in ((False, False), (True, False), (False, True))]
    return dict(lv_changed_pointer=replaced, lv_receive=received, lv_then_d1=histories,
                lv_status_requests=[one, two], lv_status_replies=replies,
                lv_stop_decisions=decisions, forced_stop_slots=forced,
                lens_dump_fields=[diagnostic_fields()])
