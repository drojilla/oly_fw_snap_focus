"""Stock E122 3101 timer delivery with a modeled cross-CPU interrupt."""

if __name__ == "__main__":
    raise SystemExit("Usage: sh research/penf_snap_focus/run_focus_checks.sh --compare")

from dataclasses import replace
from itertools import permutations
import struct

from check_focus_a3 import WORKER
from check_focus_queue import SECOND_OFFSET, timer_boundary
from check_focus_status import TRANSPORT, capture, checked, evidence, word
from check_focus_timers import TOKEN
from check_focus_transport import saved
from penf_emulator import Region, image_region


SEND = 0x6006FCD2
CALLBACK = 0x60181530
DOORBELL = 0x6006FDA5
DIAGNOSTIC = 0x6002331E
REGISTERS = (0x99200308, 0x99300308, 0x99B00308)
HANDLERS = (0x6006C73F, 0x6006C840, 0x6006C944)
HANDLER_ENDS = (*HANDLERS[1:], 0x6006CA46)
# (receiver, sender) -> (drainer entry, return to IRQ handler)
DRAINERS = {
    (0, 1): (0x6006FE08, 0x6006C828),
    (0, 2): (0x6006FE5C, 0x6006C83D),
    (1, 0): (0x6006FEB0, 0x6006C917),
    (1, 2): (0x6006FF58, 0x6006C941),
    (2, 0): (0x6006FFAC, 0x6006CA19),
    (2, 1): (0x60070000, 0x6006CA2E),
}


def resume(regions, run, link, value):
    args = run["registers"]
    if args["mdr"] != link:
        raise AssertionError("Unexpected cross-CPU service link")
    return saved(regions, run), dict(args, pc=link, sp=run["before_last_instruction"]["sp"], d0=value)


def registration():
    """Start after the initializer and check all three stock calls for IRQ120."""
    regions = [image_region("IRQ registration", 0x6006BEA9, 0x6006BEE2),
               Region("stack", WORKER - 768, bytes(800), "rw", True)]
    args = dict(pc=0x6006BEA9, sp=WORKER)
    calls, runs = [], []
    for owner, link in enumerate((0x6006BEBC, 0x6006BECF, 0x6006BEE2)):
        run = checked(regions, args, 0x60086CE7)
        runs.append(run)
        regs = run["registers"]
        if (regs["a0"], regs["a1"], regs["d0"], regs["d1"]) != (HANDLERS[owner], owner, 120, 2):
            raise AssertionError("Unexpected IRQ120 registration")
        calls.append(dict(owner=regs["a1"], irq=regs["d0"], level=regs["d1"],
                          handler=hex(regs["a0"]), link=hex(regs["mdr"])))
        regions, args = resume(regions, run, link, 0)
    return dict(calls=calls, **evidence(*runs))


def publish(caller, owner, scanner, control, *, before_write=False):
    """Continue the periodic caller through publication or the first rejected step."""
    prior, args = caller
    if (args["pc"], args["d0"], args["a0"], args["a1"]) != (SEND, owner, CALLBACK, TRANSPORT):
        raise AssertionError("Wrong remote timer arguments")
    table = image_region("interrupt routes", 0x600944B0, 0x6009454C)
    head, tail, slots, mask = struct.unpack_from("<4I", table.data, 16 * (owner * 3 + scanner))
    register, = struct.unpack_from("<I", table.data, 144 + 4 * owner)
    if tail != head + 1 or mask != 8 << scanner or register != REGISTERS[owner]:
        raise AssertionError("Unexpected interrupt route")
    put = 31 if control in ("wrap", "full") else 0
    get = 0 if control == "full" else put
    indices = Region("indices", head, bytes((put, get)), "rw", True)
    entries = Region("entries", slots, bytes(32 * 8), "rw", True)
    regions = prior + [image_region("interrupt request", SEND, 0x6006FDB4), table, indices, entries,
                       Region("kernel ready", 0x8FF00000, word(7))]
    enter = checked(regions, args, 0x60086C0B)
    regs = enter["registers"]
    if (regs["a3"], regs["a2"], regs["d0"]) != (head, tail, 0):
        raise AssertionError("Unexpected interrupt ring selection")
    regions, args = resume(regions, enter, 0x6006FD1C, TOKEN)
    full = control == "full"
    queued = checked(regions, args, DIAGNOSTIC if full else DOORBELL)
    regs = queued["registers"]
    expected = bytearray(entries.data)
    if not full:
        expected[put * 8:put * 8 + 8] = word(CALLBACK) + word(TRANSPORT)
    after = put if full else (put + 1) % 32
    if capture(queued, "entries") != expected or capture(queued, "indices") != bytes((after, get)):
        raise AssertionError("Unexpected interrupt ring content")
    record = dict(indices=hex(head), slots=hex(slots), put=put, get=get, after=after,
                  published=not full, mask=mask, register=hex(register), stop=hex(regs["pc"]))
    if full:
        if regs["mdr"] != 0x6006FD3E or regs["a0"] != 0x60094564:
            raise AssertionError("Unexpected full ring diagnostic")
        return dict(record, **evidence(enter, queued)), None
    if (regs["a0"], regs["d0"]) != (register, mask):
        raise AssertionError("Unexpected interrupt request")
    if before_write:
        # Preserve the independent sender-only controls without mapping the register.
        return dict(record, **evidence(enter, queued)), None

    regions = saved(regions, queued) + [Region("request", register, bytes(4), "w", True)]
    leave = checked(regions, regs, 0x60086C54)
    if capture(leave, "request") != word(mask) or leave["registers"]["d0"] != TOKEN:
        raise AssertionError("Unexpected doorbell or interrupt restoration token")
    regions, args = resume(regions, leave, 0x6006FDB0, 0)
    done = checked(regions, args, 0x6008740E)
    if (capture(done, "entries") != expected or capture(done, "indices") != bytes((after, get))
            or capture(done, "request") != word(mask)):
        raise AssertionError("Unexpected sender return state")
    record.update(stop=hex(done["registers"]["pc"]), **evidence(enter, queued, leave, done))
    return record, [replace(region, data=capture(done, region.name)) for region in (indices, entries)]


def receiver_regions(owner, mask, drainers):
    register = REGISTERS[owner]
    return [
        image_region("IRQ120", HANDLERS[owner], HANDLER_ENDS[owner]),
        *drainers,
        Region("stack", WORKER - 768, bytes(800), "rw", True),
        Region("CPU index", 0x8050, word(owner)),
        Region("latched request", register, word(mask)),
        Region("acknowledgement", register + 4, bytes(4), "w", True),
    ]


def deliver(owner, scanner, ring, request, empty):
    """Latch one observed sender write and enter a separate receiver stack."""
    drainer, link = DRAINERS[owner, scanner]
    indices, entries = ring
    if empty:
        # A stale interrupt with equal indices, retaining the exact callback bytes.
        indices = replace(indices, data=indices.data[:1] * 2)
    code = image_region("interrupt drainer", drainer, drainer + 0x54)
    regions = receiver_regions(owner, request["mask"], [code]) + [indices, entries]
    irq = checked(regions, dict(pc=HANDLERS[owner], sp=WORKER), drainer)
    if (irq["registers"]["mdr"] != link or capture(irq, "acknowledgement") != word(request["mask"])):
        raise AssertionError("Unexpected interrupt acknowledgement or handler route")
    regions = saved(regions, irq)
    run = checked(regions, irq["registers"], link if empty else CALLBACK)
    regs = run["registers"]
    if capture(run, "indices") != indices.data or capture(run, "entries") != entries.data:
        raise AssertionError("Unexpected ring change before callback or empty return")
    record = dict(handler=hex(HANDLERS[owner]), drainer=hex(drainer), ack=request["mask"],
                  indices=list(indices.data), stop=hex(regs["pc"]), **evidence(irq, run))
    if empty:
        return record, None
    if (regs["a0"], regs["mdr"], regs["d0"]) != (TRANSPORT, drainer + 0x32, 8 * request["get"]):
        raise AssertionError("Unexpected remote timer callback arguments")
    record.update(pointer=hex(regs["a0"]), argument=regs["d0"])
    return record, (saved(regions, run), regs)


def paired_sources(owner, asserted, occupied):
    """Supply two synthetic rings and stop at first callback entry or handler return."""
    senders = [cpu for cpu in range(3) if cpu != owner]
    routes = [DRAINERS[owner, cpu] for cpu in senders]
    mask = sum(8 << cpu for cpu, enabled in zip(senders, asserted) if enabled)
    drainers = [image_region(f"drainer {i}", pc, pc + 0x54) for i, (pc, _) in enumerate(routes)]
    regions = receiver_regions(owner, mask, drainers)
    table = image_region("interrupt routes", 0x600944B0, 0x6009454C)
    pointers = (TRANSPORT, TRANSPORT + SECOND_OFFSET)
    rings = []
    for i, cpu in enumerate(senders):
        head, tail, slots, bit = struct.unpack_from("<4I", table.data, 16 * (owner * 3 + cpu))
        if tail != head + 1 or bit != 8 << cpu:
            raise AssertionError("Unexpected paired ring route")
        # Both slots retain bytes even when their indices indicate an empty ring.
        data = word(CALLBACK) + word(pointers[i]) + bytes(248)
        rings.extend([Region(f"indices {i}", head, bytes((1, int(not occupied[i]))), "rw", True),
                      Region(f"entries {i}", slots, data, "rw", True)])
    regions.extend(rings)
    regs = dict(pc=HANDLERS[owner], sp=WORKER)
    runs, acknowledgements = [], []
    selected = None
    for i, (drainer, link) in enumerate(routes):
        if not asserted[i]:
            continue
        irq = checked(regions, regs, drainer)
        runs.append(irq)
        regs = irq["registers"]
        ack = int.from_bytes(capture(irq, "acknowledgement"), "little")
        if regs["mdr"] != link or ack != 8 << senders[i]:
            raise AssertionError("Unexpected paired interrupt acknowledgement")
        acknowledgements.append(ack)
        regions = saved(regions, irq)
        if occupied[i]:
            selected = i
            break
    end = checked(regions, regs, CALLBACK if selected is not None else 0)
    regs = end["registers"]
    if any(capture(end, r.name) != r.data for r in rings):
        raise AssertionError("Unexpected paired ring mutation")
    if capture(end, "acknowledgement") != word(acknowledgements[-1] if acknowledgements else 0):
        raise AssertionError("Unexpected final acknowledgement")
    row = dict(owner=owner, scanners=senders, mask=mask, occupied=occupied,
               acknowledgements=acknowledgements, stop=hex(regs["pc"]), **evidence(*runs, end))
    if selected is None:
        if regs["sp"] != WORKER:
            raise AssertionError("Unbalanced IRQ120 stack")
    else:
        if (regs["a0"], regs["mdr"]) != (pointers[selected], routes[selected][0] + 0x32):
            raise AssertionError("Unexpected first callback from paired rings")
        row.update(scanner=senders[selected], pointer=hex(regs["a0"]))
    return row


def paired_cases():
    both = (True, True)
    neither = (False, False)
    controls = ((neither, both), ((True, False), both), ((False, True), both),
                (both, both), (both, (False, True)), (both, neither))
    return [paired_sources(owner, asserted, occupied)
            for owner in range(3) for asserted, occupied in controls]


def cross_cpu_cases(prepare, *, cpu2=False):
    """Keep the original CPU2 boundaries even when testing a modeled latch separately."""
    rows = []
    for owner, scanner in permutations(range(3), 2):
        if cpu2 and owner != 2:
            continue
        before_write = owner == 2 and not cpu2
        controls = ["first", "wrap"] if cpu2 else ["full", "first", "wrap"]
        if not before_write:
            controls.extend(("empty", "after_scan", "replacement"))
        for control in controls:
            mode = control if control in ("after_scan", "replacement") else "no_reply"
            controller = None
            if not before_write and control not in ("full", "empty"):
                controller = int(control in ("wrap", "replacement"))
            row, caller, pending = prepare(owner, scanner, mode, controller)
            sender, ring = publish(caller, owner, scanner, control, before_write=before_write)
            row.update(scanner=scanner, control=control, sender=sender)
            if ring is not None:
                receiver, callback = deliver(owner, scanner, ring, sender, control == "empty")
                row["receiver"] = receiver
                if callback is not None:
                    row["boundary"] = timer_boundary(mode, pending, receiver["argument"], controller,
                                                     dispatch=callback, remote=True)
            rows.append(row)
    return rows
