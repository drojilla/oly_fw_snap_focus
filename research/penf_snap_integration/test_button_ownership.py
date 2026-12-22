"""Paired raw and logical input contract, including the a46960c regressions."""

from copy import deepcopy
from itertools import product
import unittest

from button_oracle import Oracle
from controls import CHANGES, KEYS, MF_SWITCH, MOVIE_PRESS, PLAY_PRESS, SLEEP_REQUEST
from lock_checks import fixtures
from protocol import Op
from readiness.adapter_inputs import check_adapters
from workflow import PROFILES, cycle
from snap_focus_locks import Binding, Decision

PROFILES_BY_MM = {p.preset_mm: p for p in PROFILES}
FN = "CUSTOM_KEY"
DIALS = ("MAIN_DIAL", "SUB_DIAL")
BAD = (None, False, True, 0, -1, 2**32, 1.0, "1")


def send(pair, name, sequence, generation=None, edge=None, **options):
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


def seeds():
    for initial, pair in fixtures(False):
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
    def deliver(self, pair, model, name, seq, gen, phase, anomaly=False):
        expected = model.deliver(name, seq, gen, phase)
        actual = send(pair, name, seq, gen, phase, delta=1, focus_neutral=True)
        self.assertEqual((model.fault, actual), (anomaly, expected))
        compare(pair, model, KEYS)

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

    def test_non_button_indications_obey_the_same_clock(self):
        for raw, logical in ((MF_SWITCH, 0xE7), (MOVIE_PRESS, 0x50), (PLAY_PRESS, 0x4C),
                             (0x04060000, 0x16), CHANGES["MODE_DIAL"], (SLEEP_REQUEST, None)):
            for bad in (*BAD, 3, 4):
                body, session = dict(fixtures(False))["ready"]
                for adapter in (body, session):
                    adapter.open_setup()
                self.assertFalse(body.route(raw, sequence=bad))
                if logical is None:
                    session.mode_indication("sleep", input_sequence=bad)
                else:
                    session.key_event(logical, sequence=bad, now=10, deadline=100)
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
