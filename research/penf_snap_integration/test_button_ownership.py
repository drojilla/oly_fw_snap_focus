"""Exercise raw and logical button deliveries on the two host adapters."""

from copy import deepcopy
from itertools import product
import unittest

from button_oracle import Oracle
from controls import CHANGES, KEYS
from lock_checks import fixtures
from protocol import Op
from readiness.adapter_inputs import check_adapters
from snap_focus_locks import Binding
from workflow import PROFILES, cycle

PROFILES_BY_MM = {p.preset_mm: p for p in PROFILES}


def send(pair, name, sequence, *, edge=None, **options):
    body, session = pair
    raw, key = KEYS.get(name) or CHANGES[name]
    if edge == "up" and name in KEYS:
        raw += 0x10000
        key += 1
    elif edge is not None:
        options["edge"] = edge
    args = dict(sequence=sequence, now=body.trace.now + 1, **options)
    mm = session.draft.distance if session.setup_open else session.distance
    if name == "CUSTOM2_KEY":
        mm = cycle(session.distance, 1)
    consumed = body.route(raw, **args)
    session.key_event(key, deadline=args["now"] + 100, calibration=PROFILES_BY_MM[mm],
                      tolerance=1, **args)
    if consumed != session.last_consumed:
        raise AssertionError(name, sequence, consumed, session.last_consumed)
    check_adapters(*pair)
    return consumed


def open_setup(pair):
    for adapter in pair:
        adapter.open_setup()


class ButtonRegressions(unittest.TestCase):
    def setUp(self):
        self.pair = next(fixtures(False))[1]
        for adapter in self.pair:
            adapter.assigned = True

    def test_controller_movement_41_leaves_input_13_for_fn1(self):
        body, session = self.pair
        send(self.pair, "MAIN_DIAL", 12)
        body.observe(Op.TICK, seq=40)
        session.controller.observe_sequence(40)
        body.observe(Op.MOVEMENT, seq=41)
        session.observe_movement(None, 41, now=body.trace.now)
        self.assertEqual((body.key_clock, session._key_clock), (12, 12))
        self.assertTrue(send(self.pair, "CUSTOM_KEY", 13))
        self.assertEqual(body.status, "pending")

    def test_tied_or_older_up_rearms_down_and_fn1(self):
        for key, stamp in product(("DOWN_KEY", "CUSTOM_KEY"), (10, 9, None, False)):
            with self.subTest(key=key, stamp=stamp):
                pair = deepcopy(self.pair)
                if key == "DOWN_KEY":
                    open_setup(pair)
                self.assertTrue(send(pair, key, 10))
                self.assertTrue(send(pair, key, stamp, edge="up"))
                if key == "DOWN_KEY":
                    self.assertTrue(send(pair, "OK_KEY", 11))
                    self.assertFalse(send(pair, key, 20))
                else:
                    self.assertTrue(send(pair, key, 20))
                    self.assertEqual(pair[0].status, "off")

    def test_stale_or_tied_ok_and_menu_after_dial_stay_local(self):
        for key, stamp in product(("OK_KEY", "MENU_KEY"), (7, 8)):
            with self.subTest(key=key, stamp=stamp):
                pair = deepcopy(self.pair)
                open_setup(pair)
                self.assertTrue(send(pair, "MAIN_DIAL", 8, delta=1))
                self.assertTrue(send(pair, key, stamp))
                self.assertTrue(pair[0].draft.enabled)
                self.assertFalse(pair[0].active)
                self.assertTrue(send(pair, key, stamp, edge="up"))

    def test_pre_setup_stock_hold_cannot_swallow_unnumbered_menu(self):
        for key in ("MENU_KEY", "OK_KEY"):
            with self.subTest(key=key):
                pair = deepcopy(self.pair)
                self.assertFalse(send(pair, key, 7))
                open_setup(pair)
                self.assertTrue(send(pair, key, None))
                self.assertFalse(pair[0].setup_open)
                self.assertTrue(send(pair, key, None, edge="up"))
                self.assertEqual(pair[0].key_clock, 7)

    def test_stock_arrow_release_cannot_retire_a_new_menu_generation(self):
        pair = self.pair
        self.assertFalse(send(pair, "DOWN_KEY", 7, generation=7, binding=Binding(7, profile=0)))
        open_setup(pair)
        self.assertTrue(send(pair, "DOWN_KEY", None, generation=8))
        self.assertFalse(send(pair, "DOWN_KEY", 9, edge="up", generation=7))
        for adapter in pair:
            self.assertFalse(adapter.locks.held)
            self.assertIsNone(adapter.locks.latched)
            self.assertEqual(adapter.draft.row, 1)
        self.assertTrue(send(pair, "DOWN_KEY", None, edge="up", generation=8))
        self.assertFalse(pair[0].held)


DIALS = ("MAIN_DIAL", "SUB_DIAL")
STAMPS = (14, None, 11, 12, 0)


def histories():
    """Each tuple names a key, edge, input stamp and producer press identity."""
    for key, setup, stamp in product((*KEYS, *DIALS), (False, True), STAMPS):
        begin = ["open"] if setup else []
        change = "close" if setup else "open"
        # A stock press and a submenu press can have opposite owners.
        first = (key, "down", stamp, 101)
        for later, lost in product((16, None, 11, 12, 14), (False, True)):
            path = [*begin, first, "tick", first, change, (key, "repeat", later, 101),
                    "movement", (key, "long", stamp, 101)]
            up = (key, "up", later, 101)
            if not lost:
                path.extend([up, up])
            # The next press overtakes the old up or a duplicate of it.
            path.extend([(key, "down", 18, 102), up, (key, "repeat", None, 101),
                         (key, "long", 19, 102), (key, "up", 18, 102),
                         (key, "down", 20, 103), "sleep", (key, "up", None, 103)])
            yield True, path
        # Legacy translations carry no generation. Lose the first up and
        # let the next context reclaim the key, even with no input stamp.
        yield False, [*begin, first, change, (key, "repeat", None, 101),
                      (key, "down", None, 102), (key, "up", stamp, 102),
                      (key, "down", 20, 103), (key, "up", 11, 103)]
        # A second physical down in the same context replaces a lost up.
        # Deliver an exact duplicate up across the context change.
        yield True, [*begin, first, (key, "down", 15, 102), (key, "up", stamp, 102),
                     change, (key, "up", stamp, 102), (key, "down", 17, 103),
                     (key, "up", 19, 101), (key, "up", None, 103)]
        if key in KEYS:
            yield False, [*begin, first, (key, "up", stamp, 101), change,
                          (key, "up", stamp, 101), (key, "down", 16, 102), (key, "up", 17, 102)]
    for dial, count, stamp in product(DIALS, range(3), STAMPS):
        path = ["open"]
        for index in range(count):
            path.extend([("DOWN_KEY", "down", None, 201 + index),
                         ("DOWN_KEY", "up", None, 201 + index)])
        yield True, [*path, (dial, "turn", stamp, 301), ("OK_KEY", "down", 17, 302),
                     ("CUSTOM_KEY", "down", 18, 303), ("OK_KEY", "up", None, 302),
                     ("CUSTOM_KEY", "up", 18, 303)]


def control(pair, action):
    body, session = pair
    if action == "open":
        open_setup(pair)
    elif action == "close":
        body.enter("photo")
        session.set_photo(True)
    elif action == "sleep":
        body.enter("sleep")
        session.sleep()
    elif action == "tick":
        body.observe(Op.TICK, seq=40)
        session.controller.observe_sequence(40)
    elif action == "movement":
        body.observe(Op.MOVEMENT, seq=41)
        session.observe_movement(session.controller._target, 41, now=body.trace.now)
    else:
        raise AssertionError(action)
    check_adapters(*pair)


class ButtonHistories(unittest.TestCase):
    def replay(self, pair, oracle, tagged, step):
        if isinstance(step, str):
            oracle.control(step)
            control(pair, step)
        else:
            key, edge, stamp, identity = step
            expected = oracle.press(*step)
            phase = None if edge == "turn" or (not tagged and edge == "down" and key in KEYS) else edge
            consumed = send(pair, key, stamp, edge=phase, generation=identity if tagged else None,
                            delta=1, focus_neutral=True)
            self.assertIs(consumed, expected)
        owners = {(KEYS.get(k) or CHANGES[k])[1]: (k, gen) in oracle.claimed
                  for k, gen in oracle.live.items()}
        for adapter in pair:
            draft = adapter.draft
            actual = None if draft is None else [draft.row, draft.enabled, draft.distance, draft.assigned]
            self.assertEqual((adapter.held, adapter.key_clock, actual, adapter.assigned, adapter.distance,
                              adapter.active), (owners, oracle.clock, oracle.draft, oracle.assigned,
                                                oracle.distance, oracle.status != "off"))
            if tagged:
                for k, gen in oracle.live.items():
                    logical = (KEYS.get(k) or CHANGES[k])[1]
                    self.assertEqual(adapter.buttons[logical].generation, gen)
        body, session = pair
        logical = session.notice or session.controller.state(session.controller._last_time)
        self.assertEqual((body.status, logical), (oracle.status,) * 2)

    def test_generated_button_ownership(self):
        total = steps = 0
        for status, base in fixtures(False):
            if status not in ("off", "pending", "ready"):
                continue
            for adapter in base:
                adapter.assigned = True
            send(base, "MAIN_DIAL", 12)
            for tagged, path in histories():
                pair, oracle = deepcopy(base), Oracle(status)
                total += 1
                for index, event in enumerate(path):
                    try:
                        self.replay(pair, oracle, tagged, event)
                    except Exception as error:
                        error.add_note(f"{status}, tagged={tagged}, prefix={path[:index+1]}")
                        raise
                    steps += 1
        self.assertEqual((total, steps), (4710, 67830))
