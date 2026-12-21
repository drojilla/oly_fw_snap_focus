"""Bounded PEN-F E122 3101 software queue ordering and capacity probes."""

if __name__ == "__main__":
    raise SystemExit("Usage: sh research/penf_snap_focus/run_focus_checks.sh --compare")

from dataclasses import dataclass, replace
from itertools import product
import struct

from check_focus_a3 import CALLBACK, WORKER, build_transport, diagnostics_off, half, u16
from check_focus_callbacks import D1_RELEASE, d1_handoff, d1_parser_code, ring_history_step
from check_focus_status import (
    CONTEXT, LENS, REPLY, TRANSPORT, capture, checked, clock, evidence, parse_status, response_bytes,
    status_request, verify_d1_update, word,
)
from check_focus_transport import (
    ACTIVE, INHIBIT, QUEUES, RECEIVE, UPPER, activate, notify, queue_insert, receive, saved, stack,
    start_consumer,
)
from penf_emulator import Region, call_function, execute, image_region


# Use a second synthetic RAM allocation at the producer boundary. Neither
# address is a claim about the stock allocator or simultaneous requests.
SECOND_OFFSET = 0x8000
AFTER_UPPER = 0x60080741
IRQ_EXIT = 0x600806A8


@dataclass(frozen=True)
class Completion:
    handoff: dict
    descriptor: bytes
    buffer: bytes
    offset: int
    record: dict

    @property
    def address(self):
        return TRANSPORT + self.offset


def prepare_completion(desc, pulse, offset=0):
    """Run one independent transfer through notification before placing it on a ring."""
    active, pending, activation = activate(desc)
    previous = bytes.fromhex("65004700")
    wire = bytes(4) if pulse is None else struct.pack("<HBB", pulse, 0x47, 0)
    bits = RECEIVE | INHIBIT if pulse is None else RECEIVE
    done, buffer, irq = receive(active, previous, wire, None, [(bits, 0)])
    handoff, updated, notification = notify(desc, pending, done)
    if notification["upper_count"] != 4 or buffer != (previous if pulse is None else wire):
        raise AssertionError("Unexpected D1 queue input")
    if offset:
        updated = updated[:28] + word(REPLY + offset) + updated[32:]
        handoff = dict(handoff, registers=dict(handoff["registers"], a1=TRANSPORT + offset))
    record = dict(register_pulse=pulse, copied=irq["copied"], buffer=buffer.hex(),
                  upper_count=notification["upper_count"], address=hex(TRANSPORT + offset),
                  activation=activation["inputs_sha256"], irq=irq["inputs_sha256"],
                  notification=notification["inputs_sha256"])
    return Completion(handoff, updated, buffer, offset, record)


def insert(cpu, data, completion):
    updated, row, runs = queue_insert(completion.handoff, cpu, data)
    if row["full"]:
        raise AssertionError(row)
    return updated, dict(cpu=cpu, slot=(row["write"] + 1) & 31,
                         address=hex(completion.address), inputs_sha256=evidence(*runs)["inputs_sha256"])


def indices(data):
    write, read = struct.unpack_from("<II", data, 0x180)
    return dict(write=write, read=read)


def consume(cpu, data, inputs, *, append=None, retire=False, fillers=0):
    """Preserve the consumer stack and ring while modeling the upper callback returns."""
    descriptors = [Region(name, item.address, item.descriptor) for name, item in inputs.items()]
    regions, irq, call = start_consumer(cpu, data, descriptors)
    runs = [irq, call]
    before = indices(data)
    pending = (before["write"] - before["read"]) & 31
    if not 0 <= fillers <= pending:
        raise ValueError("Invalid number of prefilled queue entries")
    calls = []
    retired = set()
    insertion = None
    for index in range(pending):
        args = call["registers"]
        slot = (before["read"] + index + 1) & 31
        upper, address, status = struct.unpack_from("<IIH", data, slot * 12)
        if (upper != UPPER or args["pc"] != UPPER or args["mdr"] != AFTER_UPPER
                or (args["a0"], args["d0"]) != (address, status)
                or capture(call, "queue") != data):
            raise AssertionError("Unexpected D1 dequeue order or premature index change")
        if index < fillers:
            if (address, status) != (CONTEXT, 0x6CF0):
                raise AssertionError("Unexpected prefilled queue entry")
        elif address in retired:
            # Independent lifetime control. Never resume this unmapped read.
            stopped = execute(regions, args, CALLBACK, limit=200)
            fault = stopped["fault"]
            if (stopped["status"] != "memory_fault" or fault["pc"] != 0x60181146
                    or fault["address"] != address + 8 or fault["access"] != "read"
                    or fault["size"] != 4 or capture(stopped, "queue") != data):
                raise AssertionError("Unexpected retired transport boundary")
            return None, dict(cpu=cpu, before=before, callbacks=calls, slot=slot,
                              descriptor=hex(address), pc=hex(fault["pc"]), access=fault["access"],
                              address=hex(fault["address"]), size=fault["size"],
                              **evidence(*runs, stopped)), None
        else:
            terminal = checked(regions, args, CALLBACK)
            runs.append(terminal)
            out = terminal["registers"]
            if (out["a0"], out["d0"]) != (address, 0) or capture(terminal, "queue") != data:
                raise AssertionError("Unexpected D1 callback argument")
            calls.append(dict(slot=slot, address=hex(out["a0"]), status=out["d0"], **indices(data)))
            if retire:
                retired.add(address)
                regions = [r for r in regions if r.address != address]
        if append is not None and index == 0:
            data, insertion = insert(cpu, data, append)
            regions = [replace(r, data=data) if r.name == "queue" else r for r in regions]
        # The parser is probed separately with the observed arguments. Resume
        # at the link saved by the consumer without assuming any service effects.
        call = checked(regions, dict(args, pc=AFTER_UPPER, d0=0), IRQ_EXIT, breakpoints=(UPPER,))
        runs.append(call)
        regions = saved(regions, call)
    updated = capture(call, "queue")
    if call["registers"]["pc"] != IRQ_EXIT or updated != data[:0x184] + word(before["write"]):
        raise AssertionError("Unexpected queue state at the software interrupt exit")
    record = dict(cpu=cpu, before=before, callbacks=calls, after=indices(updated),
                  inputs_sha256=evidence(*runs)["inputs_sha256"])
    if fillers:
        record["fillers"] = fillers
    return updated, record, insertion


def schedule(cpu, mode, inputs):
    """Exercise one ring across wraparound or two independently serviced rings."""
    split = mode in ("old_first", "replacement_first")
    other = (cpu + 1) % len(QUEUES) if split else cpu
    queues = {cpu: b"\xa5" * 0x180 + word(30) * 2}
    if split:
        queues[other] = b"\xa5" * 0x180 + word(31) * 2
    queues[cpu], first = insert(cpu, queues[cpu], inputs["old"])
    delayed = mode == "append_during"
    if not delayed:
        queues[other], second = insert(other, queues[other], inputs["replacement"])
    order = [cpu, other] if split or delayed else [cpu]
    if mode == "replacement_first":
        order.reverse()
    passes = []
    for index, owner in enumerate(order):
        append = inputs["replacement"] if delayed and index == 0 else None
        queues[owner], result, insertion = consume(owner, queues[owner], inputs, append=append)
        if insertion is not None:
            second = insertion
        passes.append(result)
    if any(indices(q)["read"] != indices(q)["write"] for q in queues.values()):
        raise AssertionError("A completion is still pending")
    return [first, second], passes


def slot_write_boundary(data, item):
    """Make just the first slot read-only in a separate parser run. Never resume it."""
    run = call_function(0x60162810, 0x60162875, 0x80, 8, [
        image_region("little-endian reader", 0x60188CC7, 0x60188CD4),
        *clock(11),
        Region("response", REPLY, item.buffer),
        Region("lens pointer", 0xA1C40090, word(LENS)),
        Region("lens prefix", LENS, data[:0x26], "rw", True),
        Region("first slot", LENS + 0x26, data[0x26:0x28], "r", True),
        Region("lens tail", LENS + 0x28, data[0x28:], "rw", True),
    ], {"d0": REPLY}, limit=150)
    fault = run["fault"]
    if (run["status"] != "memory_fault" or run["registers"]["pc"] != 0x60162822
            or fault["pc"] != 0x60162822 or fault["address"] != LENS + 0x26
            or fault["access"] != "write" or fault["size"] != 2
            or capture(run, "first slot") != data[0x26:0x28]):
        raise AssertionError("Unexpected D1 slot write boundary")
    return dict(source=item.record, pc=hex(fault["pc"]), access=fault["access"],
                offset=fault["address"] - LENS, size=fault["size"],
                prior_pulse=int.from_bytes(data[0x26:0x28], "little"), **evidence(run))


def occupied_ring(count):
    """Leave the next insertion at slot zero. Existing entries are inert fixtures."""
    data = bytearray(b"\xa5" * 0x180 + word(31) + word(31 - count))
    for slot in range(32 - count, 32):
        struct.pack_into("<IIH", data, slot * 12, UPPER, CONTEXT, 0x6CF0)
    return bytes(data)


def producer_return(cpu, data, item, *, map_request=True, finish=False, counter=11):
    """Follow insertion status through the request write and back to the IRQ clock call."""
    updated, row, (enter, put) = queue_insert(item.handoff, cpu, data)
    regions = [
        image_region("producer tail", 0x60080573, 0x6008058C),
        image_region("notification return", 0x60180EDE, 0x60180F61),
        image_region("active return", 0x6018152D, 0x60181530),
        image_region("final clock call", 0x6017D462, 0x6017D469),
        *clock(counter),
        Region("stack", WORKER - 256, capture(put, "stack"), "rw", True),
        Region("queue", QUEUES[cpu], updated, "rw", True),
    ]
    request = checked(regions, put["registers"], 0x60086D2C)
    regs = request["registers"]
    if regs["mdr"] != 0x60080578 or regs["d0"] != 30:
        raise AssertionError("Unexpected software interrupt service")
    # Model the service return using its caller's stack. The unmapped controls
    # terminate here on the first write and are never resumed.
    args = dict(regs, pc=regs["mdr"], sp=put["registers"]["sp"], d0=0)
    after = saved(regions, request)
    if not map_request:
        boundary = execute(after, args, 0x60086C54, limit=30)
        fault = boundary["fault"]
        if (boundary["status"] != "memory_fault" or boundary["registers"]["pc"] != 0x6008057A
                or fault["address"] != 0x9B8000F4 or fault["size"] != 4 or fault["access"] != "write"
                or boundary["registers"]["d0"] != 1 or capture(boundary, "queue") != updated):
            raise AssertionError("Unexpected software interrupt write boundary")
        return updated, dict(row, pc=hex(fault["pc"]), address=hex(fault["address"]),
                             access=fault["access"], size=fault["size"], value=boundary["registers"]["d0"],
                             **evidence(enter, put, request, boundary))

    # Use the same write-only request register as the repository runtime model.
    after.append(Region("IRQ 30", 0x9B8000F4, bytes(4), "w", True))
    restore = checked(after, args, 0x60086C54)
    regs = restore["registers"]
    if regs["mdr"] != 0x60080587 or capture(restore, "IRQ 30") != word(1):
        raise AssertionError("Unexpected IRQ request or interrupt restoration")
    # Skip interrupt restoration without delivering the software interrupt.
    after = saved(after, restore)
    returned = checked(after, dict(regs, pc=regs["mdr"], sp=args["sp"], d0=0), 0x60180F4C)
    active = checked(saved(after, returned), returned["registers"], 0x6018152D)
    irq = checked(saved(after, active), active["registers"], 0x6017D462)
    timed = checked(saved(after, irq), irq["registers"], 0x6017D469)
    values = [run["registers"]["d0"] for run in (returned, active, irq)]
    if (values != [row["insertion_status"]] * 3 or timed["registers"]["d0"] != 0x3FFFFFFF - counter
            or capture(timed, "queue") != updated or capture(timed, "IRQ 30") != word(1)):
        raise AssertionError("Unexpected status after queue insertion")
    runs = [enter, put, request, restore, returned, active, irq, timed]
    if finish:
        regions = saved(after, timed) + [
            image_region("timestamp store", 0x6017D469, 0x6017D472),
            image_region("IRQ", 0x6017CF68, 0x6017D168),
            Region("completion time", 0x6184E368, word(0xA5A5A5A5), "rw", True),
        ]
        stored = checked(regions, timed["registers"], 0x6017D071)
        # The zero return address comes from the original synthetic worker stack.
        exit_run = checked(saved(regions, stored), stored["registers"], 0)
        stamp = timed["registers"]["d0"]
        if (capture(exit_run, "completion time") != word(stamp)
                or capture(exit_run, "queue") != updated
                or exit_run["registers"]["sp"] != WORKER or exit_run["registers"]["d0"] != stamp):
            raise AssertionError("Unexpected transport IRQ return")
        row.update(counter=counter, timestamp=stamp, irq_return=exit_run["registers"]["d0"],
                   stack_restored=True)
        runs.extend((stored, exit_run))
    return updated, dict(row, after=indices(updated), request=1, returns=values,
                         after_clock=timed["registers"]["d0"], **evidence(*runs))


def capacity_case(cpu, count, inputs):
    """Submit two D1 completions at opposite ends of one existing consumer pass."""
    data = occupied_ring(count)
    regions, irq, call = start_consumer(cpu, data, [])
    attempts, runs = [], [irq, call]
    for index in range(count):
        args = call["registers"]
        if (args["pc"] != UPPER or args["mdr"] != AFTER_UPPER or args["a0"] != CONTEXT
                or args["d0"] != 0x6CF0 or capture(call, "queue") != data):
            raise AssertionError("Unexpected callback or early movement of the read index")
        if index in (0, count - 1):
            name = "old" if index == 0 else "replacement"
            data, attempt = producer_return(cpu, data, inputs[name])
            attempts.append(dict(attempt, query=name, during_callback=index + 1))
            regions = [replace(r, data=data) if r.name == "queue" else r for r in regions]
        # Model only the return of each filler. No descriptor is mapped for it.
        call = checked(regions, dict(args, pc=AFTER_UPPER, d0=0), IRQ_EXIT, breakpoints=(UPPER,))
        runs.append(call)
        regions = saved(regions, call)
    drained = capture(call, "queue")
    if call["registers"]["pc"] != IRQ_EXIT or drained != data[:0x184] + word(31):
        raise AssertionError("Unexpected end of the prefilled queue pass")

    # Independent insertions using the same completed transfer on either side
    # of read-index publication. Keep the original second pass unchanged.
    retained, during = producer_return(cpu, data, inputs["replacement"])
    requeued, control = producer_return(cpu, drained, inputs["replacement"])
    final, follow, _ = consume(cpu, drained, inputs)
    delivered = [entry["address"] for entry in follow["callbacks"]]
    expected = [hex(inputs[name].address) for name in ("old", "replacement")][:31 - count]
    if control["full"] or delivered != expected or indices(final)["read"] != indices(final)["write"]:
        raise AssertionError("Unexpected D1 delivery after draining the prefilled queue")
    original = dict(cpu=cpu, occupied=count, attempts=attempts, drained=indices(drained),
                    after_exit_control=control, second_pass=follow, **evidence(*runs))
    if not during["full"] or retained != data:
        raise AssertionError("Unexpected space before read-index publication")
    _, batch, _ = consume(cpu, requeued, inputs)
    if [c["address"] for c in batch["callbacks"]] != expected + [hex(inputs["replacement"].address)]:
        raise AssertionError("Unexpected delivery after repeat insertion")
    retry = dict(cpu=cpu, occupied=count, replacement=inputs["replacement"].record,
                 attempts=[attempts[-1], during, control], second_pass=batch, **evidence(*runs))
    return original, retry, requeued


def reply_lifetime(cpu, data, inputs, builder, baseline, mode):
    """Keep the repeated descriptor mapped and vary only its reply before slot 2."""
    parent = bytes.fromhex(builder["descriptor"]).ljust(68 + 0x77, b"\0")
    regions, irq, call = start_consumer(cpu, data, [
        *d1_parser_code(), *clock(13),
        Region("retry counter", 0x6184E068, b"\xa5\xa5", "rw", True),
        Region("parent", 0x6184E3B8, parent, "rw", True),
        Region("lens pointer", 0xA1C40090, word(LENS)),
        Region("lens", LENS, baseline, "rw", True),
        Region("D1 flag", 0xA1C3FE00, bytes(2), "rw", True),
        *[Region(name, item.address, item.descriptor) for name, item in inputs.items()],
        *[Region(name + " reply", REPLY + item.offset, item.buffer) for name, item in inputs.items()],
    ])
    runs = [irq, call]
    updates = []
    record = dict(cpu=cpu, mode=mode, before=indices(data), updates=updates)
    lens = baseline
    for slot, name in enumerate(("old", "replacement", "replacement")):
        item = inputs[name]
        reply, destination = item.buffer, REPLY + item.offset
        counter = 13 - slot
        regions = [replace(r, data=word(counter)) if r.name == "modeled clock" else r for r in regions]
        if slot == 2 and mode == "retired":
            regions = [r for r in regions if r.address != destination]
        elif slot == 2 and mode == "changed":
            # A synthetic RAM substitution. No second receive interrupt occurs.
            reply = half(103) + reply[2:]
            regions = [replace(r, data=reply) if r.address == destination else r for r in regions]
        args = call["registers"]
        if (args["pc"], args["mdr"], args["a0"], args["d0"]) != (UPPER, AFTER_UPPER, item.address, 0):
            raise AssertionError("Unexpected repeated D1 entry")
        callback = checked(regions, args, CALLBACK)
        regs = callback["registers"]
        if (regs["a0"], regs["d0"]) != (item.address, 0):
            raise AssertionError("Unexpected D1 parser inputs")
        parsed = execute(saved(regions, callback), regs, D1_RELEASE, limit=450)
        runs.extend((callback, parsed))
        if capture(parsed, "queue") != data:
            raise AssertionError("Queue changed before callback return")
        updated, result = capture(parsed, "lens"), capture(parsed, "parent")[148:152]
        if slot == 2 and mode == "retired":
            fault = parsed["fault"]
            if (parsed["status"] != "memory_fault" or fault["pc"] != 0x601727FA
                    or fault["address"] != destination or fault["access"] != "read" or fault["size"] != 1
                    or updated != lens or result != item.buffer):
                raise AssertionError("Unexpected retired reply boundary")
            return dict(record, pc=hex(fault["pc"]), address=hex(destination), access=fault["access"],
                        size=fault["size"], **evidence(*runs))
        if (parsed["fault"] or parsed["registers"]["pc"] != D1_RELEASE
                or parsed["registers"]["a0"] != destination or result != reply):
            raise AssertionError("Unexpected reply at D1 release")
        verify_d1_update(lens, reply, updated, counter=counter)
        lens = updated
        updates.append(dict(slot=slot, descriptor=hex(item.address), destination=hex(destination),
                            parent_reply=result.hex(), pulse=u16(lens, 0x26),
                            state_time=struct.unpack_from("<I", lens, 0x228)[0]))
        # Skip release and the remaining callback services. Retain the stack,
        # parent, lens descriptor and ring from the actual parser execution.
        regions = saved(regions, parsed)
        call = checked(regions, dict(args, pc=AFTER_UPPER, d0=0), IRQ_EXIT, breakpoints=(UPPER,))
        runs.append(call)
        regions = saved(regions, call)
    drained = capture(call, "queue")
    if call["registers"]["pc"] != IRQ_EXIT or drained != data[:0x184] + word(2):
        raise AssertionError("Unexpected end of repeated reply pass")
    return dict(record, after=indices(drained), **evidence(*runs))


def timer_boundary(kind, pending, argument, controller, *, dispatch=None, remote=False):
    """Run an isolated or dispatched timer entry up to the first controller write."""
    pointer = int.from_bytes(pending[:4], "little")
    regions = [
        image_region("timer", 0x60181530, 0x60181563),
        image_region("timer service", 0x6017CC4C, 0x6017CC52),
        image_region("IRQ error", 0x6017D472, 0x6017D4D4),
        stack(), diagnostics_off(),
        Region("pending", 0x6184E5F8, pending, "rw", True),
        Region("busy", 0x6184E360, word(ACTIVE if pointer else 0), "rw", True),
        Region("active pointer", 0x6184E33C, word(ACTIVE), "rw", True),
        Region("accumulated", 0x6184E364, word(0), "rw", True),
        Region("channel flags", 0x6184E36F, bytes(2), "rw", True),
        Region("controller", 0x9BB00014, word(controller)),
    ]
    if dispatch is None:
        entry = dict(pc=0x60181530, a0=TRANSPORT, d0=argument, sp=WORKER)
    else:
        caller, entry = dispatch
        regions = caller + [region for region in regions if region.name != "stack"]
    service = checked(regions, entry, 0x6017CC4C)
    updated = capture(service, "pending")
    if service["registers"]["d0"] != 0x6C20 or updated != pending[:8] + half(0) + pending[10:]:
        raise AssertionError("Unexpected pending record or timer service code")
    run = execute(saved(regions, service), service["registers"], 0x6017CC52, limit=110)
    fault = run["fault"]
    pc, address = (0x6017D4BA, 0x9BB00018) if controller else (0x6017D4CD, 0x9BB00034)
    if (run["status"] != "memory_fault" or fault["pc"] != pc or fault["address"] != address
            or fault["access"] != "write" or fault["size"] != 4 or run["registers"]["d2"] != 0x6C20
            or capture(run, "channel flags") != bytes((1, controller))):
        raise AssertionError("Unexpected timer controller boundary")
    table = "unmapped"
    if dispatch is not None:
        required = {"timer slots", "timer counters"}
        mapped = {r.name: r.data for r in caller if r.name in required}
        if mapped.keys() != (set() if remote else required):
            raise AssertionError("Unexpected timer mappings at callback entry")
        if not remote:
            if any(capture(run, name) != data for name, data in mapped.items()):
                raise AssertionError("Dispatched callback altered the timer table")
            table = "unchanged"
    return dict(kind=kind, argument=argument, controller=controller, pointer=hex(pointer),
                timer_table=table,
                before_handle=u16(pending, 8), after_handle=u16(updated, 8),
                code=service["registers"]["d0"], pc=hex(pc), address=hex(address),
                access=fault["access"], size=fault["size"], **evidence(service, run))


def timer_controls(desc, handoff):
    """Vary pending ownership without assuming that a cancelled timer can fire."""
    _, pending, _ = activate(desc)
    reused = pending[:8] + half(78) + pending[10:]
    slots = dict(original=pending, cleared=capture(handoff, "pending"), reused=reused,
                 replacement=word(TRANSPORT + SECOND_OFFSET) + reused[4:])
    return [timer_boundary(kind, slots[kind], argument, controller)
            for kind, argument, controller in product(slots, (0, 77), (0, 1))]


def run_queue_checks(build_d1):
    """Replay the actual queue order against a single lens descriptor and ring cache."""
    builder = build_d1(1)
    desc, *runs = build_transport(0x6184E3B8, bytes.fromhex(builder["descriptor"]), 0)
    pair, _ = status_request(0)
    baseline, prior = parse_status(pair, response_bytes(0x100, (102, 110)))
    replacement = prepare_completion(desc, 102, SECOND_OFFSET)
    modes = ("batch", "append_during", "old_first", "replacement_first")
    rows, boundaries = [], []
    for pulse in (None, 101, 102, 103):
        inputs = dict(old=prepare_completion(desc, pulse), replacement=replacement)
        boundaries.append(slot_write_boundary(baseline, inputs["old"]))
        names = {hex(item.address): name for name, item in inputs.items()}
        for cpu, mode in product(range(len(QUEUES)), modes):
            insertions, passes = schedule(cpu, mode, inputs)
            order = [names[call["address"]] for batch in passes for call in batch["callbacks"]]
            expected = ["old", "replacement"]
            if mode == "replacement_first":
                expected.reverse()
            if order != expected:
                raise AssertionError(order)
            data, cache = baseline, None
            updates = []
            for name, counter in zip(order, (12, 11)):
                item = inputs[name]
                result = d1_handoff(builder, data, item.buffer, transport=item.descriptor,
                                    offset=item.offset, counter=counter)
                position = int.from_bytes(item.buffer[:2], "little")
                data, cache, update = ring_history_step(result, cache, position, counter)
                if cache is None:
                    raise AssertionError("Unexpected ring dispatch during D1 delivery")
                updates.append(dict(query=name, **update))
            rows.append(dict(mode=mode, cpu=cpu, baseline=prior["inputs_sha256"],
                             old=inputs["old"].record, replacement=replacement.record,
                             insertions=insertions, passes=passes, updates=updates,
                             **evidence(builder, *runs)))
    pressure = dict(old=prepare_completion(desc, 101), replacement=replacement)
    limits = [producer_return(cpu, occupied_ring(count), replacement, map_request=False)[1]
              for cpu, count in product(range(len(QUEUES)), (30, 31))]
    returns = [producer_return(cpu, occupied_ring(count), replacement, finish=True, counter=counter)[1]
               for cpu, count, counter in product(range(len(QUEUES)), (30, 31), (11, 12))]
    capacity, retries, retired, replies = [], [], [], []
    for cpu, count in product(range(len(QUEUES)), (29, 30, 31)):
        case, retry, requeued = capacity_case(cpu, count, pressure)
        capacity.append(dict(case, old=pressure["old"].record, replacement=replacement.record))
        retries.append(retry)
        if count == 29:
            stopped, boundary, _ = consume(cpu, requeued, pressure, retire=True)
            if stopped is not None or boundary["callbacks"] != retry["second_pass"]["callbacks"][:2]:
                raise AssertionError("Unexpected delivery after retiring a transport")
            retired.append(boundary)
            for mode in ("retained", "changed", "retired"):
                replies.append(reply_lifetime(cpu, requeued, pressure, builder, baseline, mode))
    return dict(d1_queue_order=rows, d1_slot_writes=boundaries,
                d1_irq_request_boundary=limits, d1_queue_capacity=capacity,
                d1_irq_return=returns, d1_reenqueue=retries, d1_retired_transport=retired,
                d1_timer_boundary=timer_controls(desc, pressure["old"].handoff), d1_reply_lifetime=replies)
