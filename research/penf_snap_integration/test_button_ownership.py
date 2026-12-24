"""Paired raw and logical input contract, including the a46960c regressions."""

from copy import deepcopy
from dataclasses import replace
from itertools import product
import unittest

from body import Body, DistanceStore
from button_oracle import DISTANCES, Oracle
from calibration_loading.file_cases import FAR_FILES, FILES, REJECTED_FILES, SD_FILES, SD_ONLY_FILES
from controls import CHANGES, KEYS, LENS_NOTICES, MF_SWITCH, MOVIE_PRESS, PLAY_PRESS, SLEEP_REQUEST
from lock_checks import fixtures
from protocol import Op
from readiness.adapter_inputs import check_adapters, file_tables
from workflow import drained_off, LENSES, PROFILES, PULSES, SUPPORTED, synthetic_lenses
from snap_focus_calibration import LensProfile
from snap_focus_locks import Binding, Decision
from snap_focus_controller import SafetySnapshot
from snap_focus_session import SnapFocusSession

PROFILES_BY_MM = {p.preset_mm: p for p in PROFILES}
PARTIAL_ROWS = {mm: row for mm, row in PROFILES_BY_MM.items() if mm not in (300, 500, 3000)}
FN = "CUSTOM_KEY"
DIALS = ("MAIN_DIAL", "SUB_DIAL")
BAD = (None, False, True, 0, -1, 2**32, 1.0, "1")


def send(pair, name, sequence, generation=None, edge=None, *, profiles=PROFILES_BY_MM, **options):
    body, session = pair
    raw, key = KEYS.get(name) or CHANGES[name]
    if edge == "turn":
        edge = None
    if edge == "up" and name in KEYS:
        raw += 0x10000
        key += 1
    elif edge is not None:
        options["edge"] = edge
    args = dict(sequence=sequence, generation=generation, now=body.trace.now + 1, **options)
    mm = session.draft.distance if session.draft is not None else session.distance
    if name == "CUSTOM2_KEY" or body.live_strip:
        # Use the mounted snapshot for navigation, including skipped rows.
        profiles = None
    consumed = body.route(raw, **args)
    session.key_event(key, deadline=args["now"] + 100, calibration=profiles.get(mm) if profiles is not None else ...,
                      tolerance=1, **args)
    if consumed != session.last_consumed:
        raise AssertionError(name, sequence, consumed, session.last_consumed)
    check_adapters(*pair)
    return consumed


def clear(pair, seq):
    body, session = pair
    body.manual(body.trace.oracle.session, False, sequence=seq)
    session.manual_switch(session.session, seq, False)
    check_adapters(*pair)


class ButtonRegressions(unittest.TestCase):
    def setUp(self):
        self.pair = next(fixtures(False))[1]
        for adapter in self.pair:
            adapter.assigned = True

    def test_withdrawal_releases_new_arrows_and_dial_turns(self):
        ready = dict(fixtures(False))["ready"]
        for editor, cause in product(("strip", "menu", "setup"),
                                     ("tick", "lock-clock", "lock-invalid", "movement", "disable")):
            with self.subTest(editor=editor, cause=cause):
                b, s = pair = deepcopy(ready)
                b.assigned = s.assigned = b.live_strip = s.live_strip = True
                if editor == "strip":
                    self.assertTrue(send(pair, "CUSTOM2_KEY", 5, 5))
                    self.assertTrue(send(pair, "CUSTOM2_KEY", 6, 5, "up"))
                else:
                    for adapter in pair:
                        if editor == "menu":
                            adapter.open_distance_menu()
                        else:
                            adapter.open_setup()
                self.assertTrue(all(a.picker or a.draft for a in pair))
                if cause == "tick":
                    self.assertEqual(s.display(False).status, "Unavailable")
                    self.assertEqual(b.display(0), s.display(0))
                    check_adapters(*pair)
                    self.assertTrue(all(a.active and (a.picker or a.draft) for a in pair))
                    b.observe(Op.TICK, now=0)
                    s.observe_time(0)
                elif cause.startswith("lock"):
                    for adapter in pair:
                        adapter.lock_edge(0x94, Binding(9), now=0 if cause == "lock-clock" else True,
                                          sequence=7, generation=7)
                elif cause == "movement":
                    b.observe(Op.MOVEMENT, now=0)
                    s.observe_movement(s.controller._target, 10, now=0)
                else:
                    b.observe(Op.DISABLE)
                    s.disable()
                check_adapters(*pair)
                self.assertEqual(b.status, "off" if cause == "disable" else "unavailable")
                self.assertFalse(any(a.active or a.picker or a.draft for a in pair))
                self.assertFalse(send(pair, "LEFT_KEY", 8, 8))
                self.assertFalse(send(pair, "LEFT_KEY", 9, 8, "up"))
                self.assertFalse(send(pair, "MAIN_DIAL", 10, delta=-1))

    def test_confirming_grey_menu_row_retires_focus_and_releases_navigation(self):
        b, s = pair = self.pair
        b.live_strip = s.live_strip = True
        b.attach(SUPPORTED, PARTIAL_ROWS.values(), input_sequence=3)
        s.observe_lens(SUPPORTED, PARTIAL_ROWS.values(), input_sequence=3, remount=True)
        drained_off(*pair)
        clear(pair, 4)
        self.assertTrue(send(pair, FN, 5, 5))
        self.assertTrue(send(pair, FN, 6, 5, "up"))
        targets = b.trace.oracle.target, s.controller._target
        for adapter in pair:
            adapter.open_distance_menu()
        self.assertTrue(send(pair, "RIGHT_KEY", 7, 7))
        self.assertTrue(send(pair, "RIGHT_KEY", 8, 7, "up"))
        self.assertEqual((b.picker.distance, b.distance, b.status), (3000, 2000, "pending"))
        self.assertTrue(send(pair, "OK_KEY", 9, 9))
        self.assertTrue(send(pair, "OK_KEY", 10, 9, "up"))
        self.assertEqual((b.status, b.distance, b.picker), ("unavailable", 2000, None))
        self.assertFalse(any(t.selection.live for t in targets))
        self.assertFalse(send(pair, "RIGHT_KEY", 11, 11))
        self.assertFalse(send(pair, "MAIN_DIAL", 12, delta=1))
        self.assertFalse(send(pair, "RIGHT_KEY", 13, 11, "up"))

    def test_incomplete_or_stale_coverage_cannot_clear_a_hazard(self):
        for change in (dict(session=False), dict(current=(1, 0, 0)), dict(count=True),
                       dict(count=1), dict(drained=False), dict(covered=None), dict(excluded=False),
                       dict(current=(2, 0, 0), live=(2, 0, 0), excluded=False),
                       dict(live=(0, 0, False)), dict(current=(3, 0, 0), live=(3, 0, 0))):
            b, s = pair = deepcopy(dict(fixtures(False))["ready"])
            for a in pair:
                a.assigned = True
                good = SafetySnapshot(a._mount_session, (0, 0, 0), (0, 0, 0), 0, True, True, True)
                self.assertFalse(a.observe_safety(replace(good, **change), sequence=5))
                a.reconcile_focus()
                self.assertFalse(a.observe_safety(good, sequence=6))
            clear(pair, 7)
            self.assertTrue(b.trace.oracle.focus_pending)
            self.assertFalse(b.active or b.trace.oracle.clear)
            for a in pair:
                a.reconcile_focus()
            clear(pair, 8)
            self.assertTrue(b.trace.oracle.clear)
            self.assertFalse(b.active)

    def test_setup_retry_for_every_nominal_row_and_a_partial_fixture(self):
        order = (2000, 3000, 5000, None, 300, 500, 1000)
        self.assertEqual(set(PROFILES_BY_MM), set(order))
        self.assertEqual(set(PARTIAL_ROWS), {1000, 2000, 5000, None})
        for rows, mm in product((PROFILES_BY_MM, PARTIAL_ROWS), order):
            with self.subTest(rows=len(rows), mm=mm):
                # Restore an explicit preference, including a row absent on this lens.
                store = DistanceStore()
                store.save(mm)
                body = Body(assigned=True, store=store)
                session = SnapFocusSession("S-AF", assigned=True, preference={"version": 1, "distance_mm": mm})
                pair = body, session
                lens = body.attach(SUPPORTED, rows.values())
                session.observe_lens(SUPPORTED, rows.values())
                drained_off(*pair)
                body.manual(lens, True, sequence=3)
                session.manual_switch(session.session, 3, True)

                def tap(name):
                    n = body.key_clock + 1
                    self.assertTrue(send(pair, name, n, n, profiles=rows))
                    self.assertTrue(send(pair, name, n + 1, n, "up", profiles=rows))

                tap(FN)
                clear(pair, body.key_clock + 1)
                accepted = mm if mm in rows else 2000
                self.assertEqual((body.distance, body.status, store.read()), (accepted, "unavailable", mm))
                for adapter in pair:
                    adapter.open_setup()
                tap("RIGHT_KEY")
                tap("OK_KEY")
                self.assertEqual(body.status, "pending")
                for target in (body.trace.oracle.target, session.controller._target):
                    self.assertEqual(target.position if target else None, PULSES[accepted])

    def test_controller_movement_41_leaves_input_13_for_fn1(self):
        body, session = self.pair
        send(self.pair, "MAIN_DIAL", 12)
        body.observe(Op.TICK, seq=40)
        session.controller.observe_sequence(40)
        body.observe(Op.MOVEMENT, seq=41)
        session.observe_movement(None, 41, now=body.trace.now)
        self.assertEqual((body.key_clock, session.key_clock), (12, 12))
        self.assertTrue(send(self.pair, FN, 13, 13))
        self.assertEqual(body.status, "pending")

    def test_late_clear_cannot_erase_takeover_across_selection(self):
        # Clear 2, select 3, release 4. A takeover at 5 may be delivered
        # behind clear 6. Replaying that clear must never restore permission.
        for state, delayed in product(("pending", "ready"), (False, True)):
            with self.subTest(state=state, delayed=delayed):
                body, session = pair = dict(fixtures(False))[state]
                if delayed:
                    clear(pair, 6)
                    self.assertEqual(body.status, state)
                body.manual(body.trace.oracle.session, True, sequence=5)
                session.manual_switch(session.session, 5, True)
                check_adapters(*pair)
                self.assertEqual((body.status, body.locks.fault), ("unavailable", delayed))
                clock = 6 if delayed else 5
                for late in (4, clock):
                    clear(pair, late)
                    self.assertEqual((body.key_clock, body.locks.fault, body.trace.oracle.clear),
                                     (clock, True, False))
                    self.assertFalse(body.active)
                clear(pair, clock + 1)
                self.assertEqual((body.status, body.active, body.trace.oracle.clear), ("off", False, True))

    def test_untagged_delayed_duplicate_up_11_after_down_12(self):
        pair = self.pair
        for seq, gen, edge in ((10, 10, "down"), (11, 10, "up"), (12, 12, "down")):
            self.assertTrue(send(pair, "CUSTOM2_KEY", seq, gen, edge))
        self.assertFalse(send(pair, "CUSTOM2_KEY", 11, None, "up"))
        self.assertEqual(pair[0].status, "unavailable")
        self.assertFalse(send(pair, "CUSTOM2_KEY", 13, 12, "up"))
        self.assertFalse(pair[0].held)

    def test_invalid_up_generation_retires_fn1_until_manual_clear(self):
        for gen in BAD:
            with self.subTest(generation=repr(gen)):
                pair = deepcopy(self.pair)
                self.assertTrue(send(pair, FN, 5, 5))
                self.assertFalse(send(pair, FN, 6, gen, "up"))
                self.assertEqual((pair[0].status, pair[0].held), ("unavailable", {}))
                clear(pair, 7)
                self.assertTrue(send(pair, FN, 8, 8))
                self.assertEqual(pair[0].status, "pending")

    def test_ael_and_fn_down_require_generation_equal_to_sequence(self):
        for lock in (True, False):
            with self.subTest(lock=lock):
                pair = deepcopy(self.pair)
                self.assertTrue(send(pair, FN, 5, 5))
                if lock:
                    for adapter in pair:
                        result = adapter.lock_edge(0x94, Binding(7, profile=0), sequence=14, generation=101)
                        self.assertEqual(result, Decision(withdraw=True))
                else:
                    self.assertFalse(send(pair, "CUSTOM2_KEY", 14, 101))
                self.assertEqual((pair[0].status, pair[0].key_clock), ("unavailable", 5))
                self.assertFalse(send(pair, FN, 15, 5, "up"))

    def test_duplicate_up_6_and_implicit_repeated_down_after_7(self):
        for edge in ("up", None):
            with self.subTest(edge=edge):
                pair = deepcopy(self.pair)
                for seq, gen, kind in ((5, 5, None), (6, 5, "up"), (7, 7, None)):
                    self.assertTrue(send(pair, FN, seq, gen, kind))
                self.assertFalse(send(pair, FN, 6, 5, edge))
                self.assertEqual(pair[0].status, "unavailable")
                self.assertFalse(send(pair, FN, 8, 7, "up"))

    def test_default_display_keeps_the_last_notice_tick(self):
        for action, text in ((9, "AFL blocked"), ("mixed", "Button blocked")):
            with self.subTest(action=action):
                body, session = pair = deepcopy(self.pair)
                self.assertTrue(send(pair, FN, 5, 5))
                self.assertTrue(send(pair, "UP_KEY", 6, 6, binding=Binding(action), ui_ms=20))
                self.assertEqual(session.display(10).notice, text)
                self.assertEqual(body.display(ui_ms=20), session.display(10))
                self.assertIsNone(session.display(11, ui_ms=1020).notice)


def mutations(clock, seq, gen, phase):
    """Corrupt one field at a time, keeping the valid prefix unchanged."""
    for bad in (*BAD, clock - 1, clock):
        yield bad, gen, phase
    for bad in (*BAD, (gen or seq) - 1, seq + 1):
        if phase != "turn" or bad is not None:
            yield seq, bad, phase
    if phase == "turn":
        return
    yield seq, gen, "invalid"
    if phase == "down":
        for orphan in ("up", "long", "repeat"):
            yield seq, gen, orphan
    else:
        yield seq, seq, "down"
        yield seq, seq, phase


def compare(pair, model, ids=None):
    """Compare each adapter against symbolic owners and complete menu state."""
    check_adapters(*pair)
    if isinstance(model, Oracle):  # The lock oracle tracks focus conflicts separately.
        body, session = pair
        for adapter in pair:
            picker = adapter.picker
            view = (picker.kind, picker.distance) if picker else None
            if (adapter.availability != tuple(mm in model.available for mm in DISTANCES)
                    or view != model.picker):
                raise AssertionError("Distance controls", view, adapter.availability, model)
        expected = model.cleared, model.photo
        for observed in ((body.trace.oracle.clear, body.photo_available),
                         (session.manual is False, session.photo_available)):
            if observed != expected:
                raise AssertionError("Unexpected clearance or photo context", observed, expected)
    owners = {(ids[key][1] if ids else key): value for key, value in model.live.items()}
    active = model.status in ("pending", "ready", "transfer_error")
    expected = (model.clock, owners, model.fault, model.draft, model.distance,
                model.assigned, active, model.status)
    for adapter in pair:
        live = {k: (v.generation, v.consumed) for k, v in adapter.locks.held.items()}
        draft = adapter.draft
        if draft:
            draft = draft.enabled, draft.distance, draft.assigned, draft.row
        if adapter is pair[0]:
            status = adapter.status
        else:
            status = adapter.notice or adapter.controller.state(adapter.controller._last_time)
        actual = (adapter.key_clock, live, adapter.locks.fault, draft, adapter.distance,
                  adapter.assigned, adapter.active, status)
        if actual != expected:
            raise AssertionError(type(adapter).__name__, actual, expected)
        if model.fault and (adapter.locks.notice.asset or pair[0].trace.oracle.clear):
            raise AssertionError("C4 left a notice or clearance")


def seeds(*, bindings=()):
    for initial, pair in fixtures(False, bindings=bindings):
        if initial == "transfer_error":
            continue
        for assigned, setup in product((False, True), repeat=2):
            current = deepcopy(pair)
            for adapter in current:
                adapter.assigned = assigned
                if setup:
                    adapter.open_setup()
            yield initial, assigned, setup, current


def paths():
    for name in KEYS:
        yield [(name, 10 + i, 10, phase) for i, phase in enumerate(("down", "repeat", "long", "up"))]
    for name in (*DIALS, "FOCUS_RING", "ZOOM_RING"):
        yield [(name, 10, None, "turn")]
    for end in ("OK_KEY", "MENU_KEY"):
        yield [("RIGHT_KEY", 10, 10, "down"), ("DOWN_KEY", 11, 11, "down"),
               ("MAIN_DIAL", 12, None, "turn"), ("DOWN_KEY", 13, 11, "up"),
               ("DOWN_KEY", 14, 14, "down"), ("SUB_DIAL", 15, None, "turn"),
               (end, 16, 16, "down"), ("RIGHT_KEY", 17, 10, "long"),
               (end, 18, 16, "up"), ("RIGHT_KEY", 19, 10, "up"),
               ("DOWN_KEY", 20, 14, "up")]


class ButtonHistories(unittest.TestCase):
    def test_idle_notice_uses_mount_support_without_selecting_a_preset(self):
        for available, expected in (((), "unsupported"), ((300, 1000), "off")):
            for touch, bracket in ((1, 0), (0, 1)):
                model = Oracle("off", True, 0)
                model.mount(1, available)
                model.observation(2, touch=touch, bracket=bracket)
                model.request()
                self.assertEqual(model.status, "touch_shutter" if touch else "focus_bracketing")
                model.observation(3, touch=0, bracket=0)
                self.assertEqual((model.status, model.cleared), (expected, False))

    def deliver(self, pair, model, name, seq, gen, phase, anomaly=False):
        expected = model.deliver(name, seq, gen, phase)
        actual = send(pair, name, seq, gen, phase, delta=1, focus_neutral=True)
        self.assertEqual((model.fault, actual), (anomaly, expected))
        compare(pair, model, KEYS)

    def test_unchanged_fallback_survives_setup_and_distance_ok(self):
        table = synthetic_lenses()
        for editor in ("setup", "menu"):
            with self.subTest(editor=editor):
                store = DistanceStore()
                store.save(3000)
                original = store.record
                b = Body(store=store)
                s = SnapFocusSession("S-AF", preference={"version": 1, "distance_mm": 3000})
                pair = b, s
                model = Oracle("off", False, 0, cleared=False, saved=(3000,))
                b.attach("synthetic-partial", table, input_sequence=1)
                s.observe_lens("synthetic-partial", table, input_sequence=1)
                model.mount(1, tuple(PARTIAL_ROWS))
                compare(pair, model, KEYS)
                if editor == "setup":
                    for adapter in pair:
                        adapter.open_setup()
                    model.open()
                    edits = ("UP_KEY", "RIGHT_KEY")
                else:
                    for adapter in pair:
                        adapter.open_distance_menu()
                    model.picker = ("menu", 2000)
                    edits = ()
                for key in (*edits, "OK_KEY"):
                    n = model.clock + 1
                    self.deliver(pair, model, key, n, n, "down")
                    self.deliver(pair, model, key, n + 1, n, "up")
                self.assertEqual((model.assigned, model.saved, store.record),
                                 (editor == "setup", (3000,), original))
                n = model.clock + 1
                b.attach(SUPPORTED, table, input_sequence=n)
                s.observe_lens(SUPPORTED, table, input_sequence=n)
                model.mount(n, DISTANCES)
                compare(pair, model, KEYS)
                self.assertEqual((b.distance, s.distance, store.record), (3000, 3000, original))

    def test_setup_enable_checks_the_row_before_shooting_settings(self):
        table = synthetic_lenses()
        for grey, touch, bracket in product((False, True), (0, 1, 2), (0, 1)):
            if not (touch or bracket):
                continue
            with self.subTest(grey=grey, touch=touch, bracket=bracket):
                lens = "synthetic-gap" if grey else SUPPORTED
                b, s = pair = Body(), SnapFocusSession("S-AF")
                b.attach(lens, table, input_sequence=1)
                s.observe_lens(lens, table, input_sequence=1)
                model = Oracle("off", False, 0, cleared=False)
                model.mount(1, (300, 1000) if grey else DISTANCES)
                levels = touch, 0, bracket
                for adapter in pair:
                    sample = SafetySnapshot(adapter._mount_session, levels, levels, 0, True, True, True)
                    adapter.observe_safety(sample, sequence=2)
                    adapter.open_setup()
                model.observation(2, touch=touch, bracket=bracket)
                model.open()
                for key in ("RIGHT_KEY", "UP_KEY", "RIGHT_KEY", "OK_KEY"):
                    n = model.clock + 1
                    self.deliver(pair, model, key, n, n, "down")
                    self.deliver(pair, model, key, n + 1, n, "up")
                expected = "unavailable" if grey else "touch_shutter" if touch else "focus_bracketing"
                self.assertEqual((b.status, b.assigned, b.store.record), (expected, True, b""))
                self.assertFalse(b.trace.oracle.attempt or s.controller._target)

    def test_fn1_uses_bin_only_for_valid_empty_sd_selections(self):
        builtin = LensProfile("L", tuple(replace(row, lens_id="L") for row in PROFILES))
        short = builtin.rows[:2]
        good = builtin.rows[3]
        for rows, usable in (((), ()), (short, ()), ((*short, good), (2000,)),
                             ((replace(good, lens_id="other"),), None),
                             ((replace(short[0], nominal_pulse=-1), good), None),
                             ((good, good), None)):
            for has_bin in (True, False):
                with self.subTest(rows=rows, builtin=has_bin):
                    sd = LensProfile("L", rows, 1000 if rows else None, source="SD")
                    table = (builtin, sd) if has_bin else (sd,)
                    self.check_fn1_mount("L", table, usable, has_bin)

    def test_fn1_after_file_selection(self):
        tables = file_tables(LENSES[0])
        for name, inputs in FILES.items():
            key = inputs["identity"].hex()
            if name in REJECTED_FILES:
                usable = None
            elif name in FAR_FILES:
                usable = (5000, None)
            else:
                usable = (2000,) if name in SD_FILES else ()
            for table in (tables[name], tables[name][::-1]):
                with self.subTest(case=name, first=table[0].source if table else None):
                    self.check_fn1_mount(key, table, usable, name not in SD_ONLY_FILES)

    def check_fn1_mount(self, key, table, usable, has_bin):
        b, s = pair = Body(assigned=True), SnapFocusSession("S-AF", assigned=True)
        b.live_strip = s.live_strip = True
        model = Oracle("off", True, 0, strip_mode=True)
        b.attach(key, table, input_sequence=1)
        s.observe_lens(key, table, input_sequence=1)
        model.mount(1, DISTANCES if has_bin else (), sd=usable)
        compare(pair, model, KEYS)
        levels = (0, 0, 0)
        for a in pair:
            self.assertEqual(a.source, model.source)
            sample = SafetySnapshot(a._mount_session, levels, levels, 0, True, True, True)
            a.observe_safety(sample, sequence=2)
        model.observation(2, touch=0, bracket=0)
        clear(pair, 3)
        model.clock, model.cleared = 3, True
        self.deliver(pair, model, FN, 4, 4, "down")
        self.deliver(pair, model, FN, 5, 4, "up")
        expected = "Focusing" if 2000 in model.available else "Unavailable"
        if not model.available:
            expected = "Lens not supported"
        label = "SNAP TEST 2.0 m" if usable else "SNAP 2.0 m"
        for view in (b.display(), s.display(b.trace.now)):
            self.assertEqual((view.label, view.status, view.confirmed), (label, expected, False))

    def test_cold_restore_and_grey_assignment(self):
        for mm, assigned, source in product(DISTANCES, (False, True), ("BIN", "SD")):
            with self.subTest(mm=mm, assigned=assigned, source=source):
                store = DistanceStore()
                store.save(mm)
                saved = store.record
                b = Body(assigned=assigned, store=store)
                s = SnapFocusSession("S-AF", assigned=assigned,
                                     preference={"version": 1, "distance_mm": mm})
                pair = b, s
                rows = tuple(p for p in PROFILES if p.preset_mm != mm)
                table = (replace(LENSES[0], source=source, rows=rows),)
                model = Oracle("off", assigned, 0, cleared=False, saved=(mm,))
                b.attach(SUPPORTED, table, input_sequence=1)
                s.observe_lens(SUPPORTED, table, input_sequence=1)
                allowed = tuple(d for d in DISTANCES if d != mm)
                if source == "SD":
                    model.mount(1, (), sd=allowed)
                else:
                    model.mount(1, allowed)
                compare(pair, model, KEYS)

                def tap(key):
                    n = model.clock + 1
                    self.deliver(pair, model, key, n, n, "down")
                    self.deliver(pair, model, key, n + 1, n, "up")

                # A switch alone cannot clear the cold gate, even for an available row.
                clear(pair, 2)
                model.clock = 2
                tap(FN)
                self.assertEqual(model.status, "unavailable" if assigned else "off")
                for adapter in pair:
                    adapter.open_setup()
                model.open()
                tap("DOWN_KEY")
                for _ in range((DISTANCES.index(mm) - 3) % len(DISTANCES)):
                    tap("RIGHT_KEY")
                tap("DOWN_KEY")
                tap("RIGHT_KEY")
                tap("OK_KEY")
                expected = not assigned if mm == 2000 else assigned
                self.assertEqual((model.assigned, model.distance, store.record), (expected, 2000, saved))
                n = model.clock + 1
                b.attach(SUPPORTED, LENSES, input_sequence=n)
                s.observe_lens(SUPPORTED, LENSES, input_sequence=n, remount=True)
                model.mount(n, DISTANCES)
                compare(pair, model, KEYS)
                self.assertEqual((b.distance, s.distance, store.record), (mm, mm, saved))

    def test_return_shortcuts_to_stock_while_a_restore_is_deferred(self):
        for lens, saved in product((None, "unidentified"), (5000, None)):
            store = DistanceStore()
            store.save(saved)
            original = store.record
            b = Body(assigned=True, store=store)
            s = SnapFocusSession("S-AF", assigned=True, preference={"version": 1, "distance_mm": saved})
            pair = b, s
            model = Oracle("off", True, 0, cleared=False, saved=(saved,))
            b.attach(lens, input_sequence=1)
            s.observe_lens(lens, input_sequence=1)
            if lens is None:
                model.interrupt(1, sleep=False)
            else:
                model.mount(1, ())
            for a in pair:
                a.open_setup()
            model.open()
            for key in ("UP_KEY", "RIGHT_KEY", "OK_KEY", FN, "CUSTOM2_KEY"):
                n = model.clock + 1
                self.deliver(pair, model, key, n, n, "down")
                self.deliver(pair, model, key, n + 1, n, "up")
            self.assertEqual((b.status, b.assigned, b.distance, store.record), ("off", False, 2000, original))
            n = model.clock + 1
            b.attach(SUPPORTED, LENSES, input_sequence=n)
            s.observe_lens(SUPPORTED, LENSES, input_sequence=n)
            model.mount(n, DISTANCES)
            compare(pair, model, KEYS)
            self.assertEqual((b.distance, s.distance), (saved, saved))

    def test_profile_and_safety_inputs_keep_live_press_ownership(self):
        seeds = dict(fixtures(False))
        histories = 0
        for state, source, (touch, bracket, message, pending) in product(
                ("off", "pending", "ready"), ("BIN", "SD"),
                [(1, 0, 0, False), (0, 1, 0, False), (1, 1, 0, False),
                 (2, 0, 0, False), (0, 0, 0, True), *((0, 0, n, False) for n in (2, 57, 58, 59))]):
            b, s = pair = deepcopy(seeds["off"])
            b.assigned = s.assigned = b.live_strip = s.live_strip = True
            rows = LENSES if source == "BIN" else (*LENSES, replace(LENSES[0], source="SD"))
            b.attach(SUPPORTED, rows, input_sequence=3)
            s.observe_lens(SUPPORTED, rows, input_sequence=3, remount=True)
            drained_off(*pair)
            clear(pair, 4)
            model = Oracle("off", True, 4, strip_mode=True, source=source)
            for a in pair:
                self.assertEqual(a.source, model.source)
            if state != "off":
                self.deliver(pair, model, FN, 5, 5, "down")
                self.deliver(pair, model, FN, 6, 5, "up")
                if state == "ready":
                    from traces import ready_path
                    ready_path(b.trace, 100)
                    c = s.controller
                    target = c._target
                    c.complete_a3(target, 0, 7, now=7)
                    stop = c.observe_stop(target, 8, now=8)
                    query = c.activate_query(target, 9, now=9)
                    c.complete_query(query, 0, query.response_copied(10, 4, 100),
                                     now=11, stop=stop, sequence=11)
                    model.status = "ready"
                compare(pair, model, KEYS)
                self.assertEqual(b.display().label, ("SNAP TEST" if source == "SD" else "SNAP") + " 2.0 m")
            self.deliver(pair, model, "CUSTOM2_KEY", 12, 12, "down")
            model.observation(13, touch=touch, bracket=bracket, message=message, pending=pending)
            for a in pair:
                levels = touch, 0, bracket
                sample = SafetySnapshot(a._mount_session, levels, levels, 0, True, not pending, True)
                self.assertFalse(a.observe_safety(sample, sequence=13, generation=13, message=message))
            compare(pair, model, KEYS)
            self.deliver(pair, model, "CUSTOM2_KEY", 14, 12, "up")
            self.deliver(pair, model, FN, 15, 15, "down")
            self.deliver(pair, model, FN, 16, 15, "up")
            if not (pending or message):
                # The idle fixture has just refused Fn1. Other fixtures
                # dismissed the warning while the setting was still on.
                for a in pair:
                    off = (0, 0, 0)
                    sample = SafetySnapshot(a._mount_session, off, off, 0, True, True, True)
                    self.assertFalse(a.observe_safety(sample, sequence=17))
                model.observation(17, touch=0, bracket=0)
                compare(pair, model, KEYS)
                self.assertEqual(model.status, "off")
                clear(pair, 18)
                model.clock, model.cleared = 18, True
                self.deliver(pair, model, FN, 19, 19, "down")
                self.assertEqual(model.status, "pending")
                self.deliver(pair, model, FN, 20, 19, "up")
            histories += 1
        self.assertEqual(histories, 54)

    def test_per_lens_choices_and_swap_while_fn2_is_held(self):
        table = synthetic_lenses()
        lenses = {SUPPORTED: DISTANCES, "synthetic-partial": (1000, 2000, 5000, None),
                  "unidentified": ()}
        seeds = dict(fixtures(False))
        histories = 0
        for lens, allowed in lenses.items():
            for initial in ("pending", "ready"):
                b, s = pair = deepcopy(seeds[initial])
                b.assigned = s.assigned = b.live_strip = s.live_strip = True
                model = Oracle(initial, True, 4, strip_mode=True)
                self.deliver(pair, model, "CUSTOM2_KEY", 5, 5, "down")
                b.attach(lens, table, input_sequence=6)
                s.observe_lens(lens, table, input_sequence=6, remount=True)
                drained_off(*pair)
                model.mount(6, allowed)
                compare(pair, model, KEYS)
                self.assertEqual((model.status, model.picker), ("unavailable", None))
                for n, phase in enumerate(("repeat", "long", "up"), 7):
                    self.deliver(pair, model, "CUSTOM2_KEY", n, 5, phase)
                histories += 1
            for kind, distance in product(("strip", "menu"), DISTANCES):
                with self.subTest(lens=lens, picker=kind, mm=distance):
                    b, s = pair = deepcopy(seeds["off"])
                    b.assigned = s.assigned = b.live_strip = s.live_strip = True
                    model = Oracle("off", True, 2, strip_mode=True)
                    b.attach(lens, table, input_sequence=3)
                    s.observe_lens(lens, table, input_sequence=3, remount=True)
                    drained_off(*pair)
                    model.mount(3, allowed)
                    clear(pair, 4)
                    model.cleared, model.clock, model.blocked = True, 4, None

                    def tap(key):
                        start = model.clock + 1
                        self.deliver(pair, model, key, start, start, "down")
                        self.deliver(pair, model, key, start + 1, start, "up")

                    if kind == "strip":
                        tap(FN)
                        tap("CUSTOM2_KEY")
                    else:
                        b.open_distance_menu()
                        s.open_distance_menu()
                        model.picker = "menu", 2000
                    offset = DISTANCES.index(distance) - 3
                    for _ in range(abs(offset)):
                        tap("LEFT_KEY" if offset < 0 else "RIGHT_KEY")
                    tap("OK_KEY")
                    if kind == "strip" and allowed:
                        self.assertEqual(model.status, "pending")
                        self.assertIn(model.distance, allowed)
                    elif distance not in allowed:
                        self.assertEqual(model.status, "unsupported" if kind == "strip" else "unavailable")
                        self.assertFalse(b.active or s.active or b.trace.oracle.target or s.controller._target)
                    elif kind == "menu":
                        self.assertEqual((model.status, model.distance), ("off", distance))
                    histories += 1
        self.assertEqual(histories, 48)

    def test_navigation_for_every_mask_and_starting_preference(self):
        histories = 0
        for mask in range(128):
            rows = {mm: row for i, (mm, row) in enumerate(PROFILES_BY_MM.items()) if mask & (1 << i)}
            for mm in DISTANCES:
                # A distance accepted before a lens change can be cycled while inactive.
                actions = ["cycle-off"]
                if mm in rows:
                    actions += ["cycle", "LEFT_KEY", "RIGHT_KEY", "MAIN_DIAL"]
                for action in actions:
                    b, s = pair = next(fixtures(False))[1]
                    b.distance = s.distance = mm
                    b.assigned = s.assigned = True
                    b.live_strip = s.live_strip = not action.startswith("cycle")
                    b.attach(SUPPORTED, rows.values(), input_sequence=3)
                    s.observe_lens(SUPPORTED, rows.values(), input_sequence=3, remount=True)
                    drained_off(*pair)
                    clear(pair, 4)
                    model = Oracle("off", True, 4, distance=mm, available=tuple(rows),
                                   strip_mode=b.live_strip)

                    def tap(key):
                        n = model.clock + 1
                        self.deliver(pair, model, key, n, n, "down")
                        self.deliver(pair, model, key, n + 1, n, "up")

                    if action != "cycle-off":
                        tap(FN)
                    if b.live_strip:
                        tap("CUSTOM2_KEY")
                    before = b.trace.record(), s.controller._target, b.store.record
                    if action == "MAIN_DIAL":
                        self.deliver(pair, model, action, model.clock + 1, None, "turn")
                    else:
                        tap(action if b.live_strip else "CUSTOM2_KEY")
                    if model.distance == mm:
                        self.assertEqual((b.trace.record(), s.controller._target, b.store.record), before)
                    else:
                        self.assertIn(model.distance, rows)
                        self.assertEqual(b.store.read(), model.distance)
                    histories += 1
        self.assertEqual(histories, 128 * 7 + 4 * 64 * 7)

    def test_fn2_during_an_ordinary_interruption(self):
        body, session = pair = dict(fixtures(False))["ready"]
        body.assigned = session.assigned = True
        body.manual(body.trace.oracle.session, True, sequence=5)
        session.manual_switch(session.session, 5, True)
        model = Oracle("unavailable", True, 5, cleared=False)
        compare(pair, model, KEYS)
        for n, phase in enumerate(("down", "repeat", "long", "up"), 6):
            self.deliver(pair, model, "CUSTOM2_KEY", n, 6, phase)
            self.assertEqual((model.distance, model.status), (3000, "unavailable"))
        for adapter in pair:
            adapter.open_setup()
        model.open()
        compare(pair, model, KEYS)
        self.deliver(pair, model, "MENU_KEY", 10, 10, "down")
        self.deliver(pair, model, "MENU_KEY", 11, 10, "up")
        self.deliver(pair, model, FN, 12, 12, "down")
        self.deliver(pair, model, FN, 13, 12, "up")
        self.assertEqual(model.status, "off")

    def test_setup_from_unavailable(self):
        exits = ("OK_KEY", "MENU_KEY", FN, "sleep", "lens")
        for released, enable, change, end in product((False, True), (False, True), (False, True), exits):
            with self.subTest(released=released, enable=enable, change=change, end=end):
                body, session = pair = dict(fixtures(False))["ready"]
                body.assigned = session.assigned = True
                body.manual(body.trace.oracle.session, True, sequence=5)
                session.manual_switch(session.session, 5, True)
                if released:
                    clear(pair, 6)
                model = Oracle("unavailable", True, 6 if released else 5, cleared=released)
                compare(pair, model, KEYS)
                for adapter in pair:
                    adapter.open_setup()
                model.open()
                compare(pair, model, KEYS)
                if enable:
                    self.deliver(pair, model, "RIGHT_KEY", 7, 7, "down")
                    self.deliver(pair, model, "RIGHT_KEY", 8, 7, "up")
                if change:
                    self.deliver(pair, model, "DOWN_KEY", 9, 9, "down")
                    self.deliver(pair, model, "DOWN_KEY", 10, 9, "up")
                    self.deliver(pair, model, "MAIN_DIAL", 11, None, "turn")
                self.assertEqual(model.draft[:2], (enable, 3000 if change else 2000))
                if end in ("OK_KEY", "MENU_KEY"):
                    for n, phase in enumerate(("down", "repeat", "long", "up"), 12):
                        self.deliver(pair, model, end, n, 12, phase)
                    continue
                # Fn1 belongs to stock in setup, including after a menu or lens exit.
                self.deliver(pair, model, FN, 12, 12, "down")
                self.assertIsNotNone(model.draft)
                if end == FN:
                    self.deliver(pair, model, "MENU_KEY", 13, 13, "down")
                    self.deliver(pair, model, "MENU_KEY", 14, 13, "up")
                else:
                    sleep = end == "sleep"
                    model.interrupt(13, sleep=sleep)
                    if sleep:
                        self.assertFalse(body.route(SLEEP_REQUEST, sequence=13))
                        session.mode_indication("sleep", input_sequence=13)
                    else:
                        self.assertFalse(body.route(LENS_NOTICES[0], sequence=13))
                        session.key_event(0x16, sequence=13, now=15, deadline=100)
                        self.assertFalse(session.last_consumed)
                    compare(pair, model, KEYS)
                    self.assertIsNone(body.lens)
                    if sleep:
                        self.deliver(pair, model, FN, 15, 12, "up", anomaly=True)
                        continue
                self.deliver(pair, model, FN, 15, 12, "up")
                self.deliver(pair, model, FN, 16, 16, "down")
                self.deliver(pair, model, FN, 17, 16, "up")

    def test_inject_at_every_button_and_turn(self):
        points = faults = releases = 0
        for initial, assigned, setup, base in seeds():
            for word in paths():
                pair = deepcopy(base)
                model = Oracle(initial, assigned, 2 if initial == "off" else 4)
                if setup:
                    model.open()
                compare(pair, model, KEYS)
                for name, seq, gen, phase in word:
                    for bad in mutations(model.clock, seq, gen, phase):
                        branch, prediction = deepcopy((pair, model))
                        with self.subTest(initial=initial, assigned=assigned, setup=setup,
                                          event=(name, seq, gen, phase), bad=bad):
                            self.deliver(branch, prediction, name, *bad, anomaly=True)
                            faults += 1
                            for index, (held, (down, _)) in enumerate(model.live.items()):
                                self.deliver(branch, prediction, held, 40 + index, down, "up", True)
                                releases += 1
                    self.deliver(pair, model, name, seq, gen, phase)
                    points += 1
        self.assertEqual((points, faults, releases), (792, 18048, 18480))

    def test_atomic_notices_ignore_phase_and_keep_the_shutter_press(self):
        notices = ((MF_SWITCH, 0xE7), (MF_SWITCH, 0xE8),
                   (LENS_NOTICES[0], 0x16), (LENS_NOTICES[0], 0x17), (LENS_NOTICES[1], 0x18),
                   CHANGES["MODE_DIAL"])
        for (raw, logical), phase in product(notices, ("down", "repeat", "long", "up", "unknown")):
            with self.subTest(logical=logical, phase=phase):
                body, session = pair = dict(fixtures(False))["ready"]
                self.assertFalse(send(pair, "1ST_RELEASE", 5, 5, focus_neutral=True))
                self.assertFalse(body.route(raw, sequence=6, edge=phase))
                session.key_event(logical, sequence=6, edge=phase, now=11, deadline=100)
                check_adapters(*pair)
                self.assertEqual((body.key_clock, body.locks.fault, body.held), (6, False, {0x2C: False}))
                self.assertFalse(session.last_consumed or body.active or body.trace.oracle.clear)
                self.assertEqual(body.lens is None, raw in LENS_NOTICES)
                self.assertEqual(body.photo_available, raw in LENS_NOTICES or raw == MF_SWITCH)
                self.assertFalse(send(pair, "1ST_RELEASE", 7, 5, "up"))
                self.assertEqual((body.key_clock, body.locks.fault, body.held), (7, False, {}))

    def test_playback_accepts_only_the_mode_notice_and_still_warns_on_c4(self):
        for phase in (None, "down", "repeat", "long", "up", "unknown"):
            with self.subTest(phase=phase):
                body, session = pair = dict(fixtures(False))["ready"]
                self.assertFalse(send(pair, "1ST_RELEASE", 5, 5, focus_neutral=True))
                self.assertFalse(body.route(PLAY_PRESS, sequence=6, edge=phase))
                session.key_event(0x4C, sequence=6, edge=phase, now=11, deadline=100)
                check_adapters(*pair)
                self.assertFalse(session.last_consumed or body.active or body.photo_available)
                expected = (6, False, {0x2C: False}) if phase is None else (5, True, {})
                self.assertEqual((body.key_clock, body.locks.fault, body.held), expected)

    def test_indications_obey_the_same_clock(self):
        for raw, logical in ((MF_SWITCH, 0xE7), (MOVIE_PRESS, 0x50), (PLAY_PRESS, 0x4C),
                             (0x04060000, 0x16), CHANGES["MODE_DIAL"], (SLEEP_REQUEST, None)):
            for bad, phase in product((*BAD, 3, 4), (None, "down")):
                body, session = dict(fixtures(False))["ready"]
                for adapter in (body, session):
                    adapter.open_setup()
                self.assertFalse(body.route(raw, sequence=bad, edge=phase))
                if logical is None:
                    session.mode_indication("sleep", input_sequence=bad)
                else:
                    session.key_event(logical, sequence=bad, edge=phase, now=10, deadline=100)
                check_adapters(body, session)
                self.assertEqual((body.key_clock, body.status, body.draft), (4, "unavailable", None))

    def test_recovery_needs_new_clearance_in_settled_photo_mode(self):
        body, session = pair = dict(fixtures(False))["ready"]
        self.assertFalse(send(pair, "MAIN_DIAL", 4))
        body.observe(Op.DISABLE)
        session.disable()
        body.enter("video")
        session.set_photo(False)
        clear(pair, 5)
        body.enter("photo")
        session.set_photo(True)
        drained_off(*pair)
        clear(pair, 5)
        self.assertEqual(body.status, "unavailable")
        for adapter in pair:
            adapter.open_setup()
            self.assertFalse(adapter.setup_open)
        clear(pair, 6)
        self.assertEqual(body.status, "off")

    def test_no_input_id_wrap_without_proven_drain(self):
        body, session = pair = dict(fixtures(False))["ready"]
        self.assertTrue(send(pair, "UP_KEY", 0xffffffff, 0xffffffff, binding=Binding(9)))
        self.assertFalse(send(pair, "UP_KEY", 1, 0xffffffff, "up"))
        body.enter("sleep", inputs_drained=True)
        session.sleep(inputs_drained=True)
        check_adapters(*pair)
        self.assertEqual((body.key_clock, body.status, body.held), (0, "unavailable", {}))

    def test_assignment_and_setup_changes_do_not_transfer_live_presses(self):
        for initial, assigned, setup, pair in seeds():
            model = Oracle(initial, assigned, 2 if initial == "off" else 4)
            if setup:
                model.open()
            self.deliver(pair, model, FN, 10, 10, "down")
            for adapter in pair:
                adapter.assigned = not assigned
                if not setup:
                    adapter.open_setup()
            model.assigned = not assigned
            if not setup:
                model.open()
            compare(pair, model, KEYS)
            for seq, phase in ((11, "repeat"), (12, "long"), (13, "up")):
                self.deliver(pair, model, FN, seq, 10, phase)

    def test_optional_atomic_generation_cannot_contradict_its_stamp(self):
        for name, gen in product(CHANGES, (0, True, 9, 11)):
            pair = dict(fixtures(False))["ready"]
            self.assertFalse(send(pair, name, 10, gen))
            self.assertEqual((pair[0].status, pair[0].key_clock), ("unavailable", 4))
