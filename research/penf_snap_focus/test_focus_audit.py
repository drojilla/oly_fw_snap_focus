"""Synthetic pulse separation and optical disagreement controls for PEN-F 3101."""

from itertools import combinations, product
from pathlib import Path
import unittest

from analyze_focus_measurements import analyze, compare_sessions, summarize
from focus_audit import audit_presets, exposure_coverage
from focus_trace import read_events
from snap_focus_calibration import Calibration, PRESETS_MM
from snap_focus_model import Feedback, prepare_a3, readiness
from test_focus_trace import encode_events, event


# Include both field boundaries and a nonmonotonic response with a separate infinity.
CENTERS = dict(zip(PRESETS_MM, (0, 40, 60, 20, 65535, 100, 80)))


def series(session, preset, pulses=None, reviews=(), limit=2, **changes):
    if pulses is None:
        pulses = (CENTERS[preset],) * 4
    labels = dict(source="synthetic", body="E122", build="3101", session=session, lens_id="fixture",
                  lens_firmware="test", focus_mode="MF", aperture=1.8, preset_mm=preset,
                  distance_mm="inf" if preset is None else str(preset))
    labels.update(changes)
    shots = [dict(shot=f"{preset}-{i}", approach="near" if i < 2 else "far", relative_detail=1,
                  optical=reviews[i] if reviews else "pass", pulse=pulse,
                  trace_issue="deadline_elapsed" if pulse is None else None)
             for i, pulse in enumerate(pulses)]
    return summarize(labels, shots, repeats=2, limit=limit)


def audit(groups, tolerances):
    comparison = compare_sessions(groups, ("one", "two"), tolerances)
    return [audit_presets(row["presets"], groups) for row in comparison["series"]]


class PresetAuditTests(unittest.TestCase):
    def test_all_pairs_with_unsigned_boundaries_and_nonmonotonic_positions(self):
        groups = [series(session, preset) for session, preset in product(("two", "one"), PRESETS_MM)]
        result, = audit(groups, dict.fromkeys(PRESETS_MM, 2))
        self.assertIs(result["all_windows_disjoint"], True)
        self.assertEqual(result["pairs_checked"], 21)
        self.assertEqual(result["missing_windows_mm"], [])
        self.assertEqual(result["overlaps"], [])
        self.assertEqual(result["windows"][0]["low"], 0)
        self.assertEqual(result["windows"][4]["high"], 65535)
        self.assertEqual(len(result["repeat_checks"]), 28)
        for shot in result["repeat_checks"]:
            self.assertIs(shot["in_selected_window"], True)
            self.assertEqual(shot["other_matches_mm"], [])

    def test_every_wrong_preset_in_both_directions_even_without_a_repeat_candidate(self):
        baseline = [series("one", preset) for preset in PRESETS_MM]
        for selected, other in product(PRESETS_MM, repeat=2):
            if selected == other:
                continue
            for index in (0, 3):
                with self.subTest(selected=selected, other=other, index=index):
                    pulses = [CENTERS[selected]] * 4
                    pulses[index] = CENTERS[other]
                    repeat = series("two", selected, pulses)
                    self.assertIsNone(repeat["candidate"])
                    result, = audit([*baseline, repeat], dict.fromkeys(PRESETS_MM, 0))
                    self.assertTrue(result["all_windows_disjoint"])
                    check = result["repeat_checks"][index]
                    self.assertEqual(check["other_matches_mm"], [other])
                    self.assertIs(check["in_selected_window"], False)
                    self.assertEqual(result["optical_pass_outside"], [check["shot"]])
                    self.assertEqual(result["optical_pass_in_other_windows"], [check["shot"]])

    def test_partial_evidence_can_prove_an_intersection_but_cannot_rule_one_out(self):
        groups = [series("one", 2000, (20, 20, 20, 51), limit=31),
                  series("one", None, (50, 80, 80, 80), limit=30), series("two", None)]
        for tolerance, verdict in ((29, None), (30, False), (31, False)):
            result, = audit(groups, {2000: tolerance, None: 30})
            self.assertIs(result["all_windows_disjoint"], verdict)
            self.assertEqual(result["pairs_checked"], 1)
            self.assertEqual(len(result["missing_windows_mm"]), 5)
            if tolerance >= 30:
                self.assertEqual(result["overlaps"], [
                    dict(presets_mm=[2000, None], low=50, high=20 + tolerance)])
            self.assertEqual(result["optical_pass_in_other_windows"], [])

    def test_pair_intersections_match_exhaustive_integer_membership(self):
        # Compare the interval arithmetic to individual integer pulse decisions.
        for a, b in combinations((0, 1, 2, 4, 6, 8), 2):
            groups = [series("one", 1000, (a, a, a, a + 4), limit=4),
                      series("one", None, (b, b, b, b + 4), limit=4),
                      series("two", 1000)]
            for x, y in product(range(5), repeat=2):
                result, = audit(groups, {1000: x, None: y})
                actual = [value for overlap in result["overlaps"]
                          for value in range(overlap["low"], overlap["high"] + 1)]
                expected = [v for v in range(13) if abs(v - a) <= max(1, x) and abs(v - b) <= max(1, y)]
                self.assertEqual(actual, expected)

    def test_windows_match_model_readiness_for_every_unsigned_pulse(self):
        baseline = []
        for preset, deviation in zip(PRESETS_MM, (0, 3, 5, 25, 4, 100, 8), strict=True):
            center = CENTERS[preset]
            edge = center - deviation if center == 65535 else center + deviation
            baseline.append(series("one", preset, (center, center, center, edge), limit=deviation))
        tolerances = dict(zip(PRESETS_MM, (2, 0, 1, 25, 4, 65535, 7)))
        result, = audit([*baseline, series("two", None)], tolerances)
        for window in result["windows"]:
            preset = window["preset_mm"]
            row = Calibration("fixture", preset, **baseline[window["baseline_group"]]["candidate"])
            _, target = prepare_a3("fixture", "two", 1, preset, row, tolerance=tolerances[preset],
                                   now=0, deadline=10, submitted_sequence=0)
            transfer = target.transfer_completed(0, 1)
            for pulse in range(65536):
                feedback = Feedback("two", 1, pulse, 4, stopped=True, response_copy_confirmed=True,
                                    stop_sequence=2, activation_sequence=3)
                state = readiness(target, "two", 5, transfer, feedback)
                inside = window["low"] <= pulse <= window["high"]
                self.assertEqual(state, "ready" if inside else "out_of_tolerance")

    def test_failed_pending_and_excluded_frames_cannot_supply_positive_evidence(self):
        repeat = series("two", 2000, (20, 20, None, 20), reviews=("fail", "pending", "pass", "pass"))
        failed, _, _, passed = repeat["shots"]
        baseline = series("one", 2000, (18, 20, 20, 22))
        other = series("one", None, (20,) * 4)
        result, = audit([baseline, repeat, other], {2000: 0, None: 0})
        self.assertEqual(result["windows"][0]["baseline_outside"], ["2000-0", "2000-3"])
        self.assertEqual(result["optical_fail_inside"], [failed["shot"]])
        self.assertEqual(result["optical_pass_in_other_windows"], [passed["shot"]])
        self.assertEqual(result["repeat_checks"][1]["optical"], "pending")
        self.assertEqual(result["repeat_checks"][2]["excluded"], "deadline_elapsed")
        self.assertIsNone(result["repeat_checks"][2]["other_matches_mm"])

    def test_no_implicit_tolerance_or_cherry_picking_groups(self):
        baseline, repeat = series("one", 2000), series("two", 2000)
        for groups, tolerances in (([baseline, repeat], {}), ([baseline, repeat, baseline], {2000: 1}),
                                   ([series("one", 2000, (20, 20)), repeat], {2000: 1})):
            result, = audit(groups, tolerances)
            self.assertEqual(result["windows"], [])
            self.assertIsNone(result["all_windows_disjoint"])
            self.assertIsNone(result["repeat_checks"][0]["in_selected_window"])
        result, = audit([baseline, repeat, repeat], {2000: 0})
        self.assertEqual(len(result["repeat_checks"]), 8)
        self.assertTrue(all(r["excluded"] == "ambiguous_repeat" for r in result["repeat_checks"]))
        repeat = series("two", 2000, distance_mm="1500")
        result, = audit([baseline, repeat], {2000: 0})
        self.assertTrue(all(r["excluded"] == "distance_mismatch" for r in result["repeat_checks"]))

    def test_windows_never_cross_conditions_or_lens_identity(self):
        for change in (dict(lens_id="other"), dict(source="observed"), dict(focus_mode="S-AF"),
                       dict(aperture=2.8), dict(lens_firmware="different")):
            baseline, repeat = audit([series("one", 2000), series("two", 2000, **change)], {2000: 65535})
            self.assertEqual(baseline["repeat_checks"], [])
            self.assertEqual(repeat["windows"], [])
            self.assertIsNone(repeat["repeat_checks"][0]["in_selected_window"])
        with self.assertRaisesRegex(ValueError, "session comparison"):
            analyze(None, None, preset_audit=True)


class CoverageTests(unittest.TestCase):
    pair = ("one", "two")

    def test_retry_chain_counts_once_and_expired_shutter_is_still_logged(self):
        sessions = read_events(Path(__file__).with_name("synthetic-timed-events.csv").read_bytes())
        record, = exposure_coverage([], sessions, self.pair)
        self.assertEqual((record["manifest_shots"], record["logged_shots"]), (0, 1))
        self.assertEqual(record["log_only"], ["late"])
        self.assertEqual(record["inactive_shots"], [])
        self.assertEqual(record["attempts_without_current_shot"], ["attempt-1", "attempt-3"])
        self.assertEqual(record["selections_without_current_shot"], ["attempt-3"])

    def test_matching_exposure_ids_cannot_bridge_sessions_lenses_or_sources(self):
        events = [event("submit", 0, request_id="r", preset_mm=2000),
                  event("activate", 1, request_id="r", query_id="q"),
                  event("shot", 2, request_id="r", query_id="q", shot="2000-0")]
        groups = [series("one", 2000), series("two", 2000), series("third", 2000)]
        for change in (dict(source="observed"), dict(lens_id="other"), dict(lens_firmware="different")):
            sessions = read_events(encode_events([dict(row, **change) for row in events]))
            records = exposure_coverage(groups, sessions, self.pair)
            self.assertEqual(len(records), 3)
            self.assertEqual(sum(len(row["manifest_only"]) for row in records), 8)
            self.assertEqual(sum(len(row["log_only"]) for row in records), 1)
            self.assertFalse(any("selections_without_current_shot" in row for row in records))
            self.assertEqual(sum("attempts_without_current_shot" in row for row in records), 1)

    def test_inactive_shots_and_preset_conflicts_cannot_hide_omissions(self):
        rows = [event("submit", 0, request_id="a", preset_mm="inf"),
                event("activate", 1, request_id="a", query_id="q"),
                event("activate", 2, request_id="a", query_id="new"),
                event("shot", 3, request_id="a", query_id="q", shot="2000-0"),
                event("submit", 4, request_id="b", preset_mm=2000),
                event("shot", 5, request_id="a", query_id="new", shot="omitted"),
                event("activate", 6, request_id="b", query_id="last"),
                event("invalidate", 7),
                event("shot", 8, request_id="b", query_id="last", shot="2000-2")]
        session = read_events(encode_events(rows))
        record, = exposure_coverage([series("one", 2000)], session, self.pair)
        self.assertEqual(record["attempts_without_current_shot"], ["a", "b"])
        self.assertEqual(record["preset_mismatch"], ["2000-0"])
        self.assertEqual(record["manifest_only"], ["2000-1", "2000-3"])
        self.assertEqual(record["log_only"], ["omitted"])
        self.assertEqual([item["reason"] for item in record["inactive_shots"]],
                         ["superseded_query", "superseded_request", "invalidated_request"])


if __name__ == "__main__":
    unittest.main()
