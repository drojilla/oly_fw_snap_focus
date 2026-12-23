"""Offline photo, menu and storage behavior under malformed and delayed inputs."""

from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import unittest

from body import Body, DistanceStore, SUPPORTED, cycle
from controls import CHANGES, EVENTS, KEYS, MF_SWITCH, MOVIE_PRESS
from interruption_order import interruption_order
from protocol import Op
from routing import clock_failures, routing
from snap_focus_session import SnapFocusSession
from traces import Trace
from workflow import (LENSES, PROFILES, PULSES, acknowledge, drained_off, fixture, query, read_profiles,
                      synthetic_lenses, tap, workflows)

FN1 = KEYS["CUSTOM_KEY"][0]
FN2 = KEYS["CUSTOM2_KEY"][0]
RELEASE = 0x10000


class Preferences(unittest.TestCase):
    def test_exact_record_restarts_off(self):
        for mm in PULSES:
            body = fixture(False)
            tap(body, "CUSTOM_KEY")
            if mm == body.distance:
                body.select(1000)
            body.select(mm)
            expected = {"version": 1, "distance_mm": mm}
            self.assertEqual(json.loads(body.store.record), expected)
            body.restart()
            self.assertEqual((body.distance, body.status, body.mode), (2000, "off", "S-AF"))
            self.assertFalse(body.active or body.assigned or body.profiles)
            self.assertIsNone(body.lens)

    def test_cold_restore_checks_the_winning_profile_before_adoption(self):
        for mm, present in product(PULSES, (False, True)):
            with self.subTest(distance=mm, available=present):
                store = DistanceStore()
                store.save(mm)
                saved = store.record
                body = Body(store=store)
                session = SnapFocusSession("S-AF", preference=json.loads(saved))
                self.assertEqual((body.distance, session.distance), (2000, 2000))
                sd = replace(LENSES[0], source="SD",
                             rows=tuple(row for row in PROFILES if present or row.preset_mm != mm))
                profiles = (*LENSES, sd)
                body.attach(SUPPORTED, profiles)
                session.observe_lens(SUPPORTED, profiles)
                for adapter in (body, session):
                    self.assertEqual(adapter.source, "SD")
                    self.assertEqual(mm in adapter.profiles, present)
                    self.assertEqual(adapter.distance, mm if present else 2000)
                    self.assertFalse(adapter.active)
                self.assertEqual(store.record, saved)
                body.attach(SUPPORTED, LENSES)
                session.observe_lens(SUPPORTED, LENSES)
                self.assertEqual((body.distance, session.distance, store.record), (mm, mm, saved))

    def test_corrupt_records_restore_only_default(self):
        valid = b'{"version":1,"distance_mm":500}'
        for data in (b"", valid[:-1], b"\xff", b"[]", b"null", b"1", valid + b"{}",
                     b'{"version":1,"distance_mm":0}', b'{"version":true,"distance_mm":null}',
                     b'{"version":2,"distance_mm":1000}', b'{"version":1,"distance_mm":5e2}',
                     b'{"version":1,"version":1,"distance_mm":null}',
                     b'{"version":1,"distance_mm":null,"active":true}', bytes(129),
                     b'{"version":1,"distance_mm":false}', valid.decode(), bytearray(valid), None):
            with self.subTest(data=data):
                body = Body(store=DistanceStore(data))
                self.assertEqual((body.status, body.distance), ("off", 2000))

    def test_refuse_bad_distance_without_side_effects(self):
        body = fixture(False)
        tap(body, "CUSTOM_KEY")
        record = body.store.record
        for distance in (0, 1005, "2", 500.0, False, -1):
            with self.assertRaises(ValueError):
                body.select(distance)
            self.assertEqual((body.distance, body.store.record, body.status), (2000, record, "pending"))

    def test_repeat_distance_does_not_replace_request(self):
        body = fixture(False)
        tap(body, "CUSTOM_KEY")
        before = body.trace.record()
        body.select(body.distance)
        self.assertEqual(before, body.trace.record())
        self.assertEqual(body.store.record, b"")

    def test_cycle_in_both_directions(self):
        order = (300, 500, 1000, 2000, 3000, 5000, None)
        self.assertEqual(tuple(PULSES), order)
        self.assertEqual(len(set(PULSES.values())), len(order))
        for current, following in zip(order, order[1:] + order[:1]):
            self.assertEqual(cycle(current, 1), following)
            self.assertEqual(cycle(following, -1), current)

    def test_distance_row_matches_fn2_and_wraps_backwards(self):
        body = fixture(False)
        body.open_setup()
        tap(body, "DOWN_KEY")
        for mm in (3000, 5000, None, 300, 500, 1000, 2000):
            tap(body, "RIGHT_KEY")
            self.assertEqual((body.distance, body.draft.distance), (2000, mm))
        for mm in (1000, 500, 300, None):
            tap(body, "LEFT_KEY")
            self.assertEqual(body.draft.distance, mm)
        tap(body, "OK_KEY")
        self.assertIsNone(body.distance)
        tap(body, "CUSTOM2_KEY")
        self.assertEqual(body.distance, 300)


class LensSafety(unittest.TestCase):
    def test_unsequenced_remount_cannot_spend_or_supply_a_mount_id(self):
        body = fixture(False)
        tap(body, "CUSTOM_KEY")
        previous = body.trace.oracle.last_seq
        self.assertEqual(body.attach(SUPPORTED, PROFILES, controller_sequence=None), 0)
        self.assertEqual(body.trace.oracle.last_seq, previous)
        self.assertFalse(body.active or body.lens or body.profiles)
        current = body.attach(SUPPORTED, PROFILES, controller_sequence=previous + 1)
        self.assertEqual(current, previous + 1)
        self.assertEqual(body.attach("retired", controller_sequence=previous), current)
        self.assertEqual(body.lens, SUPPORTED)
        self.assertIn(2000, body.profiles)

    def test_ambiguous_raw_lens_notices_require_reidentification(self, *, native=False):
        for raw, seq, stage in product((0x04060000, 0x04060060), (None, 0, 2, 12),
                                       ("off", "pending", "ready")):
            with self.subTest(raw=raw, sequence=seq, stage=stage):
                body = fixture(native, mode="C-AF")
                old = body.trace.oracle.session
                if stage != "off":
                    tap(body, "CUSTOM_KEY")
                if stage == "ready":
                    acknowledge(body, 0, False)
                    body.observe(Op.STOP, value=1)
                    query(body)
                self.assertEqual(body.status, stage)
                body.open_setup()
                self.assertFalse(body.route(raw, sequence=seq))
                expected = "off" if stage == "off" and seq in (2, 12) else "unavailable"
                self.assertEqual((body.status, body.mode, body.lens, body.draft),
                                 (expected, "C-AF", None, None))
                self.assertFalse(body.profiles or body.trace.oracle.session)
                # The setup event can repeat the loss notification without any MF edge.
                self.assertFalse(body.route(0x04060000, sequence=13))
                new = body.attach(SUPPORTED, PROFILES)
                drained_off(body)
                self.assertNotEqual(old, new)
                body.manual(old, False, sequence=15)
                body.manual(new, False, sequence=13)
                body.start()
                self.assertEqual(body.status, "unavailable")
                body.manual(new, False, sequence=16)
                body.start()
                self.assertEqual(body.status, "pending")
                acknowledge(body, 0, False)
                body.observe(Op.STOP, value=1)
                query(body)
                self.assertEqual(body.status, "ready")

    def test_remount_preserves_the_latest_input_boundary(self):
        for stamp in (None, 7, 10):
            with self.subTest(stamp=stamp):
                body = fixture(False)
                body.manual(body.trace.oracle.session, False, sequence=10)
                new = body.attach(SUPPORTED, PROFILES, input_sequence=stamp)
                body.manual(new, False, sequence=10)
                body.start()
                self.assertEqual(body.status, "unavailable")
                self.assertFalse(new)
                new = body.attach(SUPPORTED, PROFILES)
                drained_off(body)
                body.manual(new, False, sequence=11)
                body.start()
                self.assertEqual(body.status, "pending")

    def test_clearance_must_follow_a_timestamped_mount(self):
        profile = next(p for p in PROFILES if p.preset_mm == 2000)
        for seq, status in ((9, "unavailable"), (10, "unavailable"), (11, "pending")):
            with self.subTest(seq=seq):
                trace = Trace()
                trace.send(Op.ATTACH, value=127, seq=10)
                trace.drained_off()
                trace.send(Op.SWITCH, seq=seq + 1)
                self.assertEqual(trace.begin(seq=13), status)
                body = Body(assigned=True)
                ident = body.attach(SUPPORTED, PROFILES, input_sequence=10)
                drained_off(body)
                body.manual(ident, False, sequence=seq)
                body.route(FN1, sequence=12, generation=12)
                session = SnapFocusSession("S-AF", assigned=True)
                lens = session.observe_lens(SUPPORTED, PROFILES, input_sequence=10)
                drained_off(session)
                session.manual_switch(lens, seq, False)
                session.key_event(KEYS["CUSTOM_KEY"][1], sequence=12, generation=12, calibration=profile,
                                  tolerance=1, now=3, deadline=100)
                self.assertEqual((body.status, session.notice or session.controller.state(3)),
                                 (status, status))

    def test_every_interruption_position_and_delivery_gap(self):
        rows = interruption_order()
        expected = {(op, source, gap) for op in ("MOVEMENT", "LOST", "SWITCH")
                    for source in range(3, 25) for gap in range(11)}
        expected.update(("SWITCH", None, gap) for gap in range(11))
        expected.update({("NEXT_PRESS", None, 0), ("NEXT_CLEAR", None, 0)})
        self.assertEqual(len(rows), len(expected))
        self.assertEqual({row[:3] for row in rows}, expected)
        self.assertEqual([row[3] for row in rows if row[1] is None and row[0] == "SWITCH"],
                         ["unavailable"] * 11)
        self.assertEqual({row[0]: row[3] for row in rows if row[0].startswith("NEXT_")},
                         {"NEXT_PRESS": "unavailable", "NEXT_CLEAR": "pending"})
        for op, source, gap, status, *_ in rows:
            if op != "MOVEMENT" or source >= 11:
                self.assertNotEqual(status, "ready", (op, source, gap))

    def test_clock_failure_agrees_after_each_step(self):
        rows = clock_failures()
        for mode, steps in rows:
            self.assertEqual(steps[3:6], [(10, True, "MF", "pending"),
                                         (5, False, mode, "unavailable"),
                                         (11, False, mode, "unavailable")])

    def test_lens_file_only_enables_matching_rows(self):
        self.assertEqual([p.lens_id for p in LENSES], [SUPPORTED])
        self.assertIsNone(LENSES[0].minimum_mm)
        spec = json.loads(Path(__file__).with_name("nominal-presets.json").read_bytes())
        spec["lenses"].append(dict(identity="synthetic-partial", minimum_mm=500,
                                  rows=[dict(preset_mm=300, pulse=4), dict(preset_mm=500, pulse=3, tolerance=3),
                                        dict(preset_mm=1000, pulse=0, tolerance=3),
                                        dict(preset_mm=2000, pulse=65535), dict(preset_mm=None, pulse=65534)]))
        table = read_profiles(json.dumps(spec))
        self.assertEqual(table[-1].rows[1].observed_deviation, 3)
        for name, usable in ((SUPPORTED, set(PULSES)), ("synthetic-partial", {500, None}),
                             ("unidentified", set()), (SUPPORTED + " ", set()), (None, set())):
            b, s = Body(), SnapFocusSession("S-AF")
            b.attach(name, table)
            s.observe_lens(name, table)
            for adapter in (b, s):
                self.assertEqual(set(adapter.profiles), usable)
                self.assertEqual(adapter.availability, tuple(mm in usable for mm in PULSES))
        for profiles in ((*table, table[-1]), (replace(table[-1], minimum_mm=False),)):
            b.attach("synthetic-partial", profiles)
            s.observe_lens("synthetic-partial", profiles, remount=True)
            self.assertFalse(any(b.availability) or any(s.availability))

    def test_both_adapters_check_zero_deviation_edges_before_fn1(self):
        for source, pulse in product(("BIN", "SD"), (0, 1, 65534, 65535)):
            with self.subTest(source=source, pulse=pulse):
                row = replace(PROFILES[3], nominal_pulse=pulse, observed_deviation=0)
                profile = replace(LENSES[0], rows=(row,), source=source)
                profiles = (*LENSES, profile) if source == "SD" else (profile,)
                body = fixture(False, profiles=profiles)
                session = SnapFocusSession("S-AF", assigned=True)
                mount = session.observe_lens(SUPPORTED, profiles)
                drained_off(session)
                session.manual_switch(mount, 1, False)
                tap(body, "CUSTOM_KEY")
                result = session.key_event(KEYS["CUSTOM_KEY"][1], sequence=2, generation=2,
                                           now=2, deadline=100)
                if pulse in (0, 65535):
                    self.assertIsNone(result)
                    self.assertIsNone(body.trace.oracle.target)
                    for adapter in (body, session):
                        self.assertFalse(any(adapter.availability) or adapter.active)
                else:
                    for target in (body.trace.oracle.target, result[1]):
                        self.assertEqual((target.position, target.tolerance), (pulse, 1))

    def test_session_can_narrow_but_never_widen_a_mounted_row(self):
        for source in ("BIN", "SD"):
            row = replace(PROFILES[3], observed_deviation=2)
            profile = replace(LENSES[0], rows=(row,), source=source)
            for args, limit in (({}, 2), ({"tolerance": 0}, 1), ({"tolerance": 1}, 1),
                                ({"tolerance": 5}, 2), ({"tolerance": False}, None),
                                ({"tolerance": None}, None), ({"tolerance": 65536}, None)):
                with self.subTest(source=source, **args):
                    session = SnapFocusSession("S-AF", assigned=True)
                    mount = session.observe_lens(SUPPORTED, (profile,))
                    drained_off(session)
                    session.manual_switch(mount, 1, False)
                    result = session.key_event(KEYS["CUSTOM_KEY"][1], sequence=2, generation=2,
                                               now=2, deadline=100, **args)
                    if limit is None:
                        self.assertIsNone(result)
                        self.assertEqual((session.notice, session.active), ("unavailable", False))
                    else:
                        self.assertEqual(result[1].tolerance, limit)

    def test_same_identity_replacement_retires_confirmed_rows(self):
        from lock_checks import fixtures
        b, s = dict(fixtures(False))["ready"]
        self.assertEqual(s.observe_lens(SUPPORTED), s.session)
        self.assertTrue(s.display(10).confirmed)
        target = s.controller._target
        old = s.session
        table = (replace(LENSES[0], rows=tuple(row for row in PROFILES if row.preset_mm != 2000)),)
        b.attach(SUPPORTED, table)
        s.observe_lens(SUPPORTED, table)
        self.assertNotEqual(old, s.session)
        self.assertFalse(target.selection.live)
        self.assertEqual((b.status, s.notice), ("unavailable", "unavailable"))
        self.assertFalse(b.availability[3] or s.availability[3])
        self.assertFalse(b.trace.oracle.clear or s.manual is False)

    def test_strip_skips_missing_row_and_retires_only_the_previous_attempt(self):
        b = Body(mode="C-AF", assigned=True)
        b.live_strip = True
        mount = b.attach("synthetic-partial", synthetic_lenses())
        drained_off(b)
        b.manual(mount, False, sequence=1)
        tap(b, "CUSTOM_KEY")
        acknowledge(b, 0, False)
        b.observe(Op.STOP, value=1)
        query(b)
        self.assertTrue(b.display().confirmed)
        old = b.trace.oracle
        attempt, activation, target = old.attempt, old.activation, old.target
        tap(b, "CUSTOM2_KEY")
        tap(b, "RIGHT_KEY")
        self.assertEqual((b.status, b.mode, b.picker.distance), ("pending", "MF", 5000))
        self.assertFalse(target.selection.live)
        self.assertEqual((b.distance, b.store.read(), old.target.position), (5000, 5000, 301))
        b.observe(Op.CALLBACK, attempt=attempt, query=activation)
        self.assertFalse(b.display().confirmed)
        tap(b, "RIGHT_KEY")
        self.assertEqual((b.distance, b.status, b.active), (None, "pending", True))
        before = b.trace.record()
        tap(b, "RIGHT_KEY")
        self.assertEqual(b.trace.record(), before)
        tap(b, "LEFT_KEY")
        self.assertEqual(b.picker.distance, 5000)
        tap(b, "LEFT_KEY")
        self.assertEqual((b.distance, b.picker.distance, old.target.position), (2000, 2000, 300))

    def test_missing_unsupported_and_invalid_profiles(self):
        base = next(p for p in PROFILES if p.preset_mm == 2000)
        for lens, profiles in (
                (SUPPORTED, ()), (None, PROFILES), ("unknown", PROFILES), (SUPPORTED, ("bad",)),
                (SUPPORTED, (base, base)), (SUPPORTED, (base, replace(base, nominal_pulse=1))),
                (SUPPORTED, (replace(base, observed_deviation=False),)),
                (SUPPORTED, (replace(base, observed_deviation=65536),)),
                (SUPPORTED, (replace(base, nominal_pulse=-1),)),
                (SUPPORTED, (replace(base, nominal_pulse=True),)),
                (SUPPORTED, (replace(base, preset_mm=2000.0),)),
                (SUPPORTED, (replace(base, lens_id="different"),))):
            with self.subTest(lens=lens, profiles=profiles):
                body = Body(mode="C-AF", assigned=True)
                mount = body.attach(lens, profiles)
                drained_off(body)
                body.manual(mount, False, sequence=1)
                tap(body, "CUSTOM_KEY")
                reason = "unsupported" if lens is not None else "unavailable"
                self.assertEqual((body.mode, body.status, body.active), ("C-AF", reason, False))
                session = SnapFocusSession("C-AF", assigned=True)
                mount = session.observe_lens(lens, profiles)
                drained_off(session)
                session.manual_switch(mount, 1, False)
                self.assertEqual(body.availability, session.availability)
                self.assertFalse(any(session.availability))
                request = session.key_event(KEYS["CUSTOM_KEY"][1], sequence=2, generation=2,
                                            now=2, deadline=100, tolerance=1, calibration=base)
                self.assertIsNone(request)
                self.assertEqual((session.mode, session.notice, session.active),
                                 ("C-AF", reason, False))

    def test_explicit_missing_distance_clears_old_ready(self):
        for mm in (300, 500, 3000):
            with self.subTest(mm=mm):
                body = fixture(False, profiles=[p for p in PROFILES if p.preset_mm != mm])
                body.select(cycle(mm, -1))
                tap(body, "CUSTOM_KEY")
                acknowledge(body, 0, False)
                body.observe(Op.STOP, value=1)
                query(body)
                self.assertEqual(body.status, "ready")
                before = body.distance, body.store.record
                body.select(mm)
                self.assertEqual((body.distance, body.store.record), before)
                self.assertEqual((body.mode, body.status, body.active), ("S-AF", "unavailable", False))

    def test_clearance_is_session_specific(self):
        body = fixture(False)
        old = body.trace.oracle.session
        tap(body, "CUSTOM_KEY")
        new = body.attach(SUPPORTED, PROFILES)
        drained_off(body)
        self.assertNotEqual(old, new)
        self.assertEqual(body.status, "unavailable")
        body.manual(old, False, sequence=body.key_clock + 1)
        tap(body, "CUSTOM_KEY")
        self.assertFalse(body.active)
        body.manual(new, False, sequence=body.key_clock + 1)
        tap(body, "CUSTOM_KEY")
        self.assertTrue(body.active)

    def test_unsequenced_level_withdraws_clearance_without_consuming_an_edge(self):
        for bad in (None, 0, -1, True, 3.0, "3", 1 << 32):
            with self.subTest(sequence=bad):
                body = Body(mode="C-AF", assigned=True)
                ident = body.attach(SUPPORTED, PROFILES, input_sequence=1)
                drained_off(body)
                body.manual(ident, False, sequence=2)
                body.open_setup()
                body.manual(ident + 1, True, sequence=bad)
                self.assertIsNone(body.draft)
                body.manual(ident, False, sequence=bad)
                self.assertIsNone(body.draft)
                self.assertFalse(body.trace.oracle.clear)
                self.assertEqual((body.key_clock, body.switch_clock, body.trace.oracle.last_seq,
                                  body.trace.oracle.switch_seq), (2, 2, 3, 3))
                body.manual(ident, False, sequence=2)
                self.assertFalse(body.trace.oracle.clear)
                body.manual(ident, False, sequence=3)
                self.assertTrue(body.route(FN1, sequence=5, generation=5))
                self.assertEqual((body.status, body.mode), ("pending", "MF"))
                self.assertFalse(body.route(MF_SWITCH))
                self.assertEqual((body.key_clock, body.switch_clock), (5, 3))
                self.assertEqual((body.status, body.mode), ("unavailable", "C-AF"))

    def test_omitted_switch_sequence_cannot_clear(self):
        body = Body(assigned=True)
        ident = body.attach(SUPPORTED, PROFILES, input_sequence=1)
        drained_off(body)
        body.manual(ident, False)
        self.assertFalse(body.route(FN1, sequence=2, generation=2))
        self.assertEqual(body.status, "unavailable")

    def test_raw_mf_hint_never_authorizes(self):
        body = fixture(False)
        tap(body, "CUSTOM_KEY")
        self.assertFalse(body.route(MF_SWITCH, sequence=body.key_clock + 1))
        self.assertEqual((body.status, body.mode), ("unavailable", "S-AF"))
        self.assertFalse(body.route(MF_SWITCH, sequence=body.key_clock + 1))
        tap(body, "CUSTOM_KEY")
        self.assertFalse(body.active)

    def test_late_clearance_cannot_override_new_engagement(self):
        body = fixture(False)
        session = body.trace.oracle.session
        body.manual(session, True, sequence=9)
        body.manual(session, False, sequence=8)
        self.assertFalse(body.route(FN1, sequence=10, generation=10))
        self.assertEqual(body.status, "unavailable")
        body.manual(session, False, sequence=12)
        body.route(MF_SWITCH, sequence=11)
        self.assertEqual(body.status, "unavailable")
        body.manual(session, False, sequence=13)
        self.assertEqual((body.status, body.active), ("off", False))
        tap(body, "CUSTOM_KEY")
        self.assertTrue(body.active)

    def test_unqualified_and_invalid_levels_disarm(self):
        for state, seq in ((None, 8), (0, 8), (False, 0), (False, True), (True, 6)):
            body = fixture(False)
            tap(body, "CUSTOM_KEY")
            body.manual(body.trace.oracle.session, state, sequence=seq)
            self.assertEqual((body.mode, body.status), ("S-AF", "unavailable"))

    def test_clearance_at_selection_must_cover_the_whole_request(self):
        body = fixture(False, mode="C-AF")
        session = body.trace.oracle.session
        body.manual(session, False, sequence=4)
        body.route(FN1, sequence=8, generation=8)
        acknowledge(body, 0, False)
        body.observe(Op.STOP, value=1)
        query(body)
        body.manual(session, False, sequence=12)
        body.manual(session, True, sequence=3)
        self.assertEqual(body.status, "unavailable")
        body.manual(session, True, sequence=6)
        self.assertEqual((body.mode, body.active, body.status), ("C-AF", False, "unavailable"))

    def test_late_manual_interruption_cannot_be_hidden_by_a_clear_level(self):
        for level in (True, None):
            with self.subTest(level=level):
                body = fixture(False, mode="C-AF")
                session = body.trace.oracle.session
                tap(body, "CUSTOM_KEY")
                acknowledge(body, 0, False)
                body.observe(Op.STOP, value=1)
                query(body)
                body.manual(session, False, sequence=12)
                body.manual(session + 1, level, sequence=13)
                self.assertEqual(body.status, "ready")
                body.manual(session, level, sequence=11)
                self.assertEqual((body.mode, body.active, body.status), ("C-AF", False, "unavailable"))
                body.manual(session, False, sequence=12)
                self.assertFalse(body.trace.oracle.clear)
                self.assertEqual(body.switch_clock, 12)

    def test_loss_invalidates_draft(self):
        body = fixture(False)
        body.open_setup()
        tap(body, "RIGHT_KEY")
        body.attach(None)
        self.assertIsNone(body.draft)
        self.assertFalse(body.route(KEYS["OK_KEY"][0]))

    def test_control_operations_require_adapter(self):
        body = Body()
        for op in (Op.START, Op.ATTACH, Op.SWITCH, Op.LOST):
            with self.assertRaises(ValueError):
                body.observe(op)


class Interactions(unittest.TestCase):
    def test_unsequenced_raw_indications_withdraw_without_taking_a_controller_id(self):
        for raw in (0x04060000, 0x02021901, 0x0200120A, 0x02000087, 0x03000055):
            with self.subTest(raw=raw):
                body = fixture(False)
                tap(body, "CUSTOM_KEY")
                last = body.trace.oracle.last_seq
                self.assertFalse(body.route(raw, sequence=None))
                self.assertFalse(body.active)
                self.assertEqual((body.trace.oracle.last_seq, body.key_clock), (last, 3))
                body.observe(Op.PHOTO, seq=last + 1)
                self.assertTrue(body.photo_available)

    def test_missing_ok_discards_an_edited_draft(self):
        body = fixture(False)
        body.open_setup()
        tap(body, "RIGHT_KEY")
        self.assertFalse(body.route(KEYS["OK_KEY"][0], sequence=None))
        self.assertEqual((body.key_clock, body.draft, body.status), (3, None, "unavailable"))
        self.assertFalse(body.active or body.held or body.store.record)

    def test_early_stock_indication_precedes_key_filter_and_draft_edit(self):
        for raw, seq in product((0x02021901, MOVIE_PRESS, 0x02000087, 0x03000055),
                                (None, 0, 2, 12)):
            with self.subTest(raw=raw, sequence=seq):
                body = fixture(False, mode="C-AF")
                tap(body, "CUSTOM_KEY")
                body.open_setup()
                self.assertFalse(body.route(raw, sequence=seq, generation=seq if raw == MOVIE_PRESS else None))
                self.assertEqual((body.status, body.active, body.draft, body.bank),
                                 ("off" if seq == 12 else "unavailable", False, None, None))
                self.assertEqual(body.store.record, b"")
                self.assertFalse(body.trace.oracle.clear)
                if raw == 0x03000055:
                    self.assertIsNone(body.lens)
                body.manual(body.trace.oracle.session, False, sequence=13)
                self.assertFalse(body.route(FN1, sequence=14, generation=14))
                self.assertFalse(body.route(FN1 + RELEASE, sequence=15, generation=14))
                body.open_setup()
                body.start()
                self.assertIsNone(body.draft)
                self.assertFalse(body.active)

    def test_direct_mode_publication_or_return_needs_new_clearance(self):
        for context in ("video", "playback", "bank"):
            with self.subTest(context=context):
                body = fixture(False)
                tap(body, "CUSTOM_KEY")
                if context == "bank":
                    body.change_mode("MF", bank="C2")
                else:
                    body.enter(context)
                    body.enter("photo")
                body.start()
                self.assertEqual(body.status, "unavailable")
                drained_off(body)
                body.manual(body.trace.oracle.session, False, sequence=body.key_clock + 1)
                body.start()
                self.assertEqual(body.status, "pending")

    def test_unordered_mode_notice_preserves_the_next_input(self):
        body = fixture(False)
        tap(body, "CUSTOM_KEY")
        self.assertFalse(body.route(0x02021901, sequence=1 << 32))
        self.assertEqual((body.key_clock, body.status), (3, "unavailable"))
        body.change_mode("MF", bank="C1")
        drained_off(body)
        body.manual(body.trace.oracle.session, False, sequence=4)
        self.assertTrue(body.route(FN1, sequence=5, generation=5))
        self.assertEqual(body.status, "pending")

    def test_unassigned_defaults(self):
        body = Body()
        for raw in EVENTS:
            self.assertFalse(body.route(raw))
        self.assertEqual((body.assigned, body.active, body.distance), (False, False, 2000))

    def test_mode_and_routing_matrix(self):
        results = routing()
        self.assertEqual({k: len(v) for k, v in results.items()}, dict(
            model_sessions=10, clock_failures=5, interruption_order=739,
            focus_modes=25, early_indications=6, pass_through=140,
            preference_lifecycle=7, lock_matrix=1612, synthetic_locks=12, lock_recovery=10,
            routed_locks=24, inactive_locks=30, localized_notices=72))

    def test_only_one_action_per_edge(self):
        body = fixture(False)
        self.assertTrue(body.route(FN1, sequence=2, generation=2))
        self.assertTrue(body.route(FN2, sequence=4, generation=4))
        request = body.trace.record()
        for seq, edge in ((5, "repeat"), (6, "long")):
            self.assertTrue(body.route(FN2, sequence=seq, generation=4, edge=edge))
        self.assertEqual(body.trace.record(), request)
        self.assertTrue(body.route(FN1 + RELEASE, sequence=7, generation=2))
        self.assertTrue(body.route(FN2 + RELEASE, sequence=8, generation=4))
        self.assertFalse(body.held)
        tap(body, "CUSTOM2_KEY")
        self.assertEqual(body.trace.record()["events"], request["events"] + 1)
        self.assertEqual(body.distance, 5000)
        tap(body, "CUSTOM2_KEY")
        self.assertIsNone(body.distance)

    def test_fn2_keeps_failed_selection_visible_without_controller_events(self):
        body = Body(assigned=True)
        lens = body.attach(SUPPORTED, PROFILES)
        drained_off(body)
        body.manual(lens, True, sequence=1)
        tap(body, "CUSTOM_KEY")
        shown = body.display()
        self.assertEqual((shown.label, shown.status), ("SNAP 2.0 m", "Unavailable"))
        before = body.trace.record()
        tap(body, "CUSTOM2_KEY")
        self.assertEqual((body.distance, body.store.read()), (3000, 3000))
        self.assertEqual(body.trace.record(), before)
        self.assertFalse(body.active or body.trace.oracle.clear)
        shown = body.display()
        self.assertEqual((shown.label, shown.status, shown.confirmed),
                         ("SNAP 3.0 m", "Unavailable", False))
        tap(body, "CUSTOM_KEY")
        self.assertIsNone(body.display())
        self.assertFalse(body.active or body.trace.oracle.clear)

    def test_setup_ok_retries_unavailable_once_with_the_committed_distance(self):
        for released, mm in product((False, True), (2000, 3000)):
            with self.subTest(released=released, mm=mm):
                body = fixture(False)
                tap(body, "CUSTOM_KEY")
                lens = body.trace.oracle.session
                body.manual(lens, True, sequence=4)
                if released:
                    body.manual(lens, False, sequence=5)
                self.assertEqual(body.status, "unavailable")
                before = len(body.trace.history)
                body.open_setup()
                self.assertFalse(body.draft.enabled)
                tap(body, "RIGHT_KEY")
                if mm != 2000:
                    tap(body, "DOWN_KEY")
                    tap(body, "RIGHT_KEY")
                self.assertEqual((body.distance, len(body.trace.history)), (2000, before))
                tap(body, "OK_KEY")
                self.assertIsNone(body.draft)
                self.assertEqual((body.distance, body.store.read()), (mm, mm))
                self.assertEqual([(e.op, e.mm, e.target) for e, _ in body.trace.history[before:]],
                                 [(Op.START, mm, PULSES[mm])])
                self.assertEqual((body.active, body.status, body.mode),
                                 (True, "pending", "MF") if released else (False, "unavailable", "S-AF"))
                self.assertFalse(body.display().confirmed)

    def test_fn1_first_dismisses_inactive_notice_without_starting_an_attempt(self):
        for clear_first in (True, False):
            with self.subTest(clear_first=clear_first):
                body = fixture(False)
                tap(body, "CUSTOM_KEY")
                body.manual(body.trace.oracle.session, True, sequence=body.key_clock + 1)
                if clear_first:
                    body.manual(body.trace.oracle.session, False, sequence=body.key_clock + 1)
                self.assertEqual((body.status, body.active), ("unavailable", False))
                gen = body.key_clock + 1
                self.assertTrue(body.route(FN1, sequence=gen, generation=gen))
                self.assertEqual((body.status, body.active, body.mode), ("off", False, "S-AF"))
                self.assertEqual(body.trace.history[-1][0].op, Op.DISABLE)
                self.assertTrue(body.route(FN1, sequence=gen + 1, generation=gen, edge="repeat"))
                self.assertFalse(body.active)
                self.assertTrue(body.route(FN1 + RELEASE, sequence=gen + 2, generation=gen))
                if not clear_first:
                    body.manual(body.trace.oracle.session, False, sequence=body.key_clock + 1)
                tap(body, "CUSTOM_KEY")
                self.assertEqual((body.status, body.active), ("pending", True))

    def _after_consumed_press(self, raw, transition):
        body = fixture(False)
        self.assertTrue(body.route(raw, sequence=5, generation=5))
        self.assertEqual((body.active, body.distance),
                         (True, 2000) if raw == FN1 else (False, 3000))
        if transition == "sleep":
            body.enter("sleep")
            body.enter("photo")
        else:
            body.restart()
        self.assertEqual(body.assigned, transition == "sleep")
        self.assertFalse(body.active)
        self.assertEqual(body.key_clock, 5)
        self.assertFalse(body.held)
        return body

    def test_orphan_fn_release_after_sleep_or_restart(self):
        for raw in (FN1, FN2):
            for transition in ("sleep", "restart"):
                for sequence in (6, 4):
                    with self.subTest(raw=raw, transition=transition, release=sequence):
                        body = self._after_consumed_press(raw, transition)
                        before = body.distance, body.store.record
                        # False hands off the release. No stock consumer runs here.
                        self.assertFalse(body.route(raw + RELEASE, sequence=sequence, generation=5))
                        self.assertEqual(body.status, "unavailable")
                        self.assertEqual(body.key_clock, 5)
                        self.assertFalse(body.route(raw + RELEASE, sequence=sequence + 1, generation=5))
                        self.assertEqual((body.distance, body.store.record), before)
                        self.assertFalse(body.active)



    def test_restart_releases_assigned_keys_for_stock_even_if_key_up_was_lost(self):
        for raw in (FN1, FN2):
            with self.subTest(raw=raw):
                body = fixture(False)
                self.assertTrue(body.route(raw, sequence=5, generation=5))
                body.restart()
                self.assertFalse(body.assigned)
                self.assertFalse(body.route(raw, sequence=7, generation=7))
                self.assertFalse(body.route(raw + RELEASE, sequence=8, generation=7))

    def test_sleep_clears_ownership_without_reviving_old_presses(self):
        body = fixture(False)
        self.assertTrue(body.route(FN1, sequence=4, generation=4))
        self.assertTrue(body.route(FN2, sequence=5, generation=5))
        body.enter("sleep")
        body.enter("photo")
        mount = body.attach(SUPPORTED, PROFILES)
        drained_off(body)
        body.manual(mount, False, sequence=6)
        self.assertFalse(body.route(FN1, sequence=4, generation=4))
        self.assertFalse(body.route(FN2 + RELEASE, sequence=6, generation=5))
        self.assertFalse(body.active)
        body.manual(body.trace.oracle.session, False, sequence=7)
        self.assertTrue(body.route(FN1, sequence=8, generation=8))
        self.assertTrue(body.active)
        self.assertTrue(body.route(FN2, sequence=9, generation=9))
        self.assertEqual(body.distance, 5000)

    def test_key_ownership_survives_context_change(self):
        body = fixture(False)
        self.assertTrue(body.route(FN1, sequence=2, generation=2))
        body.enter("hsl")
        self.assertTrue(body.route(FN1 + RELEASE, sequence=3, generation=2))
        self.assertFalse(body.route(FN1, sequence=4, generation=4))
        body.enter("photo")
        self.assertFalse(body.route(FN1, sequence=5, generation=4, edge="repeat"))
        self.assertFalse(body.route(FN1 + RELEASE, sequence=6, generation=4))
        self.assertFalse(body.active)
        tap(body, "CUSTOM_KEY")
        self.assertTrue(body.active)

    def test_invalid_key_inputs(self):
        body = fixture(False)
        for raw, seq in ((True, 6), (0, 6), (FN1, False), (FN1, 0), (FN1, 2.5), (float(FN1), 7)):
            self.assertFalse(body.route(raw, sequence=seq))
        self.assertFalse(body.active)

    def test_canceled_draft_has_no_effect(self):
        body = fixture(False)
        body.assigned = False
        body.open_setup()
        tap(body, "RIGHT_KEY")
        tap(body, "DOWN_KEY")
        tap(body, "LEFT_KEY")
        self.assertFalse(body.route(FN1, sequence=8, generation=8))
        self.assertFalse(body.route(FN1 + RELEASE, sequence=9, generation=8))
        tap(body, "MENU_KEY")
        self.assertEqual((body.active, body.assigned, body.distance, body.store.record),
                         (False, False, 2000, b""))

    def test_setup_owns_fresh_dial_even_with_multiple_or_invalid_detents(self):
        for name, row in product(("MAIN_DIAL", "SUB_DIAL"), range(3)):
            body = fixture(False)
            body.open_setup()
            for _ in range(row):
                tap(body, "DOWN_KEY")
            before = replace(body.draft)
            for seq, delta in enumerate((2, -2, 0, None, False, True, 1.0, "1"), 8):
                with self.subTest(dial=name, row=row, delta=delta):
                    self.assertTrue(body.route(CHANGES[name][0], delta=delta, sequence=seq))
                    self.assertEqual((body.key_clock, body.draft), (seq, before))

    def test_dial_input_requires_known_direction_and_new_sequence(self):
        body = fixture(False)
        dial = CHANGES["MAIN_DIAL"][0]
        self.assertFalse(body.route(dial, delta=1, sequence=2))
        body.open_setup()
        tap(body, "DOWN_KEY")
        for sequence, value in enumerate((None, False, True, 0, -2, 1.0), 5):
            self.assertTrue(body.route(dial, delta=value, sequence=sequence))
            self.assertEqual(body.draft.distance, 2000)
        self.assertTrue(body.route(dial, delta=-1, sequence=25))
        self.assertEqual((body.distance, body.draft.distance), (2000, 1000))
        tap(body, "OK_KEY")
        self.assertEqual(body.distance, 1000)
        self.assertFalse(body.active)

    def test_apply_and_disable_from_setup(self):
        body = fixture(False)
        body.open_setup()
        tap(body, "RIGHT_KEY")
        tap(body, "UP_KEY")
        tap(body, "LEFT_KEY")
        tap(body, "OK_KEY")
        self.assertTrue(body.active)
        self.assertFalse(body.assigned)
        body.open_setup()
        tap(body, "RIGHT_KEY")
        tap(body, "OK_KEY")
        self.assertFalse(body.active)
        self.assertEqual(body.mode, "S-AF")

    def test_reject_unknown_modes_banks_and_contexts(self):
        with self.assertRaises(ValueError):
            Body(mode="unknown")
        body = fixture(False)
        with self.assertRaises(ValueError):
            body.change_mode("MF", bank="C5")
        with self.assertRaises(ValueError):
            body.enter("unknown")
        body.enter("video")
        body.open_setup()
        body.start()
        self.assertIsNone(body.draft)
        self.assertFalse(body.active)

    def test_end_to_end_replay(self):
        sweep, interruption, menu, stale = workflows().values()
        self.assertEqual({f["mm"] for f in sweep if f["status"] == "Ready"}, set(PULSES))
        self.assertEqual([frame["status"] for frame in interruption[-4:]],
                         ["Unavailable", "Off", "Focusing", "Off"])
        self.assertEqual(interruption[-1]["bank"], "C3")
        self.assertEqual((menu[-1]["status"], menu[-1]["mm"]), ("Off", 5000))
        self.assertEqual([f["status"] for f in stale], ["Focusing", "Focus error", "Focus error", "Off"])


if __name__ == "__main__":
    unittest.main()
