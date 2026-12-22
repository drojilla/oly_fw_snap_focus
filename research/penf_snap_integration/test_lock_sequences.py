"""Bounded exploration of raw and logical PEN-F lock inputs without firmware."""

from collections import deque
from copy import deepcopy
from itertools import product
import unittest

from controls import KEYS, MOVIE_PRESS
from lock_checks import fixtures
from lock_oracle import Oracle
from traces import ready_path
from workflow import PROFILES, SUPPORTED
from snap_focus_locks import Binding, Decision, Locks

RAW, KEY = KEYS["UP_KEY"]
MOVIE = 0x50
SOURCES = {KEY: RAW, MOVIE: MOVIE_PRESS}
FN1, START = KEYS["CUSTOM_KEY"]
PROFILE = next(p for p in PROFILES if p.preset_mm == 2000)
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
}
CONFLICT = KEYS["CUSTOM2_KEY"][1]
TIMES = ("fresh", "old", None, 0)
CONTROLS = (("sleep",), ("fn1",), ("confirm",), ("reconcile",))
INPUTS = (
    *product(("down",), (KEY,), TIMES, (*BINDINGS, None)),
    *product(("up",), (KEY,), TIMES, (True, False)),
    *product(("repeat", "long"), (KEY,), ("fresh", None), ("hold", "profile", "focus")),
    ("down", KEY, "fresh", "hold", "older"), ("down", KEY, "fresh", "focus", "newer"),
    *product(("up",), (KEY,), ("fresh", None), (False,), ("older", "newer", "current", "invalid")),
    *CONTROLS,
)
TWO_KEYS = (
    *product(("down",), (KEY,), ("fresh", None), ("hold", "split")),
    *product(("down",), (MOVIE,), ("fresh", None), ("toggle", "override")),
    *product(("up",), SOURCES, ("fresh", "old", None), (False,)),
    ("long", KEY, "fresh", "hold"), ("repeat", MOVIE, None, "toggle"),
    ("down", KEY, "fresh", "hold", "current"), ("up", KEY, "fresh", "toggle"),
    *product(("up",), SOURCES, ("fresh",), (False,), ("older", "newer", "current", "invalid")),
    *CONTROLS,
)


def label(key, kind):
    return "navigation" if kind == "override" and key == KEY else kind


def seeded():
    for status, (body, session) in fixtures(False):
        if status in ("off", "pending", "ready"):
            body.assigned = session.assigned = True
            body.manual(body.trace.oracle.session, False, sequence=6)
            session.manual_switch(session.session, 6, False)
            yield status, (body, session, Oracle())


def route(body, session, raw, key, seq, now, binding=None, generation=None):
    args = dict(sequence=seq, now=now, binding=binding, generation=generation)
    consumed = body.route(raw, **args)
    session.key_event(key, deadline=now + 100, calibration=PROFILE, tolerance=1, **args)
    return consumed


def confirm(body, session, now):
    ready_path(body.trace, 100)
    engine = session.controller
    target = engine._target
    seq = target.submitted_sequence
    engine.complete_a3(target, 0, seq + 1, now=now)
    stop = engine.observe_stop(target, seq + 2, now=now)
    query = engine.activate_query(target, seq + 3, now=now)
    sample = query.response_copied(seq + 4, 4, 100)
    engine.observe_enqueue(query, seq + 5, 0, now=now)
    engine.complete_query(query, 0, sample, now=now, stop=stop, sequence=seq + 6)


class LockSequences(unittest.TestCase):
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
            locks, model = Locks(), Oracle()
            adapters = dict(fixtures(False))["ready"]
            for key, action, op, seq, generation in (
                    (0xFC, "hold", "down", 5, 5), (0xFC, kind, "up", 6, gen),
                    (MOVIE, "toggle", "down", 7, None)):
                binding = BINDINGS["hold"] if action == "hold" else Binding(8)
                args = dict(edge=op, sequence=seq, generation=generation)
                result = locks.edge(key, binding, clock=seq-1, active=True, status="ready",
                                    session=1, ui_ms=0, conflict=False, **args)
                self.assertEqual(result, model.edge(key, action, op, seq, generation, seq-1, True))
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
            self.step(body, session, model, event, 10 + index)
            if index == 2:
                self.assertTrue(model.blocked)
                self.assertFalse(model.keys)
            if index == 3:
                self.assertEqual(model.keys[KEY][2], "stock")
        self.assertFalse(body.trace.oracle.focus_pending)

    def step(self, body, session, stock, event, now):
        clock = body.key_clock
        pending = body.trace.oracle.focus_pending
        status = body.status
        op = event[0]
        if op == "sleep":
            body.enter("sleep")
            session.sleep()
            body.enter("photo")
            session.set_photo(True)
            body.attach(SUPPORTED, PROFILES)
            session.observe_lens(SUPPORTED)
            stock, status = Oracle(), "off"
        if op in ("sleep", "reconcile"):
            if op == "reconcile":
                body.reconcile_focus()
                session.reconcile_focus()
                pending = bool(stock.blocked)
            body.manual(body.trace.oracle.session, False, sequence=clock + 1)
            session.manual_switch(session.session, clock + 1, False)
        elif op == "fn1":
            self.assertTrue(route(body, session, FN1, START, clock + 1, now))
            self.assertTrue(route(body, session, FN1 + 0x10000, START + 1, clock + 2, now))
            status = "off" if status != "off" else "unavailable" if pending else "pending"
        elif op == "confirm":
            if status == "pending":
                confirm(body, session, now)
                status = "ready"
        else:
            _, key, timing, supplied, *generation = event
            prior = stock.keys.get(key)
            start = prior[0] if prior else None
            sequence = {"fresh": clock + 1, "old": 1, "tied": clock,
                        "original": start}.get(timing, timing)
            current = sequence if op == "down" else start
            gen = {"current": current if current else clock, "older": (current or clock) - 1,
                   "newer": clock + 2, "invalid": False}.get(generation[0] if generation else None)
            up = op == "up"
            if supplied is True:
                supplied = prior[1] if prior else "focus"
                if supplied == "navigation":
                    supplied = "override"
            binding = BINDINGS.get(supplied)
            direct = op in ("repeat", "long") or key not in SOURCES
            routed = direct or prior or binding or (up and key in stock.blocked)
            expected = (False, (), None, False)
            if routed:
                expected = stock.edge(key, label(key, supplied or None), op, sequence, gen, clock,
                                      status in ("pending", "ready"), key == CONFLICT)
            if direct:
                for adapter in (body, session):
                    self.assertEqual(adapter.lock_edge(key, binding, edge=op, sequence=sequence,
                                                       generation=gen, now=now), expected)
            else:
                consumed = route(body, session, SOURCES[key] + (up << 16), key + up, sequence, now,
                                 binding, generation=gen)
                self.assertEqual(consumed, expected[0])
            if expected[3]:
                pending = True
                if status != "off":
                    status = "unavailable"
            self.assertEqual(body.locks.history, [expected] if routed else [])
            self.assertEqual(session.locks.history, body.locks.history)
            self.assertEqual(body.key_clock, clock + (timing == "fresh"))

        engine = session.controller
        self.assertEqual(body.key_clock, session._key_clock)
        self.assertFalse(body.held or session._held)
        self.assertEqual(body.status, status)
        self.assertEqual(session.notice or engine.state(now), status)
        self.assertEqual(body.active, status in ("pending", "ready"))
        self.assertEqual(body.active, session.active)
        self.assertEqual(body.trace.oracle.focus_pending, pending)
        self.assertEqual(engine.focus_pending, pending)
        if stock.blocked:
            self.assertTrue(pending)
            self.assertFalse(body.active)
        for locks in (body.locks, session.locks):
            locks.history.clear()
            self.assertIs(locks.latched, stock.exposure)
            self.assertEqual(locks.slot, stock.slot)
            self.assertEqual(locks.conflicting, bool(stock.blocked))
            self.assertEqual(locks.focus_keys, stock.blocked)
            self.assertEqual(locks.held.keys(), stock.keys.keys())
            for key, (start, kind, owner) in stock.keys.items():
                press = locks.held[key]
                self.assertEqual((press.generation, press.consumed, press.observed),
                                 (start, owner == "snap", owner != "uncertain"))
        return stock

    def recover(self, body, session, stock):
        # Drain stock work and prove a new selection is reachable without sleep.
        now = 60

        def apply(*event):
            nonlocal now
            now += 3
            self.step(body, session, stock, event, now)

        for key in sorted(stock.keys.keys() | stock.blocked):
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

    def explore(self, inputs):
        queue = deque()
        seen = set()
        recovered = set()

        def enqueue(body, session, stock, path):
            # The next old ID is always 1. Only its relation to the down
            # matters here. The generation matrix below also exercises ties.
            keys = tuple(sorted((k, min(start or 0, 2), kind, owner)
                                for k, (start, kind, owner) in stock.keys.items()))
            state = (body.status, body.trace.oracle.focus_pending, keys, stock.exposure,
                     stock.slot, frozenset(stock.blocked))
            if state not in seen and len(path) <= 6:
                body.trace.history.clear()
                seen.add(state)
                queue.append((body, session, stock, path))
            if state not in recovered and (stock.exposure is None or state[1]):
                recovered.add(state)
                self.recover(*deepcopy((body, session, stock)))

        for status, triple in seeded():
            enqueue(*triple, (status,))
        while queue:
            body, session, stock, path = queue.popleft()
            for event in inputs:
                left, right, model = deepcopy((body, session, stock))
                try:
                    model = self.step(left, right, model, event, len(path) * 10)
                    enqueue(left, right, model, path + (event,))
                except Exception as error:
                    error.add_note(f"Shortest failing prefix: {path + (event,)}")
                    raise
        return len(seen), len(inputs), len(recovered)

    def test_generation_matrix(self):
        # Exhaust the next edge at idle, after a down, and after disabling
        # mid-press. A competing assignment tests both directions of change.
        assignments = [(KEY, k) for k in ("hold", "toggle", "focus", "mixed", "split",
                                          "split-toggle", "profile", "override")]
        assignments += [(MOVIE, "override"), (MOVIE, "toggle"),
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
                    for i, event in enumerate(prefix):
                        self.step(body, session, model, event, 10+i)
                    alternative = "toggle" if kind == "hold" else "hold"
                    times = (*TIMES, "tied", "original") if prefix else (*TIMES, "tied")
                    for event in product(("down", "up", "repeat", "long"), (key,), times,
                                         (kind, alternative), (None, "current", "older", "newer", "invalid")):
                        try:
                            self.step(*deepcopy((body, session, model)), event, 20)
                        except Exception as error:
                            error.add_note(f"Generation case: {status}, {prefix}, {event}")
                            raise
                        count += 1
        self.assertEqual(count, 21600)

    def test_all_prefixes_through_six_inputs(self):
        self.assertEqual(self.explore(INPUTS), (314, 90, 244))

    def test_two_key_prefixes_through_six_inputs(self):
        self.assertEqual(self.explore(TWO_KEYS), (436, 30, 382))
