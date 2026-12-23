"""Small synthetic chart and trace fixtures. No camera photographs required."""

from collections import Counter
import csv
from hashlib import sha256
from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest

from analyze_focus_measurements import COLUMNS, TRACE, analyze
from snap_focus_calibration import PRESETS_MM
from test_focus_trace import encode_events, event


def chart(path, contrast, bias=0, width=8):
    # Alternating columns make the RMS pixel difference exactly contrast.
    samples = bytes(20 + bias + (x % 2) * contrast for x in range(width)) * 8
    path.write_bytes(f"P5\n{width} 8\n255\n".encode() + samples)


@unittest.skipUnless(find_spec("PIL"), "Pillow is required for chart comparisons")
class MeasurementTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.manifest = self.root / "shots.csv"
        self.rows = []
        chart(self.root / "reference.pgm", 160)
        for i, pulse in enumerate((99, 100, 100, 100, 101, 102)):
            chart(self.root / f"{i}.pgm", 80 if i < 3 else 120, i)
            seq = 10 * i
            self.rows.append(dict(
                source="synthetic", body="E122", build="3101", lens_id="fixture",
                lens_firmware="test", session="one", preset_mm="2000", distance_mm="2000",
                aperture="1.8", focus_mode="MF", shot=str(i), approach="near" if i < 3 else "far",
                image=f"{i}.pgm", reference="reference.pgm", optical="pass",
                request_id=f"r{i}", query_id=f"q{i}", submit_seq=seq, a3_seq=seq+1,
                stop_seq=seq+2, query_seq=seq+3, copy_seq=seq+4, callback_seq=seq+5,
                shot_seq=seq+6, a3_status=0, query_status=0, copied_bytes=4, pulse=pulse,
            ))

    def report(self, *, limit=2, roi=(1, 1, 6, 6), events=None, **options):
        with self.manifest.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(self.rows)
        path = None
        if events is not None:
            path = self.root / "events.csv"
            path.write_bytes(encode_events(events))
        return analyze(self.manifest, roi, limit=limit, events=path, **options)

    def event_series(self):
        events = []
        for i, row in enumerate(self.rows):
            seq = 100 * i
            attempt = dict(request_id=row["request_id"], session=row["session"])
            query = dict(attempt, query_id=row["query_id"])
            events.extend([
                event("submit", seq, **attempt, preset_mm=row["preset_mm"]),
                event("a3", seq + 10, **attempt, status=0),
                event("stop", seq + 20, **attempt),
                event("activate", seq + 30, **query),
                event("copy", seq + 40, **query, copied_bytes=4, pulse=row["pulse"]),
                event("callback", seq + 50, **query, status=0),
                event("shot", seq + 60, **query, shot=row["shot"]),
            ])
            row.update(dict.fromkeys(TRACE, ""))
        return events

    def test_inline_stop_before_or_at_ack_blocks_calibration(self):
        self.rows[0]["a3_seq"] = 2
        for seq in (1, 2):
            with self.subTest(stop_seq=seq):
                self.rows[0]["stop_seq"] = seq
                group, = self.report()["groups"]
                self.assertEqual(group["shots"][0]["trace_issue"], "unverified_order")
                self.assertIsNone(group["candidate"])

    def test_two_exposures_share_one_logged_sample_in_event_order(self):
        events = self.event_series()
        extra = event("shot", 70, request_id="r0", query_id="q0", shot="1")
        events = events[:7] + [extra] + events[14:]
        self.rows.reverse()
        for timed in (False, True):
            with self.subTest(timed=timed):
                if timed:
                    for row in events:
                        row["tick"] = int(row["sequence"]) // 10
                        if row["event"] == "submit":
                            row["deadline_tick"] = row["tick"] + 9
                report = self.report(events=events)
                group, = report["groups"]
                shots = {shot["shot"]: shot for shot in group["shots"]}
                self.assertEqual(len(shots), 6)
                self.assertEqual(shots["0"]["pulse"], 99)
                self.assertEqual(shots["1"]["trace_issue"], "repeated_exposure")
                self.assertIsNone(shots["1"]["pulse"])
                self.assertEqual(shots["1"]["events"]["shot_seq"], 70)
                self.assertEqual(shots["1"]["relative_detail"], 0.5)
                self.assertEqual(shots["2"]["pulse"], 100)
                self.assertEqual(group["directions"]["near"]["trace_samples"], 2)
                self.assertIsNone(group["candidate"])
                if timed:
                    attempt = report["timed_sessions"][0]["attempts"][0]
                    self.assertEqual(attempt["shots"], ["0", "1"])

    def test_extra_exposure_keeps_the_specific_supersession_reason(self):
        events = self.event_series()
        extra = event("shot", 170, request_id="r0", query_id="q0", shot="1")
        query = event("activate", 70, request_id="r0", query_id="new")
        for reason, prefix in (("superseded_request", events[:13]),
                               ("superseded_query", events[:7] + [query])):
            with self.subTest(reason=reason):
                group, = self.report(events=prefix + [extra] + events[14:])["groups"]
                first, second = group["shots"][:2]
                self.assertEqual(first["pulse"], 99)
                self.assertEqual(second["trace_issue"], reason)
                self.assertIsNone(second["pulse"])

    def test_event_log_matches_inline_candidate_and_hashes_source(self):
        inline, = self.report()["groups"]
        events = self.event_series()
        report = self.report(events=events)
        self.assertEqual(report["events_sha256"], sha256(encode_events(events)).hexdigest())
        group, = report["groups"]
        for key in ("candidate", "directions", "far_minus_near_pulses", "blockers"):
            self.assertEqual(inline[key], group[key])
        first = group["shots"][0]["events"]
        self.assertEqual((first["request_id"], first["query_id"], first["shot_seq"]), ("r0", "q0", 60))

    def test_audit_keeps_failed_reviews_and_reconciles_incomplete_logs(self):
        for i, original in enumerate(self.rows.copy()):
            image = f"repeat-{i}.pgm"
            chart(self.root / image, 96, i)
            self.rows.append(dict(original, session="two", image=image, optical="fail" if not i else "pass"))
        events = self.event_series()
        for row in events:
            row["tick"] = int(row["sequence"]) // 10
            if row["event"] == "submit":
                row["deadline_tick"] = row["tick"] + 7
            if row["session"] == "two" and row["shot"] == "2":
                row["shot"] = "unreviewed"
        report = self.report(events=events, session_pair=("one", "two"),
                             tolerances={2000: 2}, preset_audit=True)
        first, second = report["session_comparison"]["exposure_coverage"]
        self.assertEqual((first["manifest_only"], first["log_only"]), ([], []))
        self.assertEqual((second["manifest_only"], second["log_only"]), (["2"], ["unreviewed"]))
        series, = report["session_comparison"]["series"]
        row = series["presets"][PRESETS_MM.index(2000)]
        self.assertEqual(row["blockers"], ["unqualified_repeat"])
        self.assertIsNone(row["within_tolerance"])
        self.assertEqual(row["controller_replay"][0]["state"], "ready")
        audit = series["preset_audit"]
        self.assertEqual(audit["optical_fail_inside"], ["0"])
        self.assertEqual(audit["repeat_checks"][2]["excluded"], "missing_shot_event")
        inline = self.report(session_pair=("one", "two"), preset_audit=True)
        self.assertNotIn("exposure_coverage", inline["session_comparison"])

    def test_repeat_replay_and_audit_use_the_same_pulse_window(self):
        self.rows[-1]["pulse"] = 101
        self.check_repeat_window(deviation=1, last=103)

    def test_one_pulse_jitter_after_perfect_calibration(self):
        for row in self.rows:
            row["pulse"] = 100
        self.check_repeat_window(deviation=0, last=99)

    def check_repeat_window(self, deviation, last):
        for i, original in enumerate(self.rows.copy()):
            image = f"repeat-{i}.pgm"
            chart(self.root / image, 96, i)
            self.rows.append(dict(original, session="two", image=image, pulse=last if i == 5 else 101))
        events = self.event_series()
        for row in events:
            row["tick"] = int(row["sequence"]) // 10
            if row["event"] == "submit":
                row["deadline_tick"] = row["tick"] + 7
        missed = ["5"] if last == 103 else []
        for requested in (4, 0):
            with self.subTest(requested=requested):
                report = self.report(events=events, session_pair=("one", "two"),
                                     tolerances={2000: requested}, preset_audit=True)
                series, = report["session_comparison"]["series"]
                row = series["presets"][PRESETS_MM.index(2000)]
                baseline = report["groups"][row["baseline_groups"][0]]
                self.assertEqual(baseline["candidate"], dict(nominal_pulse=100, observed_deviation=deviation))
                self.assertIs(row["within_tolerance"], not missed)
                self.assertEqual((row["tolerance"], row["effective_tolerance"]), (requested, 1))
                self.assertEqual([shot for direction in ("near", "far")
                                  for shot in row["directions"][direction]["outside_tolerance"]], missed)
                audit = series["preset_audit"]
                window, = audit["windows"]
                self.assertEqual((window["low"], window["high"]), (99, 101))
                self.assertEqual(audit["optical_pass_outside"], missed)
                for shot, check in zip(row["controller_replay"], audit["repeat_checks"], strict=True):
                    self.assertEqual(shot["shot"], check["shot"])
                    inside = shot["shot"] not in missed
                    self.assertIs(check["in_selected_window"], inside)
                    self.assertEqual(shot["state"], "ready" if inside else "out_of_tolerance")

    def test_timed_repeat_keeps_the_frame_but_rejects_late_or_conflicting_feedback(self):
        for i, original in enumerate(self.rows.copy()):
            image = f"repeat-{i}.pgm"
            chart(self.root / image, 96, i)
            self.rows.append(dict(original, session="two", image=image))
        events = self.event_series()
        options = dict(session_pair=("one", "two"), tolerances={2000: 2})
        legacy = self.report(events=events, **options)
        first = legacy["session_comparison"]["series"][0]["presets"][PRESETS_MM.index(2000)]
        self.assertTrue(first["within_tolerance"])
        self.assertNotIn("controller_replay", first)
        for row in events:
            row["tick"] = int(row["sequence"]) // 10
            if row["event"] == "submit":
                row["deadline_tick"] = row["tick"] + 7
        # A late exposure still has a timely callback. A separate shot has
        # a contradictory inline pulse, despite a complete event stream.
        first_frame = {row["session"]: row for row in events if row["shot"] == "0"}
        first_frame["two"]["tick"] += 1
        self.rows[7]["pulse"] = 321
        report = self.report(events=events, **options)
        item = report["session_comparison"]["series"][0]["presets"][PRESETS_MM.index(2000)]
        self.assertEqual(item["blockers"], ["unqualified_repeat"])
        self.assertIsNone(item["within_tolerance"])
        self.assertEqual([r["state"] for r in item["controller_replay"]],
                         ["timeout", "unavailable"] + ["ready"] * 4)
        group = report["groups"][item["repeat_groups"][0]]
        late, conflict = group["shots"][:2]
        self.assertEqual(late["trace_issue"], "deadline_elapsed")
        self.assertEqual(late["relative_detail"], 0.6)
        self.assertIsNone(late["pulse"])
        self.assertEqual(late["events"]["recorded_pulse"], 99)
        self.assertEqual(late["events"]["timing"]["elapsed_ticks"], 7)
        self.assertEqual(conflict["trace_issue"], "trace_conflict")
        # The repeat must never be its own baseline.
        first_frame["one"]["tick"] += 1
        blocked = self.report(events=events, **options)
        item = blocked["session_comparison"]["series"][0]["presets"][PRESETS_MM.index(2000)]
        self.assertIn("unqualified_baseline", item["blockers"])
        self.assertNotIn("controller_replay", item)

    def test_unphotographed_replacements_and_interruptions_block_a_shot(self):
        events = self.event_series()
        for interruption, reason in (
                (event("submit", 55, request_id="other", preset_mm=3000), "superseded_request"),
                (event("submit", 55, request_id="retry", preset_mm=2000), "superseded_request"),
                (event("activate", 55, request_id="r0", query_id="new"), "superseded_query"),
                (event("cancel", 55, request_id="r0"), "invalidated_request"),
                (event("invalidate", 55), "invalidated_request")):
            with self.subTest(interruption=interruption):
                group, = self.report(events=events[:6] + [interruption] + events[6:])["groups"]
                self.assertEqual(group["blockers"], [reason])
                self.assertIsNone(group["candidate"])
                self.assertIsNone(group["shots"][0]["pulse"])
                self.assertEqual(group["directions"]["near"]["trace_samples"], 2)

    def test_old_attempt_events_do_not_change_a_replacement(self):
        events = self.event_series()
        earlier = [event("submit", 70, request_id="old", preset_mm=2000),
                   event("activate", 80, request_id="old", query_id="oldq")]
        delayed = [event("callback", 151, request_id="old", query_id="oldq", status=1),
                   event("cancel", 152, request_id="old")]
        group, = self.report(events=events[:7] + earlier + events[7:13] + delayed + events[13:])["groups"]
        self.assertEqual(group["blockers"], [])
        self.assertEqual(group["candidate"]["nominal_pulse"], 100)

    def test_replay_d1_rechecks_keeps_earlier_evidence_out_of_calibration(self):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        events = self.event_series()
        old = dict(request_id="r0", query_id="q0")
        new = dict(request_id="r0", query_id="replacement")
        outcomes = Counter()
        for case in report["d1_recheck"]:
            first = case["first"]["transfer"]
            second = case["second"]["transfer"]
            middle = case["lv"]["pulse"]
            log = events[:4] + [
                event("copy", 40, **old, copied_bytes=first["copied"], upper_count=first["upper_count"],
                      reply_hex=first["buffer"]),
                event("callback", 50, **old, status=first["status"]),
                event("descriptor", 51, **old, pulse=middle),
                event("activate", 52, **new),
                event("copy", 53, **new, copied_bytes=second["copied"],
                      upper_count=second["upper_count"], reply_hex=second["buffer"]),
                event("callback", 54, **new, status=second["status"]),
                event("descriptor", 55, **new, pulse=case["second"]["pulse"]),
                event("shot", 60, **new, shot="0"),
            ] + events[7:]
            group, = self.report(events=log, limit=4)["groups"]
            shot = group["shots"][0]
            prior, current = shot["events"]["query_history"]
            self.assertEqual(prior["superseded_seq"], 52)
            self.assertEqual(prior["recorded_pulse"], 102)
            self.assertEqual(prior["descriptor_comparison"]["max_abs_pulse_delta"], abs(middle - 102))
            self.assertEqual(current["recorded_pulse"], case["register_pulse"])
            self.assertEqual(current["copied_bytes"], second["copied"])
            self.assertEqual(shot["pulse"], case["register_pulse"])
            self.assertEqual(shot["relative_detail"], 0.5)
            self.assertEqual(group["candidate"] is None, second["copied"] == 0)
            self.assertEqual(group["directions"]["near"]["trace_samples"], 3 if second["copied"] else 2)
            outcomes[shot["trace_issue"]] += 1
        self.assertEqual(outcomes, {None: 9, "unconfirmed_copy": 3})

    def test_claiming_the_first_query_preserves_the_replacement_without_falling_back(self):
        events = self.event_series()
        query = dict(request_id="r0", query_id="later")
        extra = [event("activate", 51, **query),
                 event("copy", 52, **query, copied_bytes=4, pulse=100, reply_hex="66004700"),
                 event("callback", 53, **query, status=0),
                 event("descriptor", 54, **query, pulse=100)]
        group, = self.report(events=events[:6] + extra + events[6:])["groups"]
        shot = group["shots"][0]
        self.assertEqual(shot["trace_issue"], "superseded_query")
        self.assertIsNone(shot["pulse"])
        self.assertEqual(shot["events"]["query_id"], "q0")
        prior, current = shot["events"]["query_history"]
        self.assertEqual((prior["recorded_pulse"], prior["superseded_seq"]), (99, 51))
        self.assertEqual(current["copy_issue"], "pulse_mismatch")
        self.assertNotIn("descriptor_comparison", current)
        self.assertNotIn("query_history", group["shots"][1]["events"])

    def test_full_queue_preserves_optical_review_and_rejects_an_unexplained_callback(self):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        events = self.event_series()
        outcomes = Counter()
        for case in report["d1_queue_capacity"]:
            log = events[:3]
            names = {}
            for attempt, seq in zip(case["attempts"], (30, 40)):
                name = attempt["query"]
                source = case[name]
                names[source["address"]] = name
                query = dict(request_id="r0", query_id=name)
                log.extend([
                    event("activate", seq, **query),
                    event("copy", seq + 1, **query, copied_bytes=source["copied"],
                          upper_count=source["upper_count"], reply_hex=source["buffer"]),
                    event("enqueue", seq + 2, **query, status=attempt["returns"][0]),
                ])
            for seq, call in enumerate(case["second_pass"]["callbacks"], 50):
                log.append(event("callback", seq, request_id="r0", query_id=names[call["address"]],
                                 status=call["status"]))
            query = dict(request_id="r0", query_id="replacement")
            for inject in (False, True):
                extra = [event("callback", 55, **query, status=0)] if inject else []
                group, = self.report(events=log + extra + [event("shot", 60, **query, shot="0")]
                                     + events[7:])["groups"]
                shot = group["shots"][0]
                issue = None
                if case["occupied"] >= 30:
                    issue = "queue_conflict" if inject else "queue_full"
                self.assertEqual(shot["trace_issue"], issue)
                self.assertEqual(shot["events"]["query_history"][-1].get("queue_issue"), issue)
                self.assertEqual(shot["events"]["recorded_pulse"], 102)
                self.assertEqual(shot["events"]["copied_bytes"], 4)
                self.assertEqual(shot["pulse"], None if issue else 102)
                self.assertEqual(shot["relative_detail"], 0.5)
                self.assertEqual(group["candidate"] is None, issue is not None)
                outcomes[issue] += 1
        self.assertEqual(outcomes, {None: 6, "queue_full": 6, "queue_conflict": 6})

    def test_expiry_blocks_late_reply_but_never_supplies_a_replacement_sample(self):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        events = self.event_series()
        old, new = (dict(request_id="r0", query_id=q) for q in ("old", "new"))
        outcomes = Counter()
        for case in report["d1_timer_expiry"] + report["d1_timer_cross_cpu"] + report["d1_timer_cpu2"]:
            mode = case["mode"]
            for record_expiry in (False, True):
                log = [event("activate", 30, **old, timer_handle=case["timer"])]
                if record_expiry and case["expired"]:
                    log.append(event("timer_expire", 37, **old, timer_handle=case["timer"]))
                if "delivery" in case:
                    copy = 35 if mode in ("before_scan", "copy_before_scan") else 39
                    log.extend([
                        event("copy", copy, **old, copied_bytes=case["copied"],
                              upper_count=case["upper_count"], reply_hex=case["buffer"]),
                        event("timer_cancel", 40, **old, timer_handle=case["cancellation"]["requested"]),
                        event("enqueue", 42, **old, status=case["producer"]["insertion_status"]),
                        event("callback", 45, **old, status=case["delivery"]["callbacks"][0]["status"]),
                    ])
                selected = old
                if mode == "replacement":
                    log.append(event("activate", 47, **new, timer_handle=case["new_registration"]["result"]))
                    selected = new
                if case.get("sender", {}).get("published"):
                    log.append(event("timer_publish", 48, **old))
                if "receiver" in case:
                    log.append(event("timer_ack", 49, **old))
                if "boundary" in case:
                    log.append(event("timer_dispatch", 50, **old))
                log.append(event("shot", 60, **selected, shot="0"))
                series = events[:3] + sorted(log, key=lambda e: int(e["sequence"])) + events[7:]
                group, = self.report(events=series)["groups"]
                shot = group["shots"][0]
                expected = None
                if mode == "replacement":
                    expected = "incomplete_trace"
                    first, last = shot["events"]["query_history"]
                    self.assertEqual(first["timer"]["dispatch_seq"], 50)
                    self.assertNotIn("dispatch_seq", first["at_replacement"]["timer"])
                    self.assertNotIn("publish_seq", first["at_replacement"]["timer"])
                    self.assertNotIn("expiry", last["timer"])
                elif record_expiry and case["expired"]:
                    expected = "timer_expired"
                elif mode == "no_reply":
                    expected = "incomplete_trace"
                self.assertEqual(shot["trace_issue"], expected)
                timer = first["timer"] if mode == "replacement" else shot["events"]["timer"]
                self.assertEqual("publish_seq" in timer, case.get("sender", {}).get("published", False))
                self.assertEqual("ack_seq" in timer, "receiver" in case)
                self.assertEqual("dispatch_seq" in timer, "boundary" in case)
                self.assertEqual(shot["pulse"], 102 if expected is None else None)
                self.assertEqual(shot["relative_detail"], 0.5)
                self.assertEqual(group["candidate"] is None, expected is not None)
                if mode in ("copy_before_scan", "after_scan"):
                    self.assertEqual(shot["events"]["recorded_pulse"], 102)
                    cancel, = shot["events"]["timer"]["cancellations"]
                    self.assertTrue(cancel["same_handle"])
                    self.assertEqual(cancel.get("after_expiry"), True if record_expiry else None)
                outcomes[record_expiry, expected] += 1
        self.assertEqual(outcomes, {(True, None): 3, (True, "timer_expired"): 52,
                                    (True, "incomplete_trace"): 12, (False, None): 21,
                                    (False, "incomplete_trace"): 46})

    def test_timer_evidence_never_supplies_a_missing_callback(self):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        events = self.event_series()
        query = dict(request_id="r0", query_id="q0")
        outcomes = Counter()
        for case in report["d1_timer_lifecycle"] + report["d1_timer_identity"]:
            log = events[:3] + [
                event("activate", 30, **query, timer_handle=case["timer"]),
                event("copy", 40, **query, copied_bytes=case["copied"],
                      upper_count=case["upper_count"], reply_hex=case["buffer"]),
            ]
            cancel = case["cancellation"]
            if cancel:
                log.append(event("timer_cancel", 41, **query, timer_handle=cancel["requested"]))
            log.append(event("enqueue", 42, **query, status=case["producer"]["insertion_status"]))
            callback, = case["delivery"]["callbacks"]
            for delivered in (False, True):
                extra = [event("callback", 50, **query, status=callback["status"])] if delivered else []
                group, = self.report(events=log + extra + events[6:])["groups"]
                shot = group["shots"][0]
                self.assertEqual(shot["trace_issue"], None if delivered else "incomplete_trace")
                self.assertEqual(shot["pulse"], 102 if delivered else None)
                self.assertEqual(group["candidate"] is not None, delivered)
                timer = shot["events"]["timer"]
                registration = timer["registration"]
                self.assertEqual(registration["handle"], case["timer"])
                self.assertEqual(registration["slot_in_range"], case["timer"] != 0)
                if cancel:
                    observed, = timer["cancellations"]
                    self.assertEqual(observed["same_handle"], cancel["matched"])
                    self.assertEqual(observed["slot_in_range"], cancel["requested"] not in (77, 78))
                    if case.get("mode") == "previous":
                        self.assertEqual(observed["slot"], registration["slot"])
                        self.assertNotEqual(observed["generation"], registration["generation"])
                else:
                    self.assertNotIn("cancellations", timer)
                outcomes[shot["trace_issue"]] += 1
        self.assertEqual(outcomes, {None: 42, "incomplete_trace": 42})

    def test_serial_submissions_with_identical_buffers_keep_separate_histories(self):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        events = self.event_series()
        outcomes = Counter()
        for case in report["d1_serial_submissions"]:
            log = events[:3]
            names = {}
            for name, seq, attempt in zip(("old", "replacement"), (30, 40), case["attempts"]):
                source = case[name]
                names[source["address"]] = name
                query = dict(request_id="r0", query_id=name)
                log.extend([
                    event("activate", seq, **query),
                    event("copy", seq + 1, **query, copied_bytes=source["copied"],
                          upper_count=source["upper_count"], reply_hex=source["buffer"]),
                    event("enqueue", seq + 2, **query, status=attempt["insertion_status"]),
                ])
                if name == "old" and not case["drain_before_replacement"]:
                    continue
                batch = case["passes"][0] if name == "old" else case["passes"][-1]
                for n, call in enumerate(batch["callbacks"], seq + 3):
                    log.append(event("callback", n, request_id="r0", query_id=names[call["address"]],
                                     status=call["status"]))
            log.append(event("shot", 60, request_id="r0", query_id="replacement", shot="0"))
            group, = self.report(events=log + events[7:])["groups"]
            shot = group["shots"][0]
            old, new = shot["events"]["query_history"]
            snapshot = old["at_replacement"]
            accepted = case["occupied"] < 31
            self.assertEqual(snapshot["callback_observed"], accepted and case["drain_before_replacement"])
            self.assertEqual(snapshot["queue_summary"]["accepted"], int(accepted))
            self.assertEqual("callback_seq" in old, accepted)
            self.assertEqual(old["reply_hex"], new["reply_hex"])
            self.assertEqual(new.get("queue_issue"), "queue_full" if case["attempts"][1]["full"] else None)
            issue = "unconfirmed_copy" if not case["replacement"]["copied"] else new.get("queue_issue")
            self.assertEqual(shot["trace_issue"], issue)
            self.assertEqual(shot["pulse"], None if issue else 102)
            self.assertEqual(group["candidate"] is None, issue is not None)
            self.assertEqual(shot["relative_detail"], 0.5)
            outcomes[issue] += 1
        self.assertEqual(outcomes, {None: 12, "unconfirmed_copy": 18, "queue_full": 6})

    def test_repeated_insertion_and_recovery_each_supply_at_most_one_sample(self):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        events = self.event_series()
        query = dict(request_id="r0", query_id="q0")
        outcomes = Counter()
        for case in report["d1_reenqueue"]:
            source = case["replacement"]
            log = events[:4] + [event("copy", 40, **query, copied_bytes=source["copied"],
                                     upper_count=source["upper_count"], reply_hex=source["buffer"])]
            for seq, attempt in enumerate(case["attempts"], 41):
                log.append(event("enqueue", seq, **query, status=attempt["insertion_status"]))
            calls = [c for c in case["second_pass"]["callbacks"] if c["address"] == source["address"]]
            for seq, call in enumerate(calls, 50):
                log.append(event("callback", seq, **query, status=call["status"]))
            group, = self.report(events=log + events[6:])["groups"]
            shot = group["shots"][0]
            self.assertIsNone(shot["trace_issue"])
            self.assertEqual(shot["pulse"], 102)
            self.assertEqual(group["directions"]["near"]["trace_samples"], 3)
            detail = shot["events"]
            duplicate = case["occupied"] == 29
            self.assertEqual(detail["queue_summary"], dict(
                accepted=2 if duplicate else 1, rejected=1 if duplicate else 2,
                first_accepted_seq=41 if duplicate else 43,
                rejected_before_first_acceptance=not duplicate, duplicate_acceptances=int(duplicate)))
            self.assertEqual(detail["callback_seq"], 50)
            self.assertEqual(detail.get("later_callbacks", []), [dict(sequence=51, status=0)] if duplicate else [])
            outcomes[duplicate] += 1
        self.assertEqual(outcomes, {True: 3, False: 6})

    def test_second_parser_write_only_affects_exposures_after_the_write(self):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        repeated = {r["cpu"]: r for r in report["d1_reenqueue"] if r["occupied"] == 29}
        events = self.event_series()
        query = dict(request_id="r0", query_id="q0")
        outcomes = Counter()
        for case in report["d1_reply_lifetime"]:
            if case["mode"] == "retired":
                continue
            row = repeated[case["cpu"]]
            source = row["replacement"]
            log = events[:4] + [event("copy", 40, **query, copied_bytes=source["copied"],
                                     upper_count=source["upper_count"], reply_hex=source["buffer"])]
            for seq, attempt in enumerate(row["attempts"], 41):
                log.append(event("enqueue", seq, **query, status=attempt["insertion_status"]))
            log.append(event("callback", 50, **query, status=0))
            for before in (False, True):
                seq = 51 if before else 61
                later = [event("slot_write", seq, **query, pulse=case["updates"][2]["pulse"]),
                         event("callback", seq + 1, **query, status=0)]
                ordered = later + [events[6]] if before else [events[6]] + later
                group, = self.report(events=log + ordered + events[7:])["groups"]
                shot = group["shots"][0]
                mismatch = before and case["mode"] == "changed"
                self.assertEqual(shot["trace_issue"], "slot_write_mismatch" if mismatch else None)
                self.assertEqual(shot["pulse"], None if mismatch else 102)
                self.assertEqual(shot["events"]["recorded_pulse"], 102)
                self.assertEqual(shot["events"]["queue_summary"]["duplicate_acceptances"], 1)
                self.assertEqual("later_callbacks" in shot["events"], before)
                self.assertEqual("slot_writes" in shot["events"], before)
                self.assertEqual(group["candidate"] is None, mismatch)
                outcomes[shot["trace_issue"]] += 1
        self.assertEqual(outcomes, {None: 9, "slot_write_mismatch": 3})

    def test_replay_d1_queue_with_and_without_observed_slot_writes(self):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        events = self.event_series()
        outcomes = Counter()
        for case in report["d1_queue_order"]:
            log = events[:3]
            for name, seq in (("old", 30), ("replacement", 40)):
                source = case[name]
                log.extend([
                    event("activate", seq, request_id="r0", query_id=name),
                    event("copy", seq + 1, request_id="r0", query_id=name,
                          copied_bytes=source["copied"], upper_count=source["upper_count"],
                          reply_hex=source["buffer"]),
                ])
            for index, update in enumerate(case["updates"]):
                query = dict(request_id="r0", query_id=update["query"])
                log.append(event("slot_write", 50 + index * 2, **query, pulse=update["pulse"]))
                log.append(event("callback", 51 + index * 2, **query, status=0))
            log += [event("shot", 60, request_id="r0", query_id="replacement", shot="0")] + events[7:]
            for observed in (False, True):
                rows = log if observed else [e for e in log if e["event"] != "slot_write"]
                group, = self.report(events=rows)["groups"]
                shot = group["shots"][0]
                conflict = observed and case["updates"][-1]["pulse"] != 102
                self.assertEqual(shot["trace_issue"], "slot_write_mismatch" if conflict else None)
                self.assertEqual(shot["pulse"], None if conflict else 102)
                self.assertEqual(shot["relative_detail"], 0.5)
                self.assertEqual(group["candidate"] is None, conflict)
                if observed:
                    summary = shot["events"]["slot_write_comparison"]
                    self.assertEqual(summary["samples"], int(case["mode"] == "replacement_first"))
                    self.assertEqual(summary["first_mismatch_seq"], 52 if conflict else None)
                    self.assertEqual(shot["events"]["recorded_pulse"], 102)
                    self.assertEqual(shot["events"]["slot_writes"][-1]["query_id"],
                                     case["updates"][-1]["query"])
                else:
                    self.assertNotIn("slot_writes", shot["events"])
                outcomes[observed, shot["trace_issue"]] += 1
        self.assertEqual(outcomes, {(False, None): 48, (True, None): 39, (True, "slot_write_mismatch"): 9})

    def test_missing_and_contradictory_evidence_cannot_fall_back_to_inline_data(self):
        events = self.event_series()
        for i, key in enumerate(("submit_seq", "a3_seq", "stop_seq", "query_seq",
                                 "copy_seq", "callback_seq", "shot_seq")):
            self.rows[0][key] = i * 10
        self.rows[0].update(request_id="r0", query_id="q0", pulse=99, copied_bytes=4,
                            a3_status=0, query_status=0)
        self.assertIsNotNone(self.report(events=events)["groups"][0]["candidate"])
        for changed, expected in (
                (events[7:], "missing_shot_event"),
                ([dict(events[0], preset_mm="3000")] + events[1:], "trace_preset_mismatch"),
                (events[:4] + [dict(events[4], pulse="100")] + events[5:], "trace_conflict"),
                (events[:2] + events[3:], "trace_conflict"),
                (events[:5] + [events[6], dict(events[5], sequence="61")] + events[7:], "trace_conflict")):
            with self.subTest(expected=expected):
                group, = self.report(events=changed)["groups"]
                self.assertIn(expected, group["blockers"])
                self.assertIsNone(group["candidate"])

    def test_duplicate_completion_cannot_repair_a_failure(self):
        events = self.event_series()
        for index in (1, 5):
            original = events[index]
            failed = dict(original, status="1")
            duplicate = dict(original, sequence=str(int(original["sequence"]) + 1))
            log = events[:index] + [failed, duplicate] + events[index + 1:]
            group, = self.report(events=log)["groups"]
            self.assertEqual(group["blockers"], ["transfer_failed"])
            self.assertIsNone(group["candidate"])

    def test_missing_pulse_or_late_callback_preserves_only_the_optical_result(self):
        events = self.event_series()
        for log in (events[:4] + [dict(events[4], pulse="", copied_bytes="0")] + events[5:],
                    events[:4] + [dict(events[4], pulse="")] + events[5:],
                    events[:5] + [events[6], dict(events[5], sequence="61")] + events[7:]):
            group, = self.report(events=log)["groups"]
            self.assertEqual(group["blockers"], ["incomplete_trace"])
            self.assertIsNone(group["candidate"])
            self.assertEqual(group["shots"][0]["relative_detail"], 0.5)
            self.assertIsNone(group["shots"][0]["pulse"])

    def test_reply_snapshot_can_supply_a_missing_pulse_after_a_full_copy(self):
        events = self.event_series()
        for row in events:
            if row["event"] == "copy":
                raw = int(row["pulse"]).to_bytes(2, "little")
                row.update(upper_count="4", reply_hex=raw.hex() + "47A1", pulse="")
        group, = self.report(events=events)["groups"]
        self.assertEqual(group["candidate"], dict(nominal_pulse=100, observed_deviation=2))
        first = group["shots"][0]
        self.assertEqual(first["pulse"], 99)
        self.assertEqual(first["events"]["reply_hex"], "630047a1")
        self.assertEqual(first["events"]["upper_count"], 4)
        self.assertEqual(first["events"]["copied_bytes"], 4)

    def test_contradictory_copy_evidence_excludes_the_shot_from_pulse_statistics(self):
        events = self.event_series()
        for changes, reason in (
                (dict(upper_count="1"), "upper_count_mismatch"),
                (dict(reply_hex="64004781"), "pulse_mismatch"),
                (dict(reply_hex="63004781", copied_bytes="1", upper_count="4"), "unconfirmed_copy"),
                (dict(reply_hex="63004781", copied_bytes="0", pulse=""), "unconfirmed_copy")):
            with self.subTest(changes=changes):
                log = events[:4] + [dict(events[4], **changes)] + events[5:]
                group, = self.report(events=log)["groups"]
                self.assertEqual(group["blockers"], [reason])
                self.assertEqual(group["directions"]["near"]["trace_samples"], 2)
                self.assertIsNone(group["candidate"])
                self.assertIsNone(group["shots"][0]["pulse"])
                self.assertEqual(group["shots"][0]["relative_detail"], 0.5)

    def test_descriptor_reads_never_supply_or_repair_a_d1_sample(self):
        events = self.event_series()
        read = event("descriptor", 55, request_id="r0", query_id="q0", pulse=99)
        early = dict(read, sequence="45", pulse="104")
        late = dict(read, sequence="65", pulse="105")
        log = events[:5] + [early, events[5], read, events[6], late] + events[7:]
        group, = self.report(events=log)["groups"]
        first = group["shots"][0]
        self.assertEqual(group["blockers"], [])
        self.assertEqual(first["pulse"], 99)
        self.assertEqual(first["events"]["descriptor_reads"],
                         [dict(sequence=45, pulse=104), dict(sequence=55, pulse=99)])
        self.assertEqual(first["events"]["descriptor_comparison"],
                         dict(samples=1, max_abs_pulse_delta=0, first_mismatch_seq=None))
        group, = self.report(events=events[:5] + [early] + events[5:])["groups"]
        self.assertEqual(group["shots"][0]["events"]["descriptor_comparison"],
                         dict(samples=0, max_abs_pulse_delta=None, first_mismatch_seq=None))

        for missing in (events[:4], events[:4] + [dict(events[4], pulse="")]):
            group, = self.report(events=missing + [events[5], read] + events[6:])["groups"]
            self.assertEqual(group["blockers"], ["incomplete_trace"])
            self.assertIsNone(group["shots"][0]["pulse"])
            self.assertIsNone(group["shots"][0]["events"]["recorded_pulse"])
            self.assertNotIn("descriptor_comparison", group["shots"][0]["events"])

        changed = dict(read, sequence="52", pulse="102")
        group, = self.report(events=events[:6] + [changed, read] + events[6:])["groups"]
        self.assertEqual(group["blockers"], ["descriptor_mismatch"])
        self.assertEqual(group["shots"][0]["events"]["recorded_pulse"], 99)
        self.assertIsNone(group["candidate"])

    def test_compare_every_recorded_step_with_the_copy_at_exposure(self):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        events = self.event_series()
        outcomes = Counter()
        for case in report["d1_lv_history"]:
            transfer = case["d1"]["transfer"]
            copy = dict(events[4], pulse="", copied_bytes=transfer["copied"],
                        reply_hex=transfer["buffer"], upper_count=transfer["upper_count"])
            callback = dict(events[5], status=transfer["status"])
            reads = [event("descriptor", i, request_id="r0", query_id="q0", pulse=step["pulse"])
                     for i, step in enumerate(case["updates"], 51)]
            group, = self.report(events=events[:4] + [copy, callback] + reads + events[6:])["groups"]
            first = group["shots"][0]
            comparison = first["events"]["descriptor_comparison"]
            changed = [i for i, step in enumerate(case["updates"], 51) if step["pulse"] != 102]
            self.assertEqual(comparison["samples"], 4)
            self.assertEqual(comparison["first_mismatch_seq"], changed[0] if changed else None)
            self.assertEqual(first["trace_issue"], "descriptor_mismatch" if changed else None)
            self.assertEqual(group["candidate"] is None, bool(changed))
            outcomes[comparison["max_abs_pulse_delta"]] += 1
        self.assertEqual(outcomes, {0: 1, 1: 16, 2: 6})

    def test_replay_d1_and_live_view_order_at_exposure(self):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        events = self.event_series()
        outcomes = Counter()
        for row in report["d1_lv_order"]:
            d1 = row["d1"]
            last = row["lv"] if row["first"] == "d1" else d1
            pulse = last["slots"][0]
            copy = dict(events[4], pulse="", copied_bytes=d1["copied"],
                        reply_hex=d1["buffer"], upper_count=d1["upper_count"])
            callback = dict(events[5], status=d1["status"])
            read = event("descriptor", 55, request_id="r0", query_id="q0", pulse=pulse)
            group, = self.report(events=events[:4] + [copy, callback, read] + events[6:])["groups"]
            shot = group["shots"][0]
            reason = None
            if not d1["copied"]:
                reason = "unconfirmed_copy"
            elif pulse != 102:
                reason = "descriptor_mismatch"
            self.assertEqual(shot["trace_issue"], reason)
            self.assertEqual(shot["events"]["recorded_pulse"], 102 if d1["copied"] else None)
            self.assertEqual(shot["events"]["descriptor_reads"], [dict(sequence=55, pulse=pulse)])
            self.assertEqual(shot["relative_detail"], 0.5)
            self.assertEqual(shot["pulse"], None if reason else 102)
            self.assertEqual(group["candidate"] is None, reason is not None)
            outcomes[reason] += 1
        self.assertEqual(outcomes, {None: 18, "unconfirmed_copy": 24, "descriptor_mismatch": 6})

    def test_header_and_bidirectional_summary(self):
        template = Path(__file__).with_name("optical-observations.csv")
        self.assertEqual(template.read_text().strip(), ",".join(COLUMNS))
        first = self.report()
        self.assertEqual(first, self.report())
        group, = first["groups"]
        self.assertEqual(group["source"], "synthetic")
        self.assertEqual(group["candidate"], dict(nominal_pulse=100, observed_deviation=2))
        self.assertEqual(group["far_minus_near_pulses"], 1)
        self.assertEqual(group["directions"]["near"]["median_relative_detail"], 0.5)
        self.assertEqual(group["directions"]["far"]["median_relative_detail"], 0.75)
        self.assertEqual(group["blockers"], [])
        self.assertEqual(len(first["csv_sha256"]), 64)

    def test_optical_only_series_keeps_metrics_without_pulses(self):
        for row in self.rows:
            row.update(dict.fromkeys(TRACE, ""))
        group, = self.report()["groups"]
        self.assertIn("optical_only", group["blockers"])
        self.assertIsNone(group["candidate"])
        self.assertIsNone(group["far_minus_near_pulses"])
        self.assertEqual(group["directions"]["far"]["shots"], 3)
        self.assertEqual(group["directions"]["near"]["trace_samples"], 0)

    def test_invalid_or_partial_correlations_block_the_whole_series(self):
        for field, value, reason in (
                ("stop_seq", "", "incomplete_trace"), ("a3_status", 1, "transfer_failed"),
                ("query_status", 1, "transfer_failed"), ("copied_bytes", 0, "unconfirmed_copy"),
                ("copied_bytes", 3, "unconfirmed_copy"), ("stop_seq", 3, "unverified_order"),
                ("shot_seq", 4, "unverified_order"), ("copy_seq", 3, "unverified_order"),
                ("optical", "pending", "optical_review_failed_or_pending"),
                ("optical", "fail", "optical_review_failed_or_pending")):
            with self.subTest(field=field, value=value):
                original = self.rows[0]
                self.rows[0] = dict(original, **{field: value})
                group, = self.report()["groups"]
                self.assertIn(reason, group["blockers"])
                self.assertIsNone(group["candidate"])
                self.rows[0] = original

    def test_requires_an_explicit_deviation_limit_and_matching_distance(self):
        for limit in (None, 1):
            self.assertIsNone(self.report(limit=limit)["groups"][0]["candidate"])
        for row in self.rows:
            row["distance_mm"] = "1900"
        self.assertIn("distance_mismatch", self.report()["groups"][0]["blockers"])

    def test_overlapping_attempts_are_ambiguous_even_across_presets(self):
        self.rows[0].update(shot_seq=10, preset_mm="500")
        for group in self.report()["groups"]:
            self.assertIn("overlapping_request", group["blockers"])
            self.assertIsNone(group["candidate"])

    def test_partial_trace_can_still_block_a_complete_series(self):
        chart(self.root / "partial.pgm", 90)
        row = dict(self.rows[0], **dict.fromkeys(TRACE, ""))
        row.update(shot="extra", image="partial.pgm", preset_mm="3000", submit_seq=5)
        self.rows.insert(0, row)
        partial, complete = self.report()["groups"]
        self.assertIn("incomplete_trace", partial["blockers"])
        self.assertEqual(complete["blockers"], ["overlapping_request"])
        self.assertIsNone(complete["candidate"])

    def test_metadata_change_is_not_an_independent_shot(self):
        raw = (self.root / "1.pgm").read_bytes()
        (self.root / "0.pgm").write_bytes(raw.replace(b"P5\n", b"P5\n# extra metadata\n"))
        with self.assertRaisesRegex(ValueError, "two observations"):
            self.report()

    def test_separates_lens_session_source_conditions_and_infinity(self):
        chart(self.root / "infinity.pgm", 140)
        for fields in (dict(session="two"), dict(lens_id="other"), dict(source="observed"),
                       dict(lens_firmware="other"), dict(aperture="2.8"),
                       dict(preset_mm="inf", distance_mm="inf", reference="infinity.pgm")):
            with self.subTest(fields=fields):
                original = self.rows[0]
                self.rows[0] = dict(original, **fields)
                groups = self.report()["groups"]
                self.assertEqual(len(groups), 2)
                self.assertTrue(all(g["candidate"] is None for g in groups))
                self.rows[0] = original

    def test_infinity_cannot_reuse_a_finite_reference(self):
        raw = (self.root / "reference.pgm").read_bytes()
        (self.root / "copy.pgm").write_bytes(raw.replace(b"P5\n", b"P5\n# renamed\n"))
        self.rows[0].update(preset_mm="inf", distance_mm="inf", reference="copy.pgm")
        with self.assertRaisesRegex(ValueError, "separate reference"):
            self.report()
        for row in self.rows:
            row.update(preset_mm="inf", distance_mm="inf", reference="copy.pgm")
        group, = self.report()["groups"]
        self.assertIsNone(group["preset_mm"])
        self.assertEqual(group["candidate"]["nominal_pulse"], 100)

    def test_rejects_repeated_evidence_and_malformed_inputs(self):
        for fields in (dict(shot="1"), dict(query_id="q1"), dict(request_id="r1"),
                       dict(image="1.pgm"), dict(image="reference.pgm"),
                       dict(pulse="nan"), dict(pulse=65536), dict(pulse=-1),
                       dict(build="3100"), dict(body="E121"), dict(aperture="nan"),
                       dict(preset_mm="inf"), dict(approach="unknown")):
            with self.subTest(fields=fields):
                original = self.rows[0]
                self.rows[0] = dict(original, **fields)
                with self.assertRaises(ValueError):
                    self.report()
                self.rows[0] = original

    def test_rejects_unusable_roi_or_reference(self):
        for roi in ((-1, 0, 5, 5), (0, 1, 1, 3), (3, 0, 6, 6)):
            with self.assertRaisesRegex(ValueError, "ROI"):
                self.report(roi=roi)
        chart(self.root / "reference.pgm", 0)
        with self.assertRaisesRegex(ValueError, "no measurable detail"):
            self.report()
        chart(self.root / "reference.pgm", 160, width=10)
        with self.assertRaisesRegex(ValueError, "framing"):
            self.report()


if __name__ == "__main__":
    unittest.main()
