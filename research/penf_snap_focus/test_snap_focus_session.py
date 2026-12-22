"""Model input transitions and interleaved request lifetimes without threads."""

from itertools import combinations, product
import unittest

from snap_focus_calibration import Calibration, PRESETS_MM
from snap_focus_session import (
    FN1_PRESS, FN1_RELEASE, FN2_PRESS, FN2_RELEASE, SnapFocusSession,
)


def mounted(mode="S-AF", *, assigned=True):
    session = SnapFocusSession(mode, assigned=assigned)
    identity = session.observe_lens("fixture")
    session.manual_switch(identity, 1, False)
    return session


def key(session, event, sequence, preset=2000):
    return session.key_event(
        event, now=sequence, deadline=1000, sequence=sequence,
        calibration=Calibration("fixture", preset, 100, 0), tolerance=0,
    )


def confirm(session):
    _, target = key(session, FN1_PRESS, 2)
    key(session, FN1_RELEASE, 3)
    session.controller.complete_a3(target, 0, 4, now=4)
    stop = target.motion_stopped(5)
    query = session.controller.activate_query(target, 6, now=6)
    copy = query.response_copied(7, 4, 100)
    session.controller.complete_query(query, 0, copy, now=8, stop=stop, sequence=8)
    return target, query, copy, stop


class SessionTests(unittest.TestCase):
    def test_unsequenced_switch_leaves_the_next_real_input_available(self):
        for bad in (None, 0, -1, True, 3.0, "3", 1 << 32):
            for recover in (False, True):
                with self.subTest(sequence=bad, recover=recover):
                    session = SnapFocusSession("C-AF", assigned=True)
                    lens = session.observe_lens("fixture", input_sequence=1)
                    session.manual_switch(lens, 2, False)
                    session.manual_switch(lens, bad, False)
                    self.assertIsNone(session.manual)
                    self.assertEqual((session._manual_sequence, session._key_clock), (2, 2))
                    if recover:
                        session.manual_switch(lens, 3, False)
                        self.assertIs(session.manual, False)
                        self.assertIsNotNone(key(session, FN1_PRESS, 5))
                    else:
                        self.assertIsNone(key(session, FN1_PRESS, 3))
                        self.assertEqual(session.notice, "unavailable")

    def test_unsequenced_switch_revokes_ready_without_changing_either_clock(self):
        session = mounted("C-AF")
        confirm(session)
        session.manual_switch("foreign", None, True)
        self.assertEqual(session.controller.state(9), "ready")
        session.manual_switch(session.session, None, False)
        self.assertEqual((session.manual, session.active, session.mode, session.notice),
                         (None, False, "C-AF", "unavailable"))
        self.assertEqual((session._manual_sequence, session._key_clock), (1, 3))

    def test_idle_takeover_blocks_late_press_without_creating_a_notice(self):
        session = mounted("C-AF")
        session.manual_switch(session.session, 8, True)
        self.assertIsNone(key(session, FN1_PRESS, 6))
        self.assertIsNone(session.display(9))
        session.manual_switch(session.session, 10, False)
        self.assertIsNotNone(key(session, FN1_PRESS, 11))

    def test_unordered_switch_cannot_clear_or_preserve_ready(self):
        for sequence in (0, -1, True, None):
            with self.subTest(sequence=sequence):
                session = mounted("C-AF")
                confirm(session)
                session.manual_switch(session.session, sequence, True)
                self.assertEqual((session.mode, session.active, session.display(9).status),
                                 ("C-AF", False, "Unavailable"))
                session.manual_switch(session.session, sequence, False)
                self.assertIsNot(session.manual, False)

    def test_clock_regression_restores_mode_and_latches_notice(self):
        session = mounted("C-AF")
        _, target = key(session, FN1_PRESS, 10)
        self.assertEqual((session.active, session.mode), (True, "MF"))
        self.assertEqual(session.display(5).status, "Unavailable")
        self.assertEqual((session.active, session.mode, session.notice),
                         (False, "C-AF", "unavailable"))
        session.controller.complete_a3(target, 0, 11, now=11)
        self.assertEqual(session.controller.state(11), "off")
        self.assertEqual(session.display(11).status, "Unavailable")
        key(session, FN1_RELEASE, 12)
        self.assertIsNone(key(session, FN1_PRESS, 13))
        self.assertIsNone(session.display(13))
        self.assertFalse(session.active)

    def test_inactive_notice_consumes_one_fn1_press_even_after_recovery(self):
        for clear_first in (True, False):
            with self.subTest(clear_first=clear_first):
                session = mounted("C-AF")
                confirm(session)
                session.manual_switch(session.session, 9, True)
                if clear_first:
                    session.manual_switch(session.session, 10, False)
                self.assertEqual(session.display(10).status, "Unavailable")
                self.assertIsNone(key(session, FN1_PRESS, 11))
                self.assertIsNone(session.display(11))
                self.assertEqual((session.mode, session.active, session.distance), ("C-AF", False, 2000))
                self.assertIsNone(key(session, FN1_PRESS, 12))
                self.assertFalse(session.active)
                key(session, FN1_RELEASE, 13)
                if not clear_first:
                    session.manual_switch(session.session, 14, False)
                self.assertIsNotNone(key(session, FN1_PRESS, 15))
                self.assertEqual(session.display(16).status, "Focusing")

    def test_sleep_rearms_both_keys_after_missing_releases(self):
        session = mounted()
        key(session, FN1_PRESS, 2)
        key(session, FN2_PRESS, 3, preset=2500)
        session.sleep()
        session.set_photo(True)
        identity = session.observe_lens("fixture")
        session.manual_switch(identity, 4, False)
        key(session, FN2_PRESS, 3, preset=3500)
        self.assertEqual(session.distance, 2500)
        self.assertIsNotNone(key(session, FN1_PRESS, 5, preset=2500))
        self.assertIsNotNone(key(session, FN2_PRESS, 6, preset=3500))
        self.assertEqual(session.distance, 3500)

    def test_only_assigned_press_edges_affect_snap(self):
        session = mounted(assigned=False)
        self.assertIsNone(key(session, FN1_PRESS, 2))
        self.assertIsNone(key(session, FN2_PRESS, 3))
        self.assertEqual((session.mode, session.distance), ("S-AF", 2000))
        session = mounted()
        self.assertIsNotNone(key(session, FN1_PRESS, 2))
        self.assertIsNone(key(session, FN1_PRESS, 3))
        self.assertEqual(session.mode, "MF")
        key(session, FN1_RELEASE, 4)
        key(session, FN1_PRESS, 5)
        self.assertEqual(session.mode, "S-AF")
        self.assertIsNone(session.display(6))

    def test_distance_wraps_through_all_presets_while_off(self):
        session = mounted()
        seen = []
        for i in range(len(PRESETS_MM)):
            self.assertIsNone(key(session, FN2_PRESS, 2 + i * 3))
            key(session, FN2_PRESS, 3 + i * 3)
            key(session, FN2_RELEASE, 4 + i * 3)
            seen.append(session.distance)
        self.assertEqual(seen, [2500, 3500, 5000, None, 1000, 1500, 2000])

    def test_old_key_presses_cannot_toggle_or_replace_a_request(self):
        session = mounted()
        _, old_query, old_copy, old_stop = confirm(session)
        key(session, FN1_PRESS, 2)
        self.assertTrue(session.display(8).confirmed)
        _, target = key(session, FN2_PRESS, 9, preset=2500)
        key(session, FN2_RELEASE, 10)
        for event, sequence in ((FN2_PRESS, 9), (FN2_PRESS, 10), (FN1_PRESS, 8)):
            self.assertIsNone(key(session, event, sequence, preset=3500))
            self.assertEqual(session.distance, 2500)
            self.assertEqual(session.display(11).status, "Focusing")
        session.controller.complete_query(old_query, 0, old_copy, now=11, stop=old_stop, sequence=11)
        session.controller.complete_a3(target, 0, 12, now=12)
        query = session.controller.activate_query(target, 14, now=14)
        session.controller.complete_query(
            query, 0, query.response_copied(15, 4, 100), now=16, stop=target.motion_stopped(13), sequence=16)
        self.assertEqual(session.display(16).label, "SNAP 2.5 m")
        self.assertTrue(session.display(16).confirmed)

    def test_delayed_key_release_rearms_only_its_own_press(self):
        session = mounted()
        key(session, FN1_PRESS, 10)
        for stale in (9, 10, True, 10.5):
            session.key_event(FN1_RELEASE, now=10, deadline=1000, sequence=stale, generation=8)
            self.assertEqual(session._held, {FN1_PRESS: True})
        key(session, FN1_PRESS, 11)
        self.assertTrue(session.active)
        key(session, FN2_PRESS, 13, preset=2500)
        # A delayed Fn1 release still follows its own press.
        key(session, FN1_RELEASE, 12)
        key(session, FN1_PRESS, 14)
        self.assertFalse(session.active)
        session.key_event(FN2_RELEASE, now=14, deadline=1000, sequence=12, generation=11)
        key(session, FN2_PRESS, 15)
        self.assertEqual(session.distance, 2500)
        key(session, FN2_RELEASE, 16)
        key(session, FN2_PRESS, 17)
        self.assertEqual(session.distance, 3500)

    def test_invalid_key_inputs_leave_distance_and_held_state_unchanged(self):
        session = mounted()
        for event, sequence in ((float(FN2_PRESS), 20), (FN2_PRESS, None),
                                (FN2_PRESS, True), (FN2_PRESS, float("nan")), (0xFFFF, 30)):
            self.assertIsNone(key(session, event, sequence))
            self.assertEqual(session.distance, 2000)
        key(session, FN2_PRESS, 2)
        self.assertEqual(session.distance, 2500)
        self.assertIsNone(session.display(30))

    def test_ring_change_orders_but_does_not_claim_the_next_shortcut(self):
        for event in (0xAF, 0xB0):
            session = mounted()
            key(session, event, 30)
            self.assertFalse(session.last_consumed)
            key(session, FN2_PRESS, 29)
            self.assertEqual((session._key_clock, session.distance, session._held),
                             (30, 2000, {FN2_PRESS: False}))
            key(session, FN2_PRESS, 31)
            self.assertEqual(session.distance, 2500)

    def test_invalid_tolerance_disarms_ready_on_distance_change(self):
        session = mounted("C-AF")
        confirm(session)
        self.assertTrue(session.display(8).confirmed)
        self.assertIsNone(session.key_event(
            FN2_PRESS, now=9, deadline=1000, sequence=9,
            calibration=Calibration("fixture", 2500, 100, 0), tolerance=65536))
        self.assertEqual((session.mode, session.active, session.display(9).status),
                         ("C-AF", False, "Unavailable"))

    def test_unqualified_distance_disarms_previous_ready_request(self):
        session = mounted()
        confirm(session)
        self.assertTrue(session.display(8).confirmed)
        self.assertIsNone(key(session, FN2_PRESS, 9, preset=2000))
        self.assertEqual(session.mode, "S-AF")
        self.assertEqual(session.controller.state(10), "off")
        self.assertEqual(session.display(10).status, "Unavailable")

    def test_confirmed_manual_takeover_latches_until_explicit_reactivation(self):
        for level in (True, None):
            session = mounted("C-AF")
            _, query, copy, stop = confirm(session)
            session.manual_switch(session.session, 10, level)
            self.assertEqual(session.mode, "C-AF")
            self.assertFalse(session.display(10).confirmed)
            session.manual_switch(session.session, 9, False)
            self.assertIsNone(key(session, FN1_PRESS, 11))
            key(session, FN1_RELEASE, 12)
            session.manual_switch(session.session, 13, False)
            session.controller.complete_query(query, 0, copy, now=14, stop=stop, sequence=14)
            self.assertEqual(session.controller.state(14), "off")
            self.assertIsNotNone(key(session, FN1_PRESS, 15))
            self.assertFalse(session.display(16).confirmed)

    def test_takeover_during_confirmation_cannot_hide_behind_a_later_clear(self):
        for level, retry in product((True, None), (False, True)):
            with self.subTest(level=level, retry=retry):
                session = mounted("C-AF")
                _, target = key(session, FN1_PRESS, 2)
                if retry:
                    target = session.controller.observe_a3_retry(target, 4, now=4)
                session.controller.complete_a3(target, 0, 5, now=5)
                stop = session.controller.observe_stop(target, 6, now=6)
                query = session.controller.activate_query(target, 8, now=8)
                copy = query.response_copied(9, 4, 100)
                session.controller.complete_query(query, 0, copy, now=10, stop=stop, sequence=10)
                session.manual_switch(session.session, 12, False)
                self.assertTrue(session.display(12).confirmed)
                session.manual_switch(session.session, 3 if retry else 7, level)
                display = session.display(13)
                self.assertEqual((session.active, session.mode, session.notice, display.status),
                                 (False, "C-AF", "unavailable", "Unavailable"))
                session.manual_switch(session.session, 12, False)
                self.assertIsNot(session.manual, False)

    def test_late_manual_interruption_after_ready_survives_a_newer_clear_level(self):
        for level in (True, None):
            with self.subTest(level=level):
                session = mounted("C-AF")
                confirm(session)
                self.assertTrue(session.display(8).confirmed)
                session.manual_switch(session.session, 11, False)
                session.manual_switch("other-session", 10, level)
                self.assertTrue(session.display(11).confirmed)
                session.manual_switch(session.session, 10, level)
                self.assertEqual((session.mode, session.active, session.display(12).status),
                                 ("C-AF", False, "Unavailable"))
                session.manual_switch(session.session, 11, False)
                self.assertIsNot(session.manual, False)

    def test_lens_notices_retire_the_mount_even_without_a_level_change(self):
        for event in (0x16, 0x17, 0x18):
            with self.subTest(event=event):
                session = mounted("C-AF")
                confirm(session)
                old = session.session
                key(session, event, 9)
                self.assertIsNone(session.session)
                self.assertEqual((session.mode, session.notice), ("C-AF", "unavailable"))
                new = session.observe_lens("fixture")
                self.assertNotEqual(new, old)
                session.manual_switch(old, 10, False)
                session.manual_switch(new, 9, False)
                self.assertIsNone(key(session, FN1_PRESS, 11))
                key(session, FN1_RELEASE, 12)
                session.manual_switch(new, 13, False)
                self.assertIsNone(key(session, FN1_PRESS, 14))
                key(session, FN1_RELEASE, 15)
                self.assertIsNotNone(key(session, FN1_PRESS, 16))

    def test_remount_cannot_replay_clearance_under_a_new_identity(self):
        session = mounted()
        session.observe_lens(None, input_sequence=10)
        lens = session.observe_lens("fixture", input_sequence=7)
        session.manual_switch(lens, 10, False)
        self.assertIsNone(session.manual)
        session.manual_switch(lens, 11, False)
        new = session.observe_lens("fixture", remount=True)
        self.assertNotEqual(new, lens)
        session.manual_switch(new, 11, False)
        self.assertIsNone(session.manual)
        session.manual_switch(new, 12, False)
        self.assertIsNotNone(key(session, FN1_PRESS, 13))

    def test_disconnection_cannot_be_cleared_by_an_old_switch_release(self):
        session = mounted()
        original = session.session
        target, query, copy, stop = confirm(session)
        session.observe_lens(None)
        new = session.observe_lens("fixture")
        self.assertNotEqual(original, new)
        session.manual_switch(original, 10, False)
        self.assertIsNone(key(session, FN1_PRESS, 11))
        key(session, FN1_RELEASE, 12)
        self.assertEqual(session.display(12).status, "Unavailable")
        session.manual_switch(new, 13, False)
        self.assertIsNone(key(session, FN1_PRESS, 14))
        self.assertIsNone(session.display(14))
        key(session, FN1_RELEASE, 15)
        self.assertIsNotNone(key(session, FN1_PRESS, 16))
        session.controller.complete_a3(target, 0, 17, now=17)
        session.controller.complete_query(query, 0, copy, now=18, stop=stop, sequence=18)
        self.assertEqual(session.controller.state(18), "pending")

    def test_lens_loss_or_replacement_shows_unavailable_only_if_interrupted(self):
        for replacement in (None, "other"):
            for ready in (False, True):
                with self.subTest(replacement=replacement, ready=ready):
                    session = mounted("C-AF")
                    if ready:
                        confirm(session)
                    else:
                        key(session, FN1_PRESS, 2)
                    session.observe_lens(replacement)
                    self.assertFalse(session.active)
                    self.assertEqual(session.mode, "C-AF")
                    self.assertEqual(session.controller.state(9), "off")
                    self.assertEqual(session.display(9).status, "Unavailable")
                    self.assertFalse(session.display(9).confirmed)
                    session.disable()
                    self.assertIsNone(session.display(10))
            idle = mounted()
            idle.observe_lens(replacement)
            self.assertIsNone(idle.display(9))

    def test_early_logical_takeover_revokes_even_a_delayed_or_unordered_notice(self):
        for event, sequence in product((0xAC, 0x50, 0x4C), (None, 2, 9)):
            with self.subTest(event=event, sequence=sequence):
                session = mounted("C-AF")
                _, query, copy, stop = confirm(session)
                key(session, event, sequence)
                self.assertIsNone(session.display(9))
                self.assertIsNone(session.manual)
                session.controller.complete_query(query, 0, copy, now=10, stop=stop, sequence=10)
                self.assertEqual(session.controller.state(10), "off")
                session.manual_switch(session.session, 11, False)
                self.assertIsNone(key(session, FN1_PRESS, 12))
                self.assertFalse(session.active)
                key(session, FN1_RELEASE, 13)
                session.external_mode("MF")
                self.assertIsNone(session.manual)
                session.manual_switch(session.session, 14, False)
                self.assertIsNotNone(key(session, FN1_PRESS, 15))

    def test_settled_mode_does_not_inherit_manual_clearance(self):
        for action in ("bank", "video"):
            with self.subTest(action=action):
                session = mounted()
                confirm(session)
                if action == "bank":
                    session.external_mode("MF")
                else:
                    session.set_photo(False)
                    session.set_photo(True)
                self.assertIsNone(key(session, FN1_PRESS, 10))
                self.assertFalse(session.active)

    def test_sleep_video_takeover_and_bank_change(self):
        for action in ("sleep", "video", "MF", "C-AF"):
            session = mounted()
            confirm(session)
            if action == "sleep":
                session.sleep()
                self.assertIsNone(session.session)
            elif action == "video":
                session.set_photo(False)
                self.assertIsNone(key(session, FN1_PRESS, 10))
                session.set_photo(True)
            else:
                session.external_mode(action)
            self.assertEqual(session.mode, "S-AF" if action in ("sleep", "video") else action)
            self.assertIsNone(session.display(20))

    def test_interleaved_requests_and_remounts(self):
        # Both requests expect exactly 100 pulses, so value equality can never
        # serve as proof of identity. Preserve causal order within each stream.
        schedules = 0
        for remount, old_error, new_error in product((False, True), repeat=3):
            new_events = ("loss", "start") if remount else ("start",)
            steps = ("ack", "stop", "query", "copy", "done")
            length = 2 * len(steps) + len(new_events)
            for slots in combinations(range(length), len(steps)):
                session = mounted()
                controller = session.controller
                _, original = key(session, FN1_PRESS, 2)
                key(session, FN1_RELEASE, 3)
                streams = [iter(steps), iter(new_events + steps)]
                targets = [original, None]
                stops, queries, copies = [None, None], [None, None], [None, None]
                expected = "pending"
                for index in range(length):
                    n = 10 + 3 * index
                    which = int(index not in slots)
                    event = next(streams[which])
                    target = targets[which]
                    if event == "loss":
                        session.observe_lens(None)
                        expected = "off"
                    elif event == "start":
                        if remount:
                            identity = session.observe_lens("fixture")
                            session.manual_switch(identity, n - 1, False)
                            _, targets[1] = key(session, FN1_PRESS, n)
                        else:
                            _, targets[1] = key(session, FN2_PRESS, n, preset=2500)
                        expected = "pending"
                    elif event == "ack":
                        controller.complete_a3(target, 0, n, now=n)
                    elif event == "stop":
                        stops[which] = target.motion_stopped(n)
                    elif event == "query":
                        queries[which] = controller.activate_query(target, n, now=n)
                    elif event == "copy" and queries[which] is not None:
                        copies[which] = queries[which].response_copied(n, 4, 100)
                    elif event == "done":
                        failed = (old_error, new_error)[which]
                        controller.complete_query(queries[which], int(failed), copies[which],
                                                  now=n, stop=stops[which], sequence=n)
                        if which or (targets[1] is None and expected != "off"):
                            expected = "pending" if failed else "ready"
                    self.assertEqual(expected, controller.state(n), (remount, slots, index))
                self.assertEqual("timeout", controller.state(1000))
                schedules += 1
        self.assertEqual(5016, schedules)


if __name__ == "__main__":
    unittest.main()
