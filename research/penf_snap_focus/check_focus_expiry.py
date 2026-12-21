"""Replay stock D1 timer expiry and receive ordering on synthetic RAM."""

if __name__ == "__main__":
    raise SystemExit("Usage: sh research/penf_snap_focus/run_focus_checks.sh --compare")

from dataclasses import replace
from hashlib import sha256
from itertools import product

from check_focus_a3 import WORKER, build_transport, half, u16
from check_focus_cross_cpu import cross_cpu_cases, paired_cases, registration
from check_focus_pending import relocate
from check_focus_queue import (
    SECOND_OFFSET, Completion, consume, occupied_ring, producer_return, timer_boundary,
)
from check_focus_status import TRANSPORT, capture, checked, evidence, word
from check_focus_timers import SLOTS, STRIDE, TABLE, TOKEN, TimerTable, initialize, timer_ram
from check_focus_transport import ACTIVE, QUEUES, RECEIVE, activate, notify, receive, saved
from penf_emulator import Region, image_region


PERIODIC = 0x600872DB
LOCAL = 0x60181530
CROSS_CPU = 0x6006FCD2


def scan(timers, cpu, *, slot=1):
    """Run one periodic scan and pause after restoration, before dispatch."""
    if not 1 <= slot <= SLOTS:
        raise ValueError("Invalid one-based timer slot")
    offset = (slot - 1) * STRIDE
    regions = [
        image_region("periodic service", PERIODIC, 0x60087433),
        Region("stack", WORKER - 768, bytes(800), "rw", True),
        *timer_ram(timers.data, timers.counters),
        Region("CPU index", 0x8050, word(cpu)),
        Region("diagnostic counters", 0xA1C3C0F8, bytes(12), "rw", True),
    ]
    regs = dict(pc=PERIODIC, sp=WORKER, a0=TABLE)
    runs = []
    for service, link, value in ((0x60086C0B, 0x600872F1, TOKEN), (0x60070BC0, 0x60087303, 1),
                                 (0x60070CB1, 0x600873CD, 0), (0x60086C54, 0x600873D4, 0)):
        run = checked(regions, regs, service, limit=1200)
        runs.append(run)
        args = run["registers"]
        if args["mdr"] != link:
            raise AssertionError("Unexpected periodic service return address")
        regions = saved(regions, run)
        regs = dict(args, pc=link, sp=run["before_last_instruction"]["sp"], d0=value)
    enter, lock, release, restore = runs
    if (enter["registers"]["d0"] != 1 or lock["registers"]["d0"] != 0x0E0D000E
            or lock["registers"]["d1"] != 255 or restore["registers"]["d0"] != TOKEN):
        raise AssertionError("Unexpected periodic exclusion arguments")
    # These histories isolate one slot. Every other record must remain intact.
    before = u16(timers.data, offset + 20)
    active = u16(timers.data, offset + 4)
    expected = bytearray(timers.data)
    after = before - active
    expected[offset + 20:offset + 22] = half(after)
    expired = active == 1 and after == 0
    if expired:
        expected[offset + 4:offset + 6] = half(0)
    count = int(active == 1 and not expired)
    if (capture(release, "timer slots") != expected or capture(restore, "timer slots") != expected
            or capture(release, "timer counters") != word(count) + timers.counters[4:]
            or capture(restore, "timer counters") != capture(release, "timer counters")):
        raise AssertionError("Unexpected periodic timer update")
    timers.data = capture(restore, "timer slots")
    timers.counters = capture(restore, "timer counters")
    return regions, regs, dict(before=before, after=after, expired=expired, count=count, **evidence(*runs))


def dispatch(timers, cpu, frame):
    """Resume the saved periodic stack with the latest global timer table."""
    regions, regs, step = frame
    memory = {"timer slots": timers.data, "timer counters": timers.counters}
    regions = [replace(r, data=memory[r.name]) if r.name in memory else r for r in regions]
    target = (LOCAL if cpu == timers.cpu else CROSS_CPU) if step["expired"] else 0
    run = checked(regions, regs, target)
    args = run["registers"]
    if capture(run, "timer slots") != timers.data or capture(run, "timer counters") != timers.counters:
        raise AssertionError("Dispatch altered the timer table")
    record = dict(target=hex(target), **evidence(run))
    if not target:
        if args["sp"] != WORKER or capture(run, "diagnostic counters") != bytes(12):
            raise AssertionError("Unexpected callback in a quiet pass")
    else:
        if target == LOCAL:
            expected = (0x600873FE, TRANSPORT, LOCAL, timers.cpu)
        else:
            expected = (0x6008740E, LOCAL, TRANSPORT, timers.cpu)
        if ((args["mdr"], args["a0"], args["a1"], args["d0"]) != expected
                or capture(run, "diagnostic counters") != word(0) + word(LOCAL) + word(0)):
            raise AssertionError("Unexpected timer dispatch arguments")
        record.update(link=hex(args["mdr"]), a0=hex(args["a0"]), a1=hex(args["a1"]), d0=args["d0"])
    return (saved(regions, run), args), record


def countdown(desc, initial):
    """Carry the unmodified registration through all 751 synthetic invocations."""
    timers = TimerTable(initial, 0)
    _, pending, activation = activate(desc, timers=timers)
    original = timers.data
    digest = sha256()
    for index in range(1, 752):
        if index == 751:
            last = timers.data
        frame = scan(timers, 0)
        step = frame[2]
        _, call = dispatch(timers, 0, frame)
        if step["after"] != 751 - index or step["expired"] != (index == 751):
            raise AssertionError("Unexpected D1 expiry index")
        for stage in (step, call):
            digest.update(bytes.fromhex(stage["inputs_sha256"]))
    row = dict(cpu=0, timer=u16(pending, 8), registration=timers.calls[0],
               activation=activation["inputs_sha256"], initial=u16(original, 20),
               quiet=index - 1, expiry=index, dispatch=call, history_sha256=digest.hexdigest(), **step)
    return row, original, last


def setup(desc, initial, original, last, cpu):
    """Use the verified one-remaining state with a separately registered CPU."""
    timers = TimerTable(initial, cpu)
    active, pending, activation = activate(desc, timers=timers)
    if (timers.data != original[:22] + half(cpu) + original[24:]
            or last != original[:20] + half(1) + original[22:]):
        raise AssertionError("Unexpected timer state before final scan")
    timers.data = last[:22] + half(cpu) + last[24:]
    return timers, active, pending, activation


def prepare_dispatch(desc, initial, original, last, cpu, mode, controller, *, scanner):
    """Interleave one IRQ and an optional replacement with the periodic scan."""
    timers, active, pending, activation = setup(desc, initial, original, last, cpu)
    row = dict(cpu=cpu, mode=mode, controller=controller, timer=u16(pending, 8),
               activation=activation["inputs_sha256"], registration=timers.calls[0])

    def reply():
        return receive(active, bytes(4), bytes.fromhex("66004700"), None, [(RECEIVE, 0)])

    def deliver(received):
        done, buf, irq = received
        handoff, updated, notice = notify(desc, pending, done, timers=timers)
        item = Completion(handoff, updated, buf, 0, {})
        data, producer = producer_return(cpu, occupied_ring(0), item, finish=True)
        _, batch, _ = consume(cpu, data, {"original": item})
        if producer["full"] or len(batch["callbacks"]) != 1:
            raise AssertionError("Unexpected D1 callback during expiry control")
        row.update(irq=irq["inputs_sha256"], copied=irq["copied"], buffer=buf.hex(),
                   upper_count=notice["upper_count"], notification=notice["inputs_sha256"],
                   cancellation=timers.calls[-1], producer=producer, delivery=batch)
        return capture(handoff, "pending")

    if mode == "before_scan":
        pending = deliver(reply())
    elif mode == "copy_before_scan":
        received = reply()
    frame = scan(timers, scanner)
    if mode == "copy_before_scan":
        pending = deliver(received)
    elif mode in ("after_scan", "replacement"):
        pending = deliver(reply())
    if mode == "replacement":
        _, pending, new = activate(relocate(desc, SECOND_OFFSET), offset=SECOND_OFFSET,
                                   pending=pending, previous=ACTIVE, timers=timers)
        row.update(replacement=new["inputs_sha256"], new_registration=timers.calls[-1])

    caller, call = dispatch(timers, scanner, frame)
    step = frame[2]
    if step["expired"] != (mode != "before_scan"):
        raise AssertionError("Unexpected cancellation order")
    row.update(dispatch=call, count_at_dispatch=u16(timers.counters, 0), **step)
    return row, caller, pending


def schedule(desc, initial, original, last, cpu, mode, controller):
    row, caller, pending = prepare_dispatch(desc, initial, original, last, cpu, mode,
                                            controller, scanner=cpu)
    if row["expired"]:
        row["boundary"] = timer_boundary(mode, pending, caller[1]["d0"], controller, dispatch=caller)
    return row


def run_expiry_checks(build_d1):
    builder = build_d1(1)
    desc, *_ = build_transport(0x6184E3B8, bytes.fromhex(builder["descriptor"]), 0)
    initial, _ = initialize(0)
    history, original, last = countdown(desc, initial)
    routes = []
    for owner, cpu in product(range(len(QUEUES)), repeat=2):
        timers, _, _, activation = setup(desc, initial, original, last, owner)
        frame = scan(timers, cpu)
        _, call = dispatch(timers, cpu, frame)
        routes.append(dict(owner=owner, cpu=cpu, activation=activation["inputs_sha256"],
                           registration=timers.calls[0], dispatch=call, **frame[2]))
    modes = ("before_scan", "copy_before_scan", "after_scan", "replacement", "no_reply")
    cases = [schedule(desc, initial, original, last, cpu, mode, controller)
             for cpu, mode in product(range(len(QUEUES)), modes)
             for controller in ((None,) if mode == "before_scan" else (0, 1))]

    def remote(owner, scanner, mode, controller):
        return prepare_dispatch(desc, initial, original, last, owner, mode, controller, scanner=scanner)

    return dict(d1_timer_countdown=[history], d1_timer_routes=routes, d1_timer_expiry=cases,
                d1_timer_cross_cpu=cross_cpu_cases(remote),
                irq120_registration=[registration()], d1_timer_cpu2=cross_cpu_cases(remote, cpu2=True),
                irq120_paired_sources=paired_cases())
