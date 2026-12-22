"""Bounded exploration of raw and logical PEN-F lock inputs without firmware."""

from collections import deque
from copy import deepcopy
from dataclasses import dataclass, field
from itertools import product
import unittest

from controls import KEYS, MOVIE_PRESS
from lock_checks import fixtures
from traces import ready_path
from workflow import PROFILES, SUPPORTED
from snap_focus_locks import Binding, Decision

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
UNKNOWN = {"profile", "action", "value", "expired", "mode", "exclusive"}
AFL = {"focus", "mixed", "split", "split-toggle"}
TIMES = ("fresh", "old", None, 0)
CONTROLS = (("sleep",), ("fn1",), ("confirm",), ("reconcile",))
INPUTS = (
    *product(("down",), (KEY,), TIMES, (*BINDINGS, None)),
    *product(("up",), (KEY,), TIMES, (True, False)),
    *product(("repeat", "long"), (KEY,), ("fresh", None), ("hold", "profile", "focus")),
    ("mismatch", KEY, "fresh", "hold"), ("mismatch", KEY, "fresh", "focus"),
    *CONTROLS,
)
TWO_KEYS = (
    *product(("down",), (KEY,), ("fresh", None), ("hold", "split")),
    *product(("down",), (MOVIE,), ("fresh", None), ("toggle", "override")),
    *product(("up",), SOURCES, ("fresh", "old", None), (False,)),
    ("long", KEY, "fresh", "hold"), ("repeat", MOVIE, None, "toggle"),
    *CONTROLS,
)


@dataclass(frozen=True)
class Held:
    kind: str
    ordered: bool
    consumed: bool
    conflict: bool
    rejected: bool = False


@dataclass
class Stock:
    """Independent model with one exposure slot and separate release owners."""

    exposure: bool | None = False
    slot: int | None = None
    focus: set = field(default_factory=set)
    released: set = field(default_factory=set)
    held: dict = field(default_factory=dict)

    @property
    def conflict(self):
        return any(press.conflict for press in self.held.values())

    def cleanup(self, key):
        return (("AEL0",) if key == self.slot else ()) + (("AFL0",) if key in self.focus else ())

    def press(self, op, key, kind, timing, active):
        prior = self.held.get(key)
        fresh = timing == "fresh"
        if prior and not (prior.rejected and fresh and op == "down"):
            return Decision(prior.consumed)
        self.held.pop(key, None)
        if kind is None:
            return Decision()
        ordered = timing in ("fresh", "old")
        navigation = kind == "override" and key == KEY
        if navigation and not fresh:
            return Decision()
        unknown = kind in UNKNOWN or (kind == "override" and not navigation)
        possible = unknown or kind in AFL
        toggle = kind in ("toggle", "split-toggle")
        level_missing = self.slot is not None or self.exposure is None
        if active and (not fresh or unknown or op != "down" or (toggle and level_missing)):
            if not (timing == "old" and key in self.released):
                self.held[key] = Held(kind, ordered, True, possible, rejected=True)
            return Decision(True, withdraw=True)

        consumed = active and kind in AFL
        self.held[key] = Held(kind, ordered, consumed, possible and not active)
        calls = ()
        if op == "down":
            if toggle:
                self.slot = None
                if fresh and not level_missing:
                    self.exposure = not self.exposure
                    calls = ("AEL1" if self.exposure else "AEL0",)
                else:
                    self.exposure = None
            if kind in ("hold", "split"):
                self.slot, self.exposure = key, True
                calls = ("AEL1",)
            if kind in AFL and not active:
                self.focus.add(key)
                calls += ("AFL1",)
        notice = ("button" if kind == "mixed" else "focus") if consumed else None
        return Decision(consumed, calls, notice, possible and not active)

    def release(self, key, timing):
        press = self.held.get(key)
        if timing in ("fresh", "old"):
            self.released.add(key)
        if not press:
            return Decision()
        if press.consumed and press.ordered and timing == "old":
            return Decision(True)
        del self.held[key]
        calls = self.cleanup(key)
        if self.slot == key:
            self.slot, self.exposure = None, False
        self.focus.discard(key)
        return Decision(press.consumed, calls)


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
    def test_delayed_release_after_its_press_uses_the_original_service(self):
        for kind, owned in (("hold", False), ("split", True)):
            body, session = dict(fixtures(False))["ready"]
            clock = max(body.key_clock, session._key_clock)
            self.assertEqual(route(body, session, RAW, KEY, clock + 1, 10, BINDINGS[kind]), owned)
            body.manual(body.trace.oracle.session, False, sequence=clock + 3)
            session.manual_switch(session.session, clock + 3, False)
            self.assertEqual(route(body, session, RAW + 0x10000, KEY + 1, clock + 2, 12), owned)
            for adapter in (body, session):
                self.assertEqual(adapter.locks.history[-1], Decision(owned, ("AEL0",)))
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
                                     [Decision(False, ("AFL1",), withdraw=True),
                                      Decision(False, ("AFL0",))])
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
            self.assertIs(adapter.locks.latched, False)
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
            self.assertEqual(adapter.lock_edge(MOVIE, None, edge="up", sequence=None).calls, ("AEL0",))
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

    def test_shortcut_conflict_does_not_change_the_exposure_level(self):
        for kind in ("hold", "focus"):
            body, session = next(fixtures(False))[1]
            for adapter in (body, session):
                adapter.assigned = True
                down = adapter.lock_edge(START, BINDINGS[kind], sequence=3)
                self.assertEqual(down, Decision(withdraw=kind == "focus"))
                self.assertEqual(adapter.locks.conflicting, kind == "focus")
                self.assertEqual(adapter.lock_edge(START, None, edge="up", sequence=None), Decision())
                self.assertIs(adapter.locks.latched, False)
                adapter.reconcile_focus()
            self.assertFalse(body.trace.oracle.focus_pending or session.controller.focus_pending)

    def step(self, body, session, stock, event, now):
        clock = body.key_clock
        pending = body.trace.oracle.focus_pending
        op = event[0]
        if op == "sleep":
            body.enter("sleep")
            session.sleep()
            self.assertFalse(body.locks.held or session.locks.held)
            body.enter("photo")
            session.set_photo(True)
            body.attach(SUPPORTED, PROFILES)
            session.observe_lens(SUPPORTED)
            stock = Stock(released=stock.released)
        if op in ("sleep", "reconcile"):
            if op == "reconcile":
                body.reconcile_focus()
                session.reconcile_focus()
                # (h) AEL uncertainty and rejected exposure presses never veto this witness.
                pending = stock.conflict
            body.manual(body.trace.oracle.session, False, sequence=clock + 1)
            session.manual_switch(session.session, clock + 1, False)
        elif op == "fn1":
            dismiss = body.active or body.status == "unavailable"
            self.assertTrue(route(body, session, FN1, START, clock + 1, now))
            self.assertTrue(route(body, session, FN1 + 0x10000, START + 1, clock + 2, now))
            self.assertEqual(body.status, "off" if dismiss else "unavailable" if pending else "pending")
        elif op == "confirm":
            if body.status == "pending":
                confirm(body, session, now)
                self.assertEqual(body.status, "ready")
        else:
            _, key, timing, supplied = event
            sequence = {"fresh": clock + 1, "old": 1}.get(timing, timing)
            up = op == "up"
            prior = stock.held.get(key)
            routed = prior is not None or bool(supplied)
            if up:
                kind = (prior.kind if prior else "focus") if supplied else None
                expected = stock.release(key, timing)
            else:
                kind = supplied
                expected = stock.press(op, key, kind, timing, body.active)
            if op in ("repeat", "long"):
                for adapter in (body, session):
                    self.assertEqual(adapter.lock_edge(key, BINDINGS[kind], edge=op,
                                                       sequence=sequence, now=now), expected)
            else:
                consumed = route(body, session, SOURCES[key] + (up << 16), key + up, sequence, now,
                                 BINDINGS.get(kind), generation=1 if op == "mismatch" else None)
                if up and prior and not prior.consumed:
                    # (g) Stock receives every up for a stock-owned press.
                    self.assertFalse(consumed)
                    self.assertNotIn(key, body.locks.held)
                self.assertEqual(consumed, expected.consumed)
            pending |= expected.withdraw
            self.assertEqual(body.locks.history, [expected] if routed else [])
            self.assertEqual(session.locks.history, body.locks.history)
            self.assertEqual(body.key_clock, clock + (timing == "fresh"))

        engine = session.controller
        self.assertEqual(body.key_clock, session._key_clock)
        self.assertFalse(body.held or session._held)
        self.assertEqual(body.status, session.notice or engine.state(now))
        self.assertEqual(body.active, session.active)
        self.assertEqual(body.trace.oracle.focus_pending, pending)
        self.assertEqual(engine.focus_pending, pending)
        # (e) Only possible stock focus work rules out Ready.
        if stock.focus or stock.conflict:
            self.assertTrue(engine.focus_pending)
            self.assertFalse(body.active)
            self.assertNotEqual(body.status, "ready")
        for locks in (body.locks, session.locks):
            locks.history.clear()
            self.assertIs(locks.latched, stock.exposure)
            self.assertEqual(locks.conflicting, stock.conflict)
            self.assertEqual(locks.held.keys(), stock.held.keys())
            for key, held in stock.held.items():
                press = locks.held[key]
                self.assertEqual((press.consumed, press.release, press.binding),
                                 (held.consumed, stock.cleanup(key), BINDINGS[held.kind]))
                self.assertEqual((press.generation is not None, press.rejected, press.conflict),
                                 (held.ordered, held.rejected, held.conflict))
        return stock

    def recover(self, body, session, stock):
        # (i) Construct a path without sleep for every distinct uncertain state.
        now = 60

        def apply(*event):
            nonlocal now
            now += 4
            self.step(body, session, stock, event, now)

        for key in list(stock.held):
            apply("up", key, "fresh", False)
        apply("reconcile")
        if stock.exposure is None:
            apply("down", KEY, "fresh", "hold")
            apply("up", KEY, "fresh", False)
            self.assertIs(stock.exposure, False)
        if body.status != "off":
            apply("fn1")
        apply("fn1")
        apply("confirm")
        self.assertEqual(body.status, "ready")

    def explore(self, inputs):
        # Fresh IDs exceed every earlier stamp. ID 1 ties or predates every
        # ordered press. No deadline can expire during the six test steps.
        queue = deque()
        seen = set()
        recovered = set()

        def enqueue(body, session, stock, path):
            state = (body.status, body.trace.oracle.focus_pending, tuple(sorted(stock.held.items())),
                     stock.exposure, stock.slot, frozenset(stock.focus), frozenset(stock.released))
            if state not in seen and len(path) <= 6:
                # The trace log never feeds a decision. Avoid copying it into every branch.
                body.trace.history.clear()
                seen.add(state)
                queue.append((body, session, stock, path))
            if state not in recovered and (stock.exposure is None or state[1] or
                                            any(h.rejected for h in stock.held.values())):
                recovered.add(state)
                self.recover(*deepcopy((body, session, stock)))

        for status, (body, session) in fixtures(False):
            if status in ("off", "pending", "ready"):
                body.assigned = session.assigned = True
                body.manual(body.trace.oracle.session, False, sequence=6)
                session.manual_switch(session.session, 6, False)
                enqueue(body, session, Stock(), (status,))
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

    def test_all_prefixes_through_six_inputs(self):
        self.assertEqual(self.explore(INPUTS), (847, 82, 731))

    def test_two_key_prefixes_through_six_inputs(self):
        self.assertEqual(self.explore(TWO_KEYS), (1815, 20, 1857))
