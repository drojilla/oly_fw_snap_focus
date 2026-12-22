"""Bounded exploration of raw and logical PEN-F lock inputs without firmware."""

from collections import deque
from copy import deepcopy
from dataclasses import replace
from itertools import product
import unittest

from controls import CHANGES, EVENTS, KEYS, MOVIE_PRESS
from lock_checks import fixtures
from lock_oracle import Assignment, Oracle
from protocol import Op
from readiness.adapter_inputs import NOTICES, check_adapters, exercise_inputs
from traces import ready_path
from workflow import PROFILES, PULSES, SUPPORTED, cycle, tap
from snap_focus_locks import Binding, Decision, Locks

RAW, KEY = KEYS["UP_KEY"]
MOVIE = 0x50
FN1, START = KEYS["CUSTOM_KEY"]
SHORTCUTS = {logical: raw for raw, logical in (KEYS["CUSTOM_KEY"], KEYS["CUSTOM2_KEY"])}
SOURCES = {KEY: RAW, MOVIE: MOVIE_PRESS, **SHORTCUTS}
PROFILES_BY_MM = {p.preset_mm: p for p in PROFILES}
BINDINGS = {
    "hold": Binding(7, profile=0),
    "toggle": Binding(7, profile=0, toggle=True),
    "focus": Binding(9),
    "split": Binding("split"),
    "split-toggle": Binding("split", toggle=True),
    "mixed": Binding("mixed"),
    "profile": Binding(7),
    "action": Binding(33),
    "value": Binding(7, profile=0, value=22),
    "expired": Binding(8, current=False),
    "mode": Binding(7, profile=0, mf=False),
    "exclusive": Binding(9, exclusive=False),
    "override": Binding(33, override=True),
    "denied": Binding(7, profile=2, guard=False),
}
CONFLICT = KEYS["CUSTOM2_KEY"][1]
TIMES = ("fresh", "old", None, 0)
CONTROLS = (("sleep",), ("fn1",), ("confirm",), ("reconcile",), ("advance", 100),
            ("video",), ("mode_pending",), ("photo",))
INPUTS = (
    *product(("down",), (KEY,), TIMES, (*BINDINGS, None)),
    *product(("up",), (KEY,), (*TIMES, "previous"), (True, False)),
    ("up", KEY, "fresh", "alternate-hold"),
    *product(("repeat", "long"), (KEY,), ("fresh", None), ("hold", "profile", "focus")),
    ("down", KEY, "fresh", "hold", "older"), ("down", KEY, "fresh", "focus", "newer"),
    *product(("up",), (KEY,), ("fresh", None), (False,), ("older", "newer", "current", "invalid")),
    *CONTROLS,
)
TWO_KEYS = (
    *product(("down",), (KEY,), ("fresh", None), ("hold", "split")),
    *product(("down",), (MOVIE,), ("fresh", None), ("toggle", "override")),
    *product(("up",), (KEY, MOVIE), ("fresh", "old", "previous", None), (False,)),
    ("long", KEY, "fresh", "hold"), ("repeat", MOVIE, None, "toggle"),
    ("down", KEY, "fresh", "hold", "current"), ("up", KEY, "fresh", "toggle"),
    *product(("up",), (KEY, MOVIE), ("fresh",), (False,), ("older", "newer", "current", "invalid")),
    *CONTROLS,
)
SERVICES = (
    *product(("down",), (MOVIE,), ("fresh",), ("hold", "toggle", "focus", "split", "denied",
                                               "alternate-hold", "alternate-focus", "target-hold"),
             (None,), (0, 1)),
    *product(("up",), (MOVIE,), ("fresh", None), (True,), (None,), (0, 1)),
    *product(("up",), (MOVIE,), ("fresh", "previous", None), (None,)),
    *product(("repeat", "long"), (MOVIE,), ("fresh",), (True,), (None,), (1,)),
    *product(("up",), (MOVIE,), ("fresh",),
             ("hold", "target-hold", "alternate-hold", "alternate-focus", "denied")),
    ("setup",), ("cancel",), *CONTROLS,
)


def assignment(key, name, prior, result):
    context = "ordinary"
    if name is True:
        symbol = prior[1] if prior else Assignment("focus")
        name, context = symbol.kind, symbol.context
    elif not name:
        return None, None
    elif name.startswith(("alternate-", "target-")):
        context, name = name.split("-", 1)
    if name == "outside":
        return Assignment(name, context, result), Binding("other", result=result)
    if name == "navigation" or (name == "override" and key == KEY):
        name, kind = "override", "navigation"
    else:
        kind = name
    binding = Binding(None) if name == "unknown" else BINDINGS[name]
    return Assignment(kind, context, result), replace(binding, context=context, result=result)


def seeded(*, include_error=False):
    for status, (body, session) in fixtures(False):
        if include_error or status in ("off", "pending", "ready"):
            body.assigned = session.assigned = True
            body.manual(body.trace.oracle.session, False, sequence=6)
            session.manual_switch(session.session, 6, False)
            deadline = None if status == "off" else 103
            yield status, (body, session, Oracle(status=status, clock=6, deadline=deadline))


def route(body, session, raw, key, seq, now, binding=None, generation=None):
    args = dict(sequence=seq, now=now, binding=binding, generation=generation)
    consumed = body.route(raw, **args)
    mm = cycle(session.distance, 1) if key == CONFLICT else session.distance
    session.key_event(key, deadline=now + 100, calibration=PROFILES_BY_MM[mm], tolerance=1, **args)
    if consumed != session.last_consumed:
        raise AssertionError(raw, key, seq, consumed, session.last_consumed)
    return consumed


def confirm(body, session, now):
    pulse = PULSES[body.distance]
    ready_path(body.trace, pulse)
    engine = session.controller
    target = engine._target
    seq = target.submitted_sequence
    engine.complete_a3(target, 0, seq + 1, now=now)
    stop = engine.observe_stop(target, seq + 2, now=now)
    query = engine.activate_query(target, seq + 3, now=now)
    sample = query.response_copied(seq + 4, 4, pulse)
    engine.observe_enqueue(query, seq + 5, 0, now=now)
    engine.complete_query(query, 0, sample, now=now, stop=stop, sequence=seq + 6)


class LockSequences(unittest.TestCase):
    def test_movement_orders_keys_only_on_the_shared_input_stream(self):
        for kwargs, expected in (({}, 6), ({"input_sequence": None}, 6), ({"input_sequence": 10}, 10)):
            body, session, _ = dict(seeded())["pending"]
            body.observe(Op.MOVEMENT, seq=8, now=10, **kwargs)
            session.observe_movement(session.controller._target, 8, now=10, **kwargs)
            check_adapters(body, session)
            self.assertEqual(body.key_clock, expected)
            self.assertEqual(route(body, session, FN1, START, 7, 11), expected == 6)
            check_adapters(body, session)

    def test_setup_dials_commit_the_same_selection_and_assignment(self):
        for dial, delta in product(("MAIN_DIAL", "SUB_DIAL"), (-1, 1)):
            body, session, _ = dict(seeded())["off"]
            body.open_setup()
            session.open_setup()
            mm = cycle(2000, delta)
            for name in (dial, "DOWN_KEY", dial, "DOWN_KEY", dial, "OK_KEY"):
                raw, key = CHANGES[name] if name == dial else KEYS[name]
                for up in ((0,) if name == dial else (0, 1)):
                    args = dict(sequence=body.key_clock + 1, now=10, delta=delta)
                    self.assertTrue(body.route(raw + (up << 16), **args))
                    session.key_event(key + up, deadline=110, calibration=PROFILES_BY_MM[mm],
                                      tolerance=1, **args)
                    self.assertTrue(session.last_consumed)
                    check_adapters(body, session)
            self.assertEqual((body.distance, body.assigned, body.status), (mm, False, "pending"))

    def test_every_translated_edge_agrees_on_clock_ownership_and_selection(self):
        pairs = sorted(set(NOTICES) | {(raw, logical) for raw, (logical, _) in EVENTS.items()})
        for status, triple in seeded():
            for pair, setup, stamp in product(pairs, (False, True), (None, 0, 5, 6, 8, True, 2**32)):
                raw, key = pair
                with self.subTest(status=status, logical=key, setup=setup, sequence=stamp):
                    body, session, _ = deepcopy(triple)
                    if setup:
                        body.open_setup()
                        session.open_setup()
                    route(body, session, raw, key, stamp, 10)
                    self.assertEqual(body.key_clock, 8 if stamp == 8 else 6)
                    check_adapters(body, session)

    def test_dial_eight_blocks_reordered_fn1_seven_for_both_adapters(self):
        for status, triple in seeded():
            for name, setup in product(("MAIN_DIAL", "SUB_DIAL"), (True, False)):
                with self.subTest(status=status, dial=name, setup=setup):
                    body, session, _ = deepcopy(triple)
                    if setup:
                        body.open_setup()
                        session.open_setup()
                    raw, key = CHANGES[name]
                    self.assertEqual(body.route(raw, sequence=8), setup)
                    session.key_event(key, now=10, deadline=110, sequence=8)
                    if setup:
                        route(body, session, *KEYS["MENU_KEY"], None, 10)
                    self.assertFalse(route(body, session, FN1, START, 7, 11))
                    self.assertEqual((body.key_clock, session._key_clock), (8, 8))
                    self.assertEqual((body.status, session.controller.state(11)), (status, status))
                    self.assertIs(body.held[START], False)
                    self.assertIs(session._held[START], False)
                    check_adapters(body, session)

    def test_active_outside_photo_cannot_miss_a_possible_focus_press(self):
        for status, triple in seeded(include_error=True):
            if status == "off":
                continue
            for name, stamp in product(("focus", "mixed", "split", "profile"), (None, 5, 7)):
                with self.subTest(status=status, binding=name, sequence=stamp):
                    body, session, model = deepcopy(triple)
                    # Inject a context loss before the normal withdrawal runs.
                    body.context = model.context = "video"
                    session.photo = False
                    expected = model.edge(0x94, Assignment(name), "down", stamp, None)
                    if expected[3]:
                        model.withdraw()
                    for adapter in (body, session):
                        self.assertTrue(adapter.active)
                        self.assertFalse(adapter.photo_available or adapter.setup_open)
                        decision = adapter.lock_edge(0x94, BINDINGS[name], sequence=stamp)
                        self.assertEqual(decision, expected)
                        self.assertTrue(decision.withdraw)
                        self.assertFalse(adapter.active)
                        self.assertEqual(adapter.locks.focus_keys, {0x94})
                    self.assertEqual(model.blocked, {0x94})
                    self.assertTrue(model.pending and body.trace.oracle.focus_pending)
                    self.assertEqual(model.status, body.status)
                    check_adapters(body, session)

    def test_setup_rejects_unordered_dials_without_passing_them_to_stock(self):
        for status, triple in seeded():
            for name, delta, stamp in product(("MAIN_DIAL", "SUB_DIAL"), (-1, 1),
                                              (None, 0, 5, 6, True, 2**32)):
                with self.subTest(status=status, name=name, delta=delta, stamp=stamp):
                    body, session, _ = deepcopy(triple)
                    for adapter in (body, session):
                        adapter.open_setup()
                    raw, logical = CHANGES[name]
                    draft, trace = replace(body.draft), body.trace.record()
                    self.assertTrue(body.route(raw, delta=delta, sequence=stamp))
                    self.assertIsNone(session.key_event(logical, now=10, deadline=110, sequence=stamp))
                    self.assertEqual((body.draft, body.trace.record()), (draft, trace))
                    self.assertTrue(session.setup_open)
                    self.assertEqual((body.key_clock, session._key_clock), (6, 6))
                    self.assertTrue(body.route(raw, delta=delta, sequence=7))
                    session.key_event(logical, now=11, deadline=111, sequence=7, delta=delta)
                    check_adapters(body, session)
                    self.assertNotEqual(body.draft.enabled, draft.enabled)

    def test_setup_afl_held_before_numbered_ok_blocks_first_selection(self):
        body, session, _ = dict(seeded())["off"]
        for adapter in (body, session):
            adapter.open_setup()
        raw, key = KEYS["RIGHT_KEY"]
        route(body, session, raw, key, 7, 7)
        route(body, session, raw + 0x10000, key + 1, 8, 8)
        check_adapters(body, session)
        self.assertTrue(body.draft.enabled)
        for adapter in (body, session):
            adapter.lock_edge(0x94, Binding(9), sequence=9)
        route(body, session, *KEYS["OK_KEY"], 10, 11)
        self.assertFalse(body.active or session.active)
        self.assertTrue(body.trace.oracle.focus_pending and session.controller.focus_pending)
        for adapter in (body, session):
            self.assertFalse(adapter.setup_open)
            self.assertEqual(adapter.locks.focus_keys, {0x94})

    def test_unsequenced_ok_leaves_release_seven_for_both_adapters(self):
        body, session, _ = dict(seeded())["ready"]
        raw, key = KEYS["OK_KEY"]
        body.open_setup()
        session.open_setup()
        self.assertTrue(route(body, session, raw, key, None, 10))
        self.assertFalse(body.setup_open or session.setup_open)
        self.assertEqual((body.held, session._held), ({key: True},) * 2)
        self.assertTrue(route(body, session, raw + 0x10000, key + 1, 7, 11))
        self.assertEqual((body.held, session._held), ({}, {}))

    def test_setup_afl_press_cannot_reach_stock_with_ready_still_visible(self):
        for adapter in dict(fixtures(False))["ready"]:
            with self.subTest(adapter=type(adapter).__name__):
                adapter.bind_lock(0x94, Binding(9))
                adapter.open_setup()
                decision = adapter.lock_edge(0x94, Binding(9), sequence=20)
                self.assertTrue(decision.consumed or decision.withdraw)
                if not decision.consumed:
                    self.assertFalse(adapter.active)
                    self.assertEqual(adapter.locks.focus_keys, {0x94})

    def test_generated_setup_focus_routes_and_next_real_id(self):
        for status, triple in seeded(include_error=True):
            for key, name, stamp in product((0x94, MOVIE, START),
                                            ("focus", "mixed", "split", "profile"), ("fresh", None)):
                with self.subTest(status=status, key=key, binding=name, timing=stamp):
                    body, session, model = deepcopy(triple)
                    for event in (("assign", False), ("bind", key, name), ("setup",),
                                  ("down", key, stamp, name), ("up", key, "fresh", name)):
                        self.step(body, session, model, event)
                    self.assertFalse(body.active or session.active)
                    self.assertTrue(model.pending)
                    self.assertEqual(model.blocked, {key})
                    self.assertEqual(model.clock, 8 if stamp else 7)
                    exercise_inputs(body, session)

    def test_generated_unsequenced_menu_edges_leave_next_number_available(self):
        for status, triple in seeded():
            for name, down, up in product(("UP_KEY", "OK_KEY", "MENU_KEY"),
                                           (None, "fresh"), (None, "fresh")):
                with self.subTest(status=status, key=name, down=down, up=up):
                    body, session, model = deepcopy(triple)
                    for event in (("setup",), ("menu", name, False, down), ("menu", name, True, up),
                                  ("setup",), ("menu", name, False, "fresh"),
                                  ("menu", name, True, "fresh")):
                        self.step(body, session, model, event)
                    self.assertFalse(body.held or session._held)
                    exercise_inputs(body, session)

    def test_stale_setup_navigation_cannot_escape_to_afl(self):
        body, session, _ = dict(seeded())["ready"]
        for adapter in (body, session):
            adapter.bind_lock(KEY, Binding(9))
            adapter.open_setup()
        for stamp in (6, 0, 5):
            self.assertTrue(route(body, session, RAW, KEY, stamp, 10))
            self.assertEqual(body.draft.row, 0)
            self.assertEqual((body.held, session._held), ({KEY: True},) * 2)
            self.assertTrue(route(body, session, RAW + 0x10000, KEY + 1, stamp, 10))
            self.assertFalse(body.held or session._held)

    def test_duplicate_up_after_repress_preserves_snap_and_exposure_owners(self):
        for profile in (2, 0):
            focus = profile == 2
            binding = Binding(7, profile=profile)
            for adapter in dict(fixtures(False))["ready"]:
                with self.subTest(adapter=type(adapter).__name__, profile=profile):
                    def edge(op, seq):
                        return adapter.lock_edge(0x94, binding, edge=op, sequence=seq)

                    down = Decision(True, notice="focus") if focus else Decision(False, ("AEL1",))
                    up = Decision(True) if focus else Decision(False, ("AEL0",))
                    self.assertEqual(edge("down", 10), down)
                    self.assertEqual(edge("up", 11), up)
                    self.assertEqual(edge("down", 12), down)
                    self.assertEqual(edge("up", 11), Decision(focus))
                    self.assertIn(0x94, adapter.locks.held)
                    self.assertEqual(adapter.locks.held[0x94].generation, 12)
                    self.assertIs(adapter.locks.latched, not focus)
                    self.assertEqual(edge("up", 13), up)
                    self.assertTrue(adapter.active)
                    self.assertFalse(adapter.locks.held or adapter.locks.conflicting)

    def test_setup_arrow_rearms_with_a_residual_stock_warning(self):
        body, _ = next(fixtures(False))[1]
        body.bind_lock(KEY, BINDINGS["focus"])
        self.assertFalse(body.route(RAW, sequence=10))
        body.manual(body.trace.oracle.session, False, sequence=12)
        self.assertFalse(body.route(RAW + 0x10000, sequence=11))
        self.assertEqual(body.locks.focus_keys, {KEY})
        body.open_setup()
        for row in (2, 1):
            tap(body, "UP_KEY")
            self.assertEqual(body.draft.row, row)
            self.assertNotIn(KEY, body.held)
        tap(body, "MENU_KEY")
        self.assertEqual(body.locks.focus_keys, {KEY})
        self.assertFalse(body.route(RAW, sequence=20))
        self.assertEqual(body.locks.history[-1].calls, ("AFL1",))
        self.assertFalse(body.route(RAW + 0x10000, sequence=21))
        self.assertEqual(body.locks.history[-1].calls, ("AFL0",))

    def test_orphan_up_after_unbinding_cannot_clear_stock_warning(self):
        for adapter in next(fixtures(False))[1]:
            with self.subTest(adapter=type(adapter).__name__):
                adapter.bind_lock(0x94, Binding(9))
                adapter.lock_edge(0x94, Binding(9), sequence=10)
                adapter.lock_edge(0x94, None, sequence=None, edge="up")
                adapter.bind_lock(0x94, None)
                self.assertEqual(adapter.lock_edge(0x94, None, sequence=11, edge="up"), Decision())
                adapter.reconcile_focus()
                self.assertEqual(adapter.locks.focus_keys, {0x94})

    def test_generated_repress_and_late_release(self):
        for key, name, timing in product((KEY, MOVIE, 0x94), ("focus", "hold", "split"),
                                         ("previous", "old")):
            with self.subTest(key=key, name=name, timing=timing):
                body, session, model = dict(seeded())["ready"]
                for event in (("down", key, "fresh", name), ("up", key, "fresh", None),
                              ("down", key, "fresh", name), ("up", key, timing, None)):
                    self.step(body, session, model, event)
                self.assertIn(key, model.keys)
                self.step(body, session, model, ("up", key, "fresh", None))
                self.assertFalse(model.keys or model.exposure)
                self.assertEqual(body.status, "ready")
                exercise_inputs(body, session)

    def test_generated_unbound_orphan_requires_a_new_stock_pair(self):
        for key, timing in product((*SOURCES, 0x94), (None, "tied")):
            with self.subTest(key=key, timing=timing):
                body, session, model = dict(seeded())["off"]
                for event in (("assign", False), ("bind", key, "focus"),
                              ("down", key, "fresh", "focus"), ("up", key, timing, None),
                              ("bind", key, None), ("up", key, "fresh", None), ("reconcile",)):
                    self.step(body, session, model, event)
                self.assertEqual(model.blocked, {key})
                self.assertTrue(model.pending)
                for event in (("down", key, "fresh", "hold"), ("up", key, "fresh", None),
                              ("reconcile",), ("assign", True), ("fn1",), ("confirm",)):
                    self.step(body, session, model, event)
                self.assertEqual(body.status, "ready")
                exercise_inputs(body, session)

    def test_generated_setup_arrow_release_before_and_after_cancel(self):
        for timing, close_held in product((None, "tied"), (True, False)):
            with self.subTest(timing=timing, close_held=close_held):
                body, session, model = dict(seeded())["off"]
                path = [("bind", KEY, "focus"), ("down", KEY, "fresh", None),
                        ("up", KEY, timing, None), ("setup",), ("arrow", False),
                        ("arrow", True), ("arrow", False)]
                release = [("arrow", True), ("cancel",)]
                path += release[::-1] if close_held else release
                path.append(("reconcile",))
                for event in path:
                    self.step(body, session, model, event)
                self.assertEqual(model.blocked, {KEY})
                self.assertTrue(model.pending)
                for event in (("down", KEY, "fresh", None), ("up", KEY, "fresh", None),
                              ("reconcile",), ("fn1",), ("confirm",)):
                    self.step(body, session, model, event)
                self.assertEqual(body.status, "ready")
                exercise_inputs(body, session)

    def test_nonphoto_press_released_in_photo_cannot_clear_stock_warning(self):
        for key, context, binding in product(SOURCES, ("video", "mode_pending"), ("hold", None)):
            with self.subTest(key=key, context=context, binding=binding):
                body, session = next(fixtures(False))[1]
                raw = SOURCES[key]
                route(body, session, raw, key, 10, 10, BINDINGS["focus"])
                route(body, session, raw + 0x10000, key + 1, None, 11)
                if context == "video":
                    body.enter("video")
                    session.set_photo(False)
                else:
                    body.observe(Op.MODE_DIAL)
                    session.mode_indication("mode_dial")
                self.assertFalse(route(body, session, raw, key, 12, 12, BINDINGS.get(binding)))
                body.enter("photo")
                session.set_photo(True)
                self.assertFalse(route(body, session, raw + 0x10000, key + 1, 13, 13))
                for adapter in (body, session):
                    adapter.reconcile_focus()
                    self.assertEqual(adapter.locks.focus_keys, {key})
                    self.assertFalse(adapter.locks.held)
                    self.assertEqual(adapter.locks.history[-1], Decision())
                self.assertTrue(body.trace.oracle.focus_pending and session.controller.focus_pending)

    def test_setup_orphan_release_keeps_stock_warning_until_photo_recovery(self):
        for key in SOURCES:
            with self.subTest(key=key):
                body, session, model = dict(seeded())["off"]
                for event in (("assign", False), ("down", key, "fresh", "focus"),
                              ("up", key, None, None), ("setup",), ("up", key, "fresh", None),
                              ("reconcile",), ("cancel",)):
                    self.step(body, session, model, event)
                self.assertEqual(model.blocked, {key})
                self.assertTrue(model.pending)
                for event in (("down", key, "fresh", "focus"), ("up", key, "fresh", None),
                              ("reconcile",), ("assign", True), ("fn1",), ("confirm",)):
                    self.step(body, session, model, event)
                self.assertEqual(body.status, "ready")

    def test_alternate_up_without_press_preserves_stock_afl_warning(self):
        for profile in (0, 1):
            body, session = next(fixtures(False))[1]
            for adapter in (body, session):
                adapter.lock_edge(MOVIE, Binding(9), sequence=10)
                adapter.lock_edge(MOVIE, None, sequence=None, edge="up")
                self.assertFalse(adapter.locks.held)
                alternate = Binding(7, profile=profile, context="alternate")
                self.assertEqual(adapter.lock_edge(MOVIE, alternate, sequence=20, edge="up"),
                                 Decision())
                adapter.reconcile_focus()
                self.assertEqual(adapter.locks.focus_keys, {MOVIE})
            self.assertTrue(body.trace.oracle.focus_pending and session.controller.focus_pending)

    def test_registered_fn_lock_can_be_reassigned_in_setup_after_release(self):
        body, session = next(fixtures(False))[1]
        for adapter in (body, session):
            adapter.bind_lock(START, Binding(9))
        self.assertFalse(route(body, session, FN1, START, 10, 10))
        for adapter in (body, session):
            with self.assertRaises(ValueError):
                adapter.bind_lock(START, None)
            with self.assertRaises(ValueError):
                adapter.assigned = True
        self.assertFalse(route(body, session, FN1 + 0x10000, START + 1, 11, 11))
        for adapter in (body, session):
            with self.assertRaises(ValueError):
                adapter.assigned = True
            adapter.bind_lock(START, None)
            self.assertEqual([edge.calls for edge in adapter.locks.history], [("AFL1",), ("AFL0",)])
        body.open_setup()
        body.draft.assigned = True
        tap(body, "OK_KEY")
        session.assigned = True
        self.assertTrue(body.assigned)
        self.assertTrue(body.trace.oracle.focus_pending and session.controller.focus_pending)
        for adapter in (body, session):
            adapter.reconcile_focus()
        body.manual(body.trace.oracle.session, False, sequence=20)
        session.manual_switch(session.session, 20, False)
        self.assertTrue(route(body, session, FN1, START, 21, 21))
        confirm(body, session, 22)
        self.assertEqual((body.status, session.controller.state(22)), ("ready", "ready"))

    def test_generated_registered_shortcut_recovery(self):
        for key, first_up, sleep in product(SHORTCUTS, (None, "old", "fresh"), (False, True)):
            with self.subTest(key=key, first_up=first_up, sleep=sleep):
                body, session, model = dict(seeded())["off"]
                path = [("assign", False), ("bind", key, "focus"),
                        ("down", key, "fresh", None), ("up", key, first_up, None)]
                if sleep:
                    path.append(("sleep",))
                else:
                    if first_up == "old":
                        path.append(("up", key, "fresh", None))
                    path += [("bind", key, None), ("assign", True), ("reconcile",),
                             ("assign", False), ("bind", key, "focus"),
                             ("down", key, "fresh", None), ("up", key, "fresh", None)]
                path += [("bind", key, None), ("assign", True), ("reconcile",),
                         ("fn1",), ("confirm",)]
                for event in path:
                    model = self.step(body, session, model, event)
                self.assertEqual(body.status, "ready")
                exercise_inputs(body, session)

    def test_generated_nonphoto_fn_tap_cannot_release_photo_warning(self):
        for key, context, assigned in product(SHORTCUTS, ("video", "mode_pending", "setup"), (True, False)):
            with self.subTest(key=key, context=context, assigned=assigned):
                body, session, model = dict(seeded())["off"]
                for event in (("assign", False), ("down", key, "fresh", "focus"),
                              ("up", key, None, None), ("assign", assigned), (context,),
                              ("fn", key, False, "fresh"), ("fn", key, True, "fresh"),
                              ("photo",), ("reconcile",)):
                    self.step(body, session, model, event)
                self.assertEqual(model.blocked, {key})
                self.assertTrue(model.pending)
                for event in (("assign", False), ("down", key, "fresh", "focus"),
                              ("up", key, "fresh", None), ("assign", True), ("reconcile",),
                              ("fn1",), ("confirm",)):
                    self.step(body, session, model, event)
                self.assertEqual(body.status, "ready")
                exercise_inputs(body, session)

    def test_snap_release_after_unordered_stock_afl_up(self):
        body, session = next(fixtures(False))[1]
        for adapter in (body, session):
            adapter.lock_edge(START, Binding(9), sequence=10)
            adapter.lock_edge(START, None, sequence=None, edge="up")
            self.assertEqual(adapter.locks.focus_keys, {START})
            self.assertFalse(adapter.locks.held)
            adapter.assigned = True
        self.assertTrue(route(body, session, FN1, START, 20, 20))
        self.assertTrue(route(body, session, FN1 + 0x10000, START + 1, 21, 21))
        self.assertFalse(body.held or session._held)
        self.assertEqual((body.status, session.notice), ("unavailable", "unavailable"))
        self.assertTrue(body.trace.oracle.focus_pending and session.controller.focus_pending)
        for adapter in (body, session):
            self.assertEqual(adapter.locks.focus_keys, {START})
            self.assertEqual(len(adapter.locks.history), 2)

    def test_snap_press_cannot_authorize_focus_after_unordered_stock_afl_up(self):
        body, session = next(fixtures(False))[1]

        def tap_fn1(seq):
            self.assertTrue(route(body, session, FN1, START, seq, seq))
            self.assertTrue(route(body, session, FN1 + 0x10000, START + 1, seq + 1, seq + 1))

        self.assertFalse(route(body, session, FN1, START, 10, 10, Binding(9)))
        self.assertFalse(route(body, session, FN1 + 0x10000, START + 1, None, 11))
        for adapter in (body, session):
            self.assertEqual(adapter.locks.history, [Decision(False, ("AFL1",), withdraw=True),
                                                     Decision(withdraw=True)])
            adapter.assigned = True
        self.assertTrue(route(body, session, FN1, START, 20, 20))
        for adapter in (body, session):
            adapter.reconcile_focus()
        self.assertTrue(route(body, session, FN1 + 0x10000, START + 1, 21, 21))
        body.manual(body.trace.oracle.session, False, sequence=22)
        session.manual_switch(session.session, 22, False)
        # Dismiss Unavailable, then try a separate activation.
        tap_fn1(23)
        self.assertEqual((body.status, session.notice), ("off", None))
        tap_fn1(25)
        self.assertEqual((body.status, session.notice), ("unavailable", "unavailable"))
        self.assertTrue(body.trace.oracle.focus_pending and session.controller.focus_pending)
        self.assertFalse(body.active or session.active)
        self.assertIsNone(body.trace.oracle.target)
        self.assertIsNone(session.controller._target)

        # Returning the key to stock and pressing it cannot count as a release.
        body.assigned = session.assigned = False
        self.assertFalse(route(body, session, FN1, START, 27, 27, BINDINGS["hold"]))
        for adapter in (body, session):
            adapter.reconcile_focus()
            self.assertEqual(adapter.locks.focus_keys, {START})
        self.assertFalse(route(body, session, FN1 + 0x10000, START + 1, 28, 28))
        self.assertTrue(body.trace.oracle.focus_pending and session.controller.focus_pending)
        for adapter in (body, session):
            self.assertFalse(adapter.locks.conflicting)
            adapter.reconcile_focus()
            adapter.assigned = True
        body.manual(body.trace.oracle.session, False, sequence=29)
        session.manual_switch(session.session, 29, False)
        tap_fn1(30)
        tap_fn1(32)
        self.assertEqual((body.status, session.controller.state(33)), ("pending", "pending"))

    def test_consumed_lock_release_preserves_warning_from_rebind(self):
        for kind in ("focus", "split"):
            body, session, model = dict(seeded())["ready"]
            self.step(body, session, model, ("down", KEY, "fresh", kind))
            self.assertEqual(model.keys[KEY][2], "snap")
            for adapter in (body, session):
                adapter.bind_lock(KEY, BINDINGS[kind])
                self.assertTrue(adapter.locks.conflicting)
            model.blocked.add(KEY)
            model.bindings[KEY] = Assignment(kind)
            model.withdraw()
            self.step(body, session, model, ("up", KEY, "fresh", None))
            self.assertEqual(model.blocked, {KEY})
            self.assertFalse(model.keys)
            self.assertIs(model.exposure, False)

    def test_missing_snap_release_rearms_without_borrowing_next_sequence(self):
        for raw, key in (KEYS["CUSTOM_KEY"], KEYS["CUSTOM2_KEY"]):
            with self.subTest(key=key):
                body, session = next(fixtures(False))[1]
                body.assigned = session.assigned = True
                self.assertTrue(route(body, session, raw, key, 10, 10))
                self.assertTrue(route(body, session, raw + 0x10000, key + 1, None, 11))
                self.assertEqual((body.held, session._held), ({}, {}))
                self.assertEqual((body.key_clock, session._key_clock), (10, 10))
                self.assertTrue(route(body, session, raw, key, 11, 12))
                self.assertFalse(body.active or session.active)
                distance = 2000 if key == START else 3500
                self.assertEqual((body.distance, session.distance), (distance, distance))

    def test_assignment_requires_a_free_key_but_does_not_clear_a_warning(self):
        body, session = next(fixtures(False))[1]
        for adapter in (body, session):
            adapter.lock_edge(START, Binding(9), sequence=10)
            with self.assertRaises(ValueError):
                adapter.assigned = True
        body.open_setup()
        body.draft.assigned = True
        tap(body, "OK_KEY")
        self.assertFalse(body.assigned)
        for adapter in (body, session):
            adapter.lock_edge(START, None, sequence=None, edge="up")
        body.open_setup()
        body.draft.assigned = True
        tap(body, "OK_KEY")
        session.assigned = True
        self.assertTrue(body.assigned)
        for adapter in (body, session):
            adapter.reconcile_focus()
            self.assertEqual(adapter.locks.focus_keys, {START})
        # A press of the other shortcut cannot retire the warning.
        self.assertTrue(route(body, session, SHORTCUTS[CONFLICT], CONFLICT, 20, 20))
        self.assertTrue(body.trace.oracle.focus_pending and session.controller.focus_pending)
        self.assertTrue(body.locks.conflicting and session.locks.conflicting)

    def test_input_reset_needs_drained_sleep_and_new_focus_evidence(self):
        for limit, drained in product((1234, 0xFFFFFFFF), (False, 1, True)):
            with self.subTest(limit=limit, drained=repr(drained)):
                body, session = dict(seeded())["ready"][:2]
                old_mount = body.trace.oracle.session, session.session
                self.assertTrue(route(body, session, FN1, START, limit - 1, 10))
                self.assertTrue(route(body, session, FN1 + 0x10000, START + 1, limit, 11))
                self.assertFalse(route(body, session, FN1, START, 1 << 32, 12))
                for adapter in (body, session):
                    self.assertEqual(adapter.lock_edge(KEY, Binding(9), sequence=1),
                                     Decision(withdraw=True))
                trace_clock = body.trace.oracle.last_seq
                body.enter("sleep", inputs_drained=drained)
                session.sleep(inputs_drained=drained)
                self.assertFalse(body.last_edge or session._key_sequences)
                expected = 0 if drained is True else limit
                self.assertEqual((body.key_clock, session._key_clock), (expected, expected))
                body.enter("photo")
                session.set_photo(True)
                mount = body.attach(SUPPORTED, PROFILES), session.observe_lens(SUPPORTED)
                for old, new in zip(old_mount, mount):
                    self.assertNotEqual(old, new)
                self.assertGreater(body.trace.oracle.last_seq, trace_clock)
                self.assertTrue(body.trace.oracle.focus_pending and session.controller.focus_pending)
                body.manual(mount[0], False, sequence=1)
                session.manual_switch(mount[1], 1, False)
                if drained is not True:
                    self.assertFalse(route(body, session, FN1, START, 2, 15))
                    self.assertFalse(body.active or session.active)
                    continue
                for adapter in (body, session):
                    self.assertEqual(adapter.lock_edge(KEY, Binding(7, profile=0), sequence=2).calls,
                                     ("AEL1",))
                    self.assertEqual(adapter.lock_edge(KEY, None, sequence=3, edge="up").calls,
                                     ("AEL0",))
                    adapter.reconcile_focus()
                self.assertTrue(route(body, session, FN1, START, 4, 15))
                self.assertEqual((body.status, session.notice), ("unavailable", "unavailable"))
                self.assertTrue(route(body, session, FN1 + 0x10000, START + 1, 5, 16))
                body.manual(mount[0], False, sequence=6)
                session.manual_switch(mount[1], 6, False)
                self.assertTrue(route(body, session, FN1, START, 7, 17))
                self.assertTrue(route(body, session, FN1 + 0x10000, START + 1, 8, 18))
                self.assertTrue(route(body, session, FN1, START, 9, 19))
                self.assertTrue(body.active and session.active)
                confirm(body, session, 20)
                self.assertEqual((body.status, session.controller.state(20)), ("ready", "ready"))

    def test_delayed_release_cannot_predict_the_original_service(self):
        for kind, owned in (("hold", False), ("split", True)):
            body, session = dict(fixtures(False))["ready"]
            clock = max(body.key_clock, session._key_clock)
            self.assertEqual(route(body, session, RAW, KEY, clock + 1, 10, BINDINGS[kind]), owned)
            body.manual(body.trace.oracle.session, False, sequence=clock + 3)
            session.manual_switch(session.session, clock + 3, False)
            self.assertFalse(route(body, session, RAW + 0x10000, KEY + 1, clock + 2, 12))
            for adapter in (body, session):
                self.assertEqual(adapter.locks.history[-1], Decision(withdraw=owned))
                self.assertIsNone(adapter.locks.latched)
                self.assertFalse(adapter.locks.held)

    def test_unassigned_fn_cannot_hide_a_later_stock_press(self):
        for missing in (None, 0):
            for raw, key in (KEYS["CUSTOM_KEY"], KEYS["CUSTOM2_KEY"]):
                body, session = next(fixtures(False))[1]
                self.assertFalse(route(body, session, raw, key, 5, 10))
                self.assertFalse(route(body, session, raw + 0x10000, key + 1, missing, 11))
                self.assertFalse(body.held or session._held)
                self.assertFalse(route(body, session, raw, key, missing, 12, Binding(9)))
                self.assertFalse(route(body, session, raw + 0x10000, key + 1, 6, 13))
                for adapter in (body, session):
                    self.assertEqual(adapter.locks.history,
                                     [Decision(withdraw=True), Decision()])
                body.start()
                self.assertEqual(body.status, "unavailable")

    def test_toggle_needs_fresh_evidence_after_lost_order(self):
        for bad in (None, 0, 1, 4):
            body, session = next(fixtures(False))[1]
            toggle = BINDINGS["toggle"]
            for seq, up, expected in ((3, 4, ("AEL1",)), (bad, None, ()), (5, 6, ())):
                self.assertFalse(route(body, session, RAW, KEY, seq, 10, toggle))
                self.assertFalse(route(body, session, RAW + 0x10000, KEY + 1, up, 11))
                for adapter in (body, session):
                    down, release = adapter.locks.history[-2:]
                    self.assertEqual(down, Decision(False, expected))
                    self.assertEqual(release, Decision())
                    self.assertIs(adapter.locks.latched, True if expected else None)
            for adapter in (body, session):
                # Inject the same stock level observation as the assignment matrix.
                adapter.locks.latched = True
            self.assertFalse(route(body, session, RAW, KEY, 7, 12, toggle))
            for adapter in (body, session):
                self.assertEqual(adapter.locks.history[-1].calls, ("AEL0",))

    def test_override_and_unknown_ael_recover_without_sleep(self):
        body, session = next(fixtures(False))[1]
        for adapter in (body, session):
            adapter.assigned = True
            adapter.lock_edge(0x68, BINDINGS["override"], sequence=3)
            self.assertTrue(adapter.locks.conflicting)
            adapter.lock_edge(0x68, None, sequence=4, edge="up")
            self.assertIsNone(adapter.locks.latched)
            adapter.lock_edge(KEY, BINDINGS["toggle"], sequence=None)
            self.assertIsNone(adapter.locks.latched)
            self.assertFalse(adapter.locks.conflicting)
            adapter.reconcile_focus()
        body.manual(body.trace.oracle.session, False, sequence=5)
        session.manual_switch(session.session, 5, False)
        route(body, session, FN1, START, 6, 10)
        route(body, session, FN1 + 0x10000, START + 1, 7, 10)
        self.assertTrue(body.active and session.active)
        confirm(body, session, 11)
        for adapter in (body, session):
            self.assertEqual(adapter.lock_edge(KEY, None, sequence=8, edge="up"), Decision())
            self.assertEqual(adapter.lock_edge(KEY, BINDINGS["toggle"], sequence=9),
                             Decision(True, withdraw=True))
            self.assertFalse(adapter.active or adapter.locks.conflicting)
            adapter.reconcile_focus()
            self.assertEqual(adapter.lock_edge(MOVIE, BINDINGS["hold"], sequence=10).calls, ("AEL1",))
            self.assertIs(adapter.locks.latched, True)
            self.assertEqual(adapter.lock_edge(MOVIE, None, edge="up", sequence=11).calls, ("AEL0",))
            self.assertIs(adapter.locks.latched, False)

    def test_two_key_slot_matches_native_controls(self):
        for other in (BINDINGS["hold"], BINDINGS["toggle"], Binding(8)):
            for adapter in next(fixtures(False))[1]:
                hold = BINDINGS["hold"]
                self.assertEqual(adapter.lock_edge(0xFC, hold, sequence=3), Decision(False, ("AEL1",)))
                second = adapter.lock_edge(0x5C, other, sequence=4)
                self.assertEqual(second, Decision(False, ("AEL1",) if other == hold else ()))
                self.assertEqual(adapter.lock_edge(0xFC, hold, edge="up", sequence=5), Decision())
                up = adapter.lock_edge(0x5C, other, edge="up", sequence=6)
                self.assertEqual(up, Decision(False, ("AEL0",) if other == hold else ()))
                self.assertFalse(adapter.locks.conflicting or adapter.locks.held)
                self.assertIs(adapter.locks.latched, False if other == hold else None)

    def test_shortcut_conflict_marks_only_possible_effects(self):
        for kind in ("hold", "focus"):
            body, session = next(fixtures(False))[1]
            for adapter in (body, session):
                adapter.assigned = True
                down = adapter.lock_edge(START, BINDINGS[kind], sequence=3)
                self.assertEqual(down, Decision(withdraw=kind == "focus"))
                self.assertEqual(adapter.locks.conflicting, kind == "focus")
                self.assertIs(adapter.locks.latched, None if kind == "hold" else False)
                adapter.assigned = False
                self.assertEqual(adapter.lock_edge(START, None, edge="up", sequence=4), Decision())
                adapter.reconcile_focus()
            self.assertFalse(body.trace.oracle.focus_pending or session.controller.focus_pending)

    def test_fixed_hold_contradiction_rejects_movie_toggle(self):
        for kind, gen in (("hold", 4), ("toggle", 5)):
            locks, model = Locks(), Oracle(status="ready")
            adapters = dict(fixtures(False))["ready"]
            for key, action, op, seq, generation in (
                    (0xFC, "hold", "down", 5, 5), (0xFC, kind, "up", 6, gen),
                    (MOVIE, "toggle", "down", 7, None)):
                binding = BINDINGS["hold"] if action == "hold" else Binding(8)
                args = dict(edge=op, sequence=seq, generation=generation)
                result = locks.edge(key, binding, clock=seq-1, active=True, status="ready",
                                    session=1, ui_ms=0, conflict=False, **args)
                model.clock = seq - 1
                self.assertEqual(result, model.edge(key, Assignment(action), op, seq, generation))
                for adapter in adapters:
                    self.assertEqual(adapter.lock_edge(key, binding, **args), result)
                    self.assertIs(adapter.locks.latched, model.exposure)
                    self.assertFalse(adapter.locks.conflicting)
                self.assertIs(locks.latched, model.exposure)
                self.assertFalse(locks.conflicting or model.blocked)
            self.assertEqual(result, Decision(True, withdraw=True))
            self.assertIsNone(locks.latched)

    def test_lost_release_after_newer_up_has_no_stale_owner(self):
        body, session, model = dict(seeded())["ready"]
        for index, event in enumerate((("down", KEY, "fresh", "focus", "current"),
                                       ("up", KEY, "fresh", None, "newer"),
                                       ("reconcile",), ("down", KEY, "fresh", "focus"),
                                       ("up", KEY, "fresh", None), ("reconcile",))):
            self.step(body, session, model, event)
            if index == 2:
                self.assertTrue(model.blocked)
                self.assertFalse(model.keys)
            if index == 3:
                self.assertEqual(model.keys[KEY][2], "stock")
        self.assertFalse(body.trace.oracle.focus_pending)

    def step(self, body, session, stock, event):
        clock = stock.clock
        op = event[0]
        # A selection uses the body's next tick. Confirmation, sleep and
        # takeover can each advance the trace by several ticks in one step.
        now = body.trace.now + (event[1] if op == "advance" else 1)
        stock.advance(now)
        if op == "sleep":
            body.enter("sleep")
            session.sleep()
            body.enter("photo")
            session.set_photo(True)
            body.attach(SUPPORTED, PROFILES)
            session.observe_lens(SUPPORTED)
            stock = Oracle(clock=clock, now=now, assigned=stock.assigned, pending=stock.pending,
                           distance=stock.distance, bindings=stock.bindings)
        if op == "advance":
            body.observe(Op.TICK, now=now, seq=body.trace.oracle.last_seq)
            session.display(now, ui_ms=0)
        elif op in ("sleep", "reconcile"):
            if op == "reconcile":
                body.reconcile_focus()
                session.reconcile_focus()
                stock.pending = bool(stock.blocked)
            stock.clear = stock.context == "photo" and not stock.pending
            stock.clock += 1
            body.manual(body.trace.oracle.session, False, sequence=stock.clock)
            session.manual_switch(session.session, stock.clock, False)
        elif op == "assign":
            body.assigned = session.assigned = stock.assigned = event[1]
        elif op == "bind":
            _, key, name = event
            if name is None:
                del stock.bindings[key]
            else:
                stock.bindings[key] = Assignment(name)
            for adapter in (body, session):
                adapter.bind_lock(key, BINDINGS.get(name))
        elif op == "setup":
            body.open_setup()
            session.open_setup()
            stock.enter(op)
        elif op in ("arrow", "menu"):
            name, up, timing = ("UP_KEY", event[1], "fresh") if op == "arrow" else event[1:]
            raw, key = KEYS[name]
            sequence = clock + 1 if timing == "fresh" else None
            before = body.last_edge.copy(), session._key_sequences.copy(), body.trace.oracle.last_seq
            stock.menu_edge(key, up, sequence)
            self.assertTrue(route(body, session, raw + (up << 16), key + up, sequence, now))
            if sequence is None:
                self.assertEqual((body.last_edge, session._key_sequences, body.trace.oracle.last_seq), before)
            self.assertFalse(body.locks.history or session.locks.history)
        elif op == "cancel":
            if stock.setup:
                for up in (False, True):
                    self.step(body, session, stock, ("menu", "MENU_KEY", up, "fresh"))
                return stock
        elif op in ("video", "mode_pending", "photo"):
            if op == "mode_pending":
                body.observe(Op.MODE_DIAL)
                session.mode_indication("mode_dial")
            else:
                body.enter(op)
                session.set_photo(op == "photo")
            stock.enter(op)
        elif op == "disable":
            body.observe(Op.DISABLE)
            session.disable()
            stock.status = "off"
            stock.deadline = None
        elif op == "fn1":
            for up in (False, True):
                self.step(body, session, stock, ("fn", START, up, "fresh"))
            return stock
        elif op == "confirm":
            if stock.status == "pending":
                confirm(body, session, now)
                stock.status = "ready"
        elif op == "fn":
            _, key, up, timing = event
            sequence = {"fresh": clock + 1, "old": 1, "tied": clock}.get(timing, timing)
            owned, history = stock.shortcut(key, up, sequence)
            self.assertEqual(route(body, session, SHORTCUTS[key] + (up << 16), key + up,
                                   sequence, now), owned)
            self.assertEqual((body.locks.history, session.locks.history), (history, history))
        else:
            _, key, timing, supplied, *options = event
            prior = stock.keys.get(key)
            start = prior[0] if prior else None
            sequence = {"fresh": clock + 1, "old": 1, "tied": clock, "previous": (start or clock) - 1,
                        "original": start}.get(timing, timing)
            current = sequence if op == "down" else start
            gen = {"current": current if current else clock, "older": (current or clock) - 1,
                   "newer": clock + 2, "invalid": False}.get(options[0] if options else None)
            up = op == "up"
            symbol, binding = assignment(key, supplied, prior, options[1] if len(options) > 1 else 0)
            direct = op in ("repeat", "long") or key not in SOURCES
            routed = direct or prior or binding or key in stock.bindings or (up and key in stock.blocked)
            expected = (False, (), None, False)
            if routed:
                expected = stock.edge(key, symbol, op, sequence, gen,
                                      conflict=stock.eligible and stock.assigned and key in SHORTCUTS)
            elif not up:
                # With no assignment the arrow down is a stock button.
                stock.buttons[key] = (sequence if timing == "fresh" else None, False)
            if direct:
                for adapter in (body, session):
                    self.assertEqual(adapter.lock_edge(key, binding, edge=op, sequence=sequence,
                                                       generation=gen, now=now), expected)
            else:
                consumed = route(body, session, SOURCES[key] + (up << 16), key + up, sequence, now,
                                 binding, generation=gen)
                self.assertEqual(consumed, expected[0])
            if expected[3]:
                stock.withdraw()
            self.assertEqual(body.locks.history, [expected] if routed else [])
            self.assertEqual(session.locks.history, body.locks.history)
            if timing == "fresh":
                stock.clock += 1

        # A pass-through or a shortcut release may emit no controller event.
        if body.trace.now < now:
            body.observe(Op.TICK, now=now, seq=body.trace.oracle.last_seq)
        now = body.trace.now
        stock.advance(now)
        engine = session.controller
        check_adapters(body, session)
        buttons = {k: owner for k, (_, owner) in stock.buttons.items()}
        for held, last in ((body.held, body.last_edge), (session._held, session._key_sequences)):
            self.assertEqual(held, buttons)
            for key, (down, _) in stock.buttons.items():
                if down is not None:
                    self.assertEqual(last[key], down)
        self.assertEqual((body.key_clock, session._key_clock), (stock.clock,) * 2)
        self.assertEqual((body.assigned, session.assigned), (stock.assigned,) * 2)
        self.assertEqual((body.context == "video", not session.photo), (stock.context == "video",) * 2)
        self.assertEqual((body.trace.oracle.engine.mode_pending, engine.mode_pending),
                         (stock.context != "photo",) * 2)
        self.assertEqual(body.draft.row if body.draft else None, stock.row)
        self.assertEqual(session.setup_open, stock.setup)
        self.assertEqual((body.trace.oracle.clear, session.manual is False), (stock.clear,) * 2)
        self.assertEqual((body.distance, session.distance), (stock.distance,) * 2)
        self.assertEqual((body.status, session.notice or engine.state(now)), (stock.status,) * 2)
        self.assertEqual((body.active, session.active), (stock.active,) * 2)
        for target in (body.trace.oracle.target, engine._target):
            self.assertEqual(target.deadline if target else None, stock.deadline)
        self.assertEqual((body.trace.oracle.focus_pending, engine.focus_pending), (stock.pending,) * 2)
        if stock.blocked:
            self.assertTrue(stock.pending)
            self.assertFalse(body.active)
        for locks in (body.locks, session.locks):
            locks.history.clear()
            self.assertEqual(locks.bindings, {k: BINDINGS[v.kind] for k, v in stock.bindings.items()})
            self.assertIs(locks.latched, stock.exposure)
            self.assertEqual(locks.slot, stock.slot)
            self.assertEqual(locks.conflicting, bool(stock.blocked))
            self.assertEqual(locks.focus_keys, stock.blocked)
            self.assertEqual(locks.held.keys(), stock.keys.keys())
            for key, (start, kind, owner) in stock.keys.items():
                press = locks.held[key]
                self.assertEqual(press.photo, key not in stock.outside)
                self.assertEqual(press.release_afl, owner == "stock" and kind.unlock)
                self.assertEqual((press.binding.context, press.binding.result), (kind.context, kind.result))
                self.assertEqual((press.generation, press.consumed, press.observed),
                                 (start, owner == "snap", owner != "uncertain"))
        return stock

    def recover(self, body, session, stock):
        # Drain stock work and prove a new selection is reachable without sleep.
        def apply(*event):
            self.step(body, session, stock, event)

        if not stock.eligible:
            apply("photo")
        for key in sorted(stock.keys):
            apply("up", key, "fresh", None)
        for key in sorted(stock.blocked):
            apply("down", key, "fresh", "hold")
            apply("up", key, "fresh", None)
        apply("reconcile")
        if stock.exposure is None:
            apply("down", KEY, "fresh", "hold")
            apply("up", KEY, "fresh", None)
            self.assertIs(stock.exposure, False)
        if body.status != "off":
            apply("fn1")
        apply("fn1")
        apply("confirm")
        self.assertEqual(body.status, "ready")
        exercise_inputs(body, session)

    def explore(self, inputs):
        queue = deque()
        seen = set()
        recovered = set()

        def enqueue(body, session, stock, path):
            # The next old ID is always 1. Only its relation to the down
            # matters here. The generation matrix below also exercises ties.
            keys = tuple(sorted((k, min(start or 0, 2), kind, owner)
                                for k, (start, kind, owner) in stock.keys.items()))
            state = (stock.status, stock.pending, keys, stock.exposure, stock.slot,
                     frozenset(stock.blocked), stock.context, stock.row, stock.clear,
                     frozenset(stock.outside))
            if state not in seen and len(path) <= 6:
                body.trace.history.clear()
                seen.add(state)
                queue.append((body, session, stock, path))
            if state not in recovered and (stock.exposure is None or stock.pending):
                recovered.add(state)
                self.recover(*deepcopy((body, session, stock)))

        for status, triple in seeded():
            enqueue(*triple, (status,))
        while queue:
            body, session, stock, path = queue.popleft()
            for event in inputs:
                left, right, model = deepcopy((body, session, stock))
                try:
                    model = self.step(left, right, model, event)
                    enqueue(left, right, model, path + (event,))
                except Exception as error:
                    error.add_note(f"Shortest failing prefix: {path + (event,)}")
                    raise
            # Every retained prefix has now produced all its successors.
            exercise_inputs(body, session)
        return len(seen), len(inputs), len(recovered)

    def test_service_prefixes_through_six_inputs(self):
        self.assertEqual(self.explore(SERVICES), (1843, 40, 1368))

    def test_afl_at_deadline_keeps_mf_without_confirming_or_showing_a_notice(self):
        for initial, triple in seeded(include_error=True):
            if initial == "off":
                continue
            for offset in (-1, 0, 1):
                with self.subTest(initial=initial, offset=offset):
                    body, session, model = deepcopy(triple)
                    press = model.deadline + offset
                    self.step(body, session, model, ("advance", press - 1 - body.trace.now))
                    self.step(body, session, model, ("down", KEY, "fresh", "focus"))
                    self.assertEqual(body.trace.now, press)
                    self.assertEqual(model.keys[KEY][2], "snap")
                    self.assertEqual((body.mode, session.mode), ("MF", "MF"))
                    view = body.display(ui_ms=0)
                    self.assertEqual(view, session.display(press, ui_ms=0))
                    if initial == "transfer_error":
                        self.assertEqual((view.status, view.confirmed, view.notice),
                                         ("Focus error", False, None))
                    elif offset < 0:
                        self.assertEqual((view.confirmed, view.notice), (initial == "ready", "AFL blocked"))
                    else:
                        self.assertEqual((view.status, view.confirmed, view.notice),
                                         ("Timed out", False, None))
                    self.step(body, session, model, ("up", KEY, "fresh", None))
                    self.assertTrue(body.active and session.active)
                    self.assertIsNone(body.locks.notice.asset)
                    self.assertIsNone(session.locks.notice.asset)
                    self.step(body, session, model, ("fn1",))
                    self.step(body, session, model, ("down", KEY, "fresh", "focus"))
                    self.assertEqual(model.keys[KEY][2], "stock")

    def test_generated_shortcuts(self):
        count = 0
        for status, triple in seeded(include_error=True):
            for key, prior_up in product(SHORTCUTS, ("idle", None, "old", "fresh")):
                with self.subTest(initial=status, key=key, stock_release=prior_up):
                    count += self.shortcut_walks(triple, key, prior_up)
        self.assertEqual(count, 6144)

    def test_generated_warning_during_owned_press(self):
        # A separate, ambiguous stock observation can arrive after the
        # shortcut has already claimed the down. Its up still belongs to Snap.
        count = 0
        for status, triple in seeded(include_error=True):
            for key, assigned, timing in product(SHORTCUTS, (True, False), ("fresh", None)):
                with self.subTest(initial=status, key=key, assigned=assigned, timing=timing):
                    body, session, model = deepcopy(triple)
                    self.step(body, session, model, ("fn", key, False, "fresh"))
                    for adapter in (body, session):
                        decision = adapter.lock_edge(key, Binding(9), edge="up", sequence=None)
                        self.assertEqual(decision, Decision(withdraw=True))
                        adapter.locks.history.clear()
                    model.blocked.add(key)
                    model.withdraw()
                    for event in (("assign", assigned), ("fn", key, True, timing),
                                  ("assign", True), ("fn", key, False, "fresh"),
                                  ("fn", key, True, "fresh"), ("reconcile",)):
                        self.step(body, session, model, event)
                    self.assertFalse(model.buttons)
                    self.assertEqual(model.blocked, {key})
                    self.assertTrue(model.pending)
                    model = self.step(body, session, model, ("sleep",))
                    self.assertFalse(model.blocked)
                    self.assertTrue(model.pending)
                    for event in (("reconcile",), ("fn1",), ("confirm",)):
                        self.step(body, session, model, event)
                    self.assertEqual(body.status, "ready")
                    exercise_inputs(body, session)
                    count += 1
        self.assertEqual(count, 32)

    def shortcut_walks(self, triple, key, prior_up):
        # Vary stock history, assignment on each edge and delivery order separately.
        timings = ("fresh", None, "old", "tied")
        count = 0
        for assigned, release_assignment, down, up, control in product(
                (True, False), (True, False), timings, timings,
                (("confirm",), ("disable",), ("advance", 100))):
            path = []
            if prior_up != "idle":
                path += [("assign", False), ("down", key, "fresh", "focus"),
                         ("up", key, prior_up, None)]
                if prior_up == "old":
                    # The older release belongs to a different press.
                    path.append(("up", key, None, None))
            path += [("assign", assigned), ("fn", key, False, down), control,
                     ("assign", release_assignment), ("fn", key, True, up),
                     ("assign", True), ("fn", key, False, "fresh"), ("fn", key, True, "fresh"),
                     ("reconcile",), ("fn1",), ("confirm",)]
            try:
                body, session, model = deepcopy(triple)
                for index, event in enumerate(path):
                    model = self.step(body, session, model, event)
                exercise_inputs(body, session)
            except Exception as error:
                error.add_note(f"Shortcut prefix: {path[:index+1]}")
                raise
            count += 1
        return count

    def test_generation_matrix(self):
        # Exhaust the next edge at idle, after a down, and after disabling
        # mid-press. A competing assignment tests both directions of change.
        assignments = [(KEY, k) for k in ("hold", "toggle", "focus", "mixed", "split",
                                          "split-toggle", "profile", "override")]
        assignments += [(MOVIE, "override"), (MOVIE, "toggle"), (MOVIE, "denied"),
                        (MOVIE, "alternate-hold"), (MOVIE, "alternate-focus"), (MOVIE, "target-hold"),
                        (CONFLICT, "hold"), (CONFLICT, "focus")]
        count = 0
        for status, triple in seeded():
            for key, kind in assignments:
                base = ("down", key, "fresh", kind, "current")
                prefixes = [(), (base,)]
                if status != "off":
                    prefixes.append((base, ("fn1",)))
                for prefix in prefixes:
                    body, session, model = deepcopy(triple)
                    for event in prefix:
                        self.step(body, session, model, event)
                    alternative = "toggle" if kind == "hold" else "hold"
                    times = (*TIMES, "tied", "original") if prefix else (*TIMES, "tied")
                    for event in product(("down", "up", "repeat", "long"), (key,), times,
                                         (kind, alternative), (None, "current", "older", "newer", "invalid")):
                        try:
                            left, right, oracle = deepcopy((body, session, model))
                            self.step(left, right, oracle, event)
                            exercise_inputs(left, right)
                        except Exception as error:
                            error.add_note(f"Generation case: {status}, {prefix}, {event}")
                            raise
                        count += 1
        self.assertEqual(count, 28800)

    def test_all_prefixes_through_six_inputs(self):
        self.assertEqual(self.explore(INPUTS), (1074, 101, 840))

    def test_two_key_prefixes_through_six_inputs(self):
        self.assertEqual(self.explore(TWO_KEYS), (1828, 36, 2052))
