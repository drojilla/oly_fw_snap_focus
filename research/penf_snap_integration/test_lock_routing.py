"""Independent lock ownership, negative evidence and display expectations."""

from dataclasses import replace
import json
import unittest

from lab_paths import HERE
from body import Body
from controls import KEYS
from lock_checks import (check_routed_case, fixtures, lock_matrix, lock_recovery, routed_cases,
                         synthetic_locks)
from protocol import Op, STATE_WORDS
from traces import mounted, ready_path
from workflow import PROFILES, SUPPORTED, fixture, tap
from snap_focus_locks import Binding, Decision, notice_asset
from snap_focus_session import SnapFocusSession

DATA = json.loads((HERE / "afl_assignments/evidence.json").read_bytes())


class Interruptions(unittest.TestCase):
    def test_late_escaped_request_retires_selection_and_blocks_restart(self):
        self.assertEqual(STATE_WORDS.size, 92)
        for seq in (None, 0, -1, True, 3, 9, 10, 11, 1 << 32):
            tr = mounted()
            tr.begin()
            ready_path(tr, 100)
            tr.send(Op.TICK)
            tr.send(Op.AFL_ON, seq=seq, session=999, attempt=999)
            self.assertEqual(tr.oracle.last_seq, 11 if seq == 11 else 10)
            self.assertEqual(tr.oracle.switch_seq, 2)
            tr.finish("unavailable")
            tr.send(Op.DISABLE)
            tr.send(Op.SWITCH)
            self.assertEqual(tr.begin(), "unavailable")
            tr.send(Op.FOCUS_CLEAR)
            self.assertEqual(tr.begin(), "unavailable")
            tr.send(Op.SWITCH)
            self.assertEqual(tr.begin(), "pending")

    def test_unqualified_shutter_can_never_keep_confirmation(self):
        for stage in (0x02000100, 0x02000101):
            body = fixture(False)
            body.start()
            ready_path(body.trace, 100)
            self.assertFalse(body.route(stage))
            self.assertEqual(body.status, "unavailable")

    def test_boundaries(self):
        from traces import afl_checks
        self.assertGreaterEqual(len(list(afl_checks(False))), 48)


class LockRouting(unittest.TestCase):
    def setUp(self):
        self.focus = Binding(7, profile=2)
        self.exposure = Binding(7, profile=0)
        self.body = fixture(False)
        self.body.start()
        self.key = 0x94

    def edge(self, binding, sequence, **options):
        return self.body.lock_edge(self.key, binding, sequence=sequence, **options)

    def test_matrix(self):
        self.assertEqual(len(lock_matrix(False)), (209 + 158 + 36) * 4)

    def test_unordered_holds_and_toggle_sleep_toggle(self):
        self.assertEqual(len(lock_recovery()), 10)

    def test_raw_and_logical_lock_edges_agree(self):
        pair = dict(fixtures(False))["pending"]
        for source, edges in routed_cases():
            with self.subTest(source=source, edges=edges):
                check_routed_case("pending", pair, source, edges)

    def test_release_before_lookup_still_orders_a_delayed_shortcut(self):
        for raw, key in ((0x02000005, 0x34), (0x0200120A, 0x50), (0x0200000B, 0x5C)):
            with self.subTest(key=key):
                body, session = dict(fixtures(False))["pending"]
                self.assertFalse(body.route(raw + 0x10000, sequence=6))
                session.key_event(key + 1, sequence=6, now=10, deadline=103)
                self.assertEqual((body.key_clock, session._key_clock), (6, 6))
                self.assertFalse(body.route(raw, binding=self.exposure, sequence=5))
                session.key_event(key, binding=self.exposure, sequence=5, now=11, deadline=103)
                for adapter in (body, session):
                    self.assertEqual(adapter.locks.history, [Decision()])
                    self.assertTrue(adapter.active)
                    self.assertIsNone(adapter.locks.latched)
                    self.assertFalse(adapter.locks.held[key].consumed)

    def test_setup_conflicts_and_existing_owner(self):
        for adapter in (self.body, SnapFocusSession("MF", assigned=True)):
            with self.assertRaises(ValueError):
                adapter.bind_lock(0x5C, self.focus)
        self.body.observe(Op.DISABLE)
        self.body.assigned = False
        self.body.bind_lock(0x5C, self.focus)
        self.assertFalse(self.body.route(0x0200000B, sequence=2))
        self.body.start()
        self.assertFalse(self.body.active)
        self.assertFalse(self.body.route(0x0201000B, sequence=3))
        self.assertEqual([edge.calls for edge in self.body.locks.history],
                         [("AFL1",), ("AFL0",)])
        self.body.open_setup()
        self.body.draft.assigned = True
        tap(self.body, "OK_KEY")
        self.assertFalse(self.body.assigned)

    def test_split_toggle_repeat_and_unmatched_release(self):
        for seq, expected in ((2, "AEL1"), (6, "AEL0")):
            toggle = Binding("split", toggle=True)
            down = self.edge(toggle, seq)
            self.assertEqual((down.consumed, down.calls, down.notice), (True, (expected,), "focus"))
            self.assertFalse(self.edge(toggle, seq + 1, edge="long").calls)
            self.assertFalse(self.edge(toggle, seq + 2, edge="repeat").notice)
            self.assertFalse(self.edge(toggle, seq + 3, edge="up").calls)
        self.assertEqual(self.edge(self.exposure, 10, edge="up"), Decision())
        blocked = self.edge(Binding("mixed"), 11)
        self.assertEqual((blocked.consumed, blocked.calls, blocked.notice), (True, (), "button"))
        self.body.observe(Op.DISABLE)
        self.assertEqual(self.edge(self.exposure, 12, edge="up"), Decision(withdraw=True))

    def test_press_generation_and_sleep(self):
        self.edge(self.focus, 2)
        self.body.restart()
        self.assertFalse(self.edge(self.focus, 3, edge="up").consumed)
        self.body.manual(self.body.attach(SUPPORTED, PROFILES), False, sequence=4)
        self.body.start()
        self.edge(self.focus, 5)
        self.assertEqual(self.edge(self.exposure, 6, edge="up", generation=2), Decision(withdraw=True))
        self.assertEqual(self.edge(self.focus, 7, edge="up", generation=5), Decision(withdraw=True))
        self.assertFalse(self.edge(self.focus, 8, edge="up").consumed)

    def test_unknown_and_changed_owner(self):
        for candidate in (Binding(7, profile=255), Binding(7, profile=False), Binding(None),
                          Binding(9, current=False), Binding(8, mf=False), Binding(7, override=None)):
            body = fixture(False)
            body.start()
            ready_path(body.trace, 100)
            edge = body.lock_edge(self.key, candidate, sequence=2)
            self.assertEqual((edge.calls, edge.consumed, body.status), ((), False, "unavailable"))
        self.edge(self.exposure, 2)
        self.assertFalse(self.edge(self.focus, 3, edge="up").calls)
        self.assertEqual(self.body.status, "unavailable")
        self.body.start()
        self.assertFalse(self.body.active)
        self.body.reconcile_focus()
        self.assertTrue(self.body.trace.oracle.focus_pending)
        self.edge(None, 4, edge="up")
        self.body.reconcile_focus()
        self.assertTrue(self.body.trace.oracle.focus_pending)
        self.edge(self.focus, 5)
        self.edge(None, 6, edge="up")
        self.body.reconcile_focus()
        self.body.manual(self.body.trace.oracle.session, False, sequence=7)
        self.body.start()
        self.assertEqual(self.body.status, "pending")

    def test_clock_priority_and_escape(self):
        for now, expected in ((103, "timeout"), (1, "unavailable")):
            body = fixture(False)
            body.start()
            edge = body.lock_edge(self.key, self.focus, sequence=2, now=now)
            self.assertIsNone(edge.notice)
            self.assertEqual(body.status, expected)
        ready_path(self.body.trace, 100)
        self.edge(self.focus, 2)
        self.body.observe(Op.AFL_ON, seq=None)
        self.assertEqual((self.body.status, self.body.mode), ("unavailable", "S-AF"))
        self.assertFalse(self.edge(self.focus, 3, edge="up").calls)
        self.assertIsNone(self.body.locks.notice.paint(1))

    def test_notices_expire_cancel_and_never_renew(self):
        notice = self.body.locks.notice
        self.edge(self.focus, 2, ui_ms=10)
        self.assertEqual(notice.paint(10), "AFL blocked")
        self.edge(self.focus, 3, edge="repeat", ui_ms=500)
        self.assertEqual(notice.paint(1009), "AFL blocked")
        self.assertIsNone(notice.paint(1010))
        self.edge(self.focus, 4, edge="up", ui_ms=1100)
        self.edge(self.focus, 5, ui_ms=1200)
        self.assertIsNone(notice.paint(None))
        self.assertIsNone(notice.paint(1201))
        self.edge(self.focus, 6, edge="up", ui_ms=1300)
        self.edge(self.focus, 7, ui_ms=1400)
        self.body.open_setup()
        self.assertIsNone(notice.paint(1401))
        self.body.restart()
        self.body.manual(self.body.attach(SUPPORTED, PROFILES), False, sequence=8)
        self.body.start()
        self.edge(self.focus, 9, ui_ms=0)
        self.assertEqual(self.body.display(ui_ms=999).notice, "AFL blocked")
        self.assertIsNone(self.body.display(ui_ms=1000).notice)

    def test_adapter_uses_the_measured_catalogue_and_width_fallback(self):
        from afl_assignments import languages
        self.assertIs(notice_asset, languages.notice_asset)
        for row in DATA["languages"]["rows"]:
            mode, tag = row["mode"], row["tag"]
            notice = self.body.locks.notice
            notice.language(mode, tag)
            language = tag if tag in ("esp", "jpn") else "enu"
            for kind, text in languages.NOTICES[language].items():
                for fits in (True, False):
                    notice.fits = fits
                    notice.show(10, self.key, kind)
                    self.assertEqual(self.body.display(ui_ms=10).notice, text if fits else "icon-" + kind)

    def test_preview_localizes_live_decisions_and_keeps_icon_controls(self):
        from workflow import lock_preview
        frames = lock_preview()
        self.assertEqual([f.get("notice") for f in frames], [
            None, "AFL blocked", "Button blocked", None, "AFL bloqueado", "Botón bloqueado",
            None, "AFL無効", "ボタン無効", None, "AFL blocked", "Button blocked", None,
            "icon-focus", "icon-button", None, None])
        self.assertEqual([f["remaining"] for f in frames if "notice" in f], [1000] * 10)


class EdgeCases(unittest.TestCase):
    def test_delayed_exposure_press_does_not_block_reconciliation(self):
        for adapter in dict(fixtures(False))["pending"]:
            hold = Binding(7, profile=0)
            self.assertEqual(adapter.lock_edge(0x94, hold, edge="up", sequence=6), Decision())
            self.assertEqual(adapter.lock_edge(0x94, hold, sequence=5), Decision())
            self.assertIsNone(adapter.locks.latched)
            self.assertFalse(adapter.locks.conflicting)
            adapter.reconcile_focus()
            self.assertTrue(adapter.active)
            self.assertEqual(adapter.lock_edge(0x94, hold, edge="up", sequence=7), Decision())
            self.assertEqual(adapter.lock_edge(0x94, hold, sequence=20).calls, ("AEL1",))
            self.assertEqual(adapter.lock_edge(0x94, hold, edge="up", sequence=21).calls, ("AEL0",))

    def test_unordered_press_and_lost_up_never_predict_stock_cleanup(self):
        hold = Binding(7, profile=1)
        for sequence in (None, 0, 2):
            for release in (None, 0, "lost"):
                for adapter in dict(fixtures(False))["pending"]:
                    with self.subTest(adapter=type(adapter).__name__, press=sequence, release=release):
                        adapter.lock_edge(0x90, hold, edge="up", sequence=6)
                        self.assertEqual(adapter.lock_edge(0x94, hold, sequence=sequence), Decision())
                        self.assertEqual(adapter.lock_edge(0x94, hold, sequence=7, edge="long"), Decision())
                        self.assertEqual(adapter.lock_edge(0x94, hold, sequence=7), Decision())
                        if release != "lost":
                            self.assertEqual(adapter.lock_edge(0x94, hold, sequence=release, edge="up"),
                                             Decision())
                            self.assertFalse(adapter.locks.held)
                        predicted = release != "lost"
                        self.assertEqual(adapter.lock_edge(0x94, hold, sequence=50).calls,
                                         ("AEL1",) if predicted else ())
                        self.assertEqual(adapter.lock_edge(0x94, hold, sequence=51, edge="up").calls,
                                         ("AEL0",) if predicted else ())
                        self.assertIs(adapter.locks.latched, False if predicted else None)
                        self.assertFalse(adapter.locks.conflicting or adapter.locks.held)
                        self.assertTrue(adapter.active)

    def test_stock_conflict_expires_at_sleep_but_selection_is_not_a_release(self):
        for adapter in dict(fixtures(False))["pending"]:
            with self.subTest(adapter=type(adapter).__name__):
                adapter.lock_edge(0x94, Binding(9), sequence=None)
                adapter.locks.start()
                self.assertTrue(adapter.locks.conflicting)
                if isinstance(adapter, Body):
                    adapter.enter("sleep")
                else:
                    adapter.sleep()
                self.assertFalse(adapter.locks.held)

    def test_stock_replacement_always_gets_its_up(self):
        hold = Binding(7, profile=1)
        for seq, generation in ((None, None), (0, None), (6, None), (11, None),
                                (12, 5), (12, 15), (12, False), (13, 11)):
            for adapter in dict(fixtures(False))["pending"]:
                with self.subTest(adapter=type(adapter).__name__, seq=seq, generation=generation):
                    adapter.lock_edge(0x94, hold, sequence=None)
                    for invalid in (False, 5):
                        self.assertEqual(adapter.lock_edge(0x94, hold, sequence=10, generation=invalid),
                                         Decision())
                    self.assertEqual(adapter.lock_edge(0x94, hold, sequence=11, generation=11), Decision())
                    up = adapter.lock_edge(0x94, hold, sequence=seq, edge="up", generation=generation)
                    self.assertEqual(up, Decision())
                    if seq == 6:
                        self.assertEqual(adapter.locks.held[0x94].generation, 11)
                        self.assertEqual(adapter.lock_edge(0x94, hold, sequence=13, edge="up"), Decision())
                    self.assertFalse(adapter.locks.held)
                    self.assertIsNone(adapter.locks.latched)
                    self.assertEqual(adapter.lock_edge(0x94, hold, sequence=14).calls, ("AEL1",))

    def test_movie_release_uses_current_assignment_after_mode_change(self):
        body, session = dict(fixtures(False))["pending"]
        hold = Binding(7, profile=0)
        for adapter in (body, session):
            adapter.bind_lock(0x50, hold)
        for raw, key, seq, binding in ((0x0200120A, 0x50, 5, hold),
                                       (0x0200120A, 0x50, 6, None),
                                       (0x0201120A, 0x51, 7, None)):
            self.assertFalse(body.route(raw, binding=binding, sequence=seq))
            session.key_event(key, binding=binding, sequence=seq, now=seq, deadline=103)
        for adapter in (body, session):
            self.assertFalse(adapter.active or adapter.locks.held)
            self.assertEqual(adapter.locks.history,
                             [Decision(False, ("AEL1",)), Decision(False, ("AEL0",))])

    def test_notice_generation_priority_and_switch(self):
        body = fixture(False)
        body.start()
        notice = body.locks.notice
        body.lock_edge(0x94, Binding(9), sequence=2, ui_ms=42)
        generation = notice.generation
        self.assertEqual(body.display(ui_ms=45).notice, "AFL blocked")
        self.assertIsNone(notice.paint(45, generation=generation - 1))
        self.assertEqual(notice.paint(46), "AFL blocked")
        notice.language(4, "esp")
        self.assertIsNone(notice.paint(47))
        body.lock_edge(0x80, Binding("mixed"), sequence=3, ui_ms=48)
        self.assertEqual(notice.paint(48), "Botón bloqueado")
        body.observe(Op.MOVEMENT)
        self.assertIsNone(notice.paint(49))
        body.lock_edge(0x68, Binding(9), sequence=4, ui_ms=50)
        body.observe(Op.ACK, value=1)
        self.assertIsNone(notice.paint(51))
        self.assertEqual(body.status, "transfer_error")

    def test_nonphoto_remap_and_shutter(self):
        body = fixture(False)
        body.start()
        ready_path(body.trace, 100)
        self.assertFalse(body.route(0x02000100, focus_neutral=True))
        self.assertEqual(body.status, "ready")
        ordinary = Binding("other", value=2000)
        self.assertFalse(body.lock_edge(0x94, ordinary, sequence=3).consumed)
        body.lock_edge(0x94, ordinary, sequence=4, edge="up")
        target = replace(ordinary, context="target")
        self.assertTrue(body.lock_edge(0x94, target, sequence=5).consumed)
        body.enter("video")
        self.assertTrue(body.lock_edge(0x94, target, sequence=6, edge="up").consumed)
        self.assertFalse(body.lock_edge(0x94, target, sequence=7).consumed)

    def test_stock_hold_cleanup_and_conflicting_rebind(self):
        body = fixture(False)
        hold = Binding(7, profile=1)
        self.assertEqual(body.lock_edge(0x94, hold, sequence=2).calls, ("AEL1",))
        body.start()
        self.assertEqual(body.lock_edge(0x94, hold, sequence=3, edge="up").calls, ("AEL0",))
        self.assertEqual(body.status, "pending")
        body.bind_lock(0x94, hold)
        body.lock_edge(0x94, hold, sequence=4)
        body.bind_lock(0x94, Binding(9))
        self.assertEqual(body.status, "unavailable")
        self.assertFalse(body.lock_edge(0x94, Binding(9), sequence=5, edge="up").calls)

    def test_controller_scenarios_include_synthetic_lock_cases(self):
        self.assertEqual(len(synthetic_locks()), 12)

    def test_interactive_notice_uses_local_catalogue_and_single_timer(self):
        from preview import render, all_scenarios
        page = render(all_scenarios(), False)
        for marker in ('id="lockLanguage"', 'id="blockFocus"', 'id="blockButton"',
                       'performance.now()', 'icon-button', 'icon-focus'):
            self.assertTrue(marker in page, marker)

    def test_conflicting_held_press_requires_independent_cleanup_after_release(self):
        body = fixture(False)
        hold = Binding(7, profile=2)
        body.lock_edge(0x94, hold, sequence=2)
        body.reconcile_focus()
        body.manual(body.trace.oracle.session, False, sequence=3)
        body.start()
        self.assertFalse(body.active)
        body.lock_edge(0x94, hold, sequence=4, edge="up")
        body.manual(body.trace.oracle.session, False, sequence=5)
        body.start()
        self.assertFalse(body.active)

    def test_delayed_stock_afl_withdraws_ready(self):
        body = fixture(False)
        body.start()
        ready_path(body.trace, 100)
        body.manual(body.trace.oracle.session, False, sequence=9)
        result = body.lock_edge(0x94, Binding(9), sequence=8)
        self.assertEqual(result, Decision(withdraw=True))
        self.assertTrue(body.locks.conflicting)
        self.assertEqual(body.status, "unavailable")

    def test_unclassified_hold_passes_release_without_a_new_lookup(self):
        hold = Binding(7, profile=1)
        for sequence in (1, 2, 0, False, -1, 1 << 32):
            with self.subTest(sequence=sequence):
                body, session = dict(fixtures(False))["ready"]
                self.assertFalse(body.route(0x02000005, binding=hold, sequence=sequence))
                session.key_event(0x34, binding=hold, sequence=sequence, now=10, deadline=103)
                self.assertFalse(body.route(0x02010005, sequence=5))
                session.key_event(0x35, sequence=5, now=11, deadline=103)
                for adapter in (body, session):
                    self.assertEqual(adapter.locks.history,
                                     [Decision(), Decision()])
                    self.assertTrue(adapter.active)
                    self.assertFalse(adapter.locks.held)
                    self.assertIsNone(adapter.locks.latched)
                    self.assertEqual(adapter.lock_edge(0x34, hold, edge="up", sequence=6), Decision())
                    self.assertEqual(adapter.lock_edge(0x34, hold, sequence=7).calls, ("AEL1",))
                    self.assertEqual(adapter.lock_edge(0x34, hold, edge="up", sequence=8).calls, ("AEL0",))

    def test_unsequenced_press_invalidates_cleanup_for_the_same_key(self):
        hold = Binding(7, profile=0)
        for adapter in dict(fixtures(False))["pending"]:
            with self.subTest(adapter=type(adapter).__name__):
                self.assertEqual(adapter.lock_edge(0x94, hold, sequence=None), Decision())
                self.assertEqual(adapter.lock_edge(0x94, hold, sequence=5, edge="repeat"), Decision())
                self.assertEqual(adapter.lock_edge(0x94, hold, sequence=6, edge="up"), Decision())
                self.assertEqual(adapter.lock_edge(0x94, hold, sequence=7).calls, ("AEL1",))
                adapter.lock_edge(0x94, hold, sequence=None)
                self.assertEqual(adapter.lock_edge(0x94, hold, sequence=8, edge="up"), Decision())
                self.assertIsNone(adapter.locks.latched)

    def test_missing_and_reversed_controller_clock_cannot_predict_afl(self):
        for now in (1, -1, True, 2**32):
            body = fixture(False)
            body.start()
            ready_path(body.trace, 100)
            result = body.lock_edge(0x94, Binding(9), now=now, sequence=2)
            self.assertEqual((result.calls, result.consumed, body.status), ((), False, "unavailable"))

    def test_mixed_stock_components_and_toggle_have_matched_cleanup(self):
        for toggle in (False, True):
            body = fixture(False)
            combo = Binding("split", toggle=toggle)
            self.assertEqual(body.lock_edge(0x94, combo, sequence=2).calls, ("AEL1", "AFL1"))
            expected = ("AFL0",) if toggle else ("AEL0", "AFL0")
            self.assertEqual(body.lock_edge(0x94, combo, sequence=3, edge="up").calls, expected)

    def test_shutter_and_movie_routing_cannot_be_shadowed(self):
        session = SnapFocusSession("S-AF", assigned=True)
        lens = session.observe_lens(SUPPORTED)
        session.manual_switch(lens, 1, False)
        session.bind_lock(0x50, Binding(9))
        session.key_event(0x5C, now=2, deadline=100, sequence=2, tolerance=1,
                          calibration=next(c for c in PROFILES if c.preset_mm == 2000))
        session.key_event(0x50, now=3, sequence=3, deadline=100)
        self.assertTrue(session.controller.mode_pending)
        self.assertFalse(session.active)

    def test_conflicting_generation_invalidates_only_exposure_for_a_hold(self):
        for key in (0x94, 0x68):
            body = fixture(False)
            body.start()
            binding = Binding(7, profile=0)
            body.lock_edge(key, binding, sequence=2)
            result = body.lock_edge(key, binding, sequence=4, generation=3, edge="up")
            self.assertEqual((result, body.status), (Decision(), "pending"))
            self.assertIsNone(body.locks.latched)

    def test_escaped_afl_beats_current_hold_even_when_failed_or_deferred(self):
        for failed in (0, 1):
            body = fixture(False)
            body.start()
            ready_path(body.trace, 100)
            original = (body.key_clock, body.switch_clock, body.trace.oracle.last_seq)
            body.observe(Op.AFL_ON, value=failed)
            self.assertEqual(body.status, "unavailable")
            self.assertEqual((body.key_clock, body.switch_clock, body.trace.oracle.last_seq), original)
            body.lock_edge(0x94, Binding(7, profile=0), sequence=2)
            body.observe(Op.CALLBACK, attempt=3, query=6)
            self.assertEqual(body.status, "unavailable")

    def test_dead_display_or_lost_continuity(self):
        body = fixture(False)
        body.start()
        ready_path(body.trace, 100)
        body.lock_edge(0x94, Binding(9), sequence=2)
        self.assertIsNone(body.display(ui_ms=2, warning=True).notice)
        self.assertEqual(body.status, "ready")
        self.assertIsNone(body.display(ui_ms=3).notice)
        body.display(ui_ms=4, focus_neutral=False)
        self.assertEqual(body.status, "unavailable")

    def test_native_comparison_includes_clock_copy_queue_and_terminal_state(self):
        from unittest.mock import patch
        from protocol import State, Status
        for word in ("now", "copy_ok", "pulse", "queued", "finished"):
            tr = mounted()
            tr.native = True
            expected = State(status=Status.PENDING, session=1, last_seq=3, clear=1,
                             attempt=3, field=400, target=100, tolerance=1, now=3,
                             deadline=100, switch_seq=2, clear_at_selection=2)
            altered = replace(expected, **{word: 99})
            with self.subTest(word=word), patch("native_controller.run_event", return_value=altered):
                with self.assertRaises(AssertionError):
                    tr.begin()

    def test_reconciliation_does_not_accept_a_previously_delayed_switch(self):
        body = fixture(False)
        body.start()
        body.lock_edge(0x94, Binding(7, profile=1), sequence=10)
        body.lock_edge(0x94, Binding(7, profile=2), sequence=11, edge="up")
        body.reconcile_focus()
        body.manual(body.trace.oracle.session, False, sequence=9)
        body.start()
        self.assertFalse(body.active)

    def test_mf_setting_change_without_stock_owner_never_mutates_a_new_binding(self):
        body = fixture(False)
        body.start()
        body.lock_edge(0x94, Binding(7, profile=2), sequence=2)
        result = body.lock_edge(0x94, Binding(8), sequence=3, edge="up")
        self.assertEqual((result.consumed, result.calls, body.status), (False, (), "unavailable"))

    def test_action_and_display_lifetime_are_independent(self):
        body = fixture(False)
        body.start()
        body.lock_edge(0x94, Binding(9), sequence=2, ui_ms=1000)
        result = body.lock_edge(0x80, Binding(9), sequence=3, ui_ms=None)
        self.assertIsNone(result.notice)
        self.assertTrue(result.consumed)
        self.assertIsNone(body.display(ui_ms=1250).notice)
        self.assertEqual(body.status, "pending")

    def test_clock_reset_and_omitted_key_time_do_not_silence_a_new_press(self):
        body, session = dict(fixtures(False))["ready"]
        raw, key = KEYS["UP_KEY"]
        previous = {}
        for adapter in (body, session):
            notice = adapter.locks.notice
            adapter.lock_edge(0x94, Binding(9), sequence=10, ui_ms=0xFFFFFFFF)
            previous[adapter] = notice.generation
            self.assertIsNone(notice.paint(0))
            self.assertIsNone(notice.owner)
            self.assertIsNone(notice.paint(5000))
            notice.language(4, "esp")
        args = dict(binding=Binding("mixed"), sequence=11, now=11)
        self.assertTrue(body.route(raw, **args))
        session.key_event(key, deadline=103, **args)
        for adapter in (body, session):
            notice = adapter.locks.notice
            self.assertEqual(adapter.locks.history[-1], Decision(True, notice="button"))
            self.assertIsNone(notice.paint(0xFFFFFFFF, generation=previous[adapter]))
            self.assertEqual(notice.until, 6000)
        for ms, text in ((5999, "Botón bloqueado"), (6000, None)):
            view = body.display(ui_ms=ms)
            self.assertEqual(view, session.display(11, ui_ms=ms))
            self.assertEqual((view.confirmed, view.notice), (True, text))

    def test_nonphoto_contexts_do_not_dispatch_photo_locks(self):
        for context in ("hsl", "sleep", "playback", "video"):
            body = fixture(False)
            body.enter(context)
            for edge in ("down", "up"):
                result = body.lock_edge(0x94, Binding(9), sequence=body.key_clock+1, edge=edge)
                self.assertFalse(result.consumed or result.withdraw or result.calls)

    def test_supplied_movie_shortcut_only_with_explicit_application_resolution(self):
        body = fixture(False)
        body.start()
        self.assertTrue(body.route(0x0200120A, binding=Binding(9), sequence=2))
        self.assertEqual(body.status, "pending")
        self.assertFalse(body.route(0x0200120A))
        self.assertEqual(body.status, "off")

    def test_real_navigation_is_not_a_candidate(self):
        body, session = dict(fixtures(False))["pending"]
        arrow = Binding(33, override=True)
        for raw, logical in ((0x02000005, 0x34), (0x02010005, 0x35)):
            self.assertFalse(body.route(raw, binding=arrow))
            session.key_event(logical, binding=arrow, sequence=None, now=10, deadline=103)
        self.assertEqual(body.locks.history, [Decision(), Decision()])
        self.assertEqual(session.locks.history, body.locks.history)
        self.assertFalse(body.route(0x02000089, binding=Binding(9)))
        self.assertEqual(body.status, "pending")

    def test_selection_recovery_after_loss_of_stock_ownership(self):
        body = fixture(False)
        body.start()
        ready_path(body.trace, 100)
        body.observe(Op.AFL_ON, seq=None)
        body.reconcile_focus()
        body.manual(body.trace.oracle.session, False, sequence=2)
        body.start()
        body.observe(Op.CALLBACK, attempt=3, query=6)
        self.assertEqual(body.status, "pending")
        ready_path(body.trace, 100)
        self.assertEqual(body.status, "ready")
        self.assertTrue(body.lock_edge(0x94, Binding(9), sequence=3).consumed)

    def test_incomplete_effective_assignment_is_not_an_exposure_press(self):
        for binding in (Binding(8, value=2000), Binding(8, profile=255), Binding(7, profile=0, value=22)):
            body = fixture(False)
            body.start()
            edge = body.lock_edge(0x94, binding, sequence=2)
            self.assertEqual((edge.calls, edge.consumed, body.status), ((), False, "unavailable"))

    def test_release_failure_does_not_skip_genuine_stock_cleanup(self):
        body = fixture(False)
        body.start()
        binding = Binding(7, profile=1)
        body.lock_edge(0x94, binding, sequence=2)
        failed = body.lock_edge(0x94, replace(binding, result=1), sequence=3, edge="up")
        self.assertEqual((failed, body.status), (Decision(False, ("AEL0",)), "pending"))
        self.assertIsNone(body.locks.latched)
        self.assertFalse(body.locks.conflicting)

    def test_explicit_assignment_cannot_be_duplicated_in_reverse_order(self):
        for adapter in (Body(), SnapFocusSession("S-AF")):
            adapter.bind_lock(0x60, Binding(9))
            with self.assertRaises(ValueError):
                adapter.assigned = True

    def test_only_the_original_owner_can_finish_a_held_press(self):
        body = fixture(False)
        body.start()
        body.lock_edge(0x94, Binding(7, profile=1), sequence=2)
        body.observe(Op.DISABLE)
        body.enter("video")
        result = body.lock_edge(0x94, Binding(7, profile=1), edge="up", sequence=3)
        self.assertEqual((result.calls, result.consumed), (("AEL0",), False))

    def test_only_a_possible_focus_rebind_keeps_the_hold_conflicting(self):
        for conflict in ("generation", "rebind"):
            body = fixture(False)
            body.start()
            exposure = Binding(7, profile=1)
            body.bind_lock(0x94, exposure)
            body.lock_edge(0x94, exposure, sequence=2)
            if conflict == "generation":
                body.lock_edge(0x94, exposure, sequence=4, edge="up", generation=3)
            else:
                body.bind_lock(0x94, Binding(9))
            body.reconcile_focus()
            body.manual(body.trace.oracle.session, False, sequence=5)
            body.start()
            self.assertEqual(body.active, conflict == "generation")

    def test_corrupt_inputs_on_active_press_never_authorize_exposure(self):
        for source, generation in ((0x94, 2.0), (0x94, False), ([], 2), (0x94, "2")):
            body = fixture(False)
            body.start()
            result = body.lock_edge(source, Binding(8), sequence=2, generation=generation)
            self.assertEqual(result, Decision(withdraw=source == []))
            self.assertIsNone(body.locks.latched)
            self.assertEqual(body.status, "unavailable" if source == [] else "pending")

    def test_contradictory_stock_generation_drops_prediction_and_owner(self):
        body = fixture(False)
        body.start()
        exposure = Binding(7, profile=1)
        for seq in (2, 4):
            body.lock_edge(0x94, exposure, sequence=seq)
            if seq == 2:
                body.lock_edge(0x94, exposure, sequence=3, edge="up")
        old = body.lock_edge(0x94, exposure, sequence=5, edge="up", generation=2)
        self.assertEqual(old, Decision())
        self.assertIsNone(body.locks.latched)
        self.assertFalse(body.locks.held)
        current = body.lock_edge(0x94, exposure, sequence=6, edge="up", generation=4)
        self.assertEqual(current, Decision())


class ReviewRegressions(unittest.TestCase):
    def test_contradictory_stock_up_invalidates_level_before_toggle(self):
        for adapter in dict(fixtures(False))["ready"]:
            hold = Binding(7, profile=1)
            self.assertEqual(adapter.lock_edge(0x94, hold, sequence=10).calls, ("AEL1",))
            up = adapter.lock_edge(0x94, hold, sequence=11, generation=8, edge="up")
            self.assertFalse(up.consumed or up.calls)
            self.assertIsNone(adapter.locks.latched)
            self.assertFalse(adapter.locks.conflicting)
            self.assertEqual(adapter.lock_edge(0x94, None, sequence=12, generation=10, edge="up"),
                             Decision())
            self.assertEqual(adapter.lock_edge(0x94, Binding(8), sequence=13),
                             Decision(True, withdraw=True))

    def test_unresolved_inactive_press_cannot_seed_active_toggle(self):
        for edge, generation, key in (("down", 8, 0x94), ("down", 12, 0x94),
                                      ("down", None, 0x60), ("repeat", None, 0x94),
                                      ("long", None, 0x94)):
            with self.subTest(edge=edge, generation=generation, key=key):
                body, session = next(fixtures(False))[1]
                for adapter in (body, session):
                    adapter.assigned = True
                    down = adapter.lock_edge(key, Binding(8), edge=edge,
                                             sequence=10, generation=generation)
                    self.assertEqual(down, Decision())
                    self.assertIsNone(adapter.locks.latched)
                    self.assertEqual(adapter.lock_edge(key, None, sequence=11, edge="up"), Decision())
                body.start()
                profile = next(p for p in PROFILES if p.preset_mm == 2000)
                session.key_event(0x5C, now=12, sequence=12, deadline=103,
                                  calibration=profile, tolerance=1)
                for adapter in (body, session):
                    self.assertTrue(adapter.active)
                    self.assertEqual(adapter.lock_edge(0x94, Binding(8), sequence=13),
                                     Decision(True, withdraw=True))
                    self.assertFalse(adapter.locks.conflicting)

    def test_newer_or_invalid_up_cannot_reconcile_possible_afl(self):
        for generation in (11, 0, False, 10.0, 1 << 32):
            for adapter in dict(fixtures(False))["ready"]:
                with self.subTest(generation=generation, adapter=type(adapter).__name__):
                    self.assertTrue(adapter.lock_edge(0x94, Binding(9), sequence=10).consumed)
                    up = adapter.lock_edge(0x94, None, sequence=12, generation=generation, edge="up")
                    self.assertTrue(adapter.locks.conflicting)
                    self.assertEqual(up, Decision(withdraw=True))
                    adapter.reconcile_focus()
                    engine = adapter.trace.oracle if isinstance(adapter, Body) else adapter.controller
                    self.assertTrue(engine.focus_pending)
                    self.assertFalse(adapter.active)
                    adapter.lock_edge(0x94, None, sequence=13, edge="up")
                    adapter.reconcile_focus()
                    self.assertTrue(engine.focus_pending)
                    adapter.lock_edge(0x94, Binding(9), sequence=14)
                    adapter.lock_edge(0x94, None, sequence=15, edge="up")
                    adapter.reconcile_focus()
                    self.assertFalse(engine.focus_pending)

    def test_fresh_down_after_lost_up_and_disable_goes_to_stock(self):
        body, session = dict(fixtures(False))["ready"]
        for adapter in (body, session):
            self.assertTrue(adapter.lock_edge(0x94, Binding(9), sequence=10).consumed)
        body.observe(Op.DISABLE)
        session.disable()
        for adapter in (body, session):
            self.assertEqual(adapter.lock_edge(0x94, Binding(9), sequence=11),
                             Decision(withdraw=True))
            self.assertTrue(adapter.locks.conflicting)
            self.assertEqual(adapter.lock_edge(0x94, None, sequence=12, edge="up"), Decision())
            self.assertFalse(adapter.locks.conflicting or adapter.locks.held)
