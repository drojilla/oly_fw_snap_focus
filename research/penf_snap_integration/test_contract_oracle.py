"""Strict input contract, synthetic PEN-F 3101 host histories only.

Run from the root with
python3 -B -m unittest research/penf_snap_integration/test_contract_oracle.py
"""

from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
import sys
import unittest

if __package__:
    from .contract_oracle import Contract, DISTANCES, FN, KEYS, LIMIT, SETUP
    from .lab_paths import add_inputs
else:  # verify.py discovers tests directly in this directory.
    from contract_oracle import Contract, DISTANCES, FN, KEYS, LIMIT, SETUP
    from lab_paths import add_inputs

add_inputs()
from calibration_loading.file_cases import BIN_FILES, FAR_FILES, FILES, REJECTED_FILES, SD_FILES, SD_ONLY_FILES

EDGES = ("down", "repeat", "long", "up")
STATES = ("off", "pending", "ready")
SEED = 310122
PHOTO_KEYS = tuple(k for k in KEYS if k != "MOVIE")  # Preserve the seeded photo histories.
ASSIGNMENTS = ("afl", "mixed", "split", "unknown", "ael", "other")
MOVIE_EXPOSURE = ("ael", "toggle", "other", "denied")


class ContractRules(unittest.TestCase):
    """Literal examples, independent of both the generator and the adapters."""

    def test_idle_warning_with_no_supported_rows(self):
        for level, reason in ((1, "touch_shutter"), (6, "focus_bracketing")):
            c = Contract()
            c.lens_change(True, ())
            c.safety(1, level, 0)
            # Start at the refusal left by a direct, non-Fn1 request.
            c.reason, c.notice = reason, True
            c.safety(2, 0, 0)
            self.assertEqual((c.reason, c.notice, c.cleared), ("unsupported", True, False))

    def test_c1_input_clock(self):
        c = Contract()
        self.assertFalse(c.edge("HALF", "down", 1, 1))
        self.assertFalse(c.edge("FULL", "down", 2, 2))
        self.assertEqual(c.clock, 2)
        self.assertTrue(c.edge("FN1", "down", 3, 3))
        self.assertTrue(c.edge("FN1", "up", LIMIT, 3))
        self.assertFalse(c.edge("FN2", "down", 1, 1))
        self.assertEqual((c.clock, c.state, c.cleared), (LIMIT, "off", False))

    def test_c1_rejected_down_leaves_id_for_clearance(self):
        c = Contract("ready", clock=4)
        self.assertFalse(c.edge("UP", "down", 5, 5))
        self.assertFalse(c.edge("UP", "down", 6, 6))
        self.assertEqual((c.clock, c.fault, c.live, c.state), (5, True, {}, "off"))
        c.manual_switch(6, False)
        self.assertEqual((c.clock, c.fault, c.cleared, c.state), (6, False, True, "off"))

    def test_c2_c3_one_owner_and_one_action(self):
        c = Contract()
        self.assertTrue(c.edge("FN1", "down", 1, 1))
        self.assertEqual(c.state, "pending")
        c.assigned = False
        self.assertTrue(c.edge("FN1", "repeat", 2, 1))
        self.assertTrue(c.edge("FN1", "long", 3, 1))
        self.assertTrue(c.edge("FN1", "up", 4, 1))
        self.assertEqual(c.state, "pending")
        self.assertFalse(c.edge("FN2", "down", 5, 5))
        c.assigned = True
        self.assertFalse(c.edge("FN2", "up", 6, 5))
        self.assertTrue(c.edge("FN2", "down", 7, 7))
        self.assertTrue(c.edge("FN2", "repeat", 8, 7))
        self.assertEqual((c.state, c.preset), ("pending", 4))
        self.assertTrue(c.edge("FN1", "down", 9, 9))
        self.assertEqual(c.state, "off")

    def test_fn2_does_not_dismiss_unavailable(self):
        c = Contract()
        c.manual_switch(1, True)
        self.assertTrue(c.edge("FN1", "down", 2, 2))
        self.assertTrue(c.edge("FN1", "up", 3, 2))
        self.assertEqual((c.state, c.notice, DISTANCES[c.preset]), ("off", True, 2000))
        for n, kind in enumerate(EDGES, 4):
            self.assertTrue(c.edge("FN2", kind, n, 4))
            self.assertEqual((c.state, c.notice, c.cleared, DISTANCES[c.preset]),
                             ("off", True, False, 3000))
        self.assertTrue(c.edge("FN1", "down", 8, 8))
        self.assertEqual((c.state, c.notice, c.cleared), ("off", False, False))

    def test_setup_retry_requires_clearance_even_after_a_distance_change(self):
        for released, change in product((False, True), repeat=2):
            c = Contract("ready")
            c.manual_switch(5, True)
            if released:
                c.manual_switch(6, False)
            c.setup()
            self.assertEqual(c.draft, [False, 3, True])
            self.assertTrue(c.edge("RIGHT", "down", 7, 7))
            if change:
                self.assertTrue(c.edge("DOWN", "down", 8, 8))
                self.assertTrue(c.edge("MAIN", "down", 9, 9))
            self.assertTrue(c.edge("OK", "down", 10, 10))
            self.assertIsNone(c.draft)
            self.assertEqual((c.state, c.notice, c.preset),
                             ("pending" if released else "off", not released, 4 if change else 3))

    def test_c3_menu(self):
        for key in SETUP:
            c = Contract()
            self.assertFalse(c.edge(key, "down", 1, 1))
            c.setup()
            self.assertFalse(c.edge(key, "repeat", 2, 1))
            self.assertFalse(c.edge(key, "up", 3, 1))
            self.assertTrue(c.edge(key, "down", 4, 4))
        for close, result in (("OK", ("pending", 4, True)), ("MENU", ("off", 3, False))):
            c = Contract(assigned=False)
            c.setup()
            self.assertTrue(c.edge("RIGHT", "down", 1, 1))
            self.assertTrue(c.edge("DOWN", "down", 2, 2))
            self.assertTrue(c.edge("MAIN", "down", 3, 3))
            self.assertTrue(c.edge("DOWN", "up", 4, 2))
            self.assertTrue(c.edge("DOWN", "down", 5, 5))
            self.assertTrue(c.edge("SUB", "down", 6, 6))
            self.assertEqual(c.draft, [True, 4, True])
            self.assertEqual((c.state, c.preset, c.assigned), ("off", 3, False))
            self.assertTrue(c.edge(close, "down", 8, 8))
            self.assertIsNone(c.draft)
            self.assertEqual((c.state, c.preset, c.assigned), result)
            self.assertTrue(c.edge(close, "up", 9, 8))
            self.assertTrue(c.edge("RIGHT", "up", 10, 1))
        c = Contract("ready")
        c.setup()
        self.assertTrue(c.edge("OK", "down", 1, 1))
        self.assertTrue(c.edge("OK", "repeat", 2, 1))
        self.assertTrue(c.edge("OK", "up", 3, 1))
        self.assertEqual((c.state, c.clock, c.draft), ("ready", 3, None))
        c.setup()
        c.edge("DOWN", "down", 4, 4)
        c.edge("LEFT", "down", 5, 5)
        self.assertTrue(c.edge("OK", "down", 6, 6))
        self.assertEqual((c.state, c.preset), ("pending", 2))

    def test_c3_stock_focus_lock(self):
        c = Contract("ready")
        self.assertFalse(c.edge("AEL", "down", 1, 1))
        self.assertTrue(c.edge("AFL", "down", 2, 2))
        self.assertEqual(c.state, "ready")
        self.assertFalse(c.edge("AFL", "down", 3, 3))
        self.assertEqual((c.clock, c.state, c.live, c.fault), (2, "off", {}, True))
        c.manual_switch(3, False)
        self.assertFalse(c.cleared)  # A rejected AFL down can reach stock.
        c = Contract("ready")
        c.setup()
        self.assertTrue(c.edge("RIGHT", "down", 2, 2))
        self.assertFalse(c.edge("AFL", "down", 3, 3))
        self.assertEqual((c.state, c.draft, c.cleared), ("off", None, False))
        self.assertTrue(c.edge("RIGHT", "up", 4, 2))
        self.assertFalse(c.edge("AFL", "up", 5, 3))
        self.assertEqual((c.fault, c.clock, c.live), (False, 5, {}))
        c = Contract()
        self.assertFalse(c.edge("AFL", "down", 1, 1))
        self.assertTrue(c.edge("FN1", "down", 2, 2))
        self.assertEqual((c.state, c.notice), ("off", True))
        self.assertFalse(c.edge("AFL", "up", 3, 1))
        c.manual_switch(4, False)
        self.assertFalse(c.cleared)

    def test_movie_interrupts_once_and_preserves_owners(self):
        c = Contract("ready")
        self.assertTrue(c.edge("FN2", "down", 1, 1))
        c.setup()
        self.assertFalse(c.edge("MOVIE", "down", 2, 2))
        self.assertEqual((c.state, c.draft, c.notice, c.photo), ("off", None, False, False))
        self.assertEqual(c.live, {"FN2": (1, True, None)})
        self.assertFalse(c.edge("MOVIE", "repeat", 3, 2))
        self.assertTrue(c.edge("FN2", "up", 4, 1))
        self.assertFalse(c.edge("MOVIE", "long", 5, 2))
        self.assertFalse(c.edge("MOVIE", "up", 6, 2))
        self.assertEqual((c.clock, c.live, c.fault), (6, {}, False))
        self.assertFalse(c.edge("MOVIE", "up", 7, 2))
        self.assertEqual((c.clock, c.fault), (7, False))

    def test_rec_needs_only_an_ordered_edge(self):
        c = Contract("ready")
        self.assertFalse(c.edge("HALF", "down", 1, 1))
        for n, kind in enumerate(("up", "long", "repeat", None, "down"), 2):
            self.assertFalse(c.edge("MOVIE", kind, n, None))
            self.assertEqual((c.live, c.clock, c.fault), ({"HALF": (1, False, None)}, n, False))
            self.assertEqual((c.photo, c.state), (True, "ready") if n < 5 else (False, "off"))
        self.assertFalse(c.edge("HALF", "up", 7, 1))
        self.assertEqual((c.live, c.clock, c.fault), ({}, 7, False))
        c.return_to_photo()
        self.assertFalse(c.edge("MOVIE", "bogus", 8, 8))
        self.assertEqual((c.photo, c.clock, c.fault), (True, 7, True))

    def test_c4_rejected_down_inherits_only_a_missing_service(self):
        for caller, risk in ((None, True), ("other", False)):
            c = Contract("pending")
            self.assertTrue(c.edge("UP", "down", 5, 5, "afl"))
            self.assertFalse(c.edge("UP", "down", 6, 6, caller))
            self.assertEqual((c.clock, c.live, c.fault), (5, {}, True))
            self.assertEqual(c.warnings, {"UP"} if risk else set())
            c.reconcile()
            c.manual_switch(6, False)
            self.assertEqual(c.cleared, not risk)

    def test_rec_continuations_survive_registration_until_the_next_down(self):
        c = Contract()
        self.assertFalse(c.edge("MOVIE", "down", 3, 3))
        c.bind("ael", "MOVIE")
        for n, kind in enumerate(("repeat", "long", "up"), 4):
            self.assertFalse(c.edge("MOVIE", kind, n, 3))
            self.assertEqual((c.clock, c.fault, c.live, c.ael_calls), (n, False, {}, ()))
        c.return_to_photo()
        self.assertFalse(c.edge("MOVIE", "down", 7, 7))
        self.assertEqual(c.ael_calls, ("AEL1",))
        self.assertFalse(c.edge("MOVIE", "up", 8, 3))
        self.assertEqual((c.clock, c.fault, c.level), (7, True, None))

    def test_new_focus_risk_requires_reconciliation_even_without_a_press(self):
        c = Contract("pending", clock=4)
        c.bind("ael")
        self.assertEqual((c.state, c.cleared), ("pending", True))
        c.bind("afl")
        self.assertEqual((c.state, c.cleared, c.notice, c.fault, c.clock),
                         ("off", False, True, False, 4))
        c.manual_switch(5, False)
        self.assertFalse(c.cleared)

    def test_registered_movie_focus_requires_a_stock_pair_and_two_witnesses(self):
        c = Contract("ready")
        c.bind("afl", "MOVIE")
        self.assertEqual((c.state, c.warnings, c.photo), ("off", {"MOVIE"}, True))
        self.assertFalse(c.edge("MOVIE", "down", 1, 1))
        c.reconcile()
        c.manual_switch(2, False)
        self.assertFalse(c.cleared)
        self.assertFalse(c.edge("MOVIE", "up", 3, 1, caller="ael"))
        self.assertFalse(c.warnings)
        c.manual_switch(4, False)
        self.assertFalse(c.cleared)
        c.reconcile()
        self.assertFalse(c.cleared)
        c.manual_switch(5, False)
        self.assertTrue(c.cleared)
        self.assertEqual(c.state, "off")

    def test_movie_assignment_before_selection(self):
        for action in ASSIGNMENTS:
            c = Contract()
            c.bind(action, "MOVIE")
            self.assertTrue(c.edge("FN1", "down", 1, 1))
            self.assertEqual(c.state, "pending")
            suppressed = action in ("afl", "mixed", "split")
            for n, phase in enumerate(EDGES, 2):
                self.assertEqual(c.edge("MOVIE", phase, n, 2), suppressed)
            self.assertTrue(c.photo)
            self.assertEqual(c.warnings, {"MOVIE"} if action == "unknown" else set())
            self.assertEqual(c.state, "off" if action == "unknown" else "pending")

    def test_r3_movie_and_fn3_share_one_level(self):
        c = Contract()
        c.bind("toggle", "MOVIE")
        for n, key, level in ((1, "FN3", True), (3, "MOVIE", False), (5, "FN3", True)):
            self.assertFalse(c.edge(key, "down", n, n))
            self.assertEqual(c.ael_calls, ("AEL1" if level else "AEL0",))
            self.assertFalse(c.edge(key, "up", n + 1, n))
            self.assertEqual((c.level, c.hold, c.ael_calls), (level, None, ()))
        self.assertFalse(c.edge("MOVIE", "down", 6, 6))
        self.assertIsNone(c.level)
        c.manual_switch(7, False)
        self.assertTrue(c.edge("FN1", "down", 8, 8))
        self.assertTrue(c.edge("FN3", "down", 9, 9))
        self.assertEqual((c.state, c.ael_calls, c.needs_witness), ("off", (), True))
        c.sleep()
        self.assertEqual((c.level, c.hold), (False, None))

    def test_r3_only_the_last_hold_can_release(self):
        for state in ("off", "ready"):
            c = Contract(state)
            c.bind("ael", "MOVIE")
            c.edge("AEL", "down", 1, 1)
            c.edge("MOVIE", "down", 2, 2)
            c.edge("AEL", "up", 3, 1)
            self.assertEqual((c.level, c.hold, c.ael_calls), (True, "MOVIE", ()))
            blocked = state == "ready"
            self.assertEqual(c.edge("FN3", "down", 4, 4), blocked)
            self.assertFalse(c.ael_calls)
            c.edge("MOVIE", "up", 5, 2)
            self.assertEqual(c.ael_calls, ("AEL0",) if blocked else ())
            self.assertIs(c.level, False if blocked else None)

    def test_c4_bad_fields_and_orphans(self):
        invalid = (None, True, False, 0, -1, 1 << 32, "8", 8.0)
        cases = [("RIGHT", "repeat", s, 7) for s in (*invalid, 6, 7)]
        cases += [("RIGHT", "long", 8, g) for g in (*invalid, 7.0, 6, 8)]
        cases += [("LEFT", k, 8, 7) for k in ("repeat", "long", "up")]
        cases += [("RIGHT", "down", 7, 7), ("FN2", "down", 8, 7),
                  ("RIGHT", "down", 8, 8), ("RIGHT", "unknown", 8, 7)]
        for event in cases:
            with self.subTest(event=event):
                c = Contract("ready")
                c.setup()
                self.assertTrue(c.edge("DOWN", "down", 6, 6))
                self.assertTrue(c.edge("RIGHT", "down", 7, 7))
                self.assertEqual(c.draft, [True, 4, True])
                self.assertFalse(c.edge(*event))
                self.assertEqual((c.state, c.cleared, c.clock), ("off", False, 7))
                self.assertEqual((c.draft, c.preset, c.assigned, c.live), (None, 3, True, {}))

    def test_c4_other_holds_and_manual_recovery(self):
        c = Contract("ready")
        self.assertTrue(c.edge("AFL", "down", 1, 1))
        self.assertTrue(c.edge("FN2", "down", 2, 2))
        self.assertFalse(c.edge("UP", "down", None, None))
        self.assertEqual((c.live, c.fault, c.notice), ({}, True, True))
        self.assertFalse(c.edge("AFL", "long", 3, 1))
        self.assertFalse(c.edge("FN2", "up", 4, 2))
        self.assertFalse(c.edge("AFL", "up", 5, 1))
        self.assertEqual(c.clock, 2)
        c.setup()
        self.assertIsNone(c.draft)
        c.manual_switch(2, False)
        self.assertFalse(c.cleared)
        self.assertFalse(c.edge("FN1", "down", 3, 3))
        self.assertFalse(c.edge("FN2", "down", 4, 4))
        self.assertEqual((c.state, c.notice, c.preset, c.clock), ("off", True, 4, 4))
        c.manual_switch(5, False)
        self.assertEqual((c.fault, c.notice, c.cleared, c.state), (False, False, True, "off"))
        self.assertFalse(c.edge("FN1", "up", 6, 3))
        self.assertFalse(c.edge("FN2", "up", 7, 4))
        self.assertTrue(c.edge("FN1", "down", 8, 8))
        self.assertEqual(c.state, "pending")

    def test_c4_second_down_cannot_commit(self):
        for assigned in (False, True):
            c = Contract("ready", assigned)
            c.setup()
            self.assertTrue(c.edge("DOWN", "down", 5, 5))
            self.assertFalse(c.edge("DOWN", "down", 7, 7))
            self.assertEqual((c.clock, c.draft, c.live, c.cleared), (5, None, {}, False))
            self.assertFalse(c.edge("RIGHT", "down", 8, 8))
            self.assertFalse(c.edge("OK", "down", 9, 9))
            self.assertEqual((c.state, c.assigned, c.preset), ("off", assigned, 3))

    def test_c5_retirement(self):
        c = Contract("pending", assigned=False)
        c.setup()
        self.assertFalse(c.edge("FN1", "down", 7, 7))
        c.close()
        self.assertEqual(c.live, {"FN1": (7, False, None)})
        self.assertFalse(c.edge("FN1", "up", 10, 7))
        c.setup()
        self.assertEqual((c.draft, c.live, c.clock), ([True, 3, False], {}, 10))
        for n in range(11, 111, 2):
            self.assertTrue(c.edge("UP", "down", n, n))
            self.assertEqual(c.live, {"UP": (n, True, None)})
            self.assertTrue(c.edge("UP", "up", n + 1, n))
            self.assertFalse(c.live)
        c.edge("FULL", "down", 111, 111)
        c.sleep()
        self.assertEqual((c.live, c.clock, c.state, c.draft), ({}, 111, "off", None))
        self.assertFalse(c.edge("FULL", "up", 112, 111))
        self.assertEqual((c.fault, c.clock), (True, 111))


# Four nominal source slots. Mutate the wire data, never the oracle state.
BAD = {"missing": None, "bool": True, "text": "10", "float": 10.0,
       "zero": 0, "negative": -1, "overflow": LIMIT + 1}


def press(key, first):
    return [(key, kind, n, first) for n, kind in enumerate(EDGES, first)]


def injections(key, slot, first=10, *, initial_clock=4):
    normal = press(key, first)
    head, tail = normal[:slot], normal[slot + 1:]
    _, kind, n, g = normal[slot]
    last = initial_clock if n == 10 else n - 1
    for label, bad in dict(BAD, stale=last - 1, tied=last).items():
        yield "seq-" + label, head + [(key, kind, bad, g)] + tail
    for label, bad in dict(BAD, mismatch=9).items():
        yield "gen-" + label, head + [(key, kind, n, bad)] + tail
    yield "duplicate", head + [normal[slot]] * 2 + tail
    # Keep every position reachable without ever pressing the orphan's key.
    prefix = [("LEFT" if key == "UP" else "UP", k, s, p) for _, k, s, p in head]
    for orphan in ("up", "repeat", "long"):
        yield "orphan-" + orphan, prefix + [(key, orphan, n, 7)] + tail


def movie_exposure_histories(base):
    """Interleave a Movie assignment with two independent toggle sources."""
    for action, toggle in product(MOVIE_EXPOSURE, ("FN3", "CUSTOM5")):
        bind = "bind-movie-" + action
        prefix = [bind, (toggle, "down", 5, 5), (toggle, "up", 6, 5)]
        follow = ["close", (toggle, "down", 15, 15), (toggle, "up", 16, 15)]
        yield base, "movie-latch", [*prefix, *press("MOVIE", 10), *follow]
        for slot in range(4):
            for _, events in injections("MOVIE", slot, initial_clock=6):
                yield base, "movie-latch-fault", [*prefix, *events, *follow]
        for first, second in (("AEL", "MOVIE"), ("MOVIE", "AEL"), ("MOVIE", toggle)):
            for reverse in (False, True):
                releases = [(first, 7), (second, 8)]
                if reverse:
                    releases.reverse()
                yield base, "movie-slot", [
                    *prefix, (first, "down", 7, 7), (second, "down", 8, 8),
                    *((key, "up", n, gen) for n, (key, gen) in enumerate(releases, 9)), *follow]
        yield base, "movie-sleep", [*prefix, ("MOVIE", "down", 7, 7), "sleep", *follow]


def movie_recording_histories(base):
    """Keep the original half-press across REC deliveries to the photo application."""
    half, release = ("HALF", "down", 5, 5), ("HALF", "up", 8, 5)
    for start, stop in product((None, "down"), repeat=2):
        yield base, "movie-stop", [half, ("MOVIE", start, 6, 6), ("MOVIE", stop, 7, 7), release]
    for kind in ("up", "repeat", "long"):
        yield base, "movie-orphan", [half, ("MOVIE", kind, 6, None), release]
    for kind in ("bogus", 5):
        yield base, "movie-edge", [half, ("MOVIE", kind, 6, 6)]
    # A registered or supplied unrelated function still needs a matching up.
    downs = [("MOVIE", "down", n, n) for n in (6, 7)]
    yield base, "movie-other", ["bind-movie-other", half, *downs]
    yield base, "movie-other", [half, *(event + ("other",) for event in downs)]


def assignment_histories(base):
    """Lose a caller lookup on rejection, or gain a registration after REC."""
    for key, action in product(("UP", "MOVIE"), ("afl", "toggle", "other")):
        # Cross into setup with a live photo press on half the starts.
        path = ["close"] if base[2] else []
        path.append((key, "down", 5, 5, action))
        if base[2]:
            path.append("open")
        yield base, "caller-rejection", [
            *path, (key, "down", 6, 6), "close", "reconcile", "clear", ("FN1", "down", 14, 14)]

    rec = ("MOVIE", None, 6, 6)
    for action in ("ael", "afl", "toggle", "other"):
        bind = "bind-movie-" + action
        yield base, "rec-registration", [rec, bind, ("MOVIE", "up", 7, 6)]
        yield base, "rec-registration", [
            ("HALF", "down", 5, 5), rec, bind, ("MOVIE", "repeat", 7, 6),
            ("MOVIE", "long", 8, 6), ("MOVIE", "up", 9, 6, "afl"), ("HALF", "up", 10, 5)]

    bind = "bind-movie-ael"
    later = ("MOVIE", "down", 7, 7)
    old = ("MOVIE", "up", 8, 6)
    for path in ([rec, "sleep", bind, old], [rec, later, bind, old],
                 [rec, bind, "close", later, old],
                 [rec, bind, "close", later, ("MOVIE", "up", 8, 7)],
                 [rec, bind, ("MOVIE", "repeat", 6, 6)],
                 [rec, bind, ("MOVIE", "long", 7, 6.0)],
                 [rec, bind, ("MOVIE", "up", 7, None)]):
        yield base, "rec-boundary", path


def setup_notice_histories(base, blocked):
    """Cross clearance, activation and distance with each way out of setup."""
    for released, enable, change in product((False, True), repeat=3):
        path = ["clutch", *blocked]
        if released:
            path.append("clear")
        path.append("open")
        if enable:
            path.extend(press("RIGHT", 14))
        if change:
            path.extend(press("DOWN", 18))
            path.extend(press("MAIN", 22))
        for key in ("OK", "MENU", "MOVIE", "AFL"):
            yield base, "setup-notice", [*path, *press(key, 26)]
        # A malformed OK discards the draft, even if the clutch is clear.
        yield base, "setup-notice", [*path, ("OK", "down", 26, None)]
        # Fn1 does not close setup. Its stock press spans cancellation,
        # sleep (which retires it), loss or a new mount of the same lens.
        for exit_events in (press("MENU", 27), ["sleep"], ["loss"], ["remount"]):
            yield base, "setup-notice", [
                *path, ("FN1", "down", 26, 26), *exit_events, ("FN1", "up", 31, 26),
                *press("FN1", 32)]


LENS_CHANGES = ("remount", "partial", "unknown", "loss")


def protection_histories(base):
    for levels, message in [(n, 0) for n in range(13)] + [(0, n) for n in (1, 2, 57, 58, 59, 69)]:
        yield base, "safety", [("FN2", "down", 5, 5), ("sample", 6, levels, message),
                                ("FN2", "up", 7, 5), *press("FN1", 8)]
        # No dismissal is necessary after an idle warning.
        dismiss = [] if base[0] == "off" else press("FN1", 14)
        yield base, "drain", [("sample", 5, levels, message), "reconcile", ("sample", 6, 0, 0),
                               "reconcile", "clear", *dismiss, *press("FN1", 18)]
    for stamp, phase, generation in ((None, None, None), (6, "up", 6), (6, None, 5),
                                     (True, None, None), (5, None, 5), (2**32, None, None)):
        yield base, "safety-fault", ["open", ("AEL", "down", 5, 5),
                                     ("sample", stamp, 0, 59, phase, generation),
                                     ("sample", 6, 0, 0), "reconcile", "clear", *press("FN1", 14)]
    for lens in ("sd", "partial", "unknown"):
        for edit in (["distance"], ["open", *press("DOWN", 14)]):
            yield base, "reject-grey", [lens, ("sample", 12, 0, 0), "clear", *edit, *press("RIGHT", 18),
                                         *press("OK", 22), *press("FN1", 26), *press("FN1", 30)]
        yield base, "profile", [lens, ("sample", 12, 0, 0), "clear", *press("FN1", 14), *press("FN1", 18), "remount"]


def lens_histories(base):
    state, _, _ = base
    if state != "off":
        for editor in (["strip-mode", *press("FN2", 5)], ["distance"], ["open"]):
            for held in (False, True):
                path = list(editor)
                if held:
                    path.append(("LEFT", "down", 10, 10))
                path.append("clock-failure")
                if held:
                    path.append(("LEFT", "up", 11, 10))
                yield base, "withdraw-editor", [*path, *press("RIGHT", 12), *press("MAIN", 16)]
    for change in LENS_CHANGES:
        sample = [] if change == "loss" else [("sample", 12, 0, 0)]
        # Keep the Fn2 owner across a remount. A repeat cannot reopen the strip.
        yield base, "lens-swap", [
            "strip-mode", ("FN2", "down", 5, 5), change,
            *press("FN2", 5)[1:], *sample, "clear", *press("FN1", 14), *press("FN1", 18)]
        for direction in ("LEFT", "MAIN", "RIGHT"):
            prefix = ["strip-mode", change, *sample, "clear"]
            if state != "off":
                prefix += press("FN1", 14)
            start = prefix + press("FN1", 18) + press("FN2", 22)
            for close in ("OK", "MENU", "HALF", "MOVIE"):
                yield base, "lens-strip", [*start, *press(direction, 26), *press(close, 30)]
            for close in ("OK", "MENU", "AFL", "unknown"):
                end = [close] if close == "unknown" else press(close, 26)
                yield base, "lens-menu", [*prefix, "distance", *press(direction, 22), *end]
        yield base, "lens-cycle", [change, *sample, "clear", *press("FN2", 14), *press("FN1", 18)]
        yield base, "lens-setup", [change, *sample, "clear", "open", *press("RIGHT", 14),
                                  *press("DOWN", 18), *press("RIGHT", 22), *press("OK", 26)]


def recovery_histories():
    """Idle observations, competing work and the settings available on any mount."""
    for state, initial in product(STATES, (1, 2, 6, 7, 8)):
        # A refusal can clear before Fn1 up. Its owner still consumes that
        # release. Pending and Ready instead withdraw on the first sample.
        down = [("FN1", "down", 6, 6)] if state == "off" else []
        up = [("FN1", "up", 12, 6)] if down else []
        for levels, message in ([(n, 0) for n in range(13)] +
                                [(0, n) for n in (1, 2, 57, 58, 59, 69)]):
            yield (state, True, False), "notice-update", [
                ("sample", 5, initial, 0), *down, ("sample", 7, levels, message),
                ("sample", 8, 0, 0), "reconcile", *up, "clear", *press("FN1", 14)]
    for state, assigned, lens, enable in product(STATES, (False, True), ("loss", "unknown"), (False, True)):
        toggle = press("RIGHT", 14) if enable else []
        yield (state, assigned, False), "unchanged-grey", [
            lens, ("sample", 12, 0, 0), "open", *toggle, *press("UP", 18),
            *press("RIGHT", 22), *press("OK", 26), *press("FN1", 30), *press("FN2", 34)]
    for state, stamp in product(STATES, (None, 4)):
        # C4 withdrawal must remember whether it interrupted a job.
        yield (state, True, False), "safety-order", [
            ("sample", stamp, 0, 0), ("sample", 5, 0, 0), "clear", *press("FN1", 14)]

    base = "off", True, False
    for lens, level, sample in product(("unknown", "gap"), (1, 6), (0, 3)):
        yield base, "notice-mount", [
            lens, ("sample", 5, level, 0), *press("FN1", 6),
            ("sample", 10, sample, 0), "clear", *press("FN1", 14)]
    # Missing input order latches C4. A numbered coverage gap only
    # invalidates clearance. Escaped bracket work also needs a witness.
    for stamp, message in product((None, 5), (0, 2)):
        cleanup = ["reconcile"] if message else []
        attempt = press("FN1", 6)
        yield base, "idle-remount", [
            ("sample", stamp, 12, message),
            *(["remount", *attempt] if stamp is None else [*attempt, "remount"]),
            ("sample", 12, 0, 0), *cleanup, "clear", *press("FN1", 14)]
    for prefix in (["loss", ("sample", 5, 0, 0), "remount"],
                   [("sample", 5, 12, 0)], ["empty"], ["uncovered"],
                   [*press("MOVIE", 5), ("sample", 9, 0, 0), "close"]):
        yield base, "idle-recovery", [*prefix, ("sample", 12, 0, 0), "clear", *press("FN1", 14)]
    for message in (2, 57, 58, 59):
        yield base, "work-recovery", [("sample", 5, 0, message), ("sample", 6, 12, 0),
                                      ("sample", 12, 0, 0), "clear", *press("FN1", 14)]
    yield base, "lens-notice", ["unknown", ("sample", 5, 0, 0), *press("FN1", 6),
                                "remount", ("sample", 12, 0, 0), "clear", *press("FN1", 14)]


def editor_histories():
    """Keep the saved 3 m across unchanged OK, or replace it with a real 1 m edit."""
    base = "off", True, False
    for lens in ("partial", "sd"):
        start = [*press("FN2", 5), "restart", lens]
        for edit in (["open", *press("UP", 14), *press("RIGHT", 18)],
                     ["distance"], ["distance", *press("LEFT", 14), *press("RIGHT", 18)],
                     [("sample", 12, 0, 0), "clear", "open", *press("RIGHT", 14)]):
            yield base, "keep-fallback", [*start, *edit, *press("OK", 22), "remount"]
        for edit in (["open", *press("DOWN", 14)], ["distance"]):
            yield base, "replace-fallback", [*start, *edit, *press("LEFT", 18),
                                             *press("OK", 22), "restart", "remount"]
    for lens, levels in product(("gap", "unknown", "partial"), (1, 2, 6, 7, 8)):
        yield base, "setup-blocked", [lens, ("sample", 12, levels, 0), "open", *press("RIGHT", 14),
                                      *press("UP", 18), *press("RIGHT", 22), *press("OK", 26)]


DAMAGED_SD = ("wrong-id-sd", "bad-pulse-sd", "duplicate-sd", *REJECTED_FILES)


def sd_histories():
    """Keep AEL held across the mount, then test AFL ownership after Fn1."""
    for state, lens in product(STATES, ("empty-sd", "filtered-sd", "empty-only", "filtered-only",
                                        "single-sd", *DAMAGED_SD, *BIN_FILES, *SD_FILES, *FAR_FILES, *SD_ONLY_FILES)):
        dismiss = [] if state == "off" else press("FN1", 14)
        yield (state, True, False), "sd-qualification", [
            ("AEL", "down", 5, 5), lens, ("AEL", "up", 6, 5), ("sample", 12, 0, 0),
            "clear", *dismiss, *press("FN1", 18), *press("AFL", 22)]


def histories():
    yield from recovery_histories()
    yield from editor_histories()
    yield from sd_histories()
    rng = Random(SEED)
    symbols = tuple(product(KEYS, EDGES))
    starts = list(product(STATES, (False, True), (False, True)))
    for state, assigned, editing in starts:
        base = state, assigned, editing
        if not editing:
            for lens in ("partial", "sd", "unknown"):
                yield base, "grey-assignment", [
                    lens, ("sample", 12, 0, 0), "clear", "open", *press("DOWN", 14),
                    *press("RIGHT", 18), *press("DOWN", 22), *press("RIGHT", 26),
                    *press("OK", 30), *press("FN1", 34)]
        if base == ("off", True, False):
            for lens in ("remount", "sd", "partial", "unknown"):
                yield base, "cold", [lens, "clear", *press("FN1", 14)]
                yield base, "restore", [*press("FN2", 5), "restart", lens, "restart", "remount"]
            for levels in (2, 5, 8, 11):
                for message in (2, 57, 58, 59, 69):
                    yield base, "refusal", [("sample", 5, levels, 0), *press("FN1", 6),
                                            ("sample", 10, 0, message), *press("FN1", 14)]
        if assigned and not editing:
            # A blocked first press and an interrupted selection leave the same notice.
            blocked = [("FN1", "down", 6, 6), ("FN1", "up", 7, 6)] if state == "off" else []
            yield from setup_notice_histories(base, blocked)
            yield from lens_histories(base)
            yield from protection_histories(base)
            for recovery in ([], ["clear"]):
                yield base, "fn2-notice", [
                    "clutch", *blocked, *press("FN2", 8), *recovery,
                    ("FN1", "down", 14, 14), ("FN1", "up", 15, 14),
                    ("FN1", "down", 16, 16), ("FN1", "up", 17, 16)]
        yield from assignment_histories(base)
        yield from movie_recording_histories(base)
        yield from movie_exposure_histories(base)
        for action, stale in (("afl", "ael"), ("ael", "afl")):
            for slot in range(4):
                path = press("MOVIE", 5)
                path[slot] += (stale,)
                yield base, "movie-stale", ["bind-movie-" + action, *path]
            # Without registration the caller supplies the action at down.
            path = press("MOVIE", 5)
            path[0] += (action,)
            yield base, "movie-caller", path
        # All length-two words, including every length-one prefix. A release
        # names the first down if one exists, otherwise a non-live generation.
        for (a, x), (b, y) in product(symbols, repeat=2):
            yield base, "pairs", [(a, x, 5, 5 if x == "down" else 3),
                                  (b, y, 6, 6 if y == "down" else 5)]
        for key in KEYS:
            for slot in range(4):
                for fault, events in injections(key, slot):
                    yield base, fault, events
            for change in ("close" if editing else "open", "sleep", "tick"):
                yield base, change, [(key, "down", 5, 5), change, (key, "repeat", 6, 5),
                                     (key, "long", 7, 5), (key, "up", 8, 5)]
            yield base, "limit", [(key, "down", LIMIT, LIMIT), (key, "up", 1, LIMIT)]
            yield base, "late-up", [(key, "down", 5, 5), (key, "up", 6, 5),
                                    (key, "down", 7, 7), (key, "up", 8, 5), (key, "up", 9, 7)]
        for held in ("HALF", "FN2", "UP"):
            yield base, "movie-held", [(held, "down", 5, 5), *press("MOVIE", 6),
                                       (held, "up", 10, 5)]
        for action in ASSIGNMENTS:
            bind = "bind-movie-" + action
            yield base, "movie-recovery", [
                bind, ("MOVIE", "down", 5, 5), "reconcile", ("MOVIE", "repeat", 6, 5),
                ("MOVIE", "long", 7, 5), ("MOVIE", "up", 8, 5), "reconcile", "clear"]
            for slot in range(4):
                for _, events in injections("MOVIE", slot):
                    yield base, "movie-fault", [bind, *events, "reconcile"]
            if base == ("off", True, False):
                yield base, "movie-preassigned", [
                    bind, ("FN1", "down", 5, 5), ("FN1", "up", 6, 5), *press("MOVIE", 7)]
        for prior, action in product((False, True), ASSIGNMENTS):
            prefix = ["bind-other"] if prior else []
            yield base, "rebind" if prior else "first-binding", [
                *prefix, ("HALF", "down", 5, 5), "bind-" + action,
                ("HALF", "up", 6, 5), "clear"]
        for close in ("OK", "MENU"):
            # Keep the original corpus for comparison. Despite the group name
            # "commit", the second DOWN has no intervening up and invokes C4.
            path = [(k, "down", n, n) for n, k in
                    enumerate(("DOWN", "MAIN", "DOWN", "RIGHT", close), 5)]
            yield base, "commit", path
            yield base, "rollback", path[:-1] + [(close, "down", 9, None)]
            if editing:
                for keys in (("RIGHT",), ("UP", "RIGHT"), ("DOWN", "MAIN")):
                    edits = [(k, "down", n, n) for n, k in enumerate(keys, 5)]
                    yield base, "rollback", edits + [(close, "down", 9, None)]
                yield base, "close-held", [("DOWN", "down", 5, 5), (close, "down", 6, 6),
                                          ("DOWN", "up", 7, 5)]
        if not editing:
            yield base, "stock-afl", [("AFL", "down", 5, 5), ("FN1", "down", 6, 6),
                                      ("FN1", "up", 7, 6), ("AFL", "up", 8, 5)]
            yield base, "two-owners", [("FN2", "down", 5, 5), ("AFL", "down", 6, 6),
                                       ("RIGHT", "down", 6, 6), ("AFL", "repeat", 7, 6),
                                       ("FN2", "long", 8, 5), ("AFL", "up", 9, 6),
                                       ("FN2", "up", 10, 5)]
            yield base, "reuse", [("UP", "down", 5, 6), ("FN2", "down", 5, 5)]
        # Neither assigned shortcut is available during an input fault.
        # The first fresh Fn1 after clearance can start a new selection.
        for key in FN:
            path = [(key, "down", 5, 5), ("FULL", "up", 6, 3),
                    (key, "repeat", 7, 5), (key, "up", 8, 5)]
            for n in (9, 11, 14, 16):
                if n == 14:
                    path.append("clear")
                path.extend([("FN1", "down", n, n), ("FN1", "up", n + 1, n)])
            yield base, "recovery", path
        for _ in range(24):
            # Producer state is separate from delivery. Cross setup boundaries
            # with outstanding presses and interleave a large controller ID.
            events, held = [], {}
            change = "close" if editing else "open"
            for n in range(5, 37):
                if n in (10, 23):
                    events.append(change)
                    change = "open" if change == "close" else "close"
                if n == 16:
                    events.append("tick")
                if held and rng.randrange(2):
                    key = rng.choice(sorted(held))
                    kind = rng.choice(EDGES[1:])
                    events.append((key, kind, n, held[key]))
                    if kind == "up":
                        del held[key]
                else:
                    key = rng.choice(PHOTO_KEYS)
                    held[key] = n
                    events.append((key, "down", n, n))
            yield base, "seeded", events

    # Also move each fault through all 32 positions of a seeded longer
    # history. Keep setup open and every earlier press complete, so a
    # closing key or lost release cannot cause a premature first failure.
    pool = [k for k in PHOTO_KEYS if k not in ("MENU", "OK", "AFL")]
    for position in range(32):
        keys = rng.sample(pool, 8)
        path = [e for i, key in enumerate(keys) for e in press(key, 10 + 4 * i)]
        i, slot = divmod(position, 4)
        start = i * 4
        for fault, events in injections(keys[i], slot, 10 + start):
            mutated = path[:start] + events + path[start + 4:]
            yield starts[position % len(starts)], "long-" + fault, mutated


class Driver:
    """Translate wire events only. Both adapters see the same synthetic inputs."""

    def __init__(self, *, native=False):
        self.native = native
        here = Path(__file__).resolve().parent
        sys.path.insert(0, str(here))
        try:
            from body import Body
            from snap_focus_session import SnapFocusSession
            from controls import CHANGES, KEYS as codes, MOVIE_PRESS
            from lock_checks import cases
            from protocol import Op
            from readiness.adapter_inputs import sd_tables
            from snap_focus_locks import Binding
            from workflow import PROFILES, synthetic_lenses
        finally:
            sys.path.remove(str(here))
        self.Body, self.Session, self.op = Body, SnapFocusSession, Op
        self.table = synthetic_lenses()
        self.sd_tables = sd_tables(self.table)
        self.lens = PROFILES[0].lens_id
        self.codes = {k: codes[name] for k, name in zip(
            ("HALF", "FULL", *SETUP[:6], *FN),
            ("1ST_RELEASE", "2ND_RELEASE", "UP_KEY", "DOWN_KEY", "LEFT_KEY",
             "RIGHT_KEY", "OK_KEY", "MENU_KEY", "CUSTOM_KEY", "CUSTOM2_KEY"), strict=True)}
        self.codes.update(MAIN=CHANGES["MAIN_DIAL"], SUB=CHANGES["SUB_DIAL"], MOVIE=(MOVIE_PRESS, 0x50))
        self.bindings = dict(afl=Binding(9), mixed=Binding("mixed"), split=Binding("split"),
                             unknown=Binding(None), ael=Binding(7, profile=0), other=Binding("other"),
                             toggle=Binding(8), denied=Binding(7, profile=2, guard=False))
        # Use logical input IDs for toggles with no verified raw button codes.
        self.locks = {"FN3": (0x68, Binding(8)), "CUSTOM5": (0x6C, Binding(7, profile=0, toggle=True))}
        # Public fixture records only. Action 7, MF profiles 0 and 2, hold.
        for key, code, profile in (("AEL", "0x90", 0), ("AFL", "0x94", 2)):
            row = dict(action=7, profile=profile, result=0)
            entry = dict(callback=dict(logical=code), ordinary=[row], alternate=[])
            logical, _, binding, _ = next(cases(dict(assignments=[entry])))
            self.locks[key] = logical, binding
        self.names = {logical: key for key, (_, logical) in self.codes.items()}
        self.names.update({logical: key for key, (logical, _) in self.locks.items()})
        self.names[0x8C] = "GRIP"

    def start(self, state, assigned, editing):
        b = self.body = self.Body(mode="MF", assigned=True, native=self.native)
        s = self.session = self.Session("MF", assigned=True)
        self.previous = {b: None, s: None}
        self.mount = b.attach(self.lens, self.table)
        s.observe_lens(self.lens, self.table)
        self.send(("sample", 1, 0, 0), 1)
        self.manual(4 if state == "off" else 2, False)
        if state != "off":
            raw, logical = self.codes["FN1"]
            b.route(raw, sequence=3, generation=3)
            _, target = s.key_event(logical, sequence=3, generation=3, now=3, deadline=103,
                                    tolerance=1)
            b.route(raw + 0x10000, sequence=4, generation=3)
            s.key_event(logical + 1, sequence=4, generation=3, now=3, deadline=103)
            if state == "ready":
                b.trace.ack()
                b.observe(self.op.STOP, value=1)
                b.observe(self.op.QUERY)
                b.trace.copied(100)
                b.observe(self.op.ENQUEUE)
                b.observe(self.op.CALLBACK)
                engine = s.controller
                engine.complete_a3(target, 0, 4, now=4)
                stop = engine.observe_stop(target, 5, now=5)
                query = engine.activate_query(target, 6, now=6)
                copy = query.response_copied(7, 4, 100)
                engine.observe_enqueue(query, 8, 0, now=8)
                engine.complete_query(query, 0, copy, now=9, stop=stop, sequence=9)
        b.assigned = s.assigned = assigned
        if editing:
            b.open_setup()
            s.open_setup()

    def manual(self, n, engaged):
        self.body.manual(self.mount, engaged, sequence=n)
        self.session.manual_switch(self.session.session, n, engaged)

    def send(self, event, now):
        b, s = self.body, self.session
        self.previous = {a: a.locks.last_decision for a in (b, s)}
        if event == "open":
            b.open_setup()
            s.open_setup()
        elif event == "close":
            b.enter("photo")
            s.set_photo(True)
        elif event == "restart":
            import json
            b.restart()
            self.session = self.Session("S-AF", preference=json.loads(b.store.record))
            self.session.locks.clock = s.key_clock
            self.previous[self.session] = None
            self.mount = 0
        elif event == "sleep":
            b.enter("sleep")
            s.sleep()
        elif event == "strip-mode":
            b.live_strip = s.live_strip = True
        elif event == "distance":
            b.open_distance_menu()
            s.open_distance_menu()
        elif event in ("empty", "uncovered") or isinstance(event, tuple) and event[0] == "sample":
            from snap_focus_controller import SafetySnapshot
            _, stamp, value, message, *extra = event if isinstance(event, tuple) else ("sample", 5, 0, 0)
            phase, generation = extra or (None, None)
            readings = (value % 3, (value // 3) % 2, value // 6)
            def observe(adapter):
                sample = None if event == "empty" else SafetySnapshot(
                    adapter._mount_session, readings, readings, 0, event != "uncovered", value < 12, True)
                return adapter.observe_safety(sample, sequence=stamp, generation=generation,
                                              edge=phase, message=message)
            return observe(b), observe(s)
        elif event in self.sd_tables:
            table = self.sd_tables[event]
            lens = FILES[event]["identity"].hex() if event in FILES else self.lens
            self.mount = b.attach(lens, table)
            s.observe_lens(lens, table, remount=True)
        elif event in (*LENS_CHANGES, "gap"):
            lens = {"remount": self.lens, "partial": "synthetic-partial",
                    "gap": "synthetic-gap", "unknown": "unidentified", "loss": None}[event]
            self.mount = b.attach(lens, self.table)
            s.observe_lens(lens, self.table, remount=True)
        elif event == "tick":
            b.observe(self.op.TICK, seq=1000, now=now)
            s.controller.observe_sequence(1000)
            s.observe_time(now)
        elif event == "clock-failure":
            b.observe(self.op.TICK, now=0)
            s.observe_time(0)
        elif event == "clutch":
            self.manual(5, True)
        elif event == "clear":
            self.manual(13, False)
        elif event == "reconcile":
            b.reconcile_focus()
            s.reconcile_focus()
        elif isinstance(event, str) and event.startswith("bind-"):
            key = 0x50 if event.startswith("bind-movie-") else 0x8C
            for adapter in (b, s):
                adapter.bind_lock(key, self.bindings[event.rsplit("-", 1)[1]])
        else:
            key, kind, n, g, *caller = event
            args = dict(sequence=n, generation=g, edge=kind, now=now)
            if caller:
                args["binding"] = self.bindings[caller[0]]
            if key in self.locks:
                return tuple(a.lock_edge(*self.locks[key], **args).consumed for a in (b, s))
            raw, logical = self.codes[key]
            if kind == "up" and key not in ("MAIN", "SUB"):
                raw += 0x10000
                logical += 1
                del args["edge"]
            consumed = b.route(raw, focus_neutral=True, delta=1, **args)
            s.key_event(logical, focus_neutral=True, delta=1, deadline=now + 100,
                        tolerance=1, **args)
            return consumed, s.last_consumed
        return None, None

    def observe(self, routes, now):
        b, s = self.body, self.session
        for adapter, consumed, status, clear, notice in (
                (b, routes[0], b.status, b.trace.oracle.clear, b.status),
                (s, routes[1], s.controller.state(now), s.manual is False, s.notice)):
            d = adapter.draft
            draft = None if d is None else (d.row, d.enabled, d.distance, d.assigned)
            owners = {self.names[k]: v for k, v in adapter.held.items()}
            warnings = {self.names[k] for k in adapter.locks.focus_keys}
            pending = b.trace.oracle.focus_pending if adapter is b else s.controller.focus_pending
            lock = adapter.locks
            # A non-lock event may leave the preceding decision intact.
            decision = lock.last_decision
            calls = () if decision is None or decision is self.previous[adapter] else decision.calls
            mounted = b.lens is not None if adapter is b else s.session is not None
            yield (consumed, adapter.active, status == "ready", clear,
                   draft, adapter.distance, adapter.assigned,
                   notice if notice in ("unsupported", "touch_shutter", "focus_bracketing")
                   else notice == "unavailable",
                   owners, adapter.locks.fault, adapter.photo_available, warnings,
                   pending, lock.latched, None if lock.slot is None else self.names[lock.slot],
                   tuple(call for call in calls if call.startswith("AEL")), mounted,
                   status == "pending", adapter.availability,
                   (adapter.picker.kind, adapter.picker.distance) if adapter.picker else None,
                   adapter.source, () if adapter._restore is ... else (adapter._restore,), adapter.key_clock)


def expected(c, event):
    consumed = None
    if event == "open":
        c.setup()
    elif event == "close":
        c.return_to_photo()
    elif event == "restart":
        c.restart()
    elif event == "sleep":
        c.sleep()
    elif event == "strip-mode":
        c.strip_mode = True
    elif event == "distance":
        c.distance_menu()
    elif event == "clock-failure":
        c.clock_failure()
    elif event in ("empty", "uncovered"):
        consumed = c.safety(5, 12, 0)
    elif isinstance(event, tuple) and event[0] == "sample":
        consumed = c.safety(*event[1:])
    elif event == "sd":
        c.lens_change(True, sd=(1000, 2000, 5000, None))
    elif event in ("empty-sd", "filtered-sd", *BIN_FILES):
        c.lens_change(True)
    elif event in FAR_FILES:
        c.lens_change(True, sd=(5000, None))
    elif event in ("single-sd", *SD_FILES):
        c.lens_change(True, sd=(2000,))
    elif event in ("empty-only", "filtered-only", *SD_ONLY_FILES):
        c.lens_change(True, ())
    elif event in DAMAGED_SD:
        c.lens_change(True, sd=None)
    elif event in (*LENS_CHANGES, "gap"):
        available = {"remount": DISTANCES, "partial": (1000, 2000, 5000, None),
                     "gap": (300, 1000), "unknown": (), "loss": ()}
        c.lens_change(event != "loss", available[event])
    elif event == "clutch":
        c.manual_switch(5, True)
    elif event == "clear":
        c.manual_switch(13, False)
    elif event == "reconcile":
        c.reconcile()
    elif isinstance(event, str) and event.startswith("bind-movie-"):
        c.bind(event.removeprefix("bind-movie-"), "MOVIE")
    elif isinstance(event, str) and event.startswith("bind-"):
        c.bind(event[5:])
    elif event not in (None, "tick"):
        consumed = c.edge(*event)
    d = c.draft
    draft = None if d is None else (c.row, d[0], DISTANCES[d[1]], d[2])
    owners = {key: owner for key, (_, owner, _) in c.live.items()}
    return (consumed, c.state != "off", c.state == "ready", c.cleared, draft,
            DISTANCES[c.preset], c.assigned, c.reason or c.notice, owners, c.fault, c.photo,
            c.warnings.copy(), c.needs_witness, c.level, c.hold,
            c.ael_calls if consumed is not None else (), c.mounted, c.state == "pending",
            tuple(mm in c.available for mm in DISTANCES),
            (c.picker[0], DISTANCES[c.picker[1]]) if c.picker else None, c.source,
            () if c.saved is None else (DISTANCES[c.saved],), c.clock)


FIELDS = ("consumed", "active", "ready", "clear", "draft", "distance", "assignment",
          "unavailable", "owners", "fault", "photo", "warnings", "focus-pending",
          "level", "hold", "ael-calls", "mounted", "pending", "available", "picker", "source",
          "deferred", "clock")
ADAPTERS = ("Body", "SnapFocusSession")


def compare_steps(driver, base, events):
    """Reproduce each difference from just its initial conditions and prefix."""
    state, assigned, editing = base
    c = Contract(state, assigned, clock=4)
    if editing:
        c.setup()
    driver.start(*base)
    initial = expected(c, None)
    for name, actual in zip(ADAPTERS, driver.observe((None, None), 10), strict=True):
        if actual != initial:
            raise AssertionError((name, "fixture", base, initial, actual))
    for i, event in enumerate(events):
        previous_preset = c.preset
        want = expected(c, event)
        now = 12 + i
        previous = driver.body.store.record
        routes = driver.send(event, now)
        if isinstance(event, tuple) and event[:2] == ("OK", "down"):
            if c.preset == previous_preset and driver.body.store.record != previous:
                raise AssertionError("OK without a distance change altered stored bytes")
            if c.preset != previous_preset and driver.body.store.read() != DISTANCES[c.preset]:
                raise AssertionError("OK did not save the selected distance")
        yield want, tuple(driver.observe(routes, now))


def signature(want, got):
    """A plus means unexpectedly true/present. A minus means unexpectedly absent."""
    fields = []
    for key, a, b in zip(FIELDS, want, got, strict=True):
        if a == b:
            continue
        if key == "draft":
            key = "+draft" if a is None else "-draft" if b is None else "draft-edit"
        elif key == "clock":
            key = ("+" if b > a else "-") + key
        elif key not in ("distance", "owners", "warnings", "level", "hold", "ael-calls"):
            key = ("+" if b else "-") + key
        fields.append(key)
    return tuple(fields)


def minimize(driver, base, path, predicate):
    """Keep the triggering event. Drop context while the observation survives."""
    i = 0
    while i < len(path) - 1:
        candidate = path[:i] + path[i + 1:]
        if predicate(list(compare_steps(driver, base, candidate))):
            path, i = candidate, 0
        else:
            i += 1
    return path


class Differential(unittest.TestCase):
    def check_idle_lens_notices(self, driver):
        """A remount clears a grey-row notice but cannot repair an input fault."""
        def replay(events):
            rows = []
            for want, actual in compare_steps(driver, ("off", True, False), events):
                self.assertEqual(actual, (want, want))
                rows.append(dict(zip(FIELDS, want, strict=True)))
            self.assertFalse(rows[-1]["active"] or rows[-1]["unavailable"] or rows[-1]["fault"])
            return rows

        grey = replay(["partial", ("sample", 12, 0, 0), "clear", *press("FN2", 14), *press("FN1", 18),
                       "distance", *press("LEFT", 22), *press("OK", 26), "remount"])
        self.assertTrue(grey[-2]["unavailable"])
        self.assertEqual(grey[-1]["distance"], 5000)
        fault = replay([("FN1", "down", None, None), "loss", "remount", ("sample", 12, 0, 0), "clear"])
        self.assertTrue(all(row["fault"] and row["unavailable"] for row in fault[:-1]))
        for message in (0, 2):
            cleanup = ["reconcile"] if message else []
            fault = replay([("sample", None, 0, message), "remount", ("sample", 12, 0, 0),
                            *cleanup, "clear"])
            self.assertTrue(all(row["fault"] and row["unavailable"] for row in fault[:-1]))
            self.assertEqual(fault[1]["focus-pending"], bool(message))
            self.assertTrue(fault[-1]["clear"])

    def check_setup_with_release(self, driver):
        """Positive controls, separate from the original double-down histories."""
        for close, result in (("OK", (3000, False)), ("MENU", (2000, True))):
            events = [("DOWN", "down", 5, 5), ("MAIN", "down", 6, 6), ("DOWN", "up", 7, 5),
                      ("DOWN", "down", 8, 8), ("RIGHT", "down", 9, 9), (close, "down", 10, 10)]
            for want, actual in compare_steps(driver, ("ready", True, True), events):
                self.assertEqual(actual, (want, want))
            self.assertEqual((driver.body.distance, driver.body.assigned), result)

    def test_both_adapters(self):
        try:
            driver = Driver()
            self.compare(driver)
            self.check_setup_with_release(driver)
            self.check_idle_lens_notices(driver)
        except (ImportError, AttributeError, TypeError) as error:
            # A change in the calling convention is distinct from a broken
            # implementation. Never turn errors inside an adapter into skips.
            frame = error.__traceback__
            while frame.tb_next:
                frame = frame.tb_next
            if frame.tb_frame.f_code.co_filename != __file__:
                raise
            if not isinstance(frame.tb_frame.f_locals.get("self"), Driver):
                raise
            if isinstance(error, TypeError) and "argument" not in str(error):
                raise
            reason = f"Contract driver API mismatch at line {frame.tb_lineno}: {error}"
            print(reason)
            self.skipTest(reason)

    def compare(self, driver):
        coverage, mismatches, failures, behavior = Counter(), Counter(), Counter(), Counter()
        fields = {name: Counter() for name in ADAPTERS}
        first = Counter()
        examples, effects = {}, {}
        steps = disagreements = 0
        for base, group, events in histories():
            coverage[group] += 1
            seen, visible = set(), set()
            for i, (want, results) in enumerate(compare_steps(driver, base, events)):
                steps += 1
                disagreements += results[0] != results[1]
                for name, got in zip(ADAPTERS, results, strict=True):
                    if got == want:
                        continue
                    mismatches[name] += 1
                    diff = signature(want, got)
                    fields[name].update(diff)
                    for field in diff:
                        if (name, field) not in effects or i + 1 < len(effects[name, field][-1]):
                            effects[name, field] = base, events[:i + 1]
                    if got[:-1] != want[:-1]:
                        visible.add(name)
                    if name in seen:
                        continue
                    seen.add(name)
                    failures[name, group] += 1
                    key = (name if results[0] != results[1] else "Both", diff)
                    if key[0] != "Both" or name == ADAPTERS[0]:
                        first[key] += 1
                    if key not in examples or i + 1 < len(examples[key][-1]):
                        examples[key] = base, events[:i + 1]
            behavior.update(visible)
        print(f"Contract seed {SEED}, {len(KEYS)} keys, {sum(coverage.values())} histories, "
              f"{steps} steps per adapter, {disagreements} cross-adapter differences. "
              f"Histories by group: {dict(coverage)}")
        self.assertEqual(coverage["pairs"], 12 * (15 * 4) ** 2)
        self.assertEqual(coverage["movie-held"], 36)
        self.assertEqual(coverage["movie-fault"], 12 * 6 * 4 * 21)
        self.assertEqual(coverage["movie-recovery"], 12 * 6)
        self.assertEqual(coverage["movie-preassigned"], 6)
        self.assertEqual((coverage["first-binding"], coverage["rebind"]), (72, 72))
        self.assertEqual(coverage["movie-latch"], 12 * 4 * 2)
        self.assertEqual(coverage["movie-latch-fault"], 12 * 4 * 2 * 4 * 21)
        self.assertEqual(coverage["movie-slot"], 12 * 4 * 2 * 6)
        self.assertEqual(coverage["movie-sleep"], 12 * 4 * 2)
        self.assertEqual(coverage["movie-stale"], 12 * 2 * 4)
        self.assertEqual(coverage["movie-caller"], 12 * 2)
        self.assertEqual(coverage["movie-stop"], 12 * 4)
        self.assertEqual(coverage["movie-orphan"], 12 * 3)
        self.assertEqual(coverage["movie-edge"], 12 * 2)
        self.assertEqual(coverage["movie-other"], 12 * 2)
        self.assertEqual(coverage["caller-rejection"], 12 * 2 * 3)
        self.assertEqual(coverage["rec-registration"], 12 * 4 * 2)
        self.assertEqual(coverage["rec-boundary"], 12 * 7)
        self.assertEqual(coverage["fn2-notice"], 6)
        self.assertEqual(coverage["setup-notice"], 3 * 2**3 * 9)
        for group in ("lens-swap", "lens-cycle", "lens-setup"):
            self.assertEqual(coverage[group], 12)
        for group in ("lens-strip", "lens-menu"):
            self.assertEqual(coverage[group], 144)
        self.assertEqual(coverage["withdraw-editor"], 2 * 3 * 2)
        self.assertEqual((coverage["safety"], coverage["drain"], coverage["safety-fault"],
                          coverage["reject-grey"], coverage["profile"]), (57, 57, 18, 18, 9))
        self.assertEqual((coverage["cold"], coverage["restore"], coverage["grey-assignment"],
                          coverage["refusal"]), (4, 4, 18, 20))
        self.assertEqual((coverage["keep-fallback"], coverage["replace-fallback"],
                          coverage["setup-blocked"]), (8, 4, 15))
        self.assertEqual((coverage["unchanged-grey"], coverage["idle-recovery"],
                          coverage["work-recovery"], coverage["lens-notice"]), (24, 5, 4, 1))
        self.assertEqual(coverage["safety-order"], 6)
        self.assertEqual(coverage["idle-remount"], 4)
        self.assertEqual(coverage["sd-qualification"], 249)
        self.assertEqual(coverage["notice-update"], 285)
        self.assertEqual(coverage["notice-mount"], 8)
        self.assertEqual((sum(coverage.values()), steps), (77336, 332600))
        for fault, _ in injections("UP", 0):
            self.assertEqual(coverage[fault], 12 * 15 * 4, fault)
            self.assertEqual(coverage["long-" + fault], 32, fault)
        for name in ADAPTERS:
            counts = {g: failures[name, g] for g in coverage if failures[name, g]}
            print(f"{name}: {sum(counts.values())} divergent histories, "
                  f"{behavior[name]} excluding clock-only differences, "
                  f"{mismatches[name]} divergent steps. Differences by field: {dict(fields[name])}. "
                  f"Histories by group: {counts}")
        if examples:
            lines = []
            for (name, diff), (base, path) in examples.items():
                indexes = (0, 1) if name == "Both" else (ADAPTERS.index(name),)

                def reproduces(steps):
                    if any(a != results[j] for a, results in steps[:-1] for j in indexes):
                        return False
                    want, results = steps[-1]
                    return all(signature(want, results[j]) == diff for j in indexes)

                path = minimize(driver, base, path, reproduces)
                lines.append(f"{name} {first[name, diff]} {' '.join(diff)} from {base} {path}")
            for (name, field), (base, path) in effects.items():
                if any(field in d and who in (name, "Both") for who, d in examples):
                    continue
                j = ADAPTERS.index(name)

                def subsequent(steps):
                    want, results = steps[-1]
                    return (any(a != r[j] for a, r in steps[:-1])
                            and field in signature(want, results[j]))

                path = minimize(driver, base, path, subsequent)
                lines.append(f"{name} subsequent {field} from {base} {path}")
            self.fail("Minimal examples per first difference (+ excess, - missing). "
                      "Start (state, assigned, setup), then (key, edge, sequence, generation):\n"
                      + "\n".join(lines))
