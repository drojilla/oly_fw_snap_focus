"""Rehearse all seven presets offline. All lens measurements here are synthetic."""

from dataclasses import replace
from importlib.util import find_spec
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import unittest

from analyze_focus_measurements import compare_sessions, summarize
from snap_focus_calibration import Calibration, LensProfile, Observation, PRESETS_MM, qualify
from snap_focus_session import FN1_PRESS, FN1_RELEASE, SnapFocusSession
from snap_focus_ui import encode_preference
import test_focus_measurements as charts


HERE = Path(__file__).resolve().parent


class RepeatabilityTests(unittest.TestCase):
    """Compare qualified groups without Pillow or a camera."""

    @staticmethod
    def series(session, pulses=(100, 100, 100, 100), **changes):
        labels = dict(source="synthetic", body="E122", build="3101", session=session,
                      lens_id="fixture", lens_firmware="test", focus_mode="MF", aperture=1.8,
                      preset_mm=2000, distance_mm="2000", reference_sha256=session)
        labels.update(changes)
        shots = [dict(shot=str(i), approach="near" if i < 2 else "far", relative_detail=1,
                      optical="pass", trace_issue=None, pulse=pulse)
                 for i, pulse in enumerate(pulses)]
        return summarize(labels, shots, repeats=2, limit=2)

    def compare(self, groups, tolerances=None):
        return compare_sessions(groups, ("one", "two"), tolerances or {})["series"]

    def test_repeat_cannot_recenter_the_baseline_or_hide_a_single_miss(self):
        base = self.series("one", (100, 100, 100, 101))
        repeat = self.series("two", (99, 100, 100, 102))
        series, = self.compare([repeat, base], {2000: 1})
        row = series["presets"][PRESETS_MM.index(2000)]
        self.assertEqual((row["baseline_groups"], row["repeat_groups"]), ([1], [0]))
        self.assertEqual((row["baseline_pulse"], row["nominal_shift"]), (100, 0))
        self.assertEqual(row["directions"]["near"]["signed_error_range"], [-1, 0])
        self.assertEqual(row["directions"]["near"]["median_shift"], -0.5)
        self.assertEqual(row["directions"]["near"]["outside_tolerance"], [])
        self.assertEqual(row["directions"]["far"]["outside_tolerance"], ["3"])
        self.assertFalse(row["within_tolerance"])
        self.assertEqual(row["max_absolute_error"], 2)
        self.assertEqual(series["presets"][-1]["blockers"], ["missing_baseline", "missing_repeat"])

    def test_perfect_baseline_preserves_zero_and_accepts_one_pulse(self):
        baseline = self.series("one")
        self.assertEqual(baseline["candidate"], dict(nominal_pulse=100, observed_deviation=0))
        for requested, pulse in product((0, 4), (98, 99, 101, 102)):
            groups = [baseline, self.series("two", (100, 100, 100, pulse))]
            series, = self.compare(groups, {2000: requested})
            row = series["presets"][PRESETS_MM.index(2000)]
            self.assertEqual(row["effective_tolerance"], 1)
            inside = pulse in (99, 101)
            self.assertEqual(row["directions"]["far"]["outside_tolerance"], [] if inside else ["3"])
            self.assertIs(row["within_tolerance"], inside)

    def test_zero_tolerance_differs_from_missing_and_does_not_transfer_to_infinity(self):
        groups = [self.series(session, preset_mm=None, distance_mm="inf") for session in ("one", "two")]
        series, = self.compare(groups, {2000: 0})
        row = series["presets"][-1]
        self.assertIsNone(row["within_tolerance"])
        self.assertIsNone(row["directions"]["near"]["outside_tolerance"])
        self.assertEqual(row["max_absolute_error"], 0)
        series, = self.compare(groups, {None: 0})
        self.assertIs(series["presets"][-1]["within_tolerance"], True)

    def test_unqualified_and_ambiguous_evidence_cannot_be_cherry_picked(self):
        first, second = self.series("one"), self.series("two")
        for groups, issue in (
            ([self.series("one", distance_mm="1500"), second], "unqualified_baseline"),
            ([first, self.series("two", (100, 100))], "unqualified_repeat"),
            ([first, second, self.series("one", reference_sha256="other")], "ambiguous_baseline"),
            ([first, second, self.series("two", reference_sha256="other")], "ambiguous_repeat"),
        ):
            with self.subTest(issue=issue):
                series, = self.compare(groups, {2000: 65535})
                row = series["presets"][PRESETS_MM.index(2000)]
                self.assertEqual(row["blockers"], [issue])
                self.assertIsNone(row["within_tolerance"])
                self.assertNotIn("max_absolute_error", row)

    def test_different_sources_lenses_and_conditions_never_share_pulses(self):
        for field, value in (("source", "observed"), ("lens_id", "other"), ("lens_firmware", "other"),
                             ("aperture", 2.8), ("focus_mode", "S-AF")):
            with self.subTest(field=field):
                rows = self.compare([self.series("one"), self.series("two", **{field: value})], {2000: 1})
                self.assertCountEqual([item["presets"][PRESETS_MM.index(2000)]["blockers"] for item in rows],
                                      [["missing_baseline"], ["missing_repeat"]])

    def test_invalid_comparisons_and_tolerances_are_rejected(self):
        groups = [self.series("one"), self.series("two")]
        for pair in (("one", "one"), ("one", "unknown"), ("", "two"), ("one",), "ab"):
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                compare_sessions(groups, pair, {})
        for values in ({2000: True}, {2000: -1}, {2000: 65536}, {500.0: 1}, {1250: 1}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.compare(groups, values)


def select(calibration, lens="fixture"):
    session = SnapFocusSession("S-AF", preference=encode_preference(calibration.preset_mm), assigned=True)
    identity = session.observe_lens(lens, (LensProfile(calibration.lens_id, (calibration,)),))
    session.controller.safety(0)
    session.manual_switch(identity, 1, False)
    request = session.key_event(FN1_PRESS, now=2, deadline=20, sequence=2, generation=2,
                                calibration=calibration, tolerance=1)
    session.key_event(FN1_RELEASE, now=3, deadline=20, sequence=3, generation=2)
    return session, request


class PresetWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        report = json.loads((HERE / "focus-native-results.json").read_bytes())
        cls.packets = report["a3_presets"]
        cls.reply = next(case for case in report["d1_timer_expiry"] if case["mode"] == "before_scan")
        cls.pulse = int.from_bytes(bytes.fromhex(cls.reply["buffer"])[:2], "little")

    def complete(self, session, target, control):
        model = session.controller
        model.complete_a3(target, int(control == "a3_failure"), 4, now=4)
        stop = None if control == "no_stop" else target.motion_stopped(5)
        query = model.activate_query(target, 6, now=6)
        if control == "a3_failure":
            self.assertIsNone(query)
            return
        self.assertIsNotNone(query)
        reply = self.reply
        copied = 0 if control == "stale" else reply["copied"]
        sample = query.response_copied(7, copied, None, upper_count=reply["upper_count"],
                                       reply=bytes.fromhex(reply["buffer"]))
        if control == "expired":
            self.assertTrue(model.observe_timer_expiry(query, 8, now=8))
        status = 1 if control == "full" else reply["producer"]["insertion_status"]
        self.assertEqual(model.observe_enqueue(query, 9, status, now=9), control != "expired")
        callback, = reply["delivery"]["callbacks"]
        model.complete_query(query, callback["status"], sample, now=10, stop=stop, sequence=10)

    def verify_preset(self, calibration):
        preset = calibration.preset_mm
        session, (encoded, target) = select(calibration)
        self.assertEqual(session.distance, preset)
        self.assertEqual(session.display(3).status, "Focusing")
        packets = [row["register_bytes"] for row in self.packets if row["mm"] == preset]
        self.assertCountEqual(packets, [prefix + "a3" + encoded.to_bytes(2, "little").hex()
                                        for prefix in ("b0", "b1")])
        self.complete(session, target, "success")
        self.assertTrue(session.display(11).confirmed)
        self.assertEqual(session.display(11).status, "Ready")
        session.key_event(FN1_PRESS, now=12, deadline=20, sequence=12, generation=12)
        self.assertEqual(session.mode, "S-AF")
        self.assertIsNone(session.display(13))

    def test_bidirectional_calibration_to_display_for_every_preset(self):
        self.assertEqual(PRESETS_MM, (300, 500, 1000, 2000, 3000, 5000, None))
        for preset in PRESETS_MM:
            with self.subTest(preset=preset):
                samples = [Observation("fixture", preset, direction, self.pulse + delta, True)
                           for direction, delta in product(("near", "far"), (-1, 0, 1))]
                measured = qualify(samples, "fixture", preset, repeats_per_direction=3,
                                   max_pulse_deviation=1)
                self.verify_preset(measured)

    def test_no_false_confirmation_across_presets(self):
        controls = {"a3_failure": "Focus error", "wrong_position": "Out of tolerance",
                    "stale": "Focusing", "no_stop": "Focusing", "full": "Focusing", "expired": "Focusing"}
        for preset in PRESETS_MM:
            calibration = Calibration("fixture", preset, self.pulse, 0)
            wrong, request = select(calibration, "other")
            self.assertIsNone(request)
            self.assertEqual(wrong.display(4).status, "Lens not supported")
            for control, expected in controls.items():
                with self.subTest(preset=preset, control=control):
                    offset = 2 if control == "wrong_position" else 0
                    session, (_, target) = select(replace(calibration, nominal_pulse=self.pulse + offset))
                    self.complete(session, target, control)
                    self.assertEqual(session.display(11).status, expected)
                    self.assertFalse(session.display(11).confirmed)
                    if expected == "Focusing":
                        self.assertEqual(session.display(20).status, "Timed out")
                    session.sleep()
                    self.assertIsNone(session.display(21))
                    self.assertEqual(session.mode, "S-AF")

    @unittest.skipUnless(find_spec("PIL"), "Pillow is required for chart comparisons")
    def test_optical_cli_to_session_with_separate_references(self):
        fixture = charts.MeasurementTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        template = fixture.rows
        fixture.rows = []
        for index, preset in enumerate(PRESETS_MM):
            reference = f"reference-{index}.pgm"
            charts.chart(fixture.root / reference, 160, index)
            distance = "inf" if preset is None else str(preset)
            for i, original in enumerate(template):
                shot = str(index * len(template) + i)
                image = f"frame-{shot}.pgm"
                charts.chart(fixture.root / image, 100, int(shot))
                fixture.rows.append(dict(original, preset_mm=distance, distance_mm=distance,
                                         reference=reference, image=image, shot=shot,
                                         request_id=f"r{shot}", query_id=f"q{shot}",
                                         pulse=self.pulse + i % 3 - 1))
        # An independently labelled series has the same spread around a
        # shifted pulse. Only the original series supplies calibration.
        for i, original in enumerate(fixture.rows.copy()):
            image = f"repeat-{i}.pgm"
            charts.chart(fixture.root / image, 110, i)
            shift = 2 if original["preset_mm"] == "inf" else 0
            fixture.rows.append(dict(original, session="two", image=image, pulse=original["pulse"] + shift))
        events = fixture.event_series()
        for event in events:
            tick = int(event["sequence"]) // 10
            event["tick"] = tick
            if event["event"] == "submit":
                event["deadline_tick"] = tick + 7
        expected = fixture.report(events=events, limit=1, session_pair=("one", "two"),
                                  tolerances={1000: 1, None: 1})
        command = [
            sys.executable, "-B", str(HERE / "analyze_focus_measurements.py"), str(fixture.manifest),
            "--events", str(fixture.root / "events.csv"), "--roi", "1", "1", "6", "6",
            "--max-pulse-deviation", "1", "--compare-sessions", "one", "two",
            "--pulse-tolerance", "1000", "1", "--pulse-tolerance", "inf", "1",
        ]
        result = json.loads(subprocess.check_output(command))
        self.assertEqual(result, json.loads(json.dumps(expected)))
        self.assertEqual(len(result["references"]), 7)
        series, = result["session_comparison"]["series"]
        self.assertNotIn("preset_audit", series)
        self.assertNotIn("exposure_coverage", result["session_comparison"])
        self.assertEqual(len(result["groups"]), 14)
        self.assertEqual([row["preset_mm"] for row in series["presets"]], list(PRESETS_MM))
        for row in series["presets"]:
            self.assertEqual(row["blockers"], [])
            self.assertEqual(row["within_tolerance"], {1000: True, None: False}.get(row["preset_mm"]))
            if row["preset_mm"] in (1000, None):
                states = [item["state"] for item in row["controller_replay"]]
                expected_states = ["ready"] * 3 if row["preset_mm"] == 1000 else [
                    "ready", "out_of_tolerance", "out_of_tolerance"]
                self.assertEqual(states, expected_states * 2)
            else:
                self.assertNotIn("controller_replay", row)
            self.assertEqual(row["max_absolute_error"], 3 if row["preset_mm"] is None else 1)
            index, = row["baseline_groups"]
            group = result["groups"][index]
            self.assertEqual(group["session"], "one")
            self.assertEqual(group["source"], "synthetic")
            self.assertEqual(group["blockers"], [])
            self.assertEqual(len(group["shots"]), 6)
            self.assertEqual(group["candidate"], {"nominal_pulse": self.pulse, "observed_deviation": 1})
            self.verify_preset(Calibration(group["lens_id"], group["preset_mm"], **group["candidate"]))

        # All seven artificial calibrations share one nominal pulse.
        command.append("--audit-presets")
        for preset in PRESETS_MM:
            if preset in (1000, None):
                continue
            command.extend(("--pulse-tolerance", str(preset), "1"))
        reviewed = json.loads(subprocess.check_output(command))
        self.assertEqual(reviewed["groups"], result["groups"])
        comparison = reviewed["session_comparison"]
        for coverage in comparison["exposure_coverage"]:
            self.assertEqual((coverage["logged_shots"], coverage["manifest_shots"]), (42, 42))
            for name in ("log_only", "manifest_only", "selections_without_current_shot"):
                self.assertEqual(coverage[name], [])
        audit = comparison["series"][0]["preset_audit"]
        self.assertFalse(audit["all_windows_disjoint"])
        self.assertEqual(len(audit["overlaps"]), 21)
        self.assertEqual(len(audit["optical_pass_in_other_windows"]), 38)
        self.assertEqual(audit["optical_pass_outside"], ["37", "38", "40", "41"])
        self.assertEqual(sum(len(s["other_matches_mm"]) for s in audit["repeat_checks"]), 228)


if __name__ == "__main__":
    unittest.main()
