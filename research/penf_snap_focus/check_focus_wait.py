"""PEN-F 3101 stop services, status notifications and cancellation in GNU libsim.

The scheduling order, clock and kernel returns are synthetic. No hardware I/O.
"""

if __name__ == "__main__":
    raise SystemExit("Usage: sh research/penf_snap_focus/run_focus_checks.sh --compare")

from dataclasses import replace
import struct

from check_focus_callbacks import d1_handoff, lv_handoff, ring_prefix
from check_focus_status import (
    LENS, STACK, capture, checked, clock, evidence, response_bytes, status_reply,
    status_request, word,
)
from check_focus_stop import CLOCK_MASK, ELAPSED, RESUME, StopLoop
from check_focus_transport import saved
from penf_emulator import Region, image_region


POOL = 0x6184D864
SELECTED = 0x6184D884
NODE = 0x6184D894
CAPACITY = 8
HEAD_INDEX = 0x6184D974
FREE = 0x6184D978
HEAD = 0x6184D97C
COUNT = 0x6184D9A3
CALLBACK = 0x60469EBC
TOKEN = 0x55
CANCELLED = 0x6413


def u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


def pool_region(data):
    return Region("waiters", POOL, data, "rw", True)


def initialize():
    run = checked([
        image_region("queue initialization", 0x6015F676, 0x6015F7E4),
        image_region("update setter", 0x6015E813, 0x6015E81C),
        pool_region(b"\xa5" * 0x170),
        Region("stack", STACK - 128, bytes(256), "rw"),
    ], dict(pc=0x6015F676, sp=STACK), 0x6015F7E4, limit=500)
    pool = capture(run, "waiters")
    if (u32(pool, 0) != 0x6015FFC2 or u32(pool, FREE - POOL) != NODE or pool[HEAD_INDEX - POOL]
            or pool[HEAD - POOL:HEAD - POOL + 8] != bytes(8) or pool[COUNT - POOL]):
        raise AssertionError("Unexpected status callback or queue heads")
    for n in range(CAPACITY):
        link = NODE + (n + 1) * 12 if n + 1 < CAPACITY else 0
        if pool[NODE - POOL + n * 12:NODE - POOL + (n + 1) * 12] != bytes(8) + word(link):
            raise AssertionError(("free list", n))
    return pool, run


def gate_regions(level):
    flags = bytes([1, 1, 0, 0, level, 0, 1, 0]) if level else bytes(8)
    return [
        image_region("wait gate", 0x60185629, 0x60185680),
        Region("gate flags", 0x6184EF70, flags),
        Region("gate option", 0xA1C531A0, b"\x01"),
    ]


class ServicePath:
    """Retain captured state across explicit service boundaries."""

    def __init__(self, regions, regs, runs):
        self.regions = regions
        self.regs = regs
        self.runs = runs

    def advance(self, destination, *, resume=None, result=0):
        regs = self.regs if resume is None else dict(self.regs, pc=resume, d0=result)
        run = checked(self.regions, regs, destination, limit=600)
        self.runs.append(run)
        self.regs = run["registers"]
        self.regions = saved(self.regions, run)

    def data(self, name):
        return next(r.data for r in self.regions if r.name == name)

    def replace_data(self, name, data):
        if len(data) != len(self.data(name)):
            raise AssertionError(name)
        self.regions = [replace(r, data=data) if r.name == name else r for r in self.regions]

    def lock(self, release):
        # Omit 0x60086c0b and 0x60086c54, preserving the token passed between them.
        if self.regs["d0"] != 5:
            raise AssertionError(self.regs)
        self.advance(release, resume=self.regs["pc"] + 7, result=TOKEN)
        if self.regs["d0"] != TOKEN:
            raise AssertionError(self.regs)

    def gate(self, expected, destination):
        self.lock(0x60185674)
        if self.regs["d2"] != expected:
            raise AssertionError(self.regs)
        self.advance(destination, resume=0x6018567B)


class Waiter(ServicePath):
    def __init__(self, index, lens, pool, level=1, *, stack_index=None):
        if stack_index is None:
            stack_index = index
        self.loop = StopLoop(index, lens, stack_top=STACK + (stack_index + 1) * 0x1000)
        self.base = self.loop.stack_top - 512
        self.name = f"caller {index}"
        # Extend the synthetic info object through the timestamp at +0x6ec.
        self.loop.regions = [
            replace(r, data=r.data + b"\xaa\xaa" + bytes(0x10A), permissions="rw", capture=True)
            if r.name == "info" else r for r in self.loop.regions
        ]
        self.wait_number = 1
        self.loop.wait(self.wait_number)
        self.start(pool, level)

    def start(self, pool, level=1):
        regions = self.loop.regions + [
            image_region("wait service", 0x6046A0C4, 0x6046A126),
            image_region("second wait wrapper", 0x60435E14, 0x60435E9E),
            image_region("wait registration", 0x60469EF5, 0x6046A0C4),
            image_region("insert waiter", 0x6015FAF6, 0x6015FBF3),
            image_region("wait wrapper", 0x60470378, 0x604703E4),
            image_region("event ID", 0x60040F16, 0x60040F18, "r"),
            image_region("delay wrapper", 0x6047049F, 0x604704A9),
            *gate_regions(level), *clock(12),
            Region("second mode", 0x6189F8BC, bytes(1)),
            Region(self.name, self.base, self.loop.stack, "rw", True),
            Region("lens", LENS, self.loop.lens, "r", True),
            pool_region(pool),
        ]
        super().__init__(regions, self.loop.regs, self.loop.runs)
        self.advance(0x6018562B)
        self.gate(level, 0x6018562B)
        self.gate(level, 0x6015FAFB if level else 0x6046A0EE)

    def insertion_log(self, code, arguments):
        """Check the diagnostic before omitting it and the token release."""
        if self.regs["d0"] != 5:
            raise AssertionError(self.regs)
        self.advance(0x6015FBC7, resume=0x6015FB02, result=TOKEN)
        frame = self.regs["sp"] - self.base
        actual = struct.unpack_from("<" + "I" * len(arguments), self.data(self.name), frame + 4)
        if (self.regs["d0"], actual) != (code, arguments):
            raise AssertionError((self.regs, actual))
        self.advance(0x6015FBE7, resume=0x6015FBCE)
        if self.regs["d0"] != TOKEN:
            raise AssertionError(self.regs)

    def register(self, position, *, early=False, new_head=False):
        head = HEAD - POOL + 4 * self.data("waiters")[HEAD_INDEX - POOL]
        if position < 4:
            self.lock(0x6015FBE7)
        else:
            self.insertion_log(0x1400E002, (2, 1, position + 1))
        pool = self.data("waiters")
        node = NODE + 12 * position
        free = node + 12 if position + 1 < CAPACITY else 0
        offset = node - POOL
        self.slot = u32(pool, offset + 4)
        if (u32(pool, offset) != CALLBACK or u32(pool, offset + 8)
                or u32(pool, FREE - POOL) != free or u32(pool, head) != (node if new_head else NODE)
                or u32(pool, SELECTED - POOL) != node
                or (position and not new_head and u32(pool, offset - 4) != node)
                or pool[COUNT - POOL] != position + 1):
            raise AssertionError("Wrong callback registration")
        self.advance(0x60469FA8, resume=0x6015FBEE)
        if self.regs["d0"] != 0 or self.slot != self.regs["sp"] + 0x18:
            raise AssertionError(self.regs)
        if not early:
            self.enter_wait()

    def enter_wait(self):
        self.advance(0x60470389)
        regs = self.regs
        if ((regs["d0"], regs["d1"]) != (0x1F, 1) or regs["a0"] + 4 != self.slot
                or u32(self.data(self.name), regs["sp"] + 4 - self.base) != 10000
                or self.data("info")[0x5E4:0x5E6] != b"\xa8\xaa"):
            raise AssertionError(regs)

    def wake(self, stack, lens, status):
        """Model a successful wait after callback delivery."""
        self.replace_data(self.name, stack)
        self.replace_data("lens", lens)
        return self.finish_wait(status, resume=0x60470390)

    def finish_wait(self, status, *, resume=None):
        if struct.unpack_from("<H", self.data(self.name), self.slot - self.base)[0] != status:
            raise AssertionError("Unexpected status in the waiting stack")
        if status:
            self.advance(0x6046A013, resume=resume)
            if self.regs["d0"] != 1:
                raise AssertionError(self.regs)
            self.advance(0x6046A032, resume=0x6046A018)
            self.advance(0x6046A04C, resume=0x6046A039)
            if self.regs["a1"] != status:
                raise AssertionError(self.regs)
            resume = 0x6046A053
        self.advance(RESUME[self.loop.index], resume=resume)
        info = self.data("info")
        if (self.regs["d0"] != (0 if self.loop.index else status)
                or info[0x5E4:0x5E6] != b"\xaa\xaa" or u32(info, 0x6EC) != CLOCK_MASK - 12):
            raise AssertionError(self.regs)
        return self.recheck(self.data("lens"))

    def recheck(self, lens):
        loop = self.loop
        if self.regs["sp"] != loop.regs["sp"]:
            raise AssertionError("Unbalanced service stack")
        loop.stack, loop.regs, loop.lens = self.data(self.name), self.regs, lens
        loop.regions = [replace(r, data=self.data(r.name)) if r.name in ("info", "channel table") else r
                        for r in loop.regions]
        loop.ticks = 108
        loop.advance(ELAPSED[loop.index])
        if loop.regs["d0"] != loop.ticks:
            raise AssertionError(loop.regs)
        if not u32(self.data("channel table"), 0):
            result = dict(next_step="return", **loop.finish(1))
        elif lens[4] & 2:
            self.wait_number += 1
            loop.wait(self.wait_number)
            result = dict(next_step="wait_again", **evidence(*loop.runs))
        else:
            result = dict(next_step="return", **loop.finish(0))
        return dict(check=loop.index + 1, service_result=self.regs["d0"], **result)


def status_path(handoff, lens, pool, runs, level=1):
    """Continue the common lens update through the registered callback."""
    regions, first, load, decision = ring_prefix(handoff, lens, 100)
    if decision["registers"]["pc"] != 0x6015D523:
        raise AssertionError("Unexpected ring event")
    runs.extend((first, load, decision))
    regions = saved(regions, decision) + [
        image_region("status tail", 0x6015D523, 0x6015D82C),
        image_region("auxiliary check", 0x6015DB2F, 0x6015DB67),
        image_region("table readers", 0x6015A895, 0x6015A95E),
        image_region("table index", 0x60187555, 0x60187577),
        image_region("enabled getter", 0x60160FDF, 0x60161037),
        image_region("enabled predicate", 0x6015C90F, 0x6015C91C),
        Region("AF level", 0xA1C3FE00, bytes(2), "rw"),
        Region("local flag", 0x6184D80E, bytes(1), "rw"),
        Region("auxiliary flag", LENS + 0x2114, bytes(1)),
        Region("channel enabled", 0x6184D730, word(1)),
        Region("table row 0x47", LENS + 0x6F0, bytes(16)),
        Region("table output", 0x6184D704, bytes(6), "rw"),
        Region("auxiliary output", 0xA1C3FDF2, bytes(4), "rw"),
        Region("row index", 0xA1C531B0, word(0), "rw"),
        Region("pending events", 0x6184D7D8, word(0)),
        image_region("update dispatch", 0x6015FFC2, 0x6016001F),
        Region("diagnostics", 0x6184E044, word(0)),
        *gate_regions(level), pool_region(pool),
    ]
    path = ServicePath(regions, decision["registers"], runs)
    path.advance(0x6018562B)
    path.gate(level, 0x60160354)
    return path


def cancellation_path(pool, runs):
    path = ServicePath([
        image_region("LV error", 0x60180410, 0x60180464),
        image_region("cancel", 0x6015FBF3, 0x6015FD18),
        Region("stack", STACK - 256, bytes(288), "rw", True),
        pool_region(pool),
    ], dict(pc=0x60180410, d0=0x6C21, sp=STACK), runs)
    path.advance(0x60180456)
    # Omit the call at 0x60180456. Continue through the real argument and call.
    path.advance(0x6015FBF6, resume=0x6018045B)
    if path.regs["d0"] != 5:
        raise AssertionError(path.regs)
    path.advance(0x60160354, resume=0x6015FBFD, result=TOKEN)
    return path


def register_during_delivery(path, arriving):
    """Pause the worker after it has detached the first list, before release."""
    pool = path.data("waiters")
    if (pool[HEAD_INDEX - POOL] != 1 or pool[COUNT - POOL] != 1
            or pool[HEAD - POOL:HEAD - POOL + 8] != bytes(8)
            or u32(pool, FREE - POOL) != NODE + 12):
        raise AssertionError("Expected one detached registration")
    arriving.replace_data("waiters", pool)
    arriving.register(1, new_head=True)
    updated = arriving.data("waiters")
    if (updated[NODE - POOL:NODE - POOL + 12] != pool[NODE - POOL:NODE - POOL + 12]
            or updated[HEAD_INDEX - POOL] != 1 or u32(updated, HEAD - POOL)):
        raise AssertionError("New registration changed the detached list")
    path.replace_data("waiters", updated)
    path.regions.append(Region(arriving.name, arriving.base, arriving.data(arriving.name), "rw", True))


def verify_drain(pool, released, arriving):
    """Account for every record, including one still linked on the second head."""
    remaining = NODE + 12 if arriving else 0
    if (pool[COUNT - POOL] or pool[HEAD_INDEX - POOL] != 1
            or (u32(pool, HEAD - POOL), u32(pool, HEAD - POOL + 4)) != (0, remaining)
            or u32(pool, FREE - POOL) != released[-1]):
        raise AssertionError("Unexpected queue state after delivery")
    if arriving:
        record = struct.unpack_from("<III", pool, remaining - POOL)
        if record != (CALLBACK, arriving.slot, 0):
            raise AssertionError("Missing second registration after first delivery")
    # Released nodes precede the rest of the original ascending free list.
    free = list(reversed(released))
    free.extend(node for node in range(NODE, NODE + 12 * CAPACITY, 12)
                if node != remaining and node not in released)
    for node, link in zip(free, free[1:] + [0]):
        if pool[node - POOL:node - POOL + 12] != bytes(8) + word(link):
            raise AssertionError("Unexpected free list after delivery")


def deliver(path, waiters, status, signal_mode, *, arriving=None, phase=None):
    """Check each registration, mapping a repeated caller's live stack only once."""
    if path.regs["d0"] != status:
        raise AssertionError(path.regs)
    before = path.data("waiters")
    node = u32(before, HEAD - POOL + 4 * before[HEAD_INDEX - POOL])
    released = []
    for w in waiters:
        if node not in range(NODE, NODE + 12 * CAPACITY, 12) or node in released:
            raise AssertionError("Invalid pending registration")
        released.append(node)
        callback, slot, node = struct.unpack_from("<III", before, node - POOL)
        if (callback, slot) != (CALLBACK, w.slot):
            raise AssertionError("Unexpected callback order")
    if node:
        raise AssertionError("Extra pending registration")
    callers = list(dict.fromkeys(waiters))
    expected_stacks = {w: bytearray(w.data(w.name)) for w in callers}
    path.regions.extend([
        image_region("drain", 0x60160354, 0x601603A7),
        image_region("status callback", CALLBACK, 0x60469EF5),
        image_region("signal wrapper", 0x60470353, 0x60470378),
        image_region("event ID", 0x60040F16, 0x60040F18, "r"),
        *[Region(w.name, w.base, w.data(w.name), "rw", True) for w in callers],
    ])
    if status:
        path.regions.append(Region("diagnostics", 0x618A36A0, word(0)))
    signal = 0x60470363 if signal_mode else 0x6047036E
    first_run = len(path.runs)
    status_before = []
    resume = None
    for waiter in waiters:
        path.advance(CALLBACK, resume=resume)
        if (path.regs["a0"], path.regs["d0"]) != (waiter.slot, status):
            raise AssertionError(path.regs)
        if phase == "callback":
            register_during_delivery(path, arriving)
        # Seed each live status cell at callback entry, even on repeated
        # delivery to a single stack. A missing write of zero must be visible.
        offset = waiter.slot - waiter.base
        marked = bytearray(path.data(waiter.name))
        struct.pack_into("<H", marked, offset, 0x5AA5)
        path.replace_data(waiter.name, bytes(marked))
        status_before.append(struct.unpack_from("<H", path.data(waiter.name), offset)[0])
        path.advance(0x60470355)
        struct.pack_into("<H", expected_stacks[waiter], offset, status)
        if any(path.data(w.name) != expected_stacks[w] for w in callers):
            raise AssertionError("Unexpected stack write during callback")
        path.advance(signal, resume=0x6047035C, result=int(signal_mode))
        if (path.regs["d0"], path.regs["d1"]) != (0x1F, 1):
            raise AssertionError(path.regs)
        if phase == "signal":
            register_during_delivery(path, arriving)
        resume = signal + 7
    path.advance(0x6015FD0D if status else 0x6016001F, resume=resume)
    if status:
        if path.regs["d0"] != TOKEN:
            raise AssertionError(path.regs)
        path.advance(0x60180464, resume=0x6015FD14)
    pool = path.data("waiters")
    verify_drain(pool, released, arriving)
    if arriving:
        if path.data(arriving.name) != arriving.data(arriving.name):
            raise AssertionError("First delivery changed the newly registered stack")
        arriving.replace_data("waiters", pool)
    for waiter in callers:
        waiter.replace_data("waiters", pool)
    signals = sum(r["registers"]["pc"] == signal for r in path.runs[first_run:])
    if signals != len(released):
        raise AssertionError("Signal boundaries differ from the drained list")
    return dict(signal=hex(signal), signals=signals, status_before=status_before)


def prepare_delivery(request, builder, receive_copy, source, prior, pool, runs, inputs):
    """Supply one lens update or cancellation to the current queue."""
    lens = prior
    status = 0
    if source == "cancel":
        status = CANCELLED
        path = cancellation_path(pool, runs)
    else:
        if source == "LV":
            lens, handoff, callback = lv_handoff(
                request, response_bytes(0x102, (0x8000,)), prior=prior, counter=12)
        else:
            reply = None
            if source != "D1 null":
                old = "64004700"
                wire = "64004700" if source == "D1 clear" else "64004702"
                inhibit = source == "D1 inhibited"
                copy = receive_copy(inhibit, old if inhibit else wire,
                                    initial=bytes.fromhex(old), wire=bytes.fromhex(wire))
                runs.append(copy)
                reply = bytes.fromhex(copy["reply"])
                inputs.update(previous=old, wire=wire, copied=copy["copied_count"])
            lens, handoff, callback = d1_handoff(builder, prior, reply)
        inputs["callback"] = callback["inputs_sha256"]
        path = status_path(handoff, lens, pool, runs)
    state = u32(lens, 4)
    if (state != (0x100 if source in ("D1 clear", "D1 inhibited") else 0x102)
            or lens[0x24] != int(source != "LV") or lens[0x26:0x28] != b"\x64\x00"):
        raise AssertionError((source, state))
    return path, lens, status


def notification(request, builder, receive_copy, source, indices, signal_mode):
    prior, original = status_reply(request, 0x102, (100,))
    pool, init = initialize()
    waiters = []
    for position, index in enumerate(indices):
        waiter = Waiter(index, prior, pool)
        waiter.register(position)
        pool = waiter.data("waiters")
        waiters.append(waiter)

    runs = [init]
    inputs = dict(initial=original["inputs_sha256"])
    path, lens, status = prepare_delivery(
        request, builder, receive_copy, source, prior, pool, runs, inputs)
    state = u32(lens, 4)
    delivery = deliver(path, waiters, status, signal_mode)
    results = [w.wake(path.data(w.name), lens, status) for w in waiters]
    return dict(source=source, inputs=inputs, state=hex(state), valid=lens[0x24],
                status=status, event_id=0x1F, mask=1, waiters=results, **delivery,
                **evidence(*runs))


def early_cancel(request, index):
    """Model cancellation after insertion but before the caller stores its result."""
    lens, _ = status_reply(request, 0x102, (100,))
    pool, init = initialize()
    w = Waiter(index, lens, pool)
    w.register(0, early=True)
    runs = [init]
    path = cancellation_path(w.data("waiters"), runs)
    delivery = deliver(path, [w], CANCELLED, 0)
    w.replace_data(w.name, path.data(w.name))
    offset = w.slot - w.base
    before = struct.unpack_from("<H", w.data(w.name), offset)[0]
    w.enter_wait()
    after = struct.unpack_from("<H", w.data(w.name), offset)[0]
    if (before, after) != (CANCELLED, 0):
        raise AssertionError((before, after))
    # No assumption about how the kernel treats a signal sent before the wait.
    return dict(check=index + 1, **delivery, before_store=before, at_wait=after,
                caller_inputs=evidence(*w.runs)["inputs_sha256"], **evidence(*runs))


def repeat_wait(request, builder, index):
    """Keep the caller frame and queue through two deliveries on the same lens."""
    lens, _ = status_reply(request, 0x102, (100,))
    pool, init = initialize()
    waiter = Waiter(index, lens, pool, level=2)
    runs, outcomes = [init], []
    for position, reply in enumerate((None, bytes.fromhex("64004700"))):
        if position:
            waiter.start(pool, level=2)
        waiter.register(0)
        lens, handoff, callback = d1_handoff(builder, lens, reply)
        path = status_path(handoff, lens, waiter.data("waiters"), runs, level=2)
        delivery = deliver(path, [waiter], 0, 0)
        pool = path.data("waiters")
        result = waiter.wake(path.data(waiter.name), lens, 0)
        outcomes.append(dict(**delivery, callback=callback["inputs_sha256"], **result))
    if [row["next_step"] for row in outcomes] != ["wait_again", "return"]:
        raise AssertionError(outcomes)
    return dict(check=index + 1, deliveries=outcomes, **evidence(*runs))


def delayed(request, index):
    """Follow the zero gate through logging and the separate delay wrapper."""
    lens, _ = status_reply(request, 0x102, (100,))
    pool, init = initialize()
    w = Waiter(index, lens, pool, level=0)
    w.advance(0x6018562B, resume=0x6046A0F5)
    w.gate(0, 0x6046A10D)
    w.advance(0x6047049F, resume=0x6046A114)
    if w.regs["d0"] != 16:
        raise AssertionError(w.regs)
    w.advance(RESUME[index], resume=0x604704A6)
    if w.data("waiters") != pool or w.data("lens") != lens:
        raise AssertionError("Unexpected update during delay")
    return dict(argument=16, init=evidence(init)["inputs_sha256"], **w.recheck(lens))


def full_pool(lens, pool, runs):
    """Run eight insertions with distinct stack slots and no deliveries."""
    records = bytearray()
    slots = set()
    for position in range(CAPACITY):
        # Reserve stack indices 0 and 1 for the caller that will be rejected.
        w = Waiter(0, lens, pool, stack_index=position + 2)
        w.register(position)
        runs.extend(w.runs)
        slots.add(w.slot)
        pool = w.data("waiters")
        link = NODE + (position + 1) * 12 if position + 1 < CAPACITY else 0
        records.extend(word(CALLBACK) + word(w.slot) + word(link))
    if len(slots) != CAPACITY or pool[NODE - POOL:NODE - POOL + len(records)] != records:
        raise AssertionError("Unexpected occupied waiter list")
    return pool


def registration_error(request, index, condition):
    """Follow a rejected registration through the next lens presence check."""
    lens, initial = status_reply(request, 0x102, (100,))
    pool, init = initialize()
    runs = [init]
    if condition == "full":
        pool = full_pool(lens, pool, runs)
    elif condition == "cancelling":
        # Replay the pre-drain snapshot independently of the cancelling task.
        pool = cancellation_path(pool, runs).data("waiters")
        if pool[0x6184D994 - POOL] != 3:
            raise AssertionError("Missing cancellation state")
    w = Waiter(index, lens, pool)
    expected = bytearray(pool)
    status = 0x6412
    if condition == "absent":
        # Loss after the loop's original presence check, before insertion.
        w.replace_data("channel table", word(0))
        w.lock(0x6015FBE7)
    elif condition == "cancelling":
        status = CANCELLED
        w.insertion_log(0x1400E003, (1, 2))
    elif condition == "full":
        expected[SELECTED - POOL:SELECTED - POOL + 4] = word(0)
        w.insertion_log(0x1400E002, (1, 0))
    else:
        raise ValueError(condition)
    w.advance(0x60469FA8, resume=0x6015FBEE)
    if w.regs["d0"] != status:
        raise AssertionError(w.regs)
    w.advance(0x60469FB2)
    frame = w.regs["sp"] - w.base
    if w.regs["d0"] != 1 or struct.unpack_from("<H", w.data(w.name), frame + 0x18)[0] != status:
        raise AssertionError(w.regs)
    # Omit the delay and two diagnostics, preserving the original service stack.
    w.advance(0x60469FD0, resume=0x60469FB7)
    if struct.unpack_from("<III", w.data(w.name), frame + 4) != (3, 0, status):
        raise AssertionError("Unexpected registration diagnostic")
    w.advance(0x60469FE9, resume=0x60469FD7)
    if w.regs["a1"] != status:
        raise AssertionError(w.regs)
    w.advance(RESUME[index], resume=0x60469FF0)
    info = w.data("info")
    if (w.regs["d0"] != (0 if index else status) or w.data("waiters") != expected
            or info[0x5E4:0x5E6] != b"\xa8\xaa" or u32(info, 0x6EC) != 0):
        raise AssertionError("Unexpected changes after failed registration")
    return dict(condition=condition, registration=hex(status), delay=1,
                queued=expected[COUNT - POOL], initial=initial["inputs_sha256"],
                setup=evidence(*runs)["inputs_sha256"], **w.recheck(lens))


def retry_wait(w, first):
    """Follow a negative first result to the second kernel call."""
    before = w.regs
    w.advance(0x604703A6, resume=0x60470390, result=first)
    frame = before["sp"] - w.base
    args = struct.unpack_from("<IIIII", w.data(w.name), frame + 4)
    if w.regs["d0"] != 0x0F8010D0 or args != (4, 0x1F, 1, 1, before["a0"]):
        raise AssertionError((w.regs, args))
    w.advance(0x604703BC, resume=0x604703AD)
    if (w.regs["d0"], w.regs["d1"], w.regs["a1"]) != (0x0F8010D0, 0x1F, 1):
        raise AssertionError(w.regs)
    w.advance(0x604703DA, resume=0x604703C3)
    if (any(before[k] != w.regs[k] for k in ("sp", "d0", "d1", "a0", "a1"))
            or u32(w.data(w.name), frame + 4) != 0xFFFFFFFF):
        raise AssertionError("Unexpected wait retry arguments")


def return_from_wait(w, results):
    """Run the wrapper return and check the value before the service reads its slot."""
    resume = 0x604703E1 if len(results) == 2 else 0x60470390
    w.advance(0x6046A00A, resume=resume, result=results[-1])
    if w.regs["d0"] != results[-1] or w.regs["sp"] + 0x18 != w.slot:
        raise AssertionError(w.regs)


def wait_result(request, builder, index, results, delivery):
    """Vary kernel returns independently of the stack status and lens data."""
    lens, initial = status_reply(request, 0x102, (100,))
    pool, init = initialize()
    w = Waiter(index, lens, pool)
    w.register(0)
    queued = w.data("waiters")
    runs = [init]
    inputs = dict(initial=initial["inputs_sha256"])
    arguments = [10000]
    if len(results) == 2:
        retry_wait(w, results[0])
        arguments.append(0xFFFFFFFF)
    stack = w.data(w.name)
    status = 0
    if delivery is not None:
        if delivery == "cancel":
            path = cancellation_path(queued, runs)
            status = CANCELLED
        elif delivery == "D1 clear":
            lens, handoff, callback = d1_handoff(builder, lens, bytes.fromhex("64004700"))
            inputs["callback"] = callback["inputs_sha256"]
            path = status_path(handoff, lens, queued, runs)
        else:
            raise ValueError(delivery)
        deliver(path, [w], status, 0)
        stack = path.data(w.name)
    w.replace_data(w.name, stack)
    w.replace_data("lens", lens)
    return_from_wait(w, results)
    outcome = w.finish_wait(status)
    state = u32(lens, 4)
    if (state != (0x100 if delivery == "D1 clear" else 0x102)
            or (delivery is None and w.data("waiters") != queued)):
        raise AssertionError("Unexpected state after kernel return")
    return dict(kernel_results=[hex(value) for value in results], wait_arguments=arguments,
                delivery=delivery, stack_status=hex(status), state=hex(state),
                queued=w.data("waiters")[COUNT - POOL], inputs=inputs,
                worker=evidence(*runs)["inputs_sha256"], **outcome)


def reenter_wait(request, builder, receive_copy, index, depth, results, source):
    """Resume one task without delivery, then deliver once while it waits again."""
    prior, original = status_reply(request, 0x102, (100,))
    pool, init = initialize()
    w = Waiter(index, prior, pool)
    slots = set()
    for position in range(depth):
        if position:
            w.start(pool)
        w.register(position)
        slots.add(w.slot)
        pool = w.data("waiters")
        if position + 1 == depth:
            break
        if len(results) == 2:
            retry_wait(w, results[0])
        return_from_wait(w, results)
        step = w.finish_wait(0)
        if (step["next_step"] != "wait_again" or w.data("waiters") != pool
                or w.loop.lens != prior or w.wait_number != position + 2):
            raise AssertionError("Unexpected change without delivery")

    if len(slots) != 1 or pool[HEAD_INDEX - POOL] != 0:
        raise AssertionError("Repeated registrations did not share one live status slot")
    runs = [init]
    inputs = dict(initial=original["inputs_sha256"])
    path, lens, status = prepare_delivery(
        request, builder, receive_copy, source, prior, pool, runs, inputs)
    # Count completed registrations and returns before waking the last caller.
    registrations = sum(r["registers"]["pc"] == 0x60469FA8 for r in w.runs)
    returns = sum(r["registers"]["pc"] == RESUME[index] for r in w.runs)
    delivery = deliver(path, [w] * depth, status, 0)
    outcome = w.wake(path.data(w.name), lens, status)
    return dict(source=source, inputs=inputs, registrations=registrations, distinct_slots=len(slots),
                waits_without_delivery=returns, kernel_results_per_wait=[hex(v) for v in results],
                **delivery, status=hex(status), queued=w.data("waiters")[COUNT - POOL],
                state=hex(u32(lens, 4)), pulse=struct.unpack_from("<H", lens, 0x26)[0],
                worker=evidence(*runs)["inputs_sha256"], **outcome)


def staggered_wait(request, builder, receive_copy, index, phase, source):
    """Insert a second caller while a null D1 response is being delivered."""
    prior, original = status_reply(request, 0x102, (100,))
    pool, init = initialize()
    first = Waiter(index, prior, pool)
    first.register(0)
    pool = first.data("waiters")
    second = Waiter(1 - index, prior, pool)
    runs = [init]
    inputs = dict(initial=original["inputs_sha256"])
    path, unchanged, status = prepare_delivery(
        request, builder, receive_copy, "D1 null", prior, pool, runs, inputs)
    if unchanged != prior or status:
        raise AssertionError("Unexpected first D1 response")
    first_delivery = deliver(path, [first], status, 0, arriving=second, phase=phase)
    outcome = first.wake(path.data(first.name), unchanged, status)
    pool = second.data("waiters")
    if outcome["next_step"] != "wait_again" or first.slot == second.slot:
        raise AssertionError("Unexpected first wait result")

    # Leave the first caller at the next service boundary. Only the second
    # caller is waiting on the new head when the next delivery runs.
    following = {}
    path, lens, status = prepare_delivery(
        request, builder, receive_copy, source, unchanged, pool, runs, following)
    second_delivery = deliver(path, [second], status, 0)
    result = second.wake(path.data(second.name), lens, status)
    return dict(phase=phase, first_inputs=inputs, first_signal=first_delivery["signal"], first=outcome,
                counter_between=pool[COUNT - POOL], pending_head=hex(u32(pool, HEAD - POOL + 4)),
                source=source, inputs=following, signal=second_delivery["signal"], status=hex(status),
                state=hex(u32(lens, 4)), second=result, **evidence(*runs))


def run_wait_checks(build_d1, receive_copy):
    request, _ = status_request(1)
    builder = build_d1(1)
    sources = ("D1 active", "D1 inhibited", "D1 clear", "D1 null", "LV", "cancel")
    return dict(
        wait_notifications=[notification(request, builder, receive_copy, source, indices, selector)
                            for source in sources for indices in ((0,), (1,), (0, 1), (1, 0))
                            for selector in (0, 1)],
        wait_early_cancel=[early_cancel(request, index) for index in (0, 1)],
        wait_repeat=[repeat_wait(request, builder, index) for index in (0, 1)],
        wait_delay=[delayed(request, index) for index in (0, 1)],
        wait_registration_errors=[registration_error(request, index, condition)
                                  for condition in ("absent", "cancelling", "full")
                                  for index in (0, 1)],
        wait_kernel_results=[wait_result(request, builder, index, results, delivery)
                             for index in (0, 1) for results, delivery in (
                                 ((0,), None), ((1,), None), ((0x7FFFFFFF,), None),
                                 ((0x80000000, 0), None), ((0xFFFFFFFF, 0xFFFFFFFF), None),
                                 ((0xFFFFFFFF, 0xFFFFFFFF), "cancel"),
                                 ((0xFFFFFFFF, 0xFFFFFFFF), "D1 clear"))],
        wait_reentries=[
            reenter_wait(request, builder, receive_copy, index, depth, results, source)
            for index in (0, 1) for depth in (2, CAPACITY)
            for results in ((0,), (0xFFFFFFFF, 0xFFFFFFFF))
            for source in ("D1 active", "D1 inhibited", "D1 clear", "cancel")
        ],
        wait_staggered=[
            staggered_wait(request, builder, receive_copy, index, phase, source)
            for index in (0, 1) for phase in ("callback", "signal")
            for source in ("D1 active", "D1 inhibited", "D1 clear", "cancel")
        ],
    )
