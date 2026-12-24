"""Differential replay of Snap adapters with synthetic memory only."""

from collections import Counter
from hashlib import sha256
from itertools import product
from struct import pack, unpack_from

from calibration_loading import calibration_file as wire, file_cases as files, make_sd_profile as sd
from native_controller import CONTEXT, INPUT, SAVED_REGS
from penf_emulator import BUFFER, INITIAL_SP, PATTERN, WRAPPER, Region, execute
from protocol import Op, State, Status, UINT_MAX
import snap_focus_calibration as model
import snap_focus_locks as locks
from snap_focus_notices import TAGS, notice_asset
from snap_focus_ui import display_snap, distance_label
import verify


def words(*values):
    return pack(f"<{len(values)}I", *(v & UINT_MAX for v in values))


class Calls:
    def __init__(self, symbols, regions):
        self.symbols, self.regions = symbols, regions
        self.counts = Counter()
        self.inputs, self.results = sha256(), sha256()
        self.maximum = 0

    def run(self, name, data, size, *, d0=0, d1=0, initial=None, extra=(), mutable=False,
            limit=50000):
        frame = 40 if name == "rows" else 20
        mask, frame = (0, 4) if name == "controller" else (0xf0, frame)
        caller = b"\xdd" + pack("<iBB", self.symbols[name] - WRAPPER, mask, frame)
        state = bytes([0xa5])*size if initial is None else initial
        verify.compare(len(state), size, "caller output size")
        regs = dict(SAVED_REGS, pc=WRAPPER, sp=INITIAL_SP, a0=CONTEXT, a1=INPUT, d0=d0, d1=d1)
        regions = [Region("caller", WRAPPER, caller, "rx"),
                   Region("stack", INITIAL_SP - 128, bytes(132), "rw"),
                   Region("out", CONTEXT, state, "rw", True),
                   Region("input", INPUT, data or b"\0", "rw" if mutable else "r"),
                   *extra, *self.regions]
        result = execute(regions, regs, WRAPPER + len(caller), limit=limit)
        out = result["registers"]
        if (result["fault"] or result["status"] != "returned" or out["sp"] != INITIAL_SP
                or any(out[k] != v for k, v in SAVED_REGS.items())):
            raise AssertionError((name, result["status"], result["fault"], hex(out["pc"])))
        verify.compare(result["engine_sha256"], verify.ENGINE_SHA256, "GNU simulator")
        actual = bytes.fromhex(result["memory"][0]["hex"])
        self.counts[name] += 1
        self.maximum = max(self.maximum, result["completed"])
        self.inputs.update(caller + words(d0, d1, size, len(data)) + state + data)
        for region in extra:
            self.inputs.update(words(region.address, len(region.data)) + region.data)
        self.results.update(words(out["d0"]) + actual)
        return out["d0"], actual

    def summary(self):
        return dict(calls=sum(self.counts.values()), entries=dict(self.counts),
                    max_steps=self.maximum, inputs_sha256=self.inputs.hexdigest(),
                    results_sha256=self.results.hexdigest())


def packed_rows(rows):
    pairs = [(rows[mm].nominal_pulse, rows[mm].observed_deviation) if mm in rows else wire.ABSENT
             for mm in model.PRESETS_MM]
    return words(model.preset_mask(rows)) + b"".join(pack("<HH", *pair) for pair in pairs)


def check_mount(cpu, label, case, *, minimum=0, linked=None):
    """Represent Python type faults at the fixed-width boundary, never truncate a key."""
    identity, inventory, data = (case[k] for k in ("identity", "firmware_ids", "data"))
    extra = []
    width = len(identity) if type(identity) is bytes else 0
    key = identity if width == 16 else bytes(16)
    bin_start = bin_length = 0
    if linked is not None:
        bin_start, bin_length = cpu.symbols["calibration"], len(linked)
        profiles = list(sd.read_sd(linked, synthetic=True))
    elif type(inventory) is not frozenset or any(type(k) is not bytes or len(k) != 16 for k in inventory):
        bin_length, profiles = 1, []  # Impossible null inventory descriptor.
    elif inventory:
        blob = files.fixture(*map(files.record, sorted(inventory)))
        bin_start, bin_length = BUFFER, len(blob)
        extra.append(Region("bin", BUFFER, blob))
        profiles = [model.LensProfile(k.hex(), tuple(model.Calibration(k.hex(), mm, *pair)
                    for mm, pair in zip(model.PRESETS_MM, files.PAIRS, strict=True)))
                    for k in sorted(inventory)]
    else:
        profiles = []
    profiles = [model.LensProfile(p.lens_id, p.rows, minimum or None) for p in profiles]
    raw = data if type(data) is bytes else b""
    if raw:
        extra.append(Region("sd", PATTERN, raw))
    args = key + words(width, bin_start, bin_length, PATTERN if raw else 0, len(raw), minimum)
    slots = wire.select(**case)
    if slots is wire.REJECTED:
        pointer = UINT_MAX
    elif slots is None:
        pointer = 0
    else:
        keys = [k for k, *_ in wire.RECORD.iter_unpack(raw[wire.HEADER.size:-wire.CHECK.size])]
        pointer = PATTERN + wire.HEADER.size + keys.index(key)*wire.RECORD.size + 16
        expected = b"".join(pack("<HH", *(pair or wire.ABSENT)) for pair in slots)
        verify.compare(raw[pointer-PATTERN:pointer-PATTERN+28], expected, label)
    candidate = wire.sd_profile(**case, minimum_mm=minimum or None)
    if candidate is not None:
        profiles.append(candidate)
    source, rows = model.mount_profile(identity.hex(), profiles)
    selected = (None, "BIN", "SD").index(source)
    answer = words(pointer, selected) + packed_rows(rows)
    verify.compare(cpu.run("mount", args, 40, extra=extra), (selected, answer), label)
    return args, extra, answer


def file_matrix():
    yield from files.FILES.items()
    key = files.IDS[1]
    for mask in range(128):
        pairs = tuple(pair if mask & (1 << i) else wire.ABSENT for i, pair in enumerate(files.PAIRS))
        yield f"mask-{mask}", files.case(files.fixture(files.record(key, pairs)))
    for slot, pulse, tolerance in product(range(7), (0, 1, 65534, 65535), range(3)):
        pairs = list(files.PAIRS)
        pairs[slot] = pulse, tolerance
        yield f"slot-{slot}-{pulse}-{tolerance}", files.case(files.fixture(files.record(key, pairs)))
    for i in range(len(files.valid)):
        data = bytearray(files.valid)
        data[i] ^= 1
        yield f"damage-{i}", files.case(bytes(data))
    for count in range(1, 5):
        keys = (bytes.fromhex("00ff" + "00"*14), bytes.fromhex("0100" + "00"*14),
                bytes.fromhex("01ff" + "ff"*14), bytes.fromhex("ff00" + "aa"*14))[:count]
        data = files.fixture(*map(files.record, keys))
        for i, identity in enumerate((*keys, files.IDS[0])):
            yield f"directory-{count}-{i}", files.case(data, identity)
    for count in (1, 4):
        path = sd.HERE / f"synthetic-{count}.hex"
        yield f"golden-{count}", files.case(bytes.fromhex(path.read_text()))


def check_files(cpu):
    for name, case in file_matrix():
        check_mount(cpu, name, case)
        data = case["data"]
        raw = data if type(data) is bytes else b""
        for synthetic in (False, True):
            try:
                profiles = sd.read_sd(data, synthetic=synthetic)
            except ValueError:
                expected = 0
            else:
                expected = 1
            accepted, last = cpu.run("read_all", raw, 32, d0=len(raw), d1=int(synthetic))
            verify.compare(accepted, expected, f"read_sd {name} synthetic={synthetic}")
            if accepted:
                verify.compare(last, packed_rows(model.rows_for(profiles[-1].lens_id, profiles)), name)
    for minimum in (301, 1000, 2001, 5001):
        for name, case in files.FILES.items():
            check_mount(cpu, name, case, minimum=minimum)


def check_stage(cpu):
    # The reader points the snapshot destination at a3 + 80 before each read, so
    # a snapshot whose field checked_read zeroed never hands the stock client a
    # null buffer. The prior value, including a null, is always overwritten.
    for prior in (0, 0x1234abcd, UINT_MAX):
        snapshot = bytearray(b"\xa5" * 96)
        snapshot[28:32] = pack("<I", prior)
        expected = bytearray(snapshot)
        expected[28:32] = pack("<I", CONTEXT + 80)
        verify.compare(cpu.run("stage", b"", 96, initial=bytes(snapshot)),
                       (CONTEXT + 80, bytes(expected)), f"stage dest {prior:#x}")


def check_rows(cpu):
    # All ordered pairs of slots including duplicates and infinity. A
    # third copy must not reinstate a BIN distance suppressed by a duplicate.
    sequences = [((i, 1, 0), (j, 65534, 1)) for i, j in product(range(7), repeat=2)]
    sequences += [((i, 1, 1),)*3 + ((6, 100, 1),) for i in range(7)]
    sequences += [((0, pulse, tol), (3, 10, 0)) for pulse, tol in product(
        (0, 1, 2, 32767, 32768, 65533, 65534, 65535), (0, 1, 2, 32767, 32768, 65535))]
    sequences += [(), ((7, 42, 0),), ((1, 1, 2), (1, 3, 2))]
    for strict, minimum, sequence in product((0, 1), (0, 1000), sequences):
        data = words(len(sequence)) + b"".join(pack("<IHH", *row) for row in sequence)
        explicit = tuple(model.Calibration("lens", (*model.PRESETS_MM, 42)[i], p, t)
                         for i, p, t in sequence)
        profile = model.LensProfile("lens", explicit, minimum or None, ("BIN", "SD")[strict])
        rows = model._usable_rows(profile)
        result = UINT_MAX if rows is None else model.preset_mask(rows)
        actual = cpu.run("rows", data, 32, d0=2+strict, d1=minimum)
        verify.compare(actual, (result, packed_rows(rows or {})), f"{profile}")
    verify.compare(cpu.run("rows", words(33), 32, d0=3), (UINT_MAX, bytes(32)), "explicit bound")


def check_table(cpu, count, table):
    bound = words(cpu.symbols["calibration"], len(table))
    verify.compare(cpu.run("bind_table", b"", 28, initial=bytes(28)),
                   (len(table), bytes(20) + bound), "linked BIN table")
    for identity, data in product(files.IDS, (None, files.valid, files.FILES["file-crc"]["data"],
                                              files.FILES["file-overflow"]["data"])):
        case = files.case(data, identity, firmware_ids=frozenset(files.IDS[:count]))
        check_mount(cpu, f"linked BIN {count}", case, linked=table)
    # Independent copy length and EOF must be available before SD can win.
    case = files.case(files.valid, files.IDS[0], firmware_ids=frozenset(files.IDS[:count]))
    case["data"] = files.fixture(files.record(files.IDS[0]))
    args, extra, good = check_mount(cpu, "successful staged file", case, linked=table)
    _, _, missing = check_mount(cpu, "ignored staged file", dict(case, data=None), linked=table)
    size = len(case["data"])
    facts = [0, size, 1, 1, 2, 3, 1, 2, 3, 1]
    for index, value in [(-1, 1), (0, 1), (1, size-1), (1, 512), (2, 0),
                         *((i, 0) for i in range(3, 10)), (8, 4)]:
        flags = facts.copy()
        flags[index] = value
        expected = good if index == -1 else missing if index < 3 else bytes(40)
        actual = cpu.run("publish", args + words(*flags), 40, extra=extra, mutable=True)
        verify.compare(actual, (unpack_from("<I", expected, 4)[0], expected), f"publication {index}")


def text_pointer(cpu, pool, text):
    base = cpu.symbols[pool]
    data = next(r.data for r in cpu.regions if r.address == base)
    needle = (text + "\0").encode("utf-16le")
    # Match whole strings, not a suffix such as the m in 2.0 m.
    return base + next(i for i in range(0, len(data), 2)
                       if data.startswith(needle, i) and (i == 0 or data[i-2:i] == b"\0\0"))


def asset_pointer(cpu, value):
    if not value:
        return 0
    if value.startswith("icon-"):
        return cpu.symbols["notice_icons"] + 32*int(value == "icon-button")
    return text_pointer(cpu, "messages", value)


def check_ui(cpu):
    for status, slot, source in product((*Status, 99), range(7), ("BIN", "SD")):
        name = status.name.lower() if status != 99 else "unknown"
        mm = model.PRESETS_MM[slot]
        notice = notice_asset(1, "enu", "button")
        args = words(status, slot, int(source == "SD"), asset_pointer(cpu, notice))
        view = display_snap(mm, name, notice=notice, source=source)
        expected = bytes(88)
        if view:
            pool = "other_states" if 4 <= status <= 6 else "messages"
            pointers = words(text_pointer(cpu, pool, view.status), view.confirmed,
                             asset_pointer(cpu, view.notice),
                             text_pointer(cpu, "labels", distance_label(mm, strip=True)),
                             text_pointer(cpu, "labels", "m"),
                             text_pointer(cpu, "experimental", "TEST") if source == "SD" else 0)
            expected = pointers + view.label.encode("utf-16le").ljust(64, b"\0")
        verify.compare(cpu.run("display", args, 88), (int(bool(view)), expected), f"{source} {name} {mm}")

    for (mode, tag), kind, fits in product((*enumerate(TAGS), (-1, "?")), ("focus", "button"), (0, 1)):
        n = locks.Notice()
        n.language(mode, tag)
        n.fits = bool(fits)
        n.show(100, 8, kind)
        address = asset_pointer(cpu, n.asset)
        args = words(1, 100, -1, 8, int(kind == "button"), fits)
        expected = words(n.generation, n.last, 100, n.owner, address)
        verify.compare(cpu.run("notice", args, 20, initial=bytes(20)), (address, expected), f"{mode} {kind}")

    n = locks.Notice()
    state = bytes(20)
    # Operation 0 paints read-only like the Python model, so repeated paints
    # between ticks leave the notice untouched. Operation 1 is a key, operation
    # 2 cancels and operation 3 is a bad UI clock: observe_ui with no tick.
    for op, ms, generation in [(1, 100, -1), (0, 1099, -1), (0, 1099, -1), (0, 1100, 1),
                                (0, 50, -1), (1, 1200, -1), (0, 1100, 0), (2, 0, -1),
                                (1, 1, -1), (0, 1, -1), (3, 0, -1)]:
        if op == 1:
            n.show(ms, 9, "focus")
            painted = n.asset
        elif op == 2:
            n.cancel()
            painted = None
        elif op == 3:
            n.advance(None)
            painted = None
        else:
            painted = n.paint(ms, generation=None if generation == -1 else generation)
        expected = words(n.generation, n.last or 0, n.until-1000 if n.until else 0,
                         n.owner or 0, asset_pointer(cpu, n.asset))
        actual = cpu.run("notice", words(op, ms, generation, 9, 0, 1), 20, initial=state)
        verify.compare(actual, (asset_pointer(cpu, painted), expected), f"notice {op} {ms}")
        state = actual[1]


def check_controls(cpu):
    for slot, step, mask, wrap in product(range(7), (-1, 1), range(128), (False, True)):
        available = [mm for i, mm in enumerate(model.PRESETS_MM) if mask & (1 << i)]
        mm = locks.cycle(model.PRESETS_MM[slot], step, available, wrap=wrap)
        result = cpu.run("cycle", words(slot, step, mask, wrap), 4, initial=bytes(4))
        verify.compare(result, (model.PRESETS_MM.index(mm), bytes(4)), "cycle")

    for sequence, edge, generation, held in product((0, 1, 2, UINT_MAX), range(1, 6), range(3), (0, 1)):
        key = locks.FIXED
        control = locks.Locks()
        control.clock = 1
        if held:
            control.held[key] = locks.Press(held, None)
        accepted = control.accept(sequence, key=key, edge=("down", "repeat", "long", "up", "?")[edge-1],
                                  generation=generation)
        args = words(sequence, edge, generation, held, 1)
        verify.compare(cpu.run("accept", args, 4, initial=words(1)),
                       (int(accepted), words(control.clock)), "edge acceptance")

    routes = ("unknown", "other", "focus", "hold", "toggle", "denied", "mixed", "split")
    contexts = ("ordinary", "target", "alternate")
    actions = {-1: "other", -2: "mixed", -3: "split"}
    combinations = product((*locks.SOURCES, 0), range(3), (-1, 0, 1, 2), (7, 8, 9, -1, -2, -3))
    for i, (key, context, profile, action) in enumerate(combinations):
        value = (2247, 46, 22, 300)[(i // 7) % 4]
        guarded, toggle = bool((i // 5) % 2), bool((i // 11) % 2)
        binding = locks.Binding(actions.get(action, action), None if profile == -1 else profile,
                                toggle, contexts[context], value, guard=guarded)
        data = words(key, 7, context, profile, action, 0, value, guarded, toggle)
        verify.compare(cpu.run("resolve", data, 4, initial=bytes(4)),
                       (routes.index(binding.resolve(key)), bytes(4)), f"{key} {binding}")


def check_lens(cpu):
    from unittest.mock import patch
    from protocol import STATE_WORDS
    from traces import mounted, ready_path

    def send(state, event):
        name = "transaction" if Op.START <= event.op <= Op.MOVEMENT else "controller"
        result, packed = cpu.run(name, event.pack_for_controller(), STATE_WORDS.size, initial=state.pack())
        updated = State(*STATE_WORDS.unpack(packed))
        verify.compare(result, updated.status, "controller result")
        return updated

    # Trace.send compares every field to the existing Python controller.
    with patch("native_controller.run_event", send):
        for mm, pulse in product(model.PRESETS_MM, (98, 99, 100, 101, 102)):
            trace = mounted(True)
            trace.begin(mm, 100, 0)
            ready_path(trace, pulse)
            trace.finish("ready" if 99 <= pulse <= 101 else "out_of_tolerance")

        # R54's zero deviation and a wider observation clipped by the caller.
        from protocol import Event, EVENT_WORDS
        from traces import Trace
        for stored, requested in ((0, 4), (5, 2)):
            row = (1200, stored)
            raw = files.fixture(files.record(files.IDS[1], (*files.absent[:3], row, *files.absent[4:])))
            args, extra, expected = check_mount(cpu, "round 54", files.case(raw, firmware_ids=frozenset()))
            source, snapshot = cpu.run("mount", args, 40, extra=extra)
            verify.compare((source, snapshot), (2, expected), "SD-only snapshot")
            event = Event(Op.START, 4, 4, session=1, mm=2000, tolerance=requested, deadline=100)
            accepted, data = cpu.run("lookup", snapshot + words(1), EVENT_WORDS.size, initial=event.pack())
            request = Event(*EVENT_WORDS.unpack(data))
            radius = model.effective_tolerance(requested, stored)
            verify.compare((accepted, request.target, request.tolerance), (1, 1200, radius), "2 m limit")
            for pulse in range(1197, 1204):
                trace = Trace(native=True)
                trace.send(Op.ATTACH, value=unpack_from("<I", snapshot, 8)[0], sd=1)
                trace.drained_off()
                trace.send(Op.SWITCH)
                trace.begin(request.mm, request.target, request.tolerance)
                ready_path(trace, pulse)
                trace.finish("ready" if abs(pulse-1200) <= radius else "out_of_tolerance")


def check_lookup(cpu, table):
    """Feed the measured SD/BIN result into START including the stored-zero case."""
    from dataclasses import replace
    from protocol import Event, EVENT_WORDS, STATE_WORDS
    from snap_focus_model import prepare_a3

    for raw in (files.valid, None, files.fixture(files.single)):
        case = files.case(raw, firmware_ids=frozenset(files.IDS[:2]))
        args, extra, expected = check_mount(cpu, "lookup", case, linked=table)
        source, mounted = cpu.run("mount", args, 40, extra=extra)
        verify.compare(mounted, expected, "mounted rows for START")
        mask = unpack_from("<I", mounted, 8)[0]
        rows = wire.select(raw if raw else table, files.IDS[1], firmware_ids=case["firmware_ids"])
        state = State(last_seq=2, session=1, switch_seq=2, clear=1, available=mask,
                      sd=int(source == 2), levels=0)
        for slot, limit, session in product(range(7), (0, 1, 2, 65535, 65536), (1, 2)):
            mm = model.PRESETS_MM[slot]
            distance = UINT_MAX if mm is None else mm
            event = Event(Op.START, 3, 1, session=1, mm=distance, deadline=9, tolerance=limit,
                          calibration_session=1, calibration_mm=distance, target=999)
            wanted = replace(event, calibration_session=0, calibration_mm=0, target=0)
            valid = rows[slot] is not None and limit <= 65535 and session == event.session
            if valid:
                row = model.Calibration("lens", mm, *rows[slot])
                _, target = prepare_a3("lens", "mount", 1, mm, row, tolerance=limit,
                                       now=1, deadline=9, submitted_sequence=3)
                wanted = replace(event, target=target.position, tolerance=target.tolerance)
            actual = cpu.run("lookup", mounted + words(session), EVENT_WORDS.size, initial=event.pack())
            verify.compare(actual, (int(valid), wanted.pack()), "requested versus stored tolerance")
            status, new = cpu.run("transaction", actual[1], STATE_WORDS.size, initial=state.pack())
            verify.compare(status, Status.PENDING if valid else Status.UNAVAILABLE, "calibration veto")
            if valid:
                result = State(*STATE_WORDS.unpack(new))
                verify.compare((result.target, result.tolerance), (target.position, target.tolerance),
                               "selected calibration")


def pulse_sweep(gnu, symbols, regions):
    """Batch independent calls to the very same linked rows entry in GNU libsim."""
    from itertools import batched
    from native_controller import CODE
    from native_sizes import LD

    # Harness code lives at the existing isolated test address. It only
    # advances two pointers, preserving the row decision and all seven cells.
    gnu.assemble("sweep", """
.text
.global sweep
sweep:
 mov a0,a2
 mov a1,a3
 mov d0,d2
 mov d1,d3
.Lbatch:
 mov a2,a0
 mov a3,a1
 mov d2,d0
 clr d1
 call rows,[d2,d3,a2,a3],40
 mov d0,(32,a2)
 add 36,a2
 add 28,a3
 add -1,d3
 bne .Lbatch
 clr d0
 ret [d2,d3,a2,a3],20
""")
    gnu.run("ld-new", *LD, "-e", "sweep", f"-Ttext={CODE:#x}", f"--defsym=rows={symbols['rows']:#x}",
            "-o", "sweep.elf", "sweep.o")
    gnu.run("objcopy", "-O", "binary", "--only-section=.text", "sweep.elf", "sweep.bytes")
    helper = (gnu.root / "sweep.bytes").read_bytes()
    cpu = Calls(dict(symbols, sweep=CODE), [*regions, Region("batch", CODE, helper, "rx")])

    def pairs():
        for pulse in range(65536):
            edge = min(pulse, 65535-pulse)
            for stored in sorted({0, 1, 2, edge, edge+1, 65535}):
                yield pulse, stored

    counts = Counter()
    for batch in batched(pairs(), 1024):
        raw, bin_rows, sd_rows = bytearray(), bytearray(), bytearray()
        for pulse, stored in batch:
            cell = pack("<HH", pulse, stored) + bytes(24)
            raw.extend(cell)
            absent = (pulse, stored) == wire.ABSENT
            valid = model.valid_pulse_window(pulse, stored)
            counts["absent" if absent else "present" if valid else "invalid"] += 1
            keep = words(1) + cell if valid else bytes(32)
            # Rejection clears all 32 output bytes and returns -1 in d0.
            bin_rows.extend(keep + words(valid))
            sd_rows.extend(keep + words(1 if valid else 0 if absent else UINT_MAX))
        for mode, expected in enumerate((bin_rows, sd_rows)):
            result, actual = cpu.run("sweep", bytes(raw), len(expected), d0=mode, d1=len(batch),
                                     limit=500000)
            if result or actual != expected:
                raise AssertionError(f"Native row sweep differs in mode {mode} near {batch[0]}")
    return dict(cpu.summary(), pairs=dict(counts), helper_sha256=sha256(helper).hexdigest())


def replay(count, symbols, regions, table, gnu):
    cpu = Calls(symbols, regions)
    check_table(cpu, count, table)
    if count == 2:
        check_files(cpu)
        check_stage(cpu)
        check_rows(cpu)
        check_ui(cpu)
        check_controls(cpu)
        check_lens(cpu)
        check_lookup(cpu, table)
    result = cpu.summary()
    if count == 2:
        result["sweep"] = pulse_sweep(gnu, symbols, regions)
    return result
