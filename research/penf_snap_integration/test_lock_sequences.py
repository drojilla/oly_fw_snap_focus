"""Bounded exploration of raw and logical PEN-F lock inputs without firmware."""

from collections import deque
from copy import deepcopy
from dataclasses import dataclass
from itertools import product
import unittest

from controls import KEYS
from lock_checks import fixtures
from traces import ready_path
from workflow import PROFILES, SUPPORTED
from snap_focus_locks import Binding, Decision

RAW, KEY = KEYS["UP_KEY"]
FN1, START = KEYS["CUSTOM_KEY"]
PROFILE = next(p for p in PROFILES if p.preset_mm == 2000)
BINDINGS = {
    "hold": Binding(7, profile=0),
    "toggle": Binding(7, profile=0, toggle=True),
    "focus": Binding(9),
    "split": Binding("split"),
    "split-toggle": Binding("split", toggle=True),
    "mixed": Binding("mixed"),
}
TIMES = ("fresh", "old", None, 0)
INPUTS = (
    *product(("down",), TIMES, (*BINDINGS, None)),
    *product(("up",), TIMES, (True, False)),
    ("sleep",), ("fn1",), ("confirm",), ("reconcile",),
)


@dataclass(frozen=True)
class Held:
    kind: str
    ordered: bool
    consumed: bool
    release: tuple
    rejected: bool = False
    replaced: bool = False


@dataclass
class Stock:
    """One physical key and two successful stock setters, independent of Binding.resolve."""

    exposure: bool = False
    focus: bool = False
    unknown: bool = False
    released: bool = False
    held: Held | None = None

    def press(self, kind, timing, active):
        prior = self.held
        fresh = timing == "fresh"
        if prior and not (prior.rejected and fresh):
            return Decision(prior.consumed)
        self.held = None
        if kind is None:
            return Decision()
        ordered = timing in ("fresh", "old")
        if active and not fresh:
            if not (ordered and self.released):
                self.held = Held(kind, ordered, True, (), rejected=True)
            return Decision(True, withdraw=True)

        # The separation of AEL and AFL is hypothetical for both split cases.
        afl = kind in ("focus", "mixed", "split", "split-toggle")
        consumed = active and afl
        calls, release = (), ()
        if kind in ("toggle", "split-toggle"):
            self.exposure = not self.exposure
            self.unknown |= not fresh
            if not self.unknown:
                calls = ("AEL1" if self.exposure else "AEL0",)
        if kind in ("hold", "split"):
            self.exposure = True
            calls, release = ("AEL1",), ("AEL0",)
        if afl and not consumed:
            self.focus = True
            calls += ("AFL1",)
            release += ("AFL0",)
        self.held = Held(kind, ordered, consumed, release, replaced=prior is not None)
        notice = ("button" if kind == "mixed" else "focus") if consumed else None
        uncertain = self.unknown and kind in ("toggle", "split-toggle")
        return Decision(consumed, calls, notice, self.focus or uncertain)

    def release(self, timing):
        press = self.held
        if press and press.ordered and timing == "old":
            # ID 1 predates or ties every ordered press. This is not its up.
            return Decision(press.consumed or bool(press.release))
        self.released |= timing in ("fresh", "old")
        if not press:
            return Decision()
        if press.replaced and press.release and timing in (None, 0):
            # Two possible owners until an ordered up arrives.
            return Decision(True, withdraw=True)
        self.held = None
        if "AEL0" in press.release:
            self.exposure = False
        if "AFL0" in press.release:
            self.focus = False
        return Decision(press.consumed, press.release)


def route(body, session, raw, key, seq, now, binding=None):
    args = dict(sequence=seq, now=now, binding=binding)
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
                    self.assertEqual(down, Decision(False, expected, withdraw=not expected))
                    self.assertEqual(release, Decision())
                    self.assertIs(adapter.locks.latched, True if expected else None)
            for adapter in (body, session):
                # Inject the same stock level observation as the assignment matrix.
                adapter.locks.latched = True
            self.assertFalse(route(body, session, RAW, KEY, 7, 12, toggle))
            for adapter in (body, session):
                self.assertEqual(adapter.locks.history[-1].calls, ("AEL0",))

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
            body.manual(body.trace.oracle.session, False, sequence=clock + 1)
            session.manual_switch(session.session, clock + 1, False)
        elif op == "fn1":
            self.assertTrue(route(body, session, FN1, START, clock + 1, now))
            self.assertTrue(route(body, session, FN1 + 0x10000, START + 1, clock + 2, now))
        elif op == "confirm":
            if body.status == "pending":
                confirm(body, session, now)
                self.assertEqual(body.status, "ready")
        else:
            _, timing, supplied = event
            sequence = {"fresh": clock + 1, "old": 1}.get(timing, timing)
            up = op == "up"
            routed = stock.held is not None or bool(supplied)
            if up:
                kind = (stock.held.kind if stock.held else "focus") if supplied else None
                expected = stock.release(timing)
            else:
                kind = supplied
                expected = stock.press(kind, timing, body.active)
            consumed = route(body, session, RAW + (up << 16), KEY + up, sequence, now,
                             BINDINGS.get(kind))
            self.assertEqual(consumed, expected.consumed)
            # Unassigned keys bypass the lock service in both adapters.
            self.assertEqual(body.locks.history, [expected] if routed else [])
            self.assertEqual(session.locks.history, body.locks.history)
            self.assertEqual(body.key_clock, clock + (timing == "fresh"))

        engine = session.controller
        self.assertEqual(body.key_clock, session._key_clock)
        self.assertFalse(body.held or session._held)
        self.assertEqual(body.status, session.notice or engine.state(now))
        self.assertEqual(body.active, session.active)
        self.assertEqual(body.trace.oracle.focus_pending, engine.focus_pending)
        if pending and op != "reconcile":
            self.assertTrue(engine.focus_pending)
        if stock.focus or stock.unknown:
            self.assertTrue(engine.focus_pending)
            self.assertFalse(body.active)
            self.assertNotEqual(body.status, "ready")
        for locks in (body.locks, session.locks):
            locks.history.clear()
            self.assertIs(locks.latched, None if stock.unknown else stock.exposure)
            self.assertEqual(set(locks.held), {KEY} if stock.held else set())
            if stock.held:
                press = locks.held[KEY]
                self.assertEqual((press.consumed, press.release, press.binding),
                                 (stock.held.consumed, stock.held.release, BINDINGS[stock.held.kind]))
                self.assertEqual(press.generation is not None, stock.held.ordered)
        return stock

    def test_all_prefixes_through_six_inputs(self):
        # Breadth first. Future timestamps are always fresh, 1 or invalid,
        # so only presence of an ordered press/release matters. No deadline
        # can expire in six steps. Reuse the shortest prefix of each state.
        queue = deque()
        seen = set()

        def enqueue(body, session, stock, path):
            state = (body.status, body.trace.oracle.focus_pending, body.locks.conflicting,
                     stock.held, stock.exposure, stock.focus, stock.unknown, stock.released)
            if state not in seen:
                seen.add(state)
                queue.append((body, session, stock, path))

        for status, (body, session) in fixtures(False):
            if status in ("off", "pending", "ready"):
                body.assigned = session.assigned = True
                body.manual(body.trace.oracle.session, False, sequence=6)
                session.manual_switch(session.session, 6, False)
                enqueue(body, session, Stock(), (status,))
        while queue:
            body, session, stock, path = queue.popleft()
            for event in INPUTS:
                left, right, model = deepcopy((body, session, stock))
                try:
                    model = self.step(left, right, model, event, len(path) * 10)
                except Exception as error:
                    error.add_note(f"Shortest failing prefix: {path + (event,)}")
                    raise
                if len(path) < 6:
                    enqueue(left, right, model, path + (event,))
        self.assertEqual((len(seen), len(INPUTS)), (370, 40))
