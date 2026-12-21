"""Bounded PEN-F E122 3101 probes of deferred MF and AF switch events."""

import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent), str(ROOT / "tools")]

from check_focus_a3 import WORKER, half, u16
from check_focus_callbacks import PUBLISH, lv_handoff, update_regions
from check_focus_expiry import scan
from check_focus_landmarks import verify_preimages
from check_focus_queue import AFTER_UPPER, IRQ_EXIT, UPPER, occupied_ring
from check_focus_signals import AF_LEVEL, AF_OFF, AF_ON, MF, MF_LEVEL, QUEUE
from check_focus_status import CONTEXT, capture, checked, evidence, response_bytes, status_request, word
from check_focus_timers import LOG, TOKEN as TIMER_TOKEN, TimerTable, initialize, timer_ram
from check_focus_transport import QUEUES, saved, stack
from check_focus_wait import ServicePath, TOKEN, gate_regions
from penf_emulator import BASE, ENGINE, MAIN_SHA256, Region, firmware, image_region


EVENTS = {"on": AF_ON, "off": AF_OFF, "mf": MF}
PENDING = 0x6184D7B4
AF_HANDLER, MF_HANDLER = 0x6015DE71, 0x6015DF08
PRODUCER, CONSUMER = 0x6017C7B0, 0x6017C779
UPDATE_TAIL, NOTIFY = 0x6015D7F8, 0x6015FFC2
TIMER_CALLBACK, DEFERRED, DRAIN = 0x6015E431, 0x6015E447, 0x6015E44C
DIAGNOSTIC = 0x600241B5
WINDOWS = {
    "update tail": (UPDATE_TAIL, 0x6015D82C),
    "event dispatcher": (PUBLISH, TIMER_CALLBACK),
    "timer and drain": (TIMER_CALLBACK, 0x6015E57B),
    "event tables": (0x601AE1BC, 0x601AE2FC),
    "switch queue": (CONSUMER, 0x6017C863),
    "wake ID": (0x60040F2E, 0x60040F30),
    "switch callbacks": (AF_HANDLER, 0x6015DF8A),
    "gate": (0x60185629, 0x60185680),
    "diagnostic policy": (DIAGNOSTIC, 0x600241CF),
    "timer wrapper": (0x60086EAA, 0x60086F1E),
    "timer registration and scan": (0x60087205, 0x60087433),
    "software producer": (0x60080530, 0x60080578),
    "ring insert": (0x60080646, 0x6008066F),
    "software IRQ": (0x6008066F, 0x600806A9),
    "dequeue": (0x60080717, 0x6008074D),
}


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def code(name, mode="rx"):
    return image_region(name, *WINDOWS[name], mode)


def state(af=0, mf=0, option=0):
    return struct.pack("<11I", 0, 0, 0, 0, 0, af, 0, 0, mf, bool(af) + bool(mf), option)


def memory(data):
    return Region("pending", PENDING, data, "rw", True)


class SwitchPath(ServicePath):
    """Stop at explicit service boundaries and preserve the caller's captured RAM."""

    def step(self, target, *other):
        result = checked(self.regions, self.regs, target, breakpoints=other, limit=900)
        self.runs.append(result)
        self.regions = saved(self.regions, result)
        self.regs = result["registers"]
        return self.regs["pc"]

    def skip(self, value):
        call = self.runs[-1]
        self.regs = dict(self.regs, pc=self.regs["mdr"], d0=value,
                         sp=call["before_last_instruction"]["sp"])

    def check_gate(self, level, link):
        self.step(0x6018562B)
        self.gate(level, link)
        require(self.regs["d0"] == level, "Gate did not return the modeled level")

    def require_args(self, **args):
        require(all(self.regs[k] == v for k, v in args.items()), (args, self.regs))


def publish(data, event, level=1, update=None):
    """Supply a switch event or resume the real MF caller on its original stack."""
    regions = [code("event dispatcher"), code("event tables", "r"), *gate_regions(level), memory(data)]
    if update is None:
        regs, end = dict(pc=PUBLISH, d0=event, sp=WORKER), 0
        regions.append(stack())
    else:
        regions.extend(saved(*update))
        regs, end = update[1]["registers"], 0x6015D3B1
        require((regs["d0"], regs["mdr"]) == (MF, end), "Unexpected MF publication")
    path = SwitchPath(regions, regs, [])
    path.check_gate(level, 0x6015E0ED)
    path.step(end)
    before = struct.unpack("<11I", data)
    af, mf = before[5], before[8]
    if event == MF:
        mf = 0 if mf else MF
    elif not af:
        af = event
    elif event != af:
        af = 0
    actual = path.data("pending")
    require(actual == state(af, mf, before[10]), ("Switch storage", event, before, actual))
    return actual, path


def storage_cases():
    rows = []
    for af, mf, name, (level, option) in product(
            (0, AF_ON, AF_OFF), (0, MF), EVENTS, ((1, 0), (2, 0), (0, 1))):
        data, path = publish(state(af, mf, option), EVENTS[name], level)
        values = struct.unpack("<11I", data)
        rows.append(dict(af=af, mf=mf, event=name, gate=level, option=option,
                         after=[values[5], values[8], values[9]], inputs=evidence(*path.runs)["inputs_sha256"]))
    return rows


def mf_history(request, initial, levels):
    """Carry the switch cache and pending storage across separate Live View updates."""
    prior = None
    data = state()
    history = []
    previous = initial
    for level in levels:
        lens, handoff, source = lv_handoff(request, response_bytes(0x100 | level, (100,)))
        regions = update_regions(handoff, lens, 100, mode=1, mf=previous, prior_cache=prior)
        run = checked(regions, handoff["registers"], 0x6015D425, breakpoints=(PUBLISH,), limit=250)
        changed = previous != level
        require((run["registers"]["pc"] == PUBLISH) == changed, "Unexpected MF edge")
        runs = [run]
        prior = capture(run, "cache")
        if changed:
            data, path = publish(data, MF, update=(regions, run))
            prior = path.data("cache")
            runs.extend(path.runs)
        require(u16(prior, 0x22) == level, "Wrong MF level")
        history.append(dict(level=level, published=changed, count=u16(data, 36),
                            source=source["inputs_sha256"], inputs=evidence(*runs)["inputs_sha256"]))
        previous = level
    return data, history


def worker(queue, mf_level, af_level):
    """Run the consumer to its first service call or its empty branch."""
    regions = [code("switch callbacks"), image_region("consumer", CONSUMER, PRODUCER), stack(),
               Region("queue", QUEUE, queue, "rw", True), Region("AF level", AF_LEVEL, half(af_level)),
               Region("MF level", MF_LEVEL, half(mf_level)), Region("diagnostics", 0x6184E044, word(0))]
    empty, mf_post, af_post = 0x6017C745, 0x6019BA34, 0x600424CF
    result = checked(regions, dict(pc=CONSUMER, sp=WORKER), empty, breakpoints=(mf_post, af_post))
    regs = result["registers"]
    require(capture(result, "queue") == queue, "Unexpected consumer queue change")
    write, read = struct.unpack_from("<HH", queue)
    if write == read:
        require(regs["pc"] == empty, "Equal indices did not take empty branch")
        return None, result
    handler, address = struct.unpack_from("<II", queue, 4 + 8 * read)
    if handler == MF_HANDLER:
        require((address, regs["pc"], regs["a0"], regs["d0"], regs["d1"]) ==
                (MF_LEVEL, mf_post, MF_LEVEL, MF, 1 - mf_level), "MF consumer")
        return dict(event=MF, argument=regs["d1"]), result
    require((handler, address, regs["pc"], regs["a0"], regs["d0"]) ==
            (AF_HANDLER, AF_LEVEL, af_post, AF_LEVEL, AF_ON if af_level else AF_OFF), "AF consumer")
    return dict(event=regs["d0"]), result


def enqueue(path, mf, context, wake_result):
    """Check all 260 bytes, including the write index on the collision path."""
    handler, address = (MF_HANDLER, MF_LEVEL) if mf else (AF_HANDLER, AF_LEVEL)
    path.require_args(pc=PRODUCER, a0=handler, a1=address, mdr=0x6015E51E)
    before = path.data("queue")
    write, read = struct.unpack_from("<HH", before)
    following = (write + 1) % 32
    collision = following == read
    path.step(0x60086C0B)
    path.require_args(mdr=0x6017C7BB)
    path.skip(TOKEN)
    path.step(0x60086C54)
    path.require_args(d0=TOKEN, mdr=0x6017C84D if collision else 0x6017C800)
    expected = bytearray(before)
    struct.pack_into("<H", expected, 0, following)
    if not collision:
        struct.pack_into("<II", expected, 4 + 8 * write, handler, address)
    require(path.data("queue") == expected, "Unexpected queue update")
    path.skip(0)
    if not collision:
        path.step(0x60039214)
        path.require_args(mdr=0x6017C807)
        path.skip(context)
        path.step(0x600690E9 if context else 0x6006906E)
        path.require_args(d0=0x2B, d1=1, mdr=0x6017C81C if context else 0x6017C836)
        path.skip(wake_result)
    if collision or wake_result:
        path.step(DIAGNOSTIC)
        path.require_args(d0=0x140A0001, mdr=0x6017C860)
    path.step(0x6015E51E)
    require(path.data("queue") == expected, "Unexpected queue change after release")
    require(path.regs["d0"] == int(collision or wake_result != 0), "Unexpected producer return")
    return dict(handler="mf" if mf else "af", slot=write, collision=collision,
                wake_result=None if collision else wake_result, returned=path.regs["d0"])


def marked_queue(write, read):
    """Distinguish every free slot and every untouched occupied slot."""
    occupancy = (write - read) % 32
    slots = bytearray()
    for i in range(32):
        if i == read and occupancy:
            # Only the head of an occupied queue can be consumed in this probe.
            slots += word(AF_HANDLER) + word(AF_LEVEL)
        else:
            occupied = (i - read) % 32 < occupancy
            slots += bytes([(0x80 if occupied else 0x40) + i]) * 8
    return half(write) + half(read) + slots


def drain(data, *, gate=1, write=0, read=0, mf_level=1, af_level=1, context=0, wake_result=0,
          deferred=False, change=False, irq=None, marked=False):
    """Execute the update tail or the later deferred function, through actual producer calls."""
    initial = (marked_queue(write, read) if marked else
               half(write) + half(read) + (word(AF_HANDLER) + word(AF_LEVEL)) * 32)
    regions = [code("update tail"), code("timer and drain"), code("event tables", "r"),
               code("switch queue"), code("wake ID", "r"), code("diagnostic policy"), *gate_regions(gate),
               stack(), memory(data), Region("queue", QUEUE, initial, "rw", True),
               Region("AF level", AF_LEVEL, half(af_level), "rw", True),
               Region("MF level", MF_LEVEL, half(mf_level), "rw", True),
               Region("suppress output", 0xA1C5840C, half(1)),
               Region("update callback", 0x6184D864, word(NOTIFY))]
    if irq is None:
        path = SwitchPath(regions, dict(pc=DEFERRED if deferred else UPDATE_TAIL, sp=WORKER), [])
        end = 0 if deferred else NOTIFY
    else:
        require(deferred and gate == 0, "IRQ control must return without rearming")
        path = irq
        path.require_args(pc=DEFERRED, mdr=AFTER_UPPER, a0=0, d0=0)
        path.regions.extend(region for region in regions if region.name != "stack")
        end = AFTER_UPPER
    af, mf, count, option = struct.unpack_from("<I8xIII", data, 20)
    if not deferred:
        path.check_gate(gate, 0x6015D7FF)
    active = deferred or (gate and count and not option)
    puts = []
    if active and count:
        for manual, event in ((False, af), (True, mf)):
            if not event:
                continue
            path.step(PRODUCER)
            puts.append(enqueue(path, manual, context, wake_result))
        path.check_gate(gate, 0x6015E537)
        if gate:
            path.step(0x60086C0B)
            path.require_args(d0=3, mdr=0x6015E553)
            path.skip(TOKEN)
            path.step(0x6015E560)
            path.require_args(a0=TIMER_CALLBACK, a1=0, d0=1, d1=100)
        else:
            path.step(end)
    else:
        path.step(end)
    expected = state(option=int(bool(gate and count))) if active else data
    require(path.data("pending") == expected, "Unexpected pending state after scan")
    queue = path.data("queue")
    if not puts:
        require(initial == queue, "Unexpected insertion while skipping the drain")
    actual_af, actual_mf = (u16(path.data(name), 0) for name in ("AF level", "MF level"))
    require(actual_af == (int(af == AF_ON) if active and af else af_level), "AF level at drain")
    require(actual_mf == mf_level, "MF level changed at drain")
    first, run = worker(queue, actual_mf ^ int(change), actual_af ^ int(change))
    write_after, read_after = struct.unpack_from("<HH", queue)
    record = dict(gate=gate, deferred=deferred, write=write, read=read, mf_level=mf_level, af_level=af_level,
                  context=context, puts=puts, indices=[write_after, read_after], first=first,
                  af_after=actual_af, change=change,
                  count=u16(expected, 36), option=u16(expected, 40), boundary=hex(path.regs["pc"]),
                  inputs=evidence(*path.runs, run)["inputs_sha256"])
    return record, path


def register(path, timers):
    """Continue the switch caller through the native one-shot registration wrapper."""
    path.regions.extend([
        code("timer wrapper"), code("timer registration and scan"),
        image_region("timer diagnostic dispatch", 0x600874E4, 0x600874EF),
        image_region("timer diagnostic", 0x600875C3, 0x600876B4),
        Region("CPU index", 0x8050, word(timers.cpu)),
        Region("diagnostic counters", 0xA1C3C0F8, bytes(12)),
        *timer_ram(timers.data, timers.counters),
    ])
    path.step(0x60086C0B)
    path.require_args(d0=1)
    path.skip(TIMER_TOKEN)
    path.step(0x60070BC0)
    path.require_args(d0=0x0E0D000E, d1=255)
    path.skip(1)
    path.step(0x60070CB1)
    path.skip(0)
    path.step(0x60086C54)
    path.require_args(d0=TIMER_TOKEN)
    path.skip(0)
    logs = 0
    if path.step(0x6015E567, DIAGNOSTIC) == DIAGNOSTIC:
        path.require_args(d0=0x19001808)
        while path.step(0x6015E567, LOG) == LOG:
            logs += 1
            require(logs <= 163, "Unexpected timer diagnostics")
            path.skip(0)
    handle = path.regs["d0"]
    before = timers.data
    timers.data = path.data("timer slots")
    timers.counters = path.data("timer counters")
    if handle:
        expected = struct.pack("<HHHHIIIHH", 257, 0, 1, 0, 50, TIMER_CALLBACK, 0, 51, timers.cpu)
        require(handle == 257 and timers.data == expected + before[24:] and
                timers.counters == word(1) + half(0) + half(1) and not logs, "Switch timer entry")
    else:
        require(timers.data == before and timers.counters == word(32) + half(0) + half(32)
                and logs == 163, "Timer exhaustion state")
    path.step(0x60086C54)
    path.require_args(d0=TOKEN, mdr=0x6015E56F)
    path.skip(0)
    path.step(NOTIFY)
    require(path.data("pending") == state(option=1), "Lost flag after registration")
    return dict(handle=handle, logs=logs, option=1, inputs=evidence(*path.runs)["inputs_sha256"])


def countdown(timers):
    """Run all 51 local scans and continue into the switch timer callback."""
    steps = []
    for index in range(1, 52):
        regions, regs, step = scan(timers, timers.cpu)
        require(step["before"] == 52 - index and step["expired"] == (index == 51), "Countdown")
        target = TIMER_CALLBACK if step["expired"] else 0
        result = checked(regions, regs, target)
        require(capture(result, "timer slots") == timers.data, "Unexpected timer slot change")
        steps.append([step["inputs_sha256"], evidence(result)["inputs_sha256"]])
    args = result["registers"]
    require((args["mdr"], args["a0"], args["a1"]) == (0x600873FE, 0, TIMER_CALLBACK),
            "Wrong callback on expiry")
    delivery = checked([*saved(regions, result), code("timer and drain")], args, 0x60080530)
    require((delivery["registers"]["a0"], delivery["registers"]["mdr"]) == (DEFERRED, 0x6015E444),
            "Wrong deferred function")
    return delivery, dict(scans=len(steps), callback=hex(TIMER_CALLBACK), scheduled=hex(DEFERRED),
                          boundary=hex(delivery["registers"]["pc"]), scans_sha256=digest(steps),
                          inputs=evidence(delivery)["inputs_sha256"])


def software_delivery(call, data, occupancy):
    """Keep the timer stack through software insertion. Supply IRQ delivery separately."""
    initial = occupied_ring(occupancy)
    cpu = Region("CPU index", 0x8050, word(0))
    put = SwitchPath([
        code("software producer"), code("ring insert"), cpu,
        Region("ring", QUEUES[0], initial, "rw", True),
        Region("stack", WORKER - 768, capture(call, "stack"), "rw", True),
    ], call["registers"], [])
    put.require_args(a0=DEFERRED, a1=0, d0=0)
    put.step(0x60080534)
    put.advance(0x60080573, resume=0x60080539)
    full = occupancy == 31
    expected = bytearray(initial)
    if not full:
        struct.pack_into("<IIH", expected, 0, DEFERRED, 0, 0)
        struct.pack_into("<I", expected, 0x180, 0)
    ring = put.data("ring")
    require(ring == expected and put.regs["d2"] == int(full), "Switch software insertion")
    row = dict(occupancy=occupancy, insertion_status=put.regs["d2"], inputs=evidence(*put.runs)["inputs_sha256"])
    if full:
        return row
    irq = SwitchPath([
        code("software IRQ"), code("dequeue"), cpu, stack(),
        Region("ring", QUEUES[0], ring, "rw", True),
    ], dict(pc=0x6008066F, sp=WORKER), [])
    irq.step(0x6008067C)
    irq.regs = dict(irq.regs, pc=0x60080681)
    for _ in range(occupancy):
        irq.step(UPPER)
        irq.require_args(mdr=AFTER_UPPER, a0=CONTEXT, d0=0x6CF0)
        irq.regs = dict(irq.regs, pc=AFTER_UPPER, d0=0)
    irq.step(DEFERRED)
    require(irq.data("ring") == ring, "Premature software read index update")
    row["delivery"], _ = drain(data, gate=0, deferred=True, irq=irq)
    irq.step(IRQ_EXIT)
    require(irq.data("ring") == ring[:0x184] + word(0), "Software read index did not wrap")
    row.update(exit=hex(IRQ_EXIT), irq_inputs=evidence(*irq.runs)["inputs_sha256"])
    return row


def history_cases():
    request, _ = status_request(1)
    result = []
    for initial, levels in product((0, 1), product((0, 1), repeat=3)):
        data, history = mf_history(request, initial, levels)
        record, _ = drain(data, mf_level=levels[-1])
        result.append(dict(initial=initial, history=history, delivery=record))
    return result


def ordered_cases():
    result = []
    for name, first, change in product(("on", "off"), ("af", "mf"), (False, True)):
        order = [name, "mf"] if first == "af" else ["mf", name]
        data = state()
        steps = []
        for key in order:
            data, path = publish(data, EVENTS[key])
            steps.extend(path.runs)
        record, _ = drain(data, af_level=int(name == "off"), write=31, read=31, change=change)
        result.append(dict(order=order, inputs=evidence(*steps)["inputs_sha256"], delivery=record))
    return result


def check_rotation(trial, occupancy, with_af, read):
    """Predict even the first trial from the initial occupancy and publication order."""
    handlers = ("af", "mf") if with_af else ("mf",)
    write = (read + occupancy) % 32
    puts = []
    for n, handler in enumerate(handlers):
        collision = occupancy + n == 31
        puts.append(dict(handler=handler, slot=(write + n) % 32, collision=collision,
                         returned=int(collision), wake_result=None if collision else 0))
    total = occupancy + len(handlers)
    if total == 32:
        first = None
    elif total == 33 or (not occupancy and not with_af):
        first = dict(event=MF, argument=0)
    else:
        first = dict(event=AF_ON)
    require((trial["write"], trial["read"], trial["indices"], trial["count"], trial["puts"], trial["first"])
            == (write, read, [(read + total) % 32, read], 0, puts, first),
            ("Unexpected queue rotation", occupancy, with_af, read))


# Separate controls preserve the original 291-case report. Each digest covers
# 32 marked trials, including the complete ordered emulator input hashes.
MARKED_TRIALS = {
    (0, False): "9fa6a6648c1e7575d57213d9e625a34480b30849ce34f3bd3d570a522a4bb95e",
    (0, True): "e52decf450ebc054ff70b8269ec5ada3796a04eab07f51b70552defd83118f1e",
    (30, False): "2518c221c928eda8624850077c7a9484ea6a6a63be2b208cbfeee739f46f5b5b",
    (30, True): "2f8ca58b97f2c8cd38ad5d70cfee12a15c5cb1eb4eb11e9871d9abf2894f3057",
    (31, False): "92be84eb628dc6b040279dd51e8893f790f1a9cc190ccc55464f4d4dbbeb0178",
    (31, True): "8be68ffdd616e110d9df1253e0c615a3b7bf91118f11e43862ec59f589a2db91",
}


def capacity_cases(*, marked=False):
    """Rotate the same queue occupancy through every read index."""
    result = []
    for occupancy, af in product((0, 30, 31), (0, AF_ON)):
        trials = []
        for read in range(32):
            record, _ = drain(state(af, MF), write=(read + occupancy) % 32, read=read, marked=marked)
            check_rotation(record, occupancy, bool(af), read)
            trials.append(record)
        result.append(dict(occupancy=occupancy, with_af=bool(af), rotations=len(trials),
                           trials_sha256=digest(trials), example=trials[0]))
    return result


def timer_case(initial, occupied):
    timers = TimerTable(initial, 0, occupied=occupied)
    data, first = publish(state(), MF)
    row, path = drain(data)
    outcome = register(path, timers)
    result = dict(occupied=occupied, first=evidence(*first.runs)["inputs_sha256"],
                  drain=row, registration=outcome)
    held = path.data("pending")
    # New worker stacks and empty work queues. Only pending storage persists here.
    data, second = publish(held, MF, level=0)
    blocked, path = drain(data)
    require(path.data("pending") == data and not blocked["puts"], "Update bypassed held flag")
    result.update(second=evidence(*second.runs)["inputs_sha256"], next_update=blocked)
    if occupied == 0:
        callback, result["expiry"] = countdown(timers)
        result["software_queue"] = [software_delivery(callback, data, n) for n in (0, 30, 31)]
        # Isolate gate changes on a separate stack with zero or one new MF event.
        result["later"] = [dict(pending=u16(events, 36),
                                delivery=drain(events, gate=gate, deferred=True)[0])
                           for events, gate in product((held, data), (0, 1, 2))]
    return result


def report():
    stock = firmware()
    provenance = json.loads((HERE.parent / "penf-build-verified.json").read_bytes())
    engine = sha256(ENGINE.read_bytes()).hexdigest()
    require(engine == provenance["sha256"][str(ENGINE.relative_to(ROOT))], "Unexpected GNU engine")
    windows = [dict(name=name, start=hex(start), end=hex(end),
                    sha256=sha256(stock[start - BASE:end - BASE]).hexdigest())
               for name, (start, end) in WINDOWS.items()]
    initial, init = initialize(0)
    return dict(firmware_sha256=MAIN_SHA256, engine_sha256=engine, windows=windows,
                storage=storage_cases(), histories=history_cases(), order=ordered_cases(),
                capacity=capacity_cases(),
                wake=[drain(state(mf=MF), gate=gate, change=change, context=context, wake_result=status)[0]
                      for gate, change, context, status in product((1, 2), (False, True), (0, 1), (0, 1))],
                timer_init=init["inputs_sha256"], timers=[timer_case(initial, n) for n in (0, 32)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Verify the saved report without writing it")
    args = parser.parse_args()
    if args.compare:
        baseline = (HERE / "evidence.json").read_bytes()
        verify_preimages(firmware(), json.loads(baseline)["windows"])
    output = json.dumps(report(), sort_keys=True, indent=2) + "\n"
    if args.compare:
        require(output.encode() == baseline, "Deferred switch evidence mismatch")
        print("Deferred switch evidence matches the saved report byte for byte.")
        guarded = capacity_cases(marked=True)
        require({(row["occupancy"], row["with_af"]): row["trials_sha256"] for row in guarded}
                == MARKED_TRIALS, "Marked rotation evidence mismatch")
        print("Verified 192 additional switch queue rotations with distinct slot markers.")
    else:
        sys.stdout.write(output)


if __name__ == "__main__":
    main()
