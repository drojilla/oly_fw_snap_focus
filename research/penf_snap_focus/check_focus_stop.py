"""Follow both PEN-F 3101 stop loops from stock calls to their callers.

Service calls are explicit scheduling boundaries. No lens or scheduler is modeled.
"""

if __name__ == "__main__":
    raise SystemExit("Usage: sh research/penf_snap_focus/run_focus_checks.sh --compare")

import struct

from check_focus_callbacks import d1_handoff
from check_focus_status import (
    CONTEXT, LENS, STACK, bind_lens_context, capture, checked,
    clock, evidence, execute_status, lens_getter, response_bytes, status_reply, status_request, word,
)
from penf_emulator import Region, image_region


# The first caller passes the context in a2, the second loads it from sp+8.
CALL = (0x6046B3AF, 0x6046C147)
RETURN = (0x6046B3B5, 0x6046C14E)
WAIT = (0x6046D9B0, 0x6046DECA)
RESUME = (0x6046D9B5, 0x6046DED1)
ELAPSED = (0x6046DA27, 0x6046DEE2)
TIMEOUT_LOG = ((0x6046DA50, 0x6046DA71, 0x6046DA83), (0x6046DF0E, 0x6046DF2F, 0x6046DF43))
CLOCK_MASK = 0x3FFFFFFF
DEADLINE = 4_000_000
MODE, INFO = CONTEXT + 0x800, CONTEXT + 0x100


class StopLoop:
    def __init__(self, index, lens, *, start=120, code=0x600, channel=0,
                 mode=0, flags=(0, 0), option=0, enabled=0, value=0, scale=0, stack_top=STACK):
        binding = bind_lens_context()
        context = bytearray(36)
        context[4:8], context[12:16] = word(MODE), word(INFO)
        context[28:36] = capture(binding, "context pointers")
        info = bytearray(0x5E4)
        for offset, field in ((4, code), (0x30, value), (0x5E2, option)):
            struct.pack_into("<H", info, offset, field)
        info[0x4BC:0x4C0] = word(scale)
        self.index = index
        self.lens = lens
        self.start = start
        self.ticks = 0
        self.runs = [binding]
        self.stack_top = stack_top
        self.regs = dict(pc=CALL[index], sp=stack_top, a2=CONTEXT, d2=0xA5, d3=0xB6)
        self.stack = bytes(520) + word(CONTEXT) + bytes(116)
        self.regions = [
            image_region("caller", CALL[index], RETURN[index]),
            image_region("stop check", (0x6046D52C, 0x6046DB56)[index],
                         (0x6046DB56, 0x6046E029)[index]),
            image_region("presence wrapper", 0x6015C8FD, 0x6015C906),
            *lens_getter(),
            image_region("diagnostic pointer", 0x60478BBE, 0x60478BC7),
            image_region("elapsed time", 0x60485A26, 0x60485A3B),
            image_region("counter mask wrapper", 0x6008FEFE, 0x6008FF06),
            image_region("counter mask", 0x600904C7, 0x600904D0),
            Region("diagnostics", 0x618A36A0, bytes(8)),
            Region("context", CONTEXT, bytes(context)),
            Region("mode", MODE, struct.pack("<H", mode) + bytes(11) + bytes(flags)),
            Region("info", INFO, bytes(info)),
        ]
        if index == 0:
            self.regions.append(image_region("mode predicate", 0x604701D4, 0x604701E6))
        else:
            self.regions.extend([
                image_region("second stop predicates", 0x60483A3D, 0x60483B80),
                image_region("mode wrapper", 0x60469E85, 0x60469E91),
                image_region("channel wrapper", 0x6015E73A, 0x6015E744),
                image_region("channel predicate", 0x601636DB, 0x601636FA),
                image_region("option getter", 0x60433F3F, 0x60433F51),
                Region("channel state", 0xA1C492D0, word(channel)),
                Region("option enabled", 0x6189F5B1, bytes([enabled])),
            ])

    def advance(self, destination, *, resume=None):
        if resume is not None:
            # Skip only the named service, preserving the original caller frame.
            self.regs = dict(self.regs, pc=resume, d0=0)
        run = checked([
            *self.regions, *clock((self.start - self.ticks) & CLOCK_MASK),
            Region("stack", self.stack_top - 512, self.stack, "rw", True),
            Region("lens", LENS, self.lens),
        ], self.regs, destination, limit=500)
        self.runs.append(run)
        self.stack = capture(run, "stack")
        self.regs = run["registers"]

    def wait(self, number):
        self.advance(WAIT[self.index])
        if self.regs["a0"] != CONTEXT or (self.index == 0 and self.regs["d3"] != number - 1):
            raise AssertionError((number, self.regs))

    def elapsed(self, ticks):
        self.ticks = ticks
        self.advance(ELAPSED[self.index], resume=RESUME[self.index])
        if self.regs["d0"] != ticks:
            raise AssertionError((ticks, self.regs))

    def finish(self, expected, resume=None):
        self.advance(RETURN[self.index], resume=resume)
        regs = self.regs
        if (regs["sp"], regs["a2"], regs["d2"], regs["d3"], regs["d0"]) != (
                self.stack_top, CONTEXT, 0xA5, 0xB6, expected):
            raise AssertionError(regs)
        return dict(caller=hex(regs["pc"]), result=regs["d0"], **evidence(*self.runs))

    def timeout(self):
        # Omit three logging calls. Check the duration and status passed to them.
        first, second, third = TIMEOUT_LOG[self.index]
        self.advance(first)
        frame = self.regs["sp"] - self.stack_top + 512
        args = struct.unpack_from("<IIII", self.stack, frame + 4)
        state, = struct.unpack_from("<I", self.lens, 4)
        if args != (3, self.index + 1, self.ticks, state if self.index else 0):
            raise AssertionError(args)
        self.advance(second, resume=first + 7)
        if self.regs["a1"] != self.ticks:
            raise AssertionError(self.regs)
        self.advance(third, resume=second + 7)
        if self.regs["d0"] != state:
            raise AssertionError(self.regs)
        return self.finish(1, resume=third + 7)


def caller_context(index, lens):
    """Leave just one of the two proposed context sources non-null."""
    probe = StopLoop(index, lens)
    a2, stack_arg = (CONTEXT, 0) if index == 0 else (0, CONTEXT)
    probe.regs["a2"] = a2
    probe.stack = probe.stack[:520] + word(stack_arg) + probe.stack[524:]
    probe.wait(1)
    return dict(a2=a2, sp_plus_8=stack_arg, service_context=probe.regs["a0"],
                destination=hex(probe.regs["pc"]), **evidence(*probe.runs))


def saved_marker(lens, marker):
    """Change one stack byte after the eleventh wait starts. Keep the lens fixed."""
    probe = StopLoop(0, lens)
    for count in range(1, 11):
        probe.wait(count)
        probe.elapsed(count)
    probe.wait(11)
    offset = probe.regs["sp"] - probe.stack_top + 512 + 0x34
    saved = probe.stack[offset]
    if saved != lens[8] or saved == marker:
        raise AssertionError((saved, lens[8], marker))
    probe.stack = probe.stack[:offset] + bytes([marker]) + probe.stack[offset + 1:]
    probe.advance(0x6046DA0C, resume=RESUME[0])
    diagnostic = probe.regs["a1"]
    if diagnostic != marker:
        raise AssertionError((diagnostic, marker))
    return dict(lens_marker=lens[8], saved=saved, injected=marker, diagnostic=diagnostic,
                **probe.finish(0, resume=0x6046DA13))


def deadline_case(index, lens, start):
    probe = StopLoop(index, lens, start=start)
    for count, elapsed in enumerate((DEADLINE - 1, DEADLINE), 1):
        probe.wait(count)
        probe.elapsed(elapsed)
    return dict(start_counter=start, elapsed=[DEADLINE - 1, DEADLINE], **probe.timeout())


def changed_case(index, initial, updated, update, *, at_deadline=False):
    """Supply the parser output while the tenth service call is outstanding."""
    probe = StopLoop(index, initial)
    for count in range(1, 11):
        probe.wait(count)
        if count == 10:
            probe.lens = updated
        # The input counter starts at 120 and the callback reads 12.
        probe.elapsed(count if count < 10 else 108)
    probe.ticks = DEADLINE if at_deadline else 109
    probe.wait(11)
    row = dict(update=update, state=hex(struct.unpack_from("<I", updated, 4)[0]),
               zm_enc=updated[8], fc_enc=updated[9], valid=updated[0x24],
               pulse=struct.unpack_from("<H", updated, 0x26)[0], at_deadline=at_deadline)
    if index == 0 and initial[8] != updated[8]:
        # A change bypasses the elapsed-time test, even at the deadline.
        probe.advance(0x6046DA0C, resume=RESUME[index])
        if (probe.regs["a1"], probe.regs["d1"]) != (initial[8], 0xAAAA):
            raise AssertionError(probe.regs)
        return dict(row, waits=11, **probe.finish(0, resume=0x6046DA13))
    probe.elapsed(probe.ticks)
    if not at_deadline:
        probe.wait(12)
        probe.elapsed(DEADLINE)
    return dict(row, waits=11 if at_deadline else 12, **probe.timeout())


def cleared_case(index, initial, updated, ticks):
    """A state-bit update during the service is only seen on the next pass."""
    probe = StopLoop(index, initial)
    probe.wait(1)
    probe.lens = updated
    probe.elapsed(ticks)
    result = probe.timeout() if ticks == DEADLINE else probe.finish(0)
    return dict(elapsed=ticks, state=hex(struct.unpack_from("<I", updated, 4)[0]), **result)


def second_predicate(lens, expected, **settings):
    """Reach the actual helper return with bit 1 still set and no valid pulse."""
    params = dict(code=0x200, channel=2, mode=0x1100, flags=(1, 0),
                  enabled=1, option=1, value=3, scale=35)
    params.update(settings)
    probe = StopLoop(1, lens, **params)
    probe.advance(0x6046DE59)
    if probe.regs["d0"] != expected:
        raise AssertionError((params, probe.regs))
    if expected:
        result = probe.finish(0)
    else:
        probe.wait(1)
        probe.elapsed(DEADLINE)
        result = probe.timeout()
    return dict(params, predicate=expected, state=hex(struct.unpack_from("<I", lens, 4)[0]),
                valid=lens[0x24], **result)


def run_stop_checks(build_d1, receive_copy):
    request, _ = status_request(1)
    initial, _ = status_reply(request, 0x102, (100,))
    invalid, _ = status_reply(request, 0x102, (0x8000,))
    builder = build_d1(1)
    changes, cleared = [], []
    for wire, previous, inhibit in (
            ("64004802", "64004702", False), ("64004802", "64004702", True),
            ("64004702", "64004802", True), ("7d004702", "64004702", False),
            ("64004700", "64004702", False)):
        extraction = receive_copy(inhibit, previous if inhibit else wire,
                                  initial=bytes.fromhex(previous), wire=bytes.fromhex(wire))
        updated, _, handoff = d1_handoff(builder, initial, bytes.fromhex(extraction["reply"]))
        update = dict(source="D1/AD", wire=wire, previous=previous, copied=extraction["copied_count"],
                      extractor=evidence(extraction)["inputs_sha256"], callback=handoff["inputs_sha256"])
        for index in (0, 1):
            if updated[4] == 0:
                for ticks in (DEADLINE - 1, DEADLINE):
                    cleared.append(dict(update=update, **cleared_case(index, initial, updated, ticks)))
            else:
                changes.append(changed_case(index, initial, updated, update))
                if not inhibit and updated[8] != initial[8]:
                    changes.append(changed_case(index, initial, updated, update, at_deadline=True))

    for zoom, focus, pulse in ((0x47, 0x24, 100), (0x48, 0x23, 100), (0x48, 0x23, 0x8000)):
        reply = bytearray(response_bytes(0x102, (pulse,)))
        reply[4:6] = bytes([zoom, focus])
        parsed, _ = execute_status(request, bytes(reply), prior=initial, counter=12)
        updated = capture(parsed, "lens")
        if (parsed["registers"]["pc"] != 0x60174E57 or updated[4:8] != word(0x102)
                or updated[8:10] != reply[4:6] or updated[0x24] != int(pulse != 0x8000)
                or updated[0x26:0x28] != initial[0x26:0x28]):
            raise AssertionError("Unexpected Live View update")
        update = dict(source="LV", input_pulse=pulse, callback=evidence(parsed)["inputs_sha256"])
        changes.extend(changed_case(index, initial, updated, update) for index in (0, 1))

    predicates = [second_predicate(invalid, expected, **fields) for expected, fields in (
        (1, {}), (2, dict(scale=36)), (2, dict(scale=37)),
        (1, dict(mode=0x1200, flags=(0, 1))),
        (0, dict(mode=0x1200)), (0, dict(flags=(0, 1))),
        (0, dict(enabled=0)), (0, dict(option=0)), (0, dict(channel=0)),
        (0, dict(code=0x600)), (0, dict(code=0x500)),
    )]
    return dict(stop_callers=[caller_context(index, initial) for index in (0, 1)],
                stop_saved_marker=[saved_marker(initial, value) for value in (0x48, 0x4A)],
                stop_deadlines=[deadline_case(index, initial, start) for index in (0, 1)
                                for start in (5_000_000, 120)],
                stop_updates=changes, stop_state_clear=cleared, stop_second_predicates=predicates)
