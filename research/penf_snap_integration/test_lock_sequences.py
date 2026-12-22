"""Paired lock histories with independent service and ownership predictions."""

from copy import deepcopy
from itertools import product
import unittest

from controls import KEYS, MOVIE_PRESS, MOVIE_RELEASE
from lock_checks import fixtures
from lock_oracle import Oracle
from readiness.adapter_inputs import check_adapters
from test_button_ownership import clear, compare, mutations, seeds, send
from snap_focus_locks import Binding, CONTROLS, SOURCES

BINDINGS = {
    "hold": Binding(7, profile=1),
    "toggle": Binding(8),
    "afl": Binding(9),
    "denied": Binding(7, profile=2, guard=False),
    "split": Binding("split"),
    "mixed": Binding("mixed"),
    "other": Binding("other"),
    "unknown": Binding(None),
}
KEYS_BY_ID = {key: name for name, (_, key) in KEYS.items()}
KEY, FIXED = 0x94, 0xFC


class LockSequences(unittest.TestCase):
    def deliver(self, pair, model, key, route, seq, gen, phase, anomaly=False):
        expected = model.deliver(key, route, seq, gen, phase)
        binding = BINDINGS[route]
        if key in KEYS_BY_ID:
            owned = send(pair, KEYS_BY_ID[key], seq, gen, phase, binding=binding)
            self.assertEqual(owned, expected[0])
        else:
            for adapter in pair:
                decision = adapter.lock_edge(key, binding, sequence=seq, generation=gen, edge=phase)
                self.assertEqual(decision, expected)
        self.assertEqual(model.fault, anomaly)
        compare(pair, model)
        for adapter in pair:
            lock = adapter.locks
            self.assertEqual(lock.last_decision, expected)
            self.assertEqual((lock.slot, lock.latched, lock.focus_keys),
                             (model.slot, model.latched, model.warnings))
        self.assertEqual(model.focus_pending, pair[0].trace.oracle.focus_pending)

    def inject(self, pair, model, key, route, seq, gen, phase):
        faults = releases = 0
        for bad in mutations(model.clock, seq, gen, phase):
            branch, prediction = deepcopy((pair, model))
            with self.subTest(route=route, key=key, phase=phase, bad=bad):
                self.deliver(branch, prediction, key, route, *bad, anomaly=True)
                faults += 1
                for i, (held, (down, _)) in enumerate(model.live.items()):
                    self.deliver(branch, prediction, held, "other", 20 + i, down, "up", True)
                    releases += 1
        self.deliver(pair, model, key, route, seq, gen, phase)
        return faults, releases

    def test_inject_at_every_lock_step(self):
        points = faults = releases = 0
        for initial, assigned, setup, base in seeds():
            keys = [KEY]
            if not setup:
                keys.append(0x34)
            if not assigned:
                keys.extend((0x5C, 0x60))
            for key, route in product(keys, BINDINGS):
                pair = deepcopy(base)
                model = Oracle(initial, assigned, 2 if initial == "off" else 4)
                if setup:
                    model.draft = (initial != "off", 2000, assigned, 0)
                compare(pair, model)
                for seq, phase in enumerate(("down", "repeat", "long", "up"), 10):
                    with self.subTest(initial=initial, assigned=assigned, setup=setup):
                        counts = self.inject(pair, model, key, route, seq, 10, phase)
                        faults += counts[0]
                        releases += counts[1]
                        points += 1
        self.assertEqual((points, faults, releases), (960, 22320, 16560))

    def test_two_key_interleavings_and_shared_slot(self):
        points = faults = releases = 0
        for initial, pair in fixtures(False):
            for first, second, reverse in product(BINDINGS, BINDINGS, (False, True)):
                with self.subTest(initial=initial, first=first, second=second, reverse=reverse):
                    branch = deepcopy(pair)
                    model = Oracle(initial, False, 2 if initial == "off" else 4)
                    keys = [(FIXED, first, 10), (KEY, second, 11)]
                    for phase, start in (("down", 10), ("repeat", 12), ("up", 14)):
                        if reverse and phase == "up":
                            keys.reverse()
                        for i, (key, route, gen) in enumerate(keys):
                            counts = self.inject(branch, model, key, route, start + i, gen, phase)
                            points += 1
                            faults += counts[0]
                            releases += counts[1]
        self.assertEqual((points, faults, releases), (3072, 71680, 94720))

    def test_movie_shortcut_continuations_keep_the_explicit_down_assignment(self):
        for initial, pair in fixtures(False):
            body, session = pair
            owner = initial != "off"
            for seq, phase in enumerate(("down", "repeat", "long", "up"), 10):
                release = phase == "up"
                args = dict(sequence=seq, generation=10, edge=phase,
                            binding=Binding(9) if phase == "down" else None)
                self.assertEqual(body.route(MOVIE_RELEASE if release else MOVIE_PRESS, **args), owner)
                session.key_event(0x50 + release, now=seq, deadline=103, **args)
                self.assertEqual(session.last_consumed, owner)
                check_adapters(*pair)
                self.assertEqual((body.key_clock, body.status), (seq, initial))
                self.assertEqual(body.held, {} if release else {0x50: owner})

    def test_full_table_has_only_live_keys(self):
        self.assertEqual((len(CONTROLS), len(SOURCES)), (24, 18))
        body, session = pair = next(fixtures(False))[1]
        for seq, key in enumerate(sorted(CONTROLS), 10):
            if key in SOURCES:
                for adapter in pair:
                    adapter.lock_edge(key, Binding("other"), sequence=seq, generation=seq)
            else:
                name = KEYS_BY_ID.get(key, "MAIN_DIAL" if key == 0xad else "SUB_DIAL")
                send(pair, name, seq, seq, "down", focus_neutral=True)
            check_adapters(*pair)
            self.assertEqual(len(body.held), seq - 9)
        for seq, key in enumerate(sorted(CONTROLS), 40):
            if key in SOURCES:
                for adapter in pair:
                    adapter.lock_edge(key, None, sequence=seq, generation=seq - 30, edge="up")
            else:
                name = KEYS_BY_ID.get(key, "MAIN_DIAL" if key == 0xad else "SUB_DIAL")
                send(pair, name, seq, seq - 30, "up")
            check_adapters(*pair)
            self.assertEqual(len(body.held), 63 - seq)
        self.assertFalse(session.locks.fault)

    def test_bound_arrow_keeps_setup_owner_and_releases_after_cancel(self):
        for initial, _, setup, pair in seeds():
            if not setup:
                continue
            for adapter in pair:
                adapter.bind_lock(0x34, Binding(9))
            self.assertTrue(send(pair, "UP_KEY", 10, 10))
            self.assertTrue(send(pair, "MENU_KEY", 11, 11))
            self.assertTrue(send(pair, "UP_KEY", 12, 10, "up"))
            self.assertTrue(send(pair, "MENU_KEY", 13, 11, "up"))
            self.assertFalse(pair[0].held or pair[0].locks.conflicting)
            self.assertEqual(pair[0].status, initial)

    def test_cross_key_fault_cancels_both_claims_without_applying_setup(self):
        for assigned, key in product((False, True), ("CUSTOM_KEY", "CUSTOM2_KEY")):
            body, session = pair = dict(fixtures(False))["ready"]
            for adapter in pair:
                adapter.assigned = assigned
            self.assertTrue(send(pair, "UP_KEY", 10, 10, binding=Binding(9)))
            self.assertEqual(send(pair, key, 11, 11), assigned)
            for adapter in pair:
                adapter.open_setup()
            self.assertTrue(send(pair, "RIGHT_KEY", 12, 12))
            before = body.distance, body.assigned, body.store.record
            self.assertFalse(send(pair, "MAIN_DIAL", 12))
            self.assertEqual((body.distance, body.assigned, body.store.record), before)
            for seq, name, down in ((13, key, 11), (14, "UP_KEY", 10), (15, "RIGHT_KEY", 12)):
                self.assertFalse(send(pair, name, seq, down, "up"))
                self.assertEqual((body.status, body.draft, body.held), ("unavailable", None, {}))
            clear(pair, 16)
            self.assertEqual(body.status, "off")

    def test_orphan_cannot_reconcile_a_possible_stock_afl(self):
        body, session = pair = next(fixtures(False))[1]
        for adapter in pair:
            adapter.bind_lock(0x5C, Binding(9))
        self.assertFalse(send(pair, "CUSTOM_KEY", 10, 10))
        self.assertFalse(send(pair, "CUSTOM_KEY", 11, None, "up"))
        for adapter in pair:
            adapter.bind_lock(0x5C, None)
            adapter.assigned = True
        self.assertFalse(send(pair, "CUSTOM_KEY", 12, 10, "up"))
        for adapter in pair:
            adapter.reconcile_focus()
            self.assertTrue(adapter.locks.conflicting)
        clear(pair, 13)
        self.assertEqual(body.status, "unavailable")
        for adapter in pair:
            adapter.assigned = False
        for seq, phase in ((14, "down"), (15, "up")):
            self.assertFalse(send(pair, "CUSTOM_KEY", seq, 14, phase, binding=Binding(9)))
        for adapter in pair:
            adapter.reconcile_focus()
        clear(pair, 16)
        self.assertEqual(body.status, "off")

    def test_afl_at_deadline_never_confirms_or_shows_a_new_notice(self):
        for initial, base in fixtures(False):
            if initial == "off":
                continue
            for now in (102, 103, 104):
                body, session = pair = deepcopy(base)
                for adapter in pair:
                    result = adapter.lock_edge(KEY, Binding(9), sequence=10, generation=10, now=now)
                    self.assertTrue(result.consumed)
                check_adapters(*pair)
                view = body.display()
                self.assertEqual(view, session.display(now))
                status = initial if initial == "transfer_error" or now < 103 else "timeout"
                self.assertEqual((body.status, view.confirmed), (status, status == "ready"))
                self.assertEqual(view.notice, "AFL blocked" if status in ("pending", "ready") else None)
