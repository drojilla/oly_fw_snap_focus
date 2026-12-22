"""Offline PEN-F 3101 transfer, IRQ and software queue probes.

Dynamic allocations, service returns and controller registers are fixtures.
Execution is bounded at each service gap and at the upper transport callback.
"""

if __name__ == "__main__":
    raise SystemExit("Usage: sh research/penf_snap_focus/run_focus_checks.sh --compare")

from dataclasses import replace
from hashlib import sha256
from itertools import product
import struct

from check_focus_a3 import (
    ALLOC, CALLBACK, SEND, WORKER, after_allocation, build_request, build_transport,
    deliver_result, diagnostics_off, half, process_response, u16,
)
from check_focus_callbacks import d1_handoff, lv_handoff, ring_history_step, ring_update
from check_focus_status import (
    REPLY, TRANSPORT, capture, checked, evidence, parse_status, response_bytes,
    status_request, stop_decisions, word,
)
from penf_emulator import Region, execute, image_region
from snap_focus_calibration import Calibration
from snap_focus_controller import SnapFocusController


ACTIVE = 0x18008000
UPPER = 0x60180F61
RECEIVE, INHIBIT = 0x00100000, 0x01000000
COPY_END, EARLY, COMPLETE = 0x6017DE8A, 0x6017D003, 0x6017D34E
QUEUES = (0x616FC940, 0xA1C38BB0, 0xA1C391D0)


def saved(regions, result):
    return [replace(r, data=capture(result, r.name)) if r.capture else r for r in regions]


def stack():
    return Region("stack", WORKER - 256, bytes(288), "rw", True)


def submission_regions(desc, *, offset=0, pending=bytes(20), previous=0, busy=0):
    """Supply one worker and the channel state at submission."""
    return [
        image_region("submit", SEND, 0x60180EDE),
        image_region("dispatch", 0x601811B0, 0x6018121B),
        image_region("active builder", 0x6018121B, 0x60181499),
        image_region("channel getters", 0x601612F2, 0x60161325),
        image_region("parameter getter", 0x601864F7, 0x60186500),
        image_region("activation", 0x6017CDA8, 0x6017CEDD),
        diagnostics_off(), stack(),
        Region("options", 0x6184E614, word(0)),
        Region("channel", 0x6184E018, bytes(5)),
        Region("parameter", 0x6184EF88, half(0x34)),
        Region("transport", TRANSPORT + offset, desc),
        Region("pending", 0x6184E5F8, pending, "rw", True),
        Region("active pointer", 0x6184E33C, word(previous), "rw", True),
        Region("busy and status", 0x6184E360, word(busy) + word(0), "rw", True),
        Region("channel flags", 0x6184E36E, bytes(12), "rw", True),
    ]


def activate(desc, *, offset=0, pending=bytes(20), previous=0, handle=77, timers=None):
    """Submit to an idle channel and capture the actual 52-byte descriptor."""
    address, destination = TRANSPORT + offset, REPLY + offset
    regions = submission_regions(desc, offset=offset, pending=pending, previous=previous)
    enter = checked(regions, dict(pc=SEND, a0=address, sp=WORKER), 0x60180E97)
    # Model 0x60086c0b returning zero, then intercept allocation.
    regions = saved(regions, enter)
    alloc = checked(regions, dict(enter["registers"], pc=0x60180E9E, d0=0), ALLOC)
    regions = saved(regions, alloc) + [Region("active", ACTIVE, bytes(52), "rw", True)]
    timer = checked(regions, after_allocation(alloc, 52, ACTIVE, 0x601812A4), 0x6018143C)
    regs = timer["registers"]
    packet = desc[18:22]
    a3 = packet[:2] in (b"\xb0\xa3", b"\xb1\xa3")
    delay = 3500 if a3 else 1500
    if (regs["a0"], regs["a1"], regs["d0"], regs["d1"]) != (0x60181530, address, 1, delay):
        raise AssertionError(regs)
    # Older controls supply the service result. The timer probe carries the
    # actual return registers, table and caller stack through this call.
    regions = saved(regions, timer)
    if timers is None:
        resume = dict(regs, pc=0x60181443, d0=handle)
    else:
        returned = timers.register(regions, regs)
        regions, resume = saved(regions, returned), returned["registers"]
        handle = resume["d0"]
    armed = checked(regions, resume, 0x6017D608)
    active = capture(armed, "active")
    pending = capture(armed, "pending")
    if (active[:8] != word(address) + word(0x60181499) or active[10:14] != packet
            or active[24:28] != word(destination) or active[40:44] != word(destination)
            or pending[:4] != word(address) or u16(pending, 8) != handle
            or capture(armed, "active pointer") != word(ACTIVE)
            or capture(armed, "busy and status") != word(ACTIVE) + word(0)):
        raise AssertionError("Unexpected active or pending descriptor")
    packed = checked([
        image_region("pack", 0x6017D6B6, 0x6017D6E5), stack(),
        Region("active pointer", 0x6184E33C, capture(armed, "active pointer")),
        Region("active", ACTIVE, active),
        Region("modeled output", 0x9BB00044, bytes(4), "rw", True),
    ], dict(pc=0x6017D6B6, sp=WORKER), 0x6017D6E5)
    if capture(packed, "modeled output") != packet:
        raise AssertionError(packet.hex())
    record = dict(packet=packet.hex(), timer_argument=delay,
                  **evidence(enter, alloc, timer, armed, packed))
    return active, pending, record


def receive_regions(active, buffer, state, bits, controller, register_count, wire, *, offset=0):
    """Map only the explicitly supplied receive bytes and length register."""
    regions = [
        image_region("IRQ", 0x6017CF68, 0x6017D168),
        image_region("extract", 0x6017DD81, 0x6017DE8D),
        diagnostics_off(), stack(),
        Region("active pointer", 0x6184E33C, word(ACTIVE)),
        Region("active", ACTIVE, active, "rw", True),
        Region("accumulated", 0x6184E364, state, "rw", True),
        Region("channel flags", 0x6184E36F, bytes(2)),
        Region("IRQ register", 0x9BB00008, word(bits), "rw"),
        Region("controller", 0x9BB00014, word(controller)),
        Region("buffer", REPLY + offset, buffer, "rw", True),
    ]
    if register_count is not None:
        regions.append(Region("reported length", 0x9BB0003C, word(register_count)))
    if wire:
        regions.append(Region("receive registers", 0x9BB000D8, wire))
    return regions


def receive(active, initial, wire, register_count, events, *, offset=0):
    """Carry the real accumulated status and buffer across successive IRQs."""
    buffer = initial + b"\xa5"
    state = word(0)
    history, runs = [], []
    expected = 0
    for index, (bits, controller) in enumerate(events):
        expected |= bits
        final = index == len(events) - 1
        regions = receive_regions(active, buffer, state, bits, controller,
                                  register_count if final else None,
                                  wire if final and not expected & INHIBIT else None, offset=offset)
        result = checked(regions, dict(pc=0x6017CF68, sp=WORKER),
                         COPY_END if final else EARLY, limit=900)
        runs.append(result)
        state = capture(result, "accumulated")
        if state != word(expected):
            raise AssertionError((expected, state.hex()))
        history.append(dict(bits=hex(bits), controller=controller, accumulated=hex(expected)))
        if not final:
            if capture(result, "active") != active or capture(result, "buffer") != buffer:
                raise AssertionError("Early IRQ altered the response")
            continue
        reported = u16(capture(result, "active"), 36)
        copied = result["registers"]["a3"]
        actual = capture(result, "buffer")
        if (reported != len(wire) or copied != (0 if expected & INHIBIT else len(wire))
                or actual != wire[:copied] + buffer[copied:]):
            raise AssertionError((reported, copied, actual.hex()))
        # Continue from the exact register and stack image at extractor return.
        regions = saved(regions, result)
        done = checked(regions, result["registers"], COMPLETE)
        if (done["registers"]["d0"] != 0 or capture(done, "accumulated") != word(0)
                or capture(done, "buffer") != actual):
            raise AssertionError("Unexpected IRQ completion")
        return done, actual[:-1], dict(events=history, register_count=register_count,
                                      reported=reported, copied=copied, **evidence(*runs, done))
    raise ValueError("An IRQ sequence is required")


def notify(desc, pending, done, *, offset=0, timers=None):
    """Test count propagation, release boundary and upper notification."""
    active = capture(done, "active")
    regions = [
        image_region("finish", COMPLETE, 0x6017D462),
        image_region("active callback", 0x60181499, 0x6018152E),
        diagnostics_off(),
        Region("options", 0x6184E614, word(0)),
        Region("stack", WORKER - 256, capture(done, "stack"), "rw", True),
        Region("active pointer", 0x6184E33C, word(ACTIVE)),
        Region("active", ACTIVE, active),
        Region("busy", 0x6184E360, word(ACTIVE), "rw", True),
        Region("last", 0x6184E36C, bytes(2), "rw", True),
        Region("channel", 0x6184E36E, bytes(1)),
        Region("cleanup", 0x6184E374, bytes(6), "rw", True),
        Region("transport", TRANSPORT + offset, desc, "rw", True),
    ]
    first = checked(regions, done["registers"], 0x6017D3BF)
    # Omit the interrupt service calls, preserving d2 and the descriptor.
    release = checked(saved(regions, first), dict(first["registers"], pc=0x6017D3F4), 0x60181521)
    regs = release["registers"]
    updated = capture(release, "transport")
    expected = bytearray(desc)
    expected[24:26] = active[36:38]
    expected[40:44] = active[44:48]
    if (updated != expected or regs["a0"] != ACTIVE or regs["a3"] != TRANSPORT + offset
            or regs["d2"] != done["registers"]["d0"] or capture(release, "busy") != word(0)
            or capture(release, "last") != desc[18:20]):
        raise AssertionError("Unexpected handoff before active release")

    # Model the free, then unmap the released object and response buffer.
    after = [
        image_region("after release", 0x60181526, 0x6018152E),
        image_region("notify", 0x60180EDE, 0x60180F61),
        diagnostics_off(),
        Region("pending", 0x6184E5F8, pending, "rw", True),
        Region("stack", WORKER - 256, capture(release, "stack"), "rw", True),
    ]
    armed = pending[:4] != word(0)
    handle = u16(pending, 8)
    if armed and handle == 0:
        # A zero handle bypasses the cancellation call entirely.
        handoff = checked(after, dict(regs, pc=0x60181526), 0x60080530, breakpoints=(0x60180F21,))
        if handoff["registers"]["pc"] != 0x60080530:
            raise AssertionError("Unexpected timer cancellation with a zero handle")
        runs = [first, release, handoff]
    else:
        cancel = checked(after, dict(regs, pc=0x60181526), 0x60180F21 if armed else 0x60180F4E)
        if not armed:
            if capture(cancel, "pending") != pending:
                raise AssertionError("Empty slot was modified")
            return None, updated, dict(notified=False, **evidence(first, release, cancel))
        regs = cancel["registers"]
        if (regs["d0"], regs["d1"]) != (1, handle) or capture(cancel, "pending") != pending:
            raise AssertionError(regs)
        after = saved(after, cancel)
        if timers is None:
            resume = dict(regs, pc=0x60180F28)
        else:
            returned = timers.cancel(after, regs)
            after, resume = saved(after, returned), returned["registers"]
        handoff = checked(after, resume, 0x60080530)
        runs = [first, release, cancel, handoff]
    regs = handoff["registers"]
    if (capture(handoff, "pending") != bytes(20)
            or (regs["a0"], regs["a1"], regs["d0"]) != (UPPER, TRANSPORT + offset, done["registers"]["d0"])):
        raise AssertionError(regs)
    return handoff, updated, dict(notified=True, upper_count=u16(updated, 24),
                                  **evidence(*runs))


def queue_insert(handoff, cpu, initial):
    """Run the stock producer against a complete ring including both indices."""
    address = QUEUES[cpu]
    write, read = struct.unpack_from("<II", initial, 0x180)
    regions = [
        image_region("enqueue", 0x60080530, 0x60080578),
        image_region("ring insert", 0x60080646, 0x6008066F),
        Region("CPU index", 0x8050, word(cpu)),
        Region("queue", address, initial, "rw", True),
        Region("stack", WORKER - 256, capture(handoff, "stack"), "rw", True),
    ]
    enter = checked(regions, handoff["registers"], 0x60080534)
    # Omit 0x60086c0b and stop before requesting delivery of the software IRQ.
    put = checked(saved(regions, enter), dict(enter["registers"], pc=0x60080539, d0=0),
                  0x60080573)
    data = capture(put, "queue")
    slot = (write + 1) & 31
    full = slot == read
    expected = bytearray(initial)
    regs = handoff["registers"]
    if not full:
        struct.pack_into("<IIH", expected, slot * 12, regs["a0"], regs["a1"], regs["d0"])
        struct.pack_into("<I", expected, 0x180, slot)
    if data != expected or put["registers"]["d2"] != int(full):
        raise AssertionError((slot, put["registers"], data[slot*12:slot*12+12].hex()))
    row = dict(cpu=cpu, read=read, write=write, full=full, insertion_status=int(full))
    return data, row, (enter, put)


def start_consumer(cpu, data, transports):
    """Stop at the first upper completion or the empty ring exit."""
    consumer = [
        image_region("software IRQ", 0x6008066F, 0x600806A9),
        image_region("dequeue", 0x60080717, 0x6008074D),
        image_region("upper completion", UPPER, 0x6018114B),
        Region("CPU index", 0x8050, word(cpu)), stack(), diagnostics_off(),
        Region("queue", QUEUES[cpu], data, "rw", True),
        *transports,
        Region("completion options", 0x6184E604, word(1) + bytes(16)),
    ]
    irq = checked(consumer, dict(pc=0x6008066F, sp=WORKER), 0x6008067C)
    # Model IRQ delivery and omit the service at 0x6008067c.
    stop = 0x600806A8 if data[0x180:0x184] == data[0x184:0x188] else UPPER
    call = checked(saved(consumer, irq), dict(irq["registers"], pc=0x60080681), stop)
    return saved(consumer, call), irq, call


def queue_delivery(handoff, desc, cpu, read, write):
    """Run the queue insertion and, if initially empty, the real consumer."""
    initial = b"\xa5" * 0x180 + word(write) + word(read)
    data, row, insertion = queue_insert(handoff, cpu, initial)
    if row["full"]:
        return None, dict(row, **evidence(*insertion))
    if read != write:
        raise ValueError("This probe drains only an initially empty queue")
    consumer, irq, call = start_consumer(cpu, data, [Region("transport", TRANSPORT, desc)])
    regs = handoff["registers"]
    args = call["registers"]
    if (args["a0"], args["d0"]) != (TRANSPORT, regs["d0"]):
        raise AssertionError(args)
    callback, = struct.unpack_from("<I", desc, 8)
    terminal = checked(consumer, args, callback)
    out = terminal["registers"]
    expected_status = {0: 0, 1: 0x6C21, 0x6CF0: 0x6CF0}[regs["d0"]]
    if (out["a0"], out["d0"]) != (TRANSPORT, expected_status):
        raise AssertionError(out)
    row.update(slot=(write + 1) & 31, callback=hex(callback), callback_status=out["d0"])
    return terminal, dict(row, **evidence(*insertion, irq, call, terminal))


# Each pair supplies the status bits and the independent controller register.
# The expected copy decision is an oracle for the whole sequence.
SEQUENCES = (
    ([(RECEIVE, 0)], True),
    ([(RECEIVE | INHIBIT, 0)], False),
    ([(RECEIVE, 1), (INHIBIT, 0)], False),
    ([(INHIBIT, 0), (RECEIVE, 0)], False),
    ([(RECEIVE, 1), (RECEIVE, 0)], True),
)


def deliver_packet(desc, active, pending, initial, wire, events, copy):
    packet = desc[18:22].hex()
    # D1/AD always reports four in this path. Leave the register unmapped.
    count = None if packet == "d1ad0000" else len(wire) + int(packet.startswith("c180"))
    done, buffer, rx = receive(active, initial, wire, count, events)
    handoff, updated, notification = notify(desc, pending, done)
    terminal, queue = queue_delivery(handoff, updated, 0, 0, 0)
    expected = len(wire) if copy else 0
    if (rx["copied"] != expected or notification["upper_count"] != len(wire)
            or buffer != wire[:expected] + initial[expected:]):
        raise AssertionError((packet, events, rx))
    row = dict(packet=packet, previous=initial.hex(), offered=wire.hex(),
               irq=rx, notification=notification, queue=queue)
    return updated, buffer, terminal, row


def deliveries(desc, activations, previous, offered, *, builder, short=False):
    """Reuse the same activation snapshot for each independent IRQ experiment."""
    active, pending, record = activate(desc)
    activations.append(dict(record, builder=builder))
    cases = [(previous, offered, events, copy) for events, copy in SEQUENCES]
    if short:
        cases.append((half(0x1EE), offered[:1], [(RECEIVE, 0)], True))
    for case in cases:
        yield deliver_packet(desc, active, pending, *case)


def position_result(data, row, slots, *, d1=False):
    """Check both stop routines against the bytes that reached the parser."""
    stop = stop_decisions(data)
    copied = row["irq"]["copied"]
    size = 4 if d1 else len(bytes.fromhex(row["offered"]))
    if copied not in (0, size):
        raise AssertionError(("Incomplete position reply", copied, size))
    fresh = copied == size
    if d1:
        payload = bytes.fromhex(row["offered"] if fresh else row["previous"])
        pulse, marker, flags = struct.unpack("<HBB", payload)
        expected = 0x100 | flags
        if data[8] != marker:
            raise AssertionError((marker, data[8]))
    else:
        expected, pulse = (0x102, 102) if fresh else (0x100, 100)
    if (stop["state"] != expected or stop["valid"] != slots
            or stop["slots"][:slots] != (pulse,) * slots
            or stop["return_values"] != ([None, None] if expected & 2 else [0, 0])):
        raise AssertionError(stop)
    row["stop"] = stop
    if d1:
        row["model"] = check_feedback(row, stop["slots"][0])


def check_feedback(row, pulse):
    """Keep both possible pulse counts in tolerance and vary only the evidence."""
    outcomes = {}
    for stopped in (False, True):
        controller = SnapFocusController()
        controller.observe_lens("fixture", "session-1", available=1 << 3)
        controller.safety(0)
        controller.manual_clearance("session-1")
        _, target = controller.begin(
            2000, Calibration("fixture", 2000, 100, 0), tolerance=2,
            now=0, deadline=100, sequence=1,
        )
        controller.complete_a3(target, 0, 2, now=1)
        query = controller.activate_query(target, 4, now=1)
        sample = query.response_copied(5, row["irq"]["copied"], pulse)
        stop = target.motion_stopped(3) if stopped else None
        controller.complete_query(query, row["queue"]["callback_status"], sample, now=2, stop=stop, sequence=6)
        state = controller.state(2)
        expected = "ready" if stopped and row["irq"]["copied"] == 4 else "pending"
        if state != expected or controller.state(100) != "timeout":
            raise AssertionError((pulse, stopped, state))
        outcomes["synthetic_stop" if stopped else "no_stop"] = state
    return outcomes


def d1_copy_controls(builder, desc, baseline):
    """Offer exactly the retained bytes. Only the IRQ copy decision varies per pulse."""
    active, pending, activation = activate(desc)
    controls = []
    for pulse in (100, 102):
        payload = struct.pack("<HBB", pulse, 0x47, 0x81)
        for inhibited in (False, True):
            bits = RECEIVE | INHIBIT if inhibited else RECEIVE
            updated, buffer, terminal, row = deliver_packet(
                desc, active, pending, payload, payload, [(bits, 0)], not inhibited)
            if terminal["registers"]["d0"] != 0 or buffer != payload:
                raise AssertionError("Unexpected D1 copy control")
            data, _, parser = d1_handoff(builder, baseline, buffer, transport=updated)
            position_result(data, row, 1, d1=True)
            controls.append(dict(row, activation=activation["inputs_sha256"], parser=parser))
    return controls


def error_boundary(active, bits, check_unmodeled_access):
    """Leave the unknown controller register and all reply data unmapped."""
    run = execute([
        image_region("IRQ", 0x6017CF68, 0x6017D168),
        image_region("IRQ error", 0x6017D472, 0x6017D4D4),
        diagnostics_off(), stack(),
        Region("active pointer", 0x6184E33C, word(ACTIVE)),
        Region("active", ACTIVE, active, "rw", True),
        Region("accumulated", 0x6184E364, word(0), "rw", True),
        Region("channel flags", 0x6184E36F, bytes(2), "rw", True),
        Region("IRQ register", 0x9BB00008, word(bits), "rw"),
        Region("controller", 0x9BB00014, word(0)),
    ], dict(pc=0x6017CF68, sp=WORKER), COMPLETE, limit=150)
    fault = check_unmodeled_access(run, 0x6017D4CD, 0x9BB00034, "write", 4)
    if (capture(run, "active") != active
            or capture(run, "channel flags") != half(1)
            or capture(run, "accumulated") != word(bits)):
        raise AssertionError("Unexpected IRQ error boundary")
    return dict(packet=active[10:14].hex(), bits=hex(bits), **fault)


def delivery_controls(request, check_unmodeled_access):
    """Vary pending ownership, ring occupancy and completion codes in isolation."""
    desc = request.transport
    active, pending, _ = activate(desc)
    done, buffer, _ = receive(active, half(400), half(656), 2, [(RECEIVE, 0)])
    slots, queues, errors = [], [], []
    for pointer in (0, TRANSPORT + 0x8000):
        handoff, updated, row = notify(desc, word(pointer) + pending[4:], done)
        if (handoff is None) != (pointer == 0):
            raise AssertionError(row)
        slots.append(dict(row, pending_pointer=hex(pointer)))
    handoff, updated, _ = notify(desc, pending, done)
    for cpu in range(len(QUEUES)):
        for read, write in ((31, 31), (1, 0)):
            terminal, row = queue_delivery(handoff, updated, cpu, read, write)
            if (terminal is None) != (read == 1):
                raise AssertionError(row)
            queues.append(row)
    for raw in (1, 0x6CF0):
        # Inject at the completion boundary to distinguish payload from padding.
        injected = dict(done, registers=dict(done["registers"], d0=raw))
        handoff, updated, notification = notify(desc, pending, injected)
        terminal, queue = queue_delivery(handoff, updated, 0, 0, 0)
        _, step = process_response(request, updated, buffer, raw, 0, delivery=terminal)
        if not step["resubmitted"] or step["status"] != queue["callback_status"]:
            raise AssertionError(step)
        errors.append(dict(injected=raw, notification=notification, queue=queue, response=step))
    faults = [error_boundary(active, bits, check_unmodeled_access)
              for bits in (1, RECEIVE | 1)]
    return dict(pending_controls=slots, queue_controls=queues, queue_errors=errors,
                irq_error_boundaries=faults)


def d1_delivery(builder, baseline, handoff, descriptor, buffer):
    """Run the queue and callback with the supplied upper descriptor and four readable bytes."""
    terminal, queue = queue_delivery(handoff, descriptor, 0, 0, 0)
    if terminal["registers"]["d0"] != 0:
        raise AssertionError(terminal["registers"])
    data, _, parser = d1_handoff(builder, baseline, buffer, transport=descriptor)
    stop = stop_decisions(data)
    pulse, marker, flags = struct.unpack("<HBB", buffer)
    if (stop["slots"][0] != pulse or stop["valid"] != 1 or data[8] != marker
            or stop["state"] != 0x100 | flags
            or stop["return_values"] != ([None, None] if flags & 2 else [0, 0])):
        raise AssertionError(stop)
    return dict(buffer=buffer.hex(), upper_count=u16(descriptor, 24), pulse=pulse, marker=marker,
                state=hex(stop["state"]), valid=stop["valid"], returns=stop["return_values"],
                callback_status=queue["callback_status"], queue=queue["inputs_sha256"],
                parser=parser["inputs_sha256"], checks=stop["inputs_sha256"])


def d1_length_checks(builder, desc, baseline, check_unmodeled_access):
    """Separate hardware read boundaries, completed transfers and injected callback inputs."""
    active, pending, activation = activate(desc)
    initial = bytes.fromhex("60014781")
    wire = bytes.fromhex("7d024883")
    guard = b"\xa5"
    setup = dict(previous=initial.hex(), offered=wire.hex(), activation=activation["inputs_sha256"])
    boundaries, completed, injected = [], [], []

    # Each fault terminates an independent experiment. Never resume the IRQ
    # or pass a partially captured buffer to a callback.
    for available in range(4):
        regions = receive_regions(active, initial + guard, word(0), RECEIVE, 0,
                                  None, wire[:available])
        run = execute(regions, dict(pc=0x6017CF68, sp=WORKER), COPY_END, limit=900)
        fault = check_unmodeled_access(run, 0x6017DE71, 0x9BB000D8 + available, "read", 1)
        count = u16(capture(run, "active"), 36)
        copied = run["registers"]["a3"]
        buffer = capture(run, "buffer")
        if (count != 4 or copied != available
                or buffer != wire[:available] + initial[available:] + guard
                or capture(run, "accumulated") != word(RECEIVE)):
            raise AssertionError("Unexpected D1 read boundary")
        boundaries.append(dict(setup, available=available, reported=count, copied=copied,
                               buffer=buffer[:-1].hex(), pc=fault["pc"], address=fault["address"],
                               access=fault["access"], **evidence(run)))

    for bits in (RECEIVE, RECEIVE | INHIBIT):
        for length in range(5):
            done, buffer, irq = receive(active, initial, wire, length, [(bits, 0)])
            handoff, updated, notification = notify(desc, pending, done)
            if notification["upper_count"] != 4:
                raise AssertionError(notification)
            result = d1_delivery(builder, baseline, handoff, updated, buffer)
            completed.append(dict(setup, irq=irq, notification=notification, **result))

    # Start from an independently completed four-byte transfer. At the queue
    # boundary vary the upper count and the supplied buffer independently.
    done, _, reference = receive(active, initial, wire, None, [(RECEIVE, 0)])
    handoff, updated, notification = notify(desc, pending, done)
    if reference["copied"] != 4 or notification["upper_count"] != 4:
        raise AssertionError("Missing complete D1 control")
    for reported in range(5):
        descriptor = updated[:24] + half(reported) + updated[26:]
        for prefix in range(5):
            mixed = wire[:prefix] + initial[prefix:]
            result = d1_delivery(builder, baseline, handoff, descriptor, mixed)
            injected.append(dict(setup, synthetic_prefix=prefix, reference_irq=reference["inputs_sha256"],
                                 handoff=notification["inputs_sha256"], **result))
    return dict(d1_read_boundaries=boundaries, d1_length_register=completed,
                d1_callback_counts=injected)


def callback_input(desc, initial, wire, *, inhibit=False):
    """Capture a separate, completed transfer for reuse in either callback order."""
    active, pending, activation = activate(desc)
    bits = RECEIVE | INHIBIT if inhibit else RECEIVE
    updated, buffer, terminal, row = deliver_packet(
        desc, active, pending, initial, wire, [(bits, 0)], not inhibit)
    if terminal["registers"]["d0"] != 0:
        raise AssertionError(terminal["registers"])
    return updated, buffer, dict(
        buffer=buffer.hex(), copied=row["irq"]["copied"],
        upper_count=row["notification"]["upper_count"], status=row["queue"]["callback_status"],
        activation=activation["inputs_sha256"], irq=row["irq"]["inputs_sha256"],
        notification=row["notification"]["inputs_sha256"], queue=row["queue"]["inputs_sha256"],
    )


def observe_callback(result, counter):
    """Read the same descriptor in two stop checks and an isolated ring decision."""
    data, handoff, parser = result
    stop = stop_decisions(data)
    current = stop["slots"][0]
    ring = ring_update(handoff, data, 100)
    stamp, = struct.unpack_from("<I", data, 0x228)
    distance, = struct.unpack_from("<i", data, 12)
    if (stamp != 0x3FFFFFFF - counter or data[9] != 0x23
            or stop["return_values"] != ([None, None] if stop["state"] & 2 else [0, 0])):
        raise AssertionError(stop)
    return data, dict(
        state=stop["state"], marker=data[8], focus=data[9], distance=distance,
        valid=stop["valid"], slots=stop["slots"], state_time=stamp,
        returns=stop["return_values"], ring_event=ring["event"],
        descriptor_sha256=sha256(data).hexdigest(), parser=parser["inputs_sha256"],
        checks=stop["inputs_sha256"], ring=ring["inputs_sha256"],
    )


def observe_lv(request, reply, prior, counter, flags, values):
    """Check each slot against the descriptor immediately before Live View ran."""
    result = lv_handoff(request, reply, prior=prior, counter=counter)
    data, observation = observe_callback(result, counter)
    slots = list(struct.unpack_from("<HH", prior, 0x26))
    for index, value in enumerate(values):
        if value != 0x8000:
            slots[index] = value
    if (observation["slots"] != tuple(slots) or observation["state"] != flags
            or observation["valid"] != sum(v != 0x8000 for v in values)
            or observation["distance"] != 2500 or observation["marker"] != 0x47):
        raise AssertionError(observation)
    return data, observation


def d1_lv_orders(builder, desc):
    """Carry only the lens descriptor between two separately delivered callbacks."""
    single, _ = status_request(1)
    pair, _ = status_request(0)
    baseline, prior = parse_status(pair, response_bytes(0x102, (100, 110)))
    old = struct.pack("<HBB", 100, 0x48, 0)
    offered = struct.pack("<HBB", 102, 0x49, 2)
    transfers = [callback_input(desc, old, offered, inhibit=inhibit)
                 for inhibit in (False, True)]
    orders = (("d1", "lv"), ("lv", "d1"))
    cases = []
    pulses = ((100,), (102,), (0x8000,), (0x8000, 104), (100, 0x8000), (104, 105))
    for flags, values in product((0x100, 0x102), pulses):
        request = single if len(values) == 1 else pair
        transport = request[2][:28] + word(REPLY) + request[2][32:]
        wire = response_bytes(flags, values, raw_distance=500)
        updated, reply, lv = callback_input(transport, bytes(len(wire)), wire)
        for (transfer, buffer, d1), order in product(transfers, orders):
            data = baseline
            row = dict(first=order[0], baseline=prior["inputs_sha256"],
                       firmware_sha256=prior["firmware_sha256"], engine_sha256=prior["engine_sha256"])
            for source in order:
                if source == "d1":
                    result = d1_handoff(builder, data, buffer, transport=transfer)
                    data, observation = observe_callback(result, 12)
                    row[source] = dict(d1, **observation)
                else:
                    counter = 24 if order[0] == "lv" else 6
                    data, observation = observe_lv((*request[:2], updated), reply, data,
                                                   counter, flags, values)
                    row[source] = dict(lv, **observation)
            cases.append(row)
    return cases


def d1_history_inputs(builder, desc):
    """Deliver one complete D1 reply and prepare repeatable Live View inputs."""
    pair, _ = status_request(0)
    baseline, prior = parse_status(pair, response_bytes(0x100, (102, 110)))
    transfer, buffer, d1 = callback_input(desc, bytes.fromhex("64004802"), bytes.fromhex("66004700"))
    result = d1_handoff(builder, baseline, buffer, transport=transfer)
    initial, initial_cache, start = ring_history_step(result, None, 102, 12)
    if initial_cache is None or d1["copied"] != 4:
        raise AssertionError("Missing D1 baseline for ring history")

    single, _ = status_request(1)
    transport = single[2][:28] + word(REPLY) + single[2][32:]
    lv_inputs = {}
    for pulse in range(100, 105):
        wire = response_bytes(0x100, (pulse,))
        updated, reply, lv = callback_input(transport, bytes(len(wire)), wire)
        lv_inputs[pulse] = ((*single[:2], updated), reply, lv)
    setup = dict(baseline=prior["inputs_sha256"], firmware_sha256=prior["firmware_sha256"],
                 engine_sha256=prior["engine_sha256"])
    return initial, initial_cache, dict(start, transfer=d1), setup, lv_inputs


def d1_lv_histories(initial, initial_cache, start, setup, lv_inputs):
    """Compare four-step Live View histories after the same verified D1 copy."""
    paths = [steps for steps in product((-1, 0, 1), repeat=4) if sum(steps) == 0]
    for sign in (-1, 1):
        paths.extend(((0, 0, sign, sign), (0, 0, 0, 2 * sign)))
    rows = []
    for steps in paths:
        data, cache = initial, initial_cache
        pulse = start["pulse"]
        updates = []
        for index, delta in enumerate(steps):
            if cache is None:
                raise AssertionError("Cannot continue beyond a ring dispatch")
            pulse += delta
            request, reply, lv = lv_inputs[pulse]
            counter = 11 - index
            result = lv_handoff(request, reply, prior=data, counter=counter)
            data, cache, observation = ring_history_step(result, cache, pulse, counter)
            updates.append(dict(observation, transfer=lv))
        rows.append(dict(deltas=steps, d1=start, updates=updates, **setup))
    return rows


def d1_rechecks(builder, desc, initial, initial_cache, start, setup, lv_inputs):
    """Recheck after Live View with a destination seeded from the first D1 copy."""
    previous = bytes.fromhex(start["transfer"]["buffer"])
    # Inhibited extraction leaves the data registers unmapped. The placeholder
    # only supplies the requested size to the transfer fixture.
    transfers = {None: callback_input(desc, previous, bytes(4), inhibit=True)}
    for pulse in (101, 102, 103):
        transfers[pulse] = callback_input(desc, previous, struct.pack("<HBB", pulse, 0x47, 0))
    rows = []
    for middle in (101, 102, 103):
        request, reply, lv = lv_inputs[middle]
        result = lv_handoff(request, reply, prior=initial, counter=11)
        data, cache, update = ring_history_step(result, initial_cache, middle, 11)
        if cache is None:
            raise AssertionError("Unexpected dispatch before the second D1 query")
        for pulse, (transfer, buffer, record) in transfers.items():
            result = d1_handoff(builder, data, buffer, transport=transfer, counter=10)
            expected = start["pulse"] if pulse is None else pulse
            _, _, last = ring_history_step(result, cache, expected, 10)
            rows.append(dict(first=start, lv=dict(update, transfer=lv), register_pulse=pulse,
                             second=dict(last, transfer=record), **setup))
    return rows


def run_transport_checks(build_d1, check_unmodeled_access):
    """Follow five packets from stock builders to the synchronous or status result."""
    activations, results = [], []
    requests = [build_request(2000, flag) for flag in (0, 1)]
    for request in requests:
        for updated, buffer, terminal, row in deliveries(
                request.transport, activations, half(400), half(656),
                builder=request.record, short=True):
            response, step = process_response(request, updated, buffer, 0, 0, delivery=terminal)
            result = deliver_result(request, response)
            expected = 3280 if row["irq"]["copied"] == 2 else 2000
            if (result["outer_value"], result["status"]) != (expected, 0):
                raise AssertionError(result)
            results.append(dict(row, response=step, result=result))

    builder = build_d1(1)
    desc, *runs = build_transport(0x6184E3B8, bytes.fromhex(builder["descriptor"]), 0)
    if (desc[18:22] != b"\xd1\xad\0\0" or runs[-1]["registers"]["a0"] != TRANSPORT
            or capture(runs[1], "available slot") != b"\0"):
        raise AssertionError("Unexpected D1 submission")
    single, _ = status_request(1)
    baseline, prior = parse_status(single, response_bytes(0x102, (150,)))
    for updated, buffer, terminal, row in deliveries(
            desc, activations, struct.pack("<HBB", 100, 0x47, 0x81),
            struct.pack("<HBB", 102, 0x47, 0x83), builder=evidence(builder, *runs)):
        if terminal["registers"]["d0"] != 0:
            raise AssertionError(terminal["registers"])
        data, _, parser = d1_handoff(builder, baseline, buffer, transport=updated)
        position_result(data, row, 1, d1=True)
        results.append(dict(row, baseline=prior["inputs_sha256"], parser=parser))

    controls = d1_copy_controls(builder, desc, baseline)
    lengths = d1_length_checks(builder, desc, baseline, check_unmodeled_access)
    orders = d1_lv_orders(builder, desc)
    history_inputs = d1_history_inputs(builder, desc)
    histories = d1_lv_histories(*history_inputs)
    rechecks = d1_rechecks(builder, desc, *history_inputs)
    for argument, slots in ((1, 1), (0, 2)):
        lv, record = status_request(argument)
        desc = lv[2][:28] + word(REPLY) + lv[2][32:]
        for updated, buffer, terminal, row in deliveries(
                desc, activations, response_bytes(0x100, (100,) * slots),
                response_bytes(0x102, (102,) * slots), builder=record):
            data, parser = parse_status((*lv[:2], updated), buffer,
                                        status=terminal["registers"]["d0"])
            position_result(data, row, slots)
            results.append(dict(row, parser=parser))
    return dict(transport_activations=activations, irq_deliveries=results, d1_copy_controls=controls,
                d1_lv_order=orders, d1_lv_history=histories, d1_recheck=rechecks, **lengths,
                **delivery_controls(requests[0], check_unmodeled_access))
