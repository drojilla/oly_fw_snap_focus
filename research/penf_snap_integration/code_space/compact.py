"""Size experiments on a detached copy of the isolated MN10300 program."""

from dataclasses import replace
from struct import pack, pack_into
from unittest.mock import Mock, call, patch

import native_controller as native
import verify
from mn103 import INVERSE, OFFSETS, Program
from penf_emulator import INITIAL_SP, Region, execute
from protocol import INFINITY, Status
from snap_focus_calibration import PRESETS_MM

# Synthetic read-only region, separate from the event, code and lens calibration.
TABLE = native.CODE + 0x10000
PRESETS = [(INFINITY, 0xffff) if mm is None else (mm, mm // 5) for mm in PRESETS_MM]
ROWS = b"".join(pack("<III", *pair, 1 << i) for i, pair in enumerate(PRESETS)) + pack("<I", 0)
OPPOSITE = {"==": "!=", "!=": "==", "<": ">=", ">=": "<", ">": "<=", "<=": ">"}
SAVE_A2 = bytes((0x20, 8))


def request_copy(p):
    """Replace exactly the seven unrolled tests. Reject unexpected source changes."""
    record = Mock(spec=Program)
    native.request(record)
    tests = []
    for i, (mm, field) in enumerate(PRESETS):
        skip = f"skip_{mm}"
        tests.extend([call.branch("e.mm", "!=", mm, skip), call.set("s.field", field),
                      call.load(1 << i, 1), call.jump("submit"), call.label(skip)])
    tests.append(call.jump("unavailable"))
    start = record.method_calls.index(tests[0])
    stop = start + len(tests)
    if record.method_calls[start:stop] != tests:
        raise ValueError("Recheck the preset selection path")
    for index, (method, args, kwargs) in enumerate(record.method_calls):
        if index == start:
            p.lookup()
        if not start <= index < stop:
            getattr(p, method)(*args, **kwargs)


class Compact(Program):
    """Use short forms, then relax the forward branches in reverse order."""

    def __init__(self):
        super().__init__()
        self.conditions = {}
        self.short = 0
        self.shared = 0
        self.last = None

    def label(self, name):
        self.last = None
        super().label(name)

    def load(self, value, reg):
        self.last = None
        if value == 0:
            self.code.append(reg)  # clr dn
        elif value == INFINITY:
            self.code.extend((0x80 + reg * 5, 0xff))  # signed byte -1
        elif isinstance(value, int) and 128 <= value <= 32767:
            self.code.append(0x2c + reg)
            self.code.extend(pack("<h", value))
        elif value in ("s.status", "e.op"):
            self.code.append(0x70 + 4 * reg + OFFSETS[value][0])  # zero displacement
        else:
            super().load(value, reg)

    def store(self, destination):
        if destination == "s.status":
            self.code.append(0x60)
        else:
            super().store(destination)

    def branch(self, left, operator, right, destination):
        # Consecutive comparisons with no intervening label or write reuse d0.
        if self.last != left:
            self.load(left, 0)
        if isinstance(right, int) and 0 <= right <= 127:
            self.code.extend((0xa0, right))  # cmp imm8,d0
        else:
            self.load(right, 1)
            self.code.append(0xa4)
        self.conditions[len(self.code) + 2] = INVERSE[OPPOSITE[operator]]
        self.code.extend((INVERSE[operator], 5))
        self.jump(destination)
        self.last = left

    def lookup(self):
        self.load("e.mm", 0)
        self.code.extend(b"\xfc\xde" + pack("<I", TABLE))  # mov imm32,a2
        loop = len(self.code)
        self.code.extend((0x76, 0xa5, 0, 0xc9, 5))  # load key, skip rejection if nonzero
        self.jump("unavailable")
        self.code.extend((0xa4, 0xc8, 6, 0x22, 12))  # advance over key, field and bit
        self.code.extend((0xca, (loop - len(self.code)) & 255))
        self.code.extend((0xf8, 2, 4))  # mov (4,a2),d0
        self.store("s.field")
        self.code.extend((0xf8, 6, 8))  # mov (8,a2),d1

    def finish(self, table=False):
        self.load("s.status", 0)
        self.code.append(0xdf)
        self.code.extend(SAVE_A2 if table else bytes((0, 4)))
        # Every fixup is forward. Replacing an inverse branch + JMP16 by
        # a direct branch removes three bytes. A nearby JMP16 to the same
        # destination can also serve as the target of a short branch.
        exits = {}
        for pc, name in reversed(self.jumps):
            distance = self.labels[name] - pc
            if not 3 <= distance <= 32767:
                raise ValueError("Unexpected branch span")
            nearby = name in exits and exits[name] - pc <= 128
            if pc in self.conditions and (distance <= 128 or nearby):
                target = self.labels[name]
                if distance > 128:
                    target = exits[name]
                    self.shared += 1
                self.code[pc-2:pc+3] = bytes((self.conditions[pc], target - pc - 1))
                for offsets in (self.labels, exits):
                    for key, offset in offsets.items():
                        if offset > pc:
                            offsets[key] -= 3
                self.short += 1
            else:
                pack_into("<h", self.code, pc + 1, distance)
                exits[name] = pc
        return bytes(self.code)


def build(*, short=False, share=False, table=False):
    p = Compact() if short else Program()
    native.dispatch(p)
    (request_copy if table else native.request)(p)
    native.feedback(p)
    for name, status in (("pending", Status.PENDING), ("timeout", Status.TIMEOUT),
                         ("error", Status.TRANSFER_ERROR), ("off", Status.OFF),
                         ("unavailable", Status.UNAVAILABLE)):
        p.label(name)
        if name in ("off", "unavailable"):
            if share:
                p.set("s.status", status)
                if name == "off":
                    p.jump("withdraw")
                else:
                    p.label("withdraw")
                    p.clear(*native.ATTEMPT_FIELDS)
                continue
            p.clear(*native.ATTEMPT_FIELDS)
        p.set("s.status", status)
        p.jump("done")
    p.label("done")
    code = p.finish(table) if short else p.finish()
    return code, p


def split_cost(p, cut="start"):
    """Measure a cut in the original forward-only graph, after an unconditional jump."""
    boundary = p.labels[cut]
    if (boundary - 3, "done") not in p.jumps:
        raise ValueError("Re-evaluate fall-through at the cut")
    crossing = [label for pc, label in p.jumps if pc < boundary <= p.labels[label]]
    # Each destination can also use one local long-jump stub if that costs less.
    cost = sum(min(2 * crossing.count(name), 5) for name in set(crossing))
    return dict(cut=cut, first=boundary, second=len(p.code) - boundary,
                crossings=len(crossing), destinations=len(set(crossing)),
                direct_extra=2 * len(crossing), shared_extra=cost)


def replay(code, table):
    """Run only the experimental bytes in a private copy of each simulator input."""
    calls = peak = 0
    results = {}

    def run(state, event):
        nonlocal calls, peak
        calls += 1
        # Identical ABI bytes + fixed code, registers and fresh stack are the
        # entire input. Cache within this one experiment, never across builds.
        key = (state.pack(), event.pack_for_controller())
        if key in results:
            return results[key]
        regions, regs, stop = native.inputs_for(state, event)
        caller, function, context, inputs, stack = regions
        regions = [caller, replace(function, data=code), context, inputs, stack]
        if table:
            regions[0] = replace(caller, data=caller.data[:-2] + SAVE_A2)
            regions[4] = replace(stack, address=INITIAL_SP - 8, data=bytes(12))
            regions.append(Region("presets", TABLE, ROWS))
        result = execute(regions, regs, stop, limit=500)
        updated = native.check_return(result)
        if any(result["registers"][r] != regs[r] for r in ("a0", "a1")):
            raise AssertionError("Unexpected pointer clobber")
        results[key] = updated
        peak = max(peak, result["completed"])
        return updated

    # Trace.send imports run_event on demand. The original controller builder
    # and its cache remain untouched even while this temporary adapter runs.
    with patch.object(native, "run_event", run):
        traces = verify.check_controller(True)
        if calls != traces["events"]:
            raise ValueError("Missing simulator calls")
        routing = verify.check_routing(True)
        frames = verify.all_scenarios(True, stock=False)
    return dict(traces=traces, routing=routing, frames=verify.summary(frames)), dict(
        events=calls, distinct_inputs=len(results), max_steps=peak)
