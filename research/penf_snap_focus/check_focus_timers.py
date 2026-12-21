"""Bounded E122 3101 D1 timer registration, cancellation and slot reuse."""

if __name__ == "__main__":
    raise SystemExit("Usage: sh research/penf_snap_focus/run_focus_checks.sh --compare")

from itertools import product
from hashlib import sha256
import struct

from check_focus_a3 import WORKER, build_transport, half, u16
from check_focus_pending import relocate
from check_focus_queue import SECOND_OFFSET, Completion, consume, occupied_ring, producer_return
from check_focus_status import TRANSPORT, capture, checked, evidence, word
from check_focus_transport import ACTIVE, QUEUES, RECEIVE, activate, notify, receive, saved, stack
from penf_emulator import Region, image_region


TABLE = 0xA1C3BDF8
COUNTERS = 0xA1C3C104
SLOTS = 32
STRIDE = 24
LOG = 0x6002331E
TOKEN = 5


def timer_ram(data, counters):
    return [Region("timer slots", TABLE, data, "rw", True),
            Region("timer counters", COUNTERS, counters, "rw", True)]


def initialize(fill):
    """Run the initializer up to the call requesting the periodic service."""
    data = bytes([fill]) * (SLOTS * STRIDE)
    counters = bytes([fill]) * 8
    result = checked([
        image_region("timer initialization", 0x600871C1, 0x60087205),
        stack(), *timer_ram(data, counters),
    ], dict(pc=0x600871C1, sp=WORKER), 0x600871FC, limit=900)
    regs = result["registers"]
    expected = b"".join(half(i + 1) + data[2:4] + bytes(8) + data[12:24] for i in range(SLOTS))
    actual = capture(result, "timer slots")
    if (actual != expected or capture(result, "timer counters") != word(0) + counters[4:]
            or (regs["a0"], regs["a1"], regs["d0"], regs["d1"]) != (0x600872DB, TABLE, 128, 2)):
        raise AssertionError("Unexpected timer table initialization")
    return actual, dict(fill=fill, slots=SLOTS, stride=STRIDE, callback=hex(regs["a0"]),
                        mode=regs["d0"], delay=regs["d1"], **evidence(result))


class TimerTable:
    """Carry one native timer table across worker and interrupt stack fixtures."""

    def __init__(self, initial, cpu, occupied=0, generation=0):
        data = bytearray(initial)
        for index in range(occupied):
            struct.pack_into("<H", data, index * STRIDE + 4, 1)
        if occupied < SLOTS:
            data[occupied * STRIDE + 1] = generation
        self.data = bytes(data)
        self.cpu = cpu
        self.counters = word(occupied) + half(0) + half(occupied)
        self.calls = []

    def run(self, caller, args, register):
        """Execute both wrappers. Omit only the paired services and diagnostic output."""
        regions = caller + [
            image_region("timer wrappers", 0x60086EAA, 0x60086F1E),
            image_region("timer registration", 0x60087205, 0x600872DB),
            image_region("timer cancellation", 0x60087433, 0x600874CA),
            image_region("timer diagnostic dispatch", 0x600874E4, 0x600874EF),
            image_region("timer diagnostic", 0x600875C3, 0x600876B4),
            image_region("diagnostic policy", 0x600241B5, 0x600241CF),
            Region("suppress output", 0xA1C5840C, half(1)),
            Region("CPU index", 0x8050, word(self.cpu)),
            Region("diagnostic counters", 0xA1C3C0F8, bytes(12)),
            *timer_ram(self.data, self.counters),
        ]
        runs = []
        end = 0x60181443 if register else 0x60180F28

        def advance(regs, stop, breaks=()):
            nonlocal regions
            result = checked(regions, regs, stop, breakpoints=breaks, limit=650)
            runs.append(result)
            regions = saved(regions, result)
            return result

        def resume(call, value):
            # Use the actual stack pointer immediately before the omitted CALL.
            regs = call["registers"]
            return dict(regs, pc=regs["mdr"], sp=call["before_last_instruction"]["sp"], d0=value)

        enter = advance(args, 0x60086C0B)
        lock = advance(resume(enter, TOKEN), 0x60070BC0)
        if (enter["registers"]["d0"] != 1 or lock["registers"]["d0"] != 0x0E0D000E
                or lock["registers"]["d1"] != 255):
            raise AssertionError("Unexpected timer exclusion arguments")
        # Model uncontended acquisition, then intercept any mismatched ID diagnostic.
        released = advance(resume(lock, 1), 0x60070CB1, (0x600241B5,))
        diagnostic = None
        if released["registers"]["pc"] == 0x600241B5:
            diagnostic = released["registers"]["d0"]
            if register or diagnostic != 0x19001806:
                raise AssertionError("Unexpected timer diagnostic")
            released = advance(released["registers"], 0x60070CB1)
        restore = advance(resume(released, 0), 0x60086C54)
        if restore["registers"]["d0"] != TOKEN:
            raise AssertionError("Unexpected timer interrupt token")
        returned = advance(resume(restore, 0), end, (0x600241B5,))
        if returned["registers"]["pc"] == 0x600241B5:
            diagnostic = returned["registers"]["d0"]
            if not register or diagnostic != 0x19001808:
                raise AssertionError("Unexpected timer exhaustion diagnostic")
            returned = advance(returned["registers"], end, (LOG,))
        logs = 0
        while returned["registers"]["pc"] == LOG:
            if not register or logs >= 163:
                raise AssertionError("Unexpected timer log call")
            logs += 1
            returned = advance(resume(returned, 0), end, (LOG,))
        if (returned["registers"]["sp"] != args["sp"]
                or capture(returned, "pending") != capture(enter, "pending")):
            raise AssertionError("Timer service changed the pending record or caller stack")
        self.data = capture(returned, "timer slots")
        self.counters = capture(returned, "timer counters")
        self.calls.append(dict(operation="register" if register else "cancel",
                               result=returned["registers"]["d0"], logs=logs,
                               diagnostic=hex(diagnostic) if diagnostic else None,
                               count=u16(self.counters, 0), peak=u16(self.counters, 6),
                               **evidence(*runs)))
        return returned

    def register(self, caller, args):
        before = self.data
        slot = next((i for i in range(SLOTS) if u16(before, i * STRIDE + 4) == 0), None)
        count, peak = u16(self.counters, 0), u16(self.counters, 6)
        result = self.run(caller, args, True)
        expected = bytearray(before)
        handle = 0
        if slot is not None:
            start = slot * STRIDE
            handle = (slot + 1) | (((before[start + 1] + 1) & 127) << 8)
            struct.pack_into("<HHHHIIIHH", expected, start, handle, 0, 1, 0, 750,
                             0x60181530, args["a1"], 751, self.cpu)
            count += 1
        if (result["registers"]["d0"] != handle or self.data != expected
                or self.counters != word(count) + half(0) + half(max(peak, count))
                or self.calls[-1]["logs"] != (163 if slot is None else 0)
                or self.calls[-1]["diagnostic"] != ("0x19001808" if slot is None else None)):
            raise AssertionError("Unexpected timer registration result")
        return result

    def cancel(self, caller, args):
        handle = args["d1"]
        slot = (handle & 255) - 1
        expected = bytearray(self.data)
        count, peak = u16(self.counters, 0), u16(self.counters, 6)
        in_range = 0 <= slot < SLOTS
        matched = (in_range and u16(expected, slot * STRIDE) == handle
                   and u16(expected, slot * STRIDE + 4) != 0)
        if matched:
            struct.pack_into("<H", expected, slot * STRIDE + 4, 0)
            count -= 1
        result = self.run(caller, args, False)
        self.calls[-1].update(requested=handle, matched=matched)
        if (result["registers"]["d0"] != 0 or self.data != expected
                or self.counters != word(count) + half(0) + half(peak)
                or self.calls[-1]["diagnostic"] != ("0x19001806" if in_range and not matched else None)):
            raise AssertionError("Unexpected timer cancellation result")
        return result


def timer_transfer(desc, timers, *, offset=0, substitute=None, previous=0):
    """Run the caller and notification with one table. Stop at queue producer entry."""
    desc = relocate(desc, offset)
    active, pending, activation = activate(desc, offset=offset, previous=previous, timers=timers)
    handle = u16(pending, 8)
    registration = timers.calls[-1]
    done, buffer, irq = receive(active, bytes(4), bytes.fromhex("66004700"), None,
                                [(RECEIVE, 0)], offset=offset)
    if substitute is not None:
        # Independent controls change only the handle presented to notification.
        pending = pending[:8] + half(substitute) + pending[10:]
    handoff, updated, notification = notify(desc, pending, done, offset=offset, timers=timers)
    cancellation = timers.calls[-1] if timers.calls[-1]["operation"] == "cancel" else None
    if ((cancellation is None) != (u16(pending, 8) == 0) or capture(handoff, "pending") != bytes(20)
            or irq["copied"] != 4 or notification["upper_count"] != 4):
        raise AssertionError("Unexpected timer and completion handoff")
    record = dict(timer=handle, address=hex(TRANSPORT + offset), buffer=buffer.hex(),
                  copied=irq["copied"], upper_count=notification["upper_count"],
                  activation=activation["inputs_sha256"], irq=irq["inputs_sha256"],
                  notification=notification["inputs_sha256"], registration=registration,
                  cancellation=cancellation)
    return Completion(handoff, updated, buffer, offset, record)


def deliver(desc, timers, **kwargs):
    """Independently request delivery on an empty software ring."""
    item = timer_transfer(desc, timers, **kwargs)
    cpu = timers.cpu
    data, attempt = producer_return(cpu, occupied_ring(0), item, finish=True)
    _, batch, _ = consume(cpu, data, {"transfer": item})
    if attempt["full"] or [c["address"] for c in batch["callbacks"]] != [hex(item.address)]:
        raise AssertionError("Unexpected D1 delivery after timer registration")
    return dict(item.record, cpu=cpu, producer=attempt, delivery=batch, **evidence(item.handoff))


def identity_case(desc, initial, cpu, mode):
    """Reuse the released timer slot with a second transport and a distinct reply."""
    timers = TimerTable(initial, cpu)
    old = deliver(desc, timers)
    substitute = {"current": None, "previous": old["timer"], "fixture_77": 77, "fixture_78": 78}[mode]
    new = deliver(desc, timers, offset=SECOND_OFFSET, substitute=substitute, previous=ACTIVE)
    if (old["timer"], new["timer"], new["cancellation"]["count"]) != (257, 513, int(mode != "current")):
        raise AssertionError("Unexpected timer slot reuse")
    return dict(mode=mode, old=old, **new)


def reuse_history(desc, initial):
    """Follow the first repeated handle without advancing a hardware clock."""
    timers = TimerTable(initial, 0)
    handles = []
    digest = sha256()
    for index in range(129):
        item = timer_transfer(desc, timers, previous=ACTIVE if index else 0)
        row = item.record
        handles.append(row["timer"])
        if row["cancellation"]["count"] != 0:
            raise AssertionError("The timer slot was not released")
        for stage in (row["activation"], row["registration"]["inputs_sha256"], row["irq"],
                      row["cancellation"]["inputs_sha256"], row["notification"]):
            digest.update(bytes.fromhex(stage))
    if len(set(handles[:-1])) != 128 or handles[-1] != handles[0]:
        raise AssertionError("Unexpected timer handle cycle")
    return dict(cpu=timers.cpu, handles=handles, history_sha256=digest.hexdigest(),
                **evidence(item.handoff))


def run_timer_checks(build_d1):
    builder = build_d1(1)
    desc, *_ = build_transport(0x6184E3B8, bytes.fromhex(builder["descriptor"]), 0)
    initial, zero = initialize(0)
    _, pattern = initialize(0xA5)
    lifecycle = []
    for cpu in range(len(QUEUES)):
        for occupied, generation in [*product((0, 15, 31), (0, 126, 127)), (32, 0)]:
            timers = TimerTable(initial, cpu, occupied, generation)
            lifecycle.append(dict(deliver(desc, timers), occupied=occupied, generation=generation))
    identities = [identity_case(desc, initial, cpu, mode)
                  for cpu, mode in product(range(len(QUEUES)), ("current", "previous", "fixture_77", "fixture_78"))]
    return dict(d1_timer_initialization=[zero, pattern], d1_timer_lifecycle=lifecycle,
                d1_timer_identity=identities, d1_timer_reuse=[reuse_history(desc, initial)])
