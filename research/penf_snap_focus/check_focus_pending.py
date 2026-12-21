"""Probe D1 submission while a preceding transfer or callback is outstanding."""

if __name__ == "__main__":
    raise SystemExit("Usage: sh research/penf_snap_focus/run_focus_checks.sh --compare")

from itertools import product

from check_focus_a3 import ALLOC, SEND, WORKER, after_allocation, build_transport, half, u16
from check_focus_queue import SECOND_OFFSET, Completion, consume, occupied_ring, producer_return
from check_focus_status import REPLY, TRANSPORT, capture, checked, evidence, word
from check_focus_transport import (
    ACTIVE, INHIBIT, QUEUES, RECEIVE, activate, notify, receive, saved, submission_regions,
)
from penf_emulator import Region, execute, image_region


def relocate(desc, offset):
    """Use distinct synthetic reply RAM before the stock worker sees the transport."""
    return desc[:28] + word(REPLY + offset) + desc[32:]


def gate_case(desc, offset, state, pending, previous, busy):
    """Stop at restoration, allocation or the first unknown controller access."""
    address = TRANSPORT + offset
    regions = submission_regions(relocate(desc, offset), offset=offset, pending=pending,
                                 previous=previous, busy=busy)
    enter = checked(regions, dict(pc=SEND, a0=address, sp=WORKER), 0x60180E97)
    regions = saved(regions, enter)
    # Model the same zero service return as an ordinary activation.
    branch = checked(regions, dict(enter["registers"], pc=0x60180E9E, d0=0),
                     ALLOC, breakpoints=(0x600241B5,))
    regs = branch["registers"]
    pointer = int.from_bytes(pending[:4], "little")
    row = dict(state=state, submitted=hex(address), pending=hex(pointer),
               handle=u16(pending, 8), previous=hex(previous), busy=hex(busy))
    runs = [enter, branch]
    regions = saved(regions, branch)
    if pointer:
        if (regs["pc"], regs["mdr"], regs["d0"], regs["a0"], regs["a2"]) != (
                0x600241B5, 0x60180ECB, 0x1400F002, pointer, address):
            raise AssertionError("Unexpected occupied D1 submission branch")
        # Native diagnostic suppression policy used by the image ownership probe.
        regions += [image_region("diagnostic", 0x600241B5, 0x600241CF),
                    Region("suppress output", 0xA1C5840C, half(1))]
        restore = checked(regions, regs, 0x60086C54)
        if (restore["registers"]["mdr"] != 0x60180EDB or capture(restore, "pending") != pending
                or capture(restore, "busy and status") != word(busy) + word(0)
                or capture(restore, "active pointer") != word(previous)):
            raise AssertionError("Occupied submission changed channel state")
        return dict(row, boundary="restore", diagnostic=hex(regs["d0"]),
                    **evidence(*runs, restore))

    if (regs["pc"], regs["d0"], regs["mdr"]) != (ALLOC, 52, 0x601812A4):
        raise AssertionError("Unexpected D1 allocation request")
    if capture(branch, "pending") != word(address) + pending[4:]:
        raise AssertionError("Unexpected pending record at allocation")
    if not busy:
        return dict(row, boundary="allocation", size=regs["d0"], **evidence(*runs))

    # Deliberately inconsistent control. Do not reuse the still busy object.
    fresh = ACTIVE + 0x1000
    regions.append(Region("active", fresh, bytes(52), "rw", True))
    timer = checked(regions, after_allocation(branch, 52, fresh, 0x601812A4), 0x6018143C)
    regs = timer["registers"]
    if (regs["a0"], regs["a1"], regs["d0"], regs["d1"]) != (0x60181530, address, 1, 1500):
        raise AssertionError("Unexpected D1 timer registration")
    stopped = execute(saved(regions, timer), dict(regs, pc=0x60181443, d0=78), 0x6017D608, limit=180)
    fault = stopped["fault"]
    if (stopped["status"] != "memory_fault" or fault["pc"] != 0x6017CE21
            or fault["access"] != "read" or fault["address"] != 0x9BB00034 or fault["size"] != 4
            or capture(stopped, "busy and status") != word(busy) + word(0)
            or capture(stopped, "active pointer") != word(previous)
            or capture(stopped, "pending") != word(address) + word(0) + half(78) + bytes(10)):
        raise AssertionError("Unexpected busy channel boundary")
    return dict(row, boundary="controller", pc=hex(fault["pc"]), address=hex(fault["address"]),
                size=fault["size"], access=fault["access"], **evidence(*runs, timer, stopped))


def transfer(desc, *, cleared=None, inhibit=False):
    """Run each activation and notification with its own transport and reply."""
    first = cleared is None
    offset = 0 if first else SECOND_OFFSET
    desc = relocate(desc, offset)
    active, pending, activation = activate(
        desc, offset=offset, pending=bytes(20) if first else cleared,
        previous=0 if first else ACTIVE, handle=77 if first else 78,
    )
    # Identical final bytes in both replacement controls. Only one writes them.
    pulse = bytes.fromhex("66004700")
    bits = RECEIVE | INHIBIT if inhibit else RECEIVE
    done, buffer, irq = receive(active, bytes(4) if first else pulse, pulse, None,
                                [(bits, 0)], offset=offset)
    handoff, updated, notification = notify(desc, pending, done, offset=offset)
    if buffer != pulse or notification["upper_count"] != 4 or capture(handoff, "pending") != bytes(20):
        raise AssertionError("Unexpected sequential D1 delivery")
    record = dict(address=hex(TRANSPORT + offset), destination=hex(REPLY + offset),
                  timer=u16(pending, 8), copied=irq["copied"], buffer=buffer.hex(),
                  upper_count=notification["upper_count"], activation=activation["inputs_sha256"],
                  irq=irq["inputs_sha256"], notification=notification["inputs_sha256"])
    return Completion(handoff, updated, buffer, offset, record), pending


def sequential_case(cpu, count, drain, old, replacement):
    """Replay two serialized transfers with optional delivery before resubmission."""
    data, first = producer_return(cpu, occupied_ring(count), old, finish=True)
    passes = []
    if drain:
        data, batch, _ = consume(cpu, data, {"old": old}, fillers=count)
        passes.append(batch)
    data, second = producer_return(cpu, data, replacement, finish=True, counter=10)
    inputs = dict(old=old, replacement=replacement)
    _, batch, _ = consume(cpu, data, inputs, fillers=0 if drain else count)
    passes.append(batch)
    expected = []
    if count < 31:
        expected.append(hex(old.address))
    if drain or count < 30:
        expected.append(hex(replacement.address))
    delivered = [c["address"] for p in passes for c in p["callbacks"]]
    if (first["full"] != (count == 31) or second["full"] != (not drain and count >= 30)
            or delivered != expected):
        raise AssertionError("Unexpected delivery after serialized D1 activation")
    return dict(cpu=cpu, occupied=count, drain_before_replacement=drain, old=old.record,
                replacement=replacement.record, attempts=[first, second], passes=passes,
                **evidence(old.handoff, replacement.handoff))


def run_pending_checks(build_d1):
    builder = build_d1(1)
    desc, *_ = build_transport(0x6184E3B8, bytes.fromhex(builder["descriptor"]), 0)
    old, pending = transfer(desc)
    cleared = capture(old.handoff, "pending")
    states = {
        "idle": (bytes(20), 0, 0),
        "armed": (pending, ACTIVE, ACTIVE),
        "before_cancel": (pending, ACTIVE, 0),
        "pointer_only": (pending[:4] + bytes(16), ACTIVE, 0),
        "handle_only": (word(0) + pending[4:], ACTIVE, 0),
        "cleared": (cleared, ACTIVE, 0),
        "busy_only": (cleared, ACTIVE, ACTIVE),
    }
    gates = [gate_case(desc, offset, name, *states[name])
             for name, offset in product(states, (0, SECOND_OFFSET))]
    replacements = [transfer(desc, cleared=cleared, inhibit=i)[0] for i in (False, True)]
    histories = [sequential_case(cpu, n, drain, old, replacement)
                 for cpu, n, drain, replacement in product(range(len(QUEUES)), (0, 30, 31),
                                                           (False, True), replacements)]
    return dict(d1_submission_gate=gates, d1_serial_submissions=histories)
