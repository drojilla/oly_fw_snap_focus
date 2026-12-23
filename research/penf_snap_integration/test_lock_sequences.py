"""Paired lock histories with independent service and ownership predictions."""

from copy import deepcopy
from dataclasses import replace
from itertools import product
import pickle
import unittest

from controls import KEYS, MOVIE_PRESS, MOVIE_RELEASE
from lock_checks import fixtures
from calibration_loading.file_cases import BIN_FILES, FAR_FILES, FILES, SD_FILES
from lock_oracle import Oracle
from protocol import Op
from readiness.adapter_inputs import check_adapters, sd_tables
from test_button_ownership import clear, compare, mutations, seeds, send
from snap_focus_locks import Binding, CONTROLS, Decision, MOVIE, SOURCES
from workflow import SUPPORTED, drained_off, synthetic_lenses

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
AWAY = ("video", "mode_pending")


def enter(pair, context):
    body, session = pair
    if context == "mode_pending":
        body.observe(Op.MODE_DIAL)
        session.mode_indication("mode_dial")
    else:
        body.enter(context)
        session.set_photo(context == "photo")
    check_adapters(*pair)


def movie(pair, sequence, phase, binding=None, generation=10):
    body, session = pair
    up = phase == "up"
    args = dict(sequence=sequence, generation=generation, edge=None if up else phase,
                now=sequence, binding=binding)
    consumed = body.route(MOVIE_RELEASE if up else MOVIE_PRESS, **args)
    session.key_event(MOVIE + up, deadline=103, **args)
    check_adapters(*pair)
    if consumed != session.last_consumed:
        raise AssertionError((sequence, phase, binding))
    return consumed


class LockSequences(unittest.TestCase):
    def check_state(self, pair, model):
        body, session = pair
        compare(pair, model)
        self.assertEqual((body.context, session.photo, session.controller.mode_pending),
                         ("video" if model.context == "video" else "photo",
                          model.context != "video", model.context != "photo"))
        self.assertEqual((body.trace.oracle.clear, body.trace.oracle.focus_pending),
                         (model.cleared, model.focus_pending))
        for adapter in pair:
            lock = adapter.locks
            self.assertEqual((lock.slot, lock.latched, lock.focus_keys),
                             (model.slot, model.latched, model.warnings))
            self.assertEqual({k: p.photo for k, p in lock.held.items()},
                             {k: d.photo for k, d in model.routes.items()})

    def deliver(self, pair, model, key, route, seq, gen, phase, anomaly=False, *,
                result=0, context="ordinary"):
        expected = model.deliver(key, route, seq, gen, phase, result=result, context=context)
        binding = replace(BINDINGS[route], result=result, context=context)
        if key in KEYS_BY_ID:
            owned = send(pair, KEYS_BY_ID[key], seq, gen, phase, binding=binding)
            self.assertEqual(owned, expected[0])
        else:
            for adapter in pair:
                decision = adapter.lock_edge(key, binding, sequence=seq, generation=gen, edge=phase)
                self.assertEqual(decision, expected)
        self.assertEqual(model.fault, anomaly)
        self.check_state(pair, model)
        for adapter in pair:
            self.assertEqual(adapter.locks.last_decision, expected)
        return expected

    def inject(self, pair, model, key, route, seq, gen, phase):
        faults = releases = 0
        # Snapshot this synthetic prefix once. Each mutation gets its own
        # independent copy, including all references to the live selection.
        prefix = pickle.dumps((pair, model))
        for bad in mutations(model.clock, seq, gen, phase):
            branch, prediction = pickle.loads(prefix)
            with self.subTest(route=route, key=key, phase=phase, bad=bad):
                self.deliver(branch, prediction, key, route, *bad, anomaly=True)
                faults += 1
                for i, (held, (down, _)) in enumerate(model.live.items()):
                    self.deliver(branch, prediction, held, "other", 20 + i, down, "up", True)
                    releases += 1
        self.deliver(pair, model, key, route, seq, gen, phase)
        return faults, releases

    def test_lock_services_follow_fn1_after_sd_filtering(self):
        tables = sd_tables(synthetic_lenses())
        for lens in ("empty-sd", "filtered-sd", "single-sd", "empty-only", "filtered-only",
                     "wrong-id-sd", "bad-pulse-sd", "duplicate-sd", *FILES):
            b, s = pair = next(fixtures(False))[1]
            b.assigned = s.assigned = True
            key = FILES[lens]["identity"].hex() if lens in FILES else SUPPORTED
            b.attach(key, tables[lens], input_sequence=3)
            s.observe_lens(key, tables[lens], input_sequence=3, remount=True)
            drained_off(*pair)
            clear(pair, 4)
            for seq, phase in ((5, "down"), (6, "up")):
                self.assertTrue(send(pair, "CUSTOM_KEY", seq, 5, phase, profiles=None))
            accepted = lens in ("empty-sd", "filtered-sd", "single-sd", *SD_FILES, *BIN_FILES)
            status = "pending" if accepted else "unavailable" if lens in FAR_FILES else "unsupported"
            for route in ("hold", "toggle", "afl", "split"):
                with self.subTest(lens=lens, route=route):
                    branch, model = deepcopy(pair), Oracle(status, True, 6)
                    compare(branch, model)
                    for seq, phase in ((7, "down"), (8, "up")):
                        self.deliver(branch, model, KEY, route, seq, 7, phase)

    def test_idle_coverage_gap_preserves_stock_focus_work_across_release(self):
        from snap_focus_controller import SafetySnapshot

        for route in ("other", "afl", "split", "mixed"):
            body, session = pair = dict(fixtures(False))["off"]
            model = Oracle("off", body.assigned, body.key_clock)
            self.deliver(pair, model, KEY, route, 5, 5, "down")
            for adapter in pair:
                self.assertFalse(adapter.observe_safety(sequence=6))
                adapter.reconcile_focus()
                levels = (0, 0, 0)
                sample = SafetySnapshot(adapter._mount_session, levels, levels, 0, True, True, True)
                self.assertFalse(adapter.observe_safety(sample, sequence=7))
            # The gap invalidates exposure knowledge. Stock still owns the up.
            model.clock, model.slot, model.latched = 7, None, None
            model.cleared = False
            self.deliver(pair, model, KEY, route, 8, 5, "up")
            clear(pair, 9)
            self.assertEqual(body.trace.oracle.clear, not model.focus_pending)
            self.assertEqual(session.controller.focus_pending, model.focus_pending)
            for adapter in pair:
                adapter.reconcile_focus()
            clear(pair, 10)
            self.assertTrue(body.trace.oracle.clear)

    def check_service_results(self):
        for initial, base in fixtures(False):
            for key, route, context, down, up, release_mode in product(
                    (KEY, FIXED, 0x34, 0x5C), BINDINGS, ("ordinary", "alternate", "target"),
                    (0, 1), (0, 1), ("photo", *AWAY)):
                with self.subTest(initial=initial, key=key, route=route, context=context,
                                  down=down, up=up, release_mode=release_mode):
                    pair = deepcopy(base)
                    model = Oracle(initial, False, 2 if initial == "off" else 4)
                    press = self.deliver(pair, model, key, route, 10, 10, "down", result=down, context=context)
                    if release_mode != "photo":
                        enter(pair, release_mode)
                        model.enter(release_mode)
                        self.check_state(pair, model)
                        self.assertTrue(model.routes[key].photo)
                    release = self.deliver(pair, model, key, route, 11, 10, "up", result=up, context=context)
                    if initial == "off" and route == "afl" and not down and up:
                        self.assertEqual(press, Decision(False, ("AFL1",), withdraw=True))
                        cleanup = context == "ordinary"
                        self.assertEqual(release, Decision(False, ("AFL0",) if cleanup else (), withdraw=cleanup))
                        self.assertEqual((model.cleared, model.focus_pending, model.warnings), (False, True, set()))

    def walk(self, base, initial, events):
        # Return after the first down so a second key can start in photo
        # while the original press still belongs to the previous context.
        paths = [{}]
        for mode in AWAY:
            paths.extend(({0: mode}, {0: mode, 1: "photo"}))
        for changes in paths:
            with self.subTest(changes=changes):
                pair, model = deepcopy((base, initial))
                self.check_state(pair, model)
                for step, event in enumerate(events):
                    if step in changes:
                        enter(pair, changes[step])
                        model.enter(changes[step])
                        self.check_state(pair, model)
                    yield self.inject(pair, model, *event)

    def test_inject_at_every_lock_step(self):
        self.check_service_results()
        points = faults = releases = 0
        for initial, assigned, setup, base in seeds():
            keys = [KEY]
            if not setup:
                keys.append(0x34)
            if not assigned:
                keys.extend((0x5C, 0x60))
            for key, route in product(keys, BINDINGS):
                model = Oracle(initial, assigned, 2 if initial == "off" else 4)
                if setup:
                    model.draft = (initial != "off", 2000, assigned, 0)
                events = [(key, route, seq, 10, phase)
                          for seq, phase in enumerate(("down", "repeat", "long", "up"), 10)]
                with self.subTest(initial=initial, assigned=assigned, setup=setup, key=key, route=route):
                    for bad, later in self.walk(base, model, events):
                        faults += bad
                        releases += later
                        points += 1
        self.assertEqual((points, faults, releases), (4800, 111600, 82800))

    def test_two_key_interleavings_and_shared_slot(self):
        points = faults = releases = 0
        for initial, pair in fixtures(False):
            for first, second, reverse in product(BINDINGS, BINDINGS, (False, True)):
                with self.subTest(initial=initial, first=first, second=second, reverse=reverse):
                    model = Oracle(initial, False, 2 if initial == "off" else 4)
                    keys = [(FIXED, first, 10), (KEY, second, 11)]
                    events = []
                    for phase, start in (("down", 10), ("repeat", 12), ("up", 14)):
                        if reverse and phase == "up":
                            keys.reverse()
                        for i, (key, route, gen) in enumerate(keys):
                            events.append((key, route, start + i, gen, phase))
                    for bad, later in self.walk(pair, model, events):
                        points += 1
                        faults += bad
                        releases += later
        self.assertEqual((points, faults, releases), (15360, 358400, 473600))

    def test_two_keys_pressed_in_different_modes_and_released_in_photo(self):
        histories = 0
        for initial, base in fixtures(False):
            for away, first, second, reverse, handler, down, up in product(
                    AWAY, BINDINGS, BINDINGS, (False, True), ("ordinary", "alternate", "target"),
                    (0, 1), (0, 1)):
                with self.subTest(initial=initial, away=away, first=first, second=second,
                                  reverse=reverse, handler=handler, down=down, up=up):
                    pair = deepcopy(base)
                    model = Oracle(initial, False, 2 if initial == "off" else 4)
                    keys = [(FIXED, first, 10), (KEY, second, 11)]
                    self.deliver(pair, model, FIXED, first, 10, 10, "down", context=handler, result=down)
                    enter(pair, away)
                    model.enter(away)
                    self.check_state(pair, model)
                    self.deliver(pair, model, KEY, second, 11, 11, "down", context=handler, result=down)
                    for key, route, start in keys:
                        self.deliver(pair, model, key, route, start + 2, start, "repeat", context=handler)
                    enter(pair, "photo")
                    model.enter("photo")
                    self.check_state(pair, model)
                    self.assertTrue(model.routes[FIXED].photo)
                    self.assertFalse(model.routes[KEY].photo)
                    if reverse:
                        keys.reverse()
                    for seq, (key, route, start) in enumerate(keys, 14):
                        self.deliver(pair, model, key, route, seq, start, "up", context=handler, result=up)
                    self.assertFalse(model.routes)
                    histories += 1
        self.assertEqual(histories, 12_288)

    def test_plain_movie_press_belongs_to_stock_in_photo_and_video(self):
        for video, explicit, extended, shutter in product((False, True), repeat=4):
            with self.subTest(video=video, explicit=explicit, extended=extended, shutter=shutter):
                body, session = pair = dict(fixtures(False))["ready"]
                if video:
                    body.enter("video")
                    session.set_photo(False)
                if shutter:
                    self.assertFalse(send(pair, "1ST_RELEASE", 10, 10, focus_neutral=True))
                phases = ["down" if explicit else None]
                if extended:
                    phases.extend(("repeat", "long"))
                phases.append("up")
                for seq, phase in enumerate(phases, 11):
                    up = phase == "up"
                    args = dict(sequence=seq, generation=11, edge=None if up else phase)
                    self.assertFalse(body.route(MOVIE_RELEASE if up else MOVIE_PRESS, **args))
                    session.key_event(0x51 if up else 0x50, now=seq, deadline=100, **args)
                    check_adapters(*pair)
                    self.assertFalse(session.last_consumed or body.locks.fault or body.photo_available)
                    self.assertEqual((body.key_clock, body.status), (seq, "off"))
                    self.assertNotIn(MOVIE, body.held)
                    self.assertEqual(0x2C in body.held, shutter)
                body.enter("photo")
                session.set_photo(True)
                if shutter:
                    self.assertFalse(send(pair, "1ST_RELEASE", 15, 10, "up"))
                check_adapters(*pair)
                self.assertEqual((body.status, body.held, body.locks.fault), ("off", {}, False))

    def test_recording_can_stop_without_movie_up_during_half_press(self):
        body, session = pair = dict(fixtures(False))["ready"]
        self.assertFalse(send(pair, "1ST_RELEASE", 9, 9, focus_neutral=True))
        shutter = body.locks.held.copy()
        self.assertEqual(body.held, {0x2C: False})
        for seq, phase in ((10, None), (11, "down")):
            before = len(body.trace.history)
            self.assertFalse(movie(pair, seq, phase, generation=None))
            self.assertEqual([row[0].op for row in body.trace.history[before:]], [Op.MOVIE])
            self.assertEqual((body.status, body.key_clock, body.locks.held), ("off", seq, shutter))
            self.assertFalse(body.photo_available or body.locks.fault)
        body.enter("photo")
        session.set_photo(True)
        self.assertFalse(send(pair, "1ST_RELEASE", 12, 9, "up"))
        self.assertEqual((body.key_clock, body.held, body.locks.fault), (12, {}, False))

    def test_unbound_movie_continuations_only_advance_the_input_clock(self):
        for phase in ("up", "repeat", "long"):
            with self.subTest(phase=phase):
                body, _ = pair = dict(fixtures(False))["ready"]
                self.assertFalse(movie(pair, 10, phase, generation=None))
                self.assertEqual((body.key_clock, body.status, body.held), (10, "ready", {}))
                self.assertTrue(body.photo_available)
                self.assertFalse(body.locks.fault)

    def test_registration_during_rec_applies_to_the_next_movie_down(self):
        for phases in (("up",), ("repeat", "long", "up"), ()):
            with self.subTest(phases=phases):
                body, session = pair = next(fixtures(False))[1]
                self.assertFalse(movie(pair, 3, None, generation=3))
                for adapter in pair:
                    adapter.bind_lock(MOVIE, BINDINGS["hold"])
                for n, phase in enumerate(phases, 4):
                    self.assertFalse(movie(pair, n, phase, generation=3))
                    self.assertEqual((body.key_clock, body.held, body.locks.fault), (n, {}, False))
                    self.assertIsNone(session.notice)
                    for adapter in pair:
                        self.assertIsNone(adapter.locks.last_decision)
                body.enter("photo")
                session.set_photo(True)
                for n, phase, call in ((7, "down", "AEL1"), (8, "up", "AEL0")):
                    self.assertFalse(movie(pair, n, phase, generation=7))
                    for adapter in pair:
                        self.assertEqual(adapter.locks.last_decision.calls, (call,))
                        self.assertFalse(adapter.locks.fault)

    def test_unbound_movie_still_rejects_bad_edges_and_sequences(self):
        for phase, seq in (("bogus", 10), (5, 10), ("up", 9), ("repeat", 8), ("long", True), ("down", 9)):
            with self.subTest(phase=phase, seq=seq):
                body, _ = pair = dict(fixtures(False))["ready"]
                self.assertFalse(send(pair, "1ST_RELEASE", 9, 9, focus_neutral=True))
                self.assertFalse(movie(pair, seq, phase))
                self.assertEqual((body.key_clock, body.status, body.held), (9, "unavailable", {}))
                self.assertTrue(body.locks.fault)
                self.assertEqual(body.photo_available, phase != "down")

    def test_registered_other_is_not_default_rec(self):
        for registered in (False, True):
            bindings = ((MOVIE, BINDINGS["other"]),) if registered else ()
            body, _ = pair = dict(fixtures(False, bindings=bindings))["ready"]
            self.assertFalse(movie(pair, 10, "down"))
            self.assertEqual(body.held, {MOVIE: False} if registered else {})
            self.assertEqual(body.status, "ready" if registered else "off")
            self.assertFalse(movie(pair, 11, "down", generation=11))
            self.assertEqual((body.photo_available, body.locks.fault), (registered, registered))
            self.assertEqual(body.status, "unavailable" if registered else "off")

    def test_first_focus_binding_matches_replacement_while_active(self):
        for state, prior, route in product(("pending", "ready"), (False, True), BINDINGS):
            with self.subTest(state=state, prior=prior, route=route):
                bindings = ((0x8C, BINDINGS["other"]),) if prior else ()
                body, session = pair = dict(fixtures(False, bindings=bindings))[state]
                for adapter in pair:
                    adapter.bind_lock(0x8C, BINDINGS[route])
                check_adapters(*pair)
                risk = route in ("afl", "mixed", "split", "unknown")
                self.assertEqual(body.status, "unavailable" if risk else state)
                self.assertEqual(body.locks.focus_keys, {0x8C} if risk else set())
                self.assertEqual(session.controller.focus_pending, risk)
                self.assertEqual((body.locks.fault, body.key_clock, body.held), (False, 4, {}))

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

    def test_movie_assignment_matrix(self):
        # A registered function may predate selection or interrupt it. A lookup
        # supplied only at the edge cannot have interrupted an earlier selection.
        sources = (("before", False), ("before", True), ("after", False),
                   ("after", True), ("caller", True))
        cases = [(None, "unbound", False)]
        cases.extend((route, when, explicit) for route in BINDINGS if route != "unknown"
                     for when, explicit in sources)
        paths = (("down", "up"), ("down", "repeat", "up"), ("down", "long", "up"))
        for state, (route, when, explicit), phases in product(("off", "pending", "ready"), cases, paths):
            with self.subTest(state=state, route=route, when=when, explicit=explicit, phases=phases):
                binding = BINDINGS.get(route)
                preset = ((MOVIE, binding),) if when == "before" else ()
                body, session = pair = dict(fixtures(False, bindings=preset))[state]
                if when == "after":
                    for adapter in pair:
                        adapter.bind_lock(MOVIE, binding)
                focus = route in ("afl", "mixed", "split")
                active = state != "off" and route is not None and not (focus and when == "after")
                owner = active and (focus or route == "denied")
                stock_focus = focus and not owner
                notice = ("button" if route == "mixed" else "focus") if owner and focus else None
                for seq, phase in enumerate(phases, 10):
                    up = phase == "up"
                    self.assertEqual(movie(pair, seq, phase, binding if explicit else None), owner)
                    self.assertEqual((body.key_clock, body.locks.fault), (seq, False))
                    self.assertEqual(body.held, {} if up or route is None else {MOVIE: owner})
                    self.assertEqual(body.photo_available, route is not None)
                    self.assertEqual(body.active, active)
                    self.assertEqual(body.status == "ready", active and state == "ready")
                    self.assertEqual(body.locks.focus_keys, {MOVIE} if stock_focus and not up else set())
                    self.assertEqual(session.controller.focus_pending, stock_focus)
                    expected = None
                    if route is not None:
                        calls = ()
                        if phase in ("down", "up"):
                            if route in ("hold", "split") or (route == "toggle" and not up):
                                calls += ("AEL0" if up else "AEL1",)
                            if stock_focus:
                                calls += ("AFL0" if up else "AFL1",)
                        expected = Decision(owner, calls, notice if phase == "down" else None,
                                            stock_focus and phase == "down")
                    for adapter in pair:
                        self.assertEqual(adapter.locks.last_decision, expected)

    def test_stock_movie_focus_blocks_start_until_release_witness_and_fresh_clear(self):
        for state, route in product(("off", "pending", "ready"), ("afl", "mixed", "split")):
            with self.subTest(state=state, route=route):
                body, session = pair = dict(fixtures(False))[state]
                for adapter in pair:
                    adapter.assigned = True
                    adapter.bind_lock(MOVIE, BINDINGS[route])
                self.assertFalse(movie(pair, 10, "down"))
                body.observe(Op.FOCUS_CLEAR)
                for adapter in pair:
                    adapter.reconcile_focus()
                clear(pair, 11)
                self.assertTrue(session.controller.focus_pending)
                self.assertFalse(body.trace.oracle.clear)
                if state != "off":
                    # The first Fn1 dismisses the assignment change warning.
                    self.assertTrue(send(pair, "CUSTOM_KEY", 12, 12))
                    self.assertTrue(send(pair, "CUSTOM_KEY", 13, 12, "up"))
                self.assertEqual(body.status, "off")
                self.assertTrue(send(pair, "CUSTOM_KEY", 14, 14))
                self.assertTrue(send(pair, "CUSTOM_KEY", 15, 14, "up"))
                self.assertEqual((body.active, body.status), (False, "unavailable"))
                self.assertFalse(movie(pair, 16, "up"))
                self.assertFalse(body.locks.conflicting)
                clear(pair, 17)
                self.assertFalse(body.trace.oracle.clear)
                for adapter in pair:
                    adapter.reconcile_focus()
                check_adapters(*pair)
                self.assertFalse(session.controller.focus_pending or body.trace.oracle.clear)
                clear(pair, 18)
                self.assertTrue(body.trace.oracle.clear)
                self.assertFalse(body.active)
                # Dismiss the failed start and make a new selection.
                self.assertTrue(send(pair, "CUSTOM_KEY", 19, 19))
                self.assertTrue(send(pair, "CUSTOM_KEY", 20, 19, "up"))
                self.assertEqual(body.status, "off")
                self.assertTrue(send(pair, "CUSTOM_KEY", 21, 21))
                self.assertEqual(body.status, "pending")

    def test_movie_uses_effective_profile_guard_and_target_remap(self):
        for binding, suppressed in ((Binding(7, profile=2), True),
                                    (Binding("other", context="target", value=2000), True),
                                    (BINDINGS["denied"], True), (BINDINGS["toggle"], False)):
            with self.subTest(binding=binding):
                body, session = pair = dict(fixtures(False, bindings=((MOVIE, binding),)))["ready"]
                self.assertEqual(movie(pair, 10, "down"), suppressed)
                self.assertEqual(movie(pair, 11, "up"), suppressed)
                self.assertEqual(body.status, "ready")
                self.assertFalse(session.controller.mode_pending)
                self.assertFalse(body.locks.conflicting or body.locks.fault or body.held)

    def test_movie_and_fn3_toggle_the_same_level(self):
        # There is no verified raw Fn3 edge. Use its logical lock input on Body.
        toggle = Binding(8)
        for registered in (False, True):
            bindings = [(0x68, toggle)]
            if registered:
                bindings.append((MOVIE, toggle))
            body, session = pair = next(fixtures(False, bindings=bindings))[1]
            for n, key, level in ((8, 0x68, True), (10, MOVIE, False), (12, 0x68, True)):
                for up in (False, True):
                    if key == MOVIE:
                        supplied = toggle if not registered and not up else None
                        self.assertFalse(movie(pair, n + up, "up" if up else "down", supplied))
                    else:
                        body.lock_edge(key, toggle, sequence=n + up, generation=n, edge="up" if up else "down")
                        session.key_event(key + up, sequence=n + up, generation=n, now=n + up, deadline=103)
                    check_adapters(*pair)
                    calls = () if up else ("AEL1" if level else "AEL0",)
                    for adapter in pair:
                        self.assertTrue(adapter.photo_available)
                        self.assertEqual(adapter.locks.last_decision, Decision(False, calls))
                        self.assertEqual((adapter.locks.latched, adapter.locks.slot), (level, None))
                if key == MOVIE:
                    body.enter("photo")
                    session.set_photo(True)

    def test_uncertain_movie_exposure_cannot_seed_a_later_toggle(self):
        for route, reason in product(("hold", "toggle"), ("late", "duplicate", "mismatch", "failed", "video")):
            with self.subTest(route=route, reason=reason):
                body, session = pair = next(fixtures(False))[1]
                for adapter in pair:
                    adapter.lock_edge(0x68, Binding(8), sequence=5, generation=5)
                    adapter.lock_edge(0x68, None, sequence=6, generation=5, edge="up")
                binding = BINDINGS[route]
                if reason == "video":
                    body.enter("video")
                    session.set_photo(False)
                if reason == "failed":
                    binding = Binding(binding.action, profile=binding.profile, result=1)
                if reason == "duplicate":
                    movie(pair, 9, "down", BINDINGS["other"], generation=9)
                n = 6 if reason == "late" else 10
                self.assertFalse(movie(pair, n, "down", binding, generation=n))
                if reason not in ("late", "duplicate"):
                    self.assertFalse(movie(pair, 11, "up", generation=9 if reason == "mismatch" else 10))
                body.enter("photo")
                session.set_photo(True)
                for adapter in pair:
                    self.assertEqual((adapter.locks.latched, adapter.locks.slot), (None, None))
                    self.assertFalse(adapter.locks.conflicting)
                    self.assertEqual(adapter.lock_edge(0x68, Binding(8), sequence=12, generation=12), Decision())
                check_adapters(*pair)

    def test_movie_release_uses_current_registration_over_stale_caller(self):
        for changed in (False, True):
            with self.subTest(changed=changed):
                focus, hold = BINDINGS["afl"], BINDINGS["hold"]
                body, session = pair = next(fixtures(False, bindings=((MOVIE, focus),)))[1]
                self.assertFalse(movie(pair, 10, "down", hold))
                for adapter in pair:
                    self.assertEqual(adapter.locks.last_decision, Decision(False, ("AFL1",), withdraw=True))
                    if changed:
                        adapter.bind_lock(MOVIE, hold)
                self.assertFalse(movie(pair, 11, "up", focus if changed else hold))
                expected = Decision(withdraw=True) if changed else Decision(False, ("AFL0",))
                for adapter in pair:
                    self.assertEqual(adapter.locks.last_decision, expected)
                    self.assertEqual(adapter.locks.conflicting, changed)
                    self.assertFalse(adapter.held or adapter.locks.fault)
                self.assertTrue(session.controller.focus_pending)

    def test_plain_movie_down_cannot_replace_a_live_shortcut(self):
        body, session = pair = dict(fixtures(False))["ready"]
        for seq, binding in ((5, Binding(9)), (6, None)):
            args = dict(sequence=seq, generation=seq, binding=binding)
            self.assertEqual(body.route(MOVIE_PRESS, **args), seq == 5)
            session.key_event(0x50, now=10, deadline=100, **args)
            self.assertEqual(session.last_consumed, seq == 5)
            check_adapters(*pair)
        self.assertEqual((body.key_clock, body.held, body.status), (5, {}, "unavailable"))
        self.assertTrue(body.locks.fault and session.controller.mode_pending)
        self.assertEqual(body.locks.focus_keys, {MOVIE})
        self.assertTrue(session.controller.focus_pending)
        self.assertFalse(body.route(MOVIE_RELEASE, sequence=7, generation=5))
        session.key_event(0x51, now=11, deadline=100, sequence=7, generation=5)
        check_adapters(*pair)
        self.assertFalse(session.last_consumed)
        # C4 retired the supplied shortcut. A later unbound up cannot clear the fault.
        self.assertEqual((body.key_clock, body.locks.fault), (7, True))

    def test_duplicate_down_without_lookup_preserves_afl_risk(self):
        for setup in (False, True):
            with self.subTest(setup=setup):
                body, session = pair = dict(fixtures(False))["pending"]
                self.assertTrue(send(pair, "UP_KEY", 5, 5, binding=BINDINGS["afl"]))
                if setup:
                    for adapter in pair:
                        adapter.open_setup()
                self.assertFalse(send(pair, "UP_KEY", 6, 6))
                self.assertEqual((body.key_clock, body.held, body.locks.focus_keys), (5, {}, {0x34}))
                self.assertTrue(session.controller.focus_pending)
                for adapter in pair:
                    adapter.reconcile_focus()
                clear(pair, 6)
                self.assertTrue(body.locks.fault)
                self.assertFalse(body.trace.oracle.clear)
                self.assertEqual(session.notice, "unavailable")

    def test_rejected_direct_lock_edge_uses_the_saved_service(self):
        starts = dict(fixtures(False))
        phases = ("down", "repeat", "long", "up", "bogus")
        for state, key, route, phase in product(("pending", "ready"), SOURCES, BINDINGS, phases):
            with self.subTest(state=state, key=key, route=route, phase=phase):
                pair = deepcopy(starts[state])
                for adapter in pair:
                    adapter.lock_edge(key, BINDINGS[route], sequence=5, generation=5)
                control = deepcopy(pair)
                # Generation 6 is either a second down or an invalid continuation.
                for hosts, lookup in ((pair, None), (control, BINDINGS[route])):
                    for adapter in hosts:
                        result = adapter.lock_edge(key, lookup, edge=phase, sequence=6, generation=6)
                        self.assertEqual(result, Decision(withdraw=True))
                        self.assertEqual((adapter.key_clock, adapter.held, adapter.locks.fault),
                                         (5, {}, True))
                    check_adapters(*hosts)
                check_adapters(pair[0], control[1])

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
        # The assignment predates selection. Changing it while active would
        # independently withdraw Snap before the navigation test.
        for initial, _, setup, pair in seeds(bindings=((0x34, Binding(9)),)):
            if not setup:
                continue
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
        for mode, held, assigned, binding in product(AWAY, (False, True), (False, True), (None, Binding("other"))):
            with self.subTest(mode=mode, held=held, assigned=assigned, binding=binding):
                branch = deepcopy(pair)
                for adapter in branch:
                    adapter.assigned = assigned
                enter(branch, mode)
                self.assertFalse(send(branch, "CUSTOM_KEY", 14, 14, binding=binding))
                if held:
                    enter(branch, "photo")
                self.assertFalse(send(branch, "CUSTOM_KEY", 15, 14, "up", binding=binding))
                if not held:
                    enter(branch, "photo")
                drained_off(*branch)
                for adapter in branch:
                    self.assertEqual(adapter.locks.focus_keys, {0x5C})
                    adapter.reconcile_focus()
                clear(branch, 16)
                self.assertTrue(branch[1].controller.focus_pending)
                self.assertEqual(branch[0].status, "unavailable")
                self.check_photo_recovery(branch, 17)
        self.check_photo_recovery(pair, 14)

    def check_photo_recovery(self, pair, down):
        for adapter in pair:
            adapter.assigned = False
        for seq, phase in enumerate(("down", "up"), down):
            self.assertFalse(send(pair, "CUSTOM_KEY", seq, down, phase, binding=Binding(9)))
        for adapter in pair:
            self.assertEqual(adapter.locks.focus_keys, set())
            adapter.reconcile_focus()
        clear(pair, down + 2)
        self.assertEqual((pair[0].status, pair[0].trace.oracle.clear), ("off", True))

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
