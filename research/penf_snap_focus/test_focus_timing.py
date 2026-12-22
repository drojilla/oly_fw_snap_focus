"""Independent clock, retry and shutter tests using only synthetic event rows."""

from hashlib import sha256
from itertools import permutations, product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from analyze_focus_measurements import event_report, trace_issue
from focus_replay import replay_session
from focus_trace import TIMED_COLUMNS, TRACE, SessionEvents, match_exposure, read_events, timed_attempts
from snap_focus_calibration import Calibration
from test_focus_trace import event, encode_events


def parse(events):
    session, = read_events(encode_events(events)).values()
    return session


def replay(session):
    presets = {2000: (Calibration("fixture", 2000, 100, 1), 1)}
    return replay_session(session, "fixture", "one", presets)


def snapshot(session, shot="s"):
    row = dict.fromkeys(TRACE, "")
    row["shot"] = shot
    mismatch = match_exposure(session, row, 2000)
    fields = {k: int(row[k]) for k in TRACE[2:] if row[k]}
    issue = mismatch or trace_issue(row, fields)
    return issue, event_report(row, fields, issue)


def submit(request="r", seq=0, tick=40, deadline=50):
    return event("submit", seq, tick=tick, request_id=request, preset_mm=2000, deadline_tick=deadline)


def delivery(request="r", query="q", tick=46):
    key = dict(request_id=request, query_id=query, tick=tick)
    return [
        event("a3", 100, tick=tick, request_id=request, status=0),
        event("stop", 101, tick=tick, request_id=request),
        event("activate", 102, **key, timer_handle=257),
        event("copy", 103, **key, copied_bytes=4, upper_count=4, reply_hex="64004700"),
        event("enqueue", 104, **key, status=0),
        event("callback", 105, **key, status=0),
    ]


def exposure(tick, *, request="r", query="q", seq=200, shot="s"):
    return event("shot", seq, tick=tick, request_id=request, query_id=query, shot=shot)


class TimingTests(unittest.TestCase):
    def test_early_stop_is_ignored_and_a_later_stop_can_qualify(self):
        idle = event("stop", 99, tick=46, request_id="r")
        ack, stop, *rest = delivery()
        for stops, issue, state in (([], "unverified_order", "pending"), ([stop], None, "ready")):
            with self.subTest(state=state):
                session = parse([submit(), idle, ack, *stops, *rest, exposure(49)])
                problem, evidence = snapshot(session)
                self.assertEqual(problem, issue)
                self.assertEqual(evidence["stop_seq"], 101 if stops else 99)
                self.assertEqual(replay(session)["s"], state)

    def test_standalone_review_without_photographs_or_image_dependencies(self):
        events = [submit(), event("submit", 1, tick=42, request_id="retry", retry_of="r", preset_mm=2000),
                  event("a3", 2, tick=43, request_id="r", status=0),
                  event("cancel", 3, tick=44, request_id="retry"),
                  submit("third", 4, 45, 50), event("invalidate", 5, tick=50),
                  submit("fourth", 6, 51, 60), submit("fifth", 7, 52, 70),
                  event("activate", 8, tick=53, request_id="fifth", query_id="q")]
        raw = encode_events(events)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "attempts.csv"
            command = [sys.executable, "-B", "-S", str(Path(__file__).with_name("focus_trace.py")), str(path)]
            path.write_bytes(raw)
            report = json.loads(subprocess.check_output(command))
            self.assertEqual(path.read_bytes(), raw)
            path.write_bytes(encode_events([event("submit", 1, request_id="r", preset_mm=2000)]))
            invalid = subprocess.run(command, capture_output=True)
            self.assertEqual(invalid.returncode, 2)
            self.assertFalse(invalid.stdout)
        self.assertEqual(report["events_sha256"], sha256(raw).hexdigest())
        series, = report["timed_sessions"]
        rows = series["attempts"]
        self.assertEqual([r["cutoff"] for r in rows],
                         ["retry", "cancel", "invalidate", "replacement", "end_of_log"])
        self.assertEqual([r["cutoff_seq"] for r in rows], [1, 3, 5, 7, 8])
        self.assertEqual([r["deadline_elapsed"] for r in rows], [False, False, True, False, False])
        self.assertEqual(rows[0]["post_cutoff_events"], 1)
        self.assertNotIn("a3_status", rows[0])
        self.assertEqual(rows[-1]["query_ids"], ["q"])
        self.assertTrue(all(not r["shots"] for r in rows))

    def test_review_cutoff_does_not_change_earlier_shots(self):
        events = [submit(), *delivery(), exposure(49),
                  event("cancel", 201, tick=52, request_id="r"), exposure(53, seq=202, shot="old")]
        session = parse(events)
        row, = timed_attempts(session)
        self.assertEqual((row["a3_status"], row["shots"], row["post_cutoff_events"]), (0, ["s"], 1))
        self.assertTrue(row["deadline_elapsed"])
        self.assertEqual(row["late_shots"], [])
        self.assertFalse(snapshot(session)[1]["timing"]["deadline_elapsed"])
        self.assertEqual(replay(session), {"s": "ready", "old": "unavailable"})

    def test_template_and_exclusive_deadline_even_after_success(self):
        template = Path(__file__).with_name("focus-timed-events.csv")
        self.assertEqual(template.read_text().strip(), ",".join(TIMED_COLUMNS))
        example = template.with_name("synthetic-timed-events.csv")
        series, = read_events(example.read_bytes()).values()
        original, retry, abandoned = timed_attempts(series)
        self.assertEqual((original["post_cutoff_events"], retry["late_shots"]), (1, ["late"]))
        self.assertEqual((abandoned["cutoff"], abandoned["shots"]), ("cancel", []))
        self.assertEqual(replay(series), {"late": "timeout"})
        self.assertEqual(snapshot(series, "late")[0], "deadline_elapsed")
        events = [submit(), *delivery(), exposure(49), exposure(50, seq=201, shot="later")]
        session = parse(events)
        self.assertEqual(replay(session), {"s": "ready", "later": "timeout"})
        for shot, expected, elapsed in (("s", None, 9), ("later", "deadline_elapsed", 10)):
            issue, detail = snapshot(session, shot)
            self.assertEqual(issue, expected)
            self.assertEqual(detail["timing"]["elapsed_ticks"], elapsed)
            self.assertEqual(detail["timing"]["deadline_elapsed"], elapsed == 10)
            self.assertEqual(detail["recorded_pulse"], 100)

    def test_retry_chain_retains_deadline_and_discards_old_stop_and_completions(self):
        events = [submit(), event("stop", 1, tick=41, request_id="r"),
                  event("submit", 2, tick=42, request_id="next", retry_of="r", preset_mm=2000),
                  event("submit", 3, tick=43, request_id="last", retry_of="next", preset_mm=2000),
                  event("a3", 4, tick=44, request_id="next", status=1),
                  event("cancel", 5, tick=44, request_id="r")]
        for tick, state in ((49, "ready"), (50, "timeout"), (51, "timeout")):
            session = parse(events + delivery("last") + [exposure(tick, request="last")])
            self.assertEqual(replay(session)["s"], state)
            _, detail = snapshot(session)
            self.assertEqual(detail["timing"], dict(
                first_request_id="r", start_tick=40, submit_tick=43, deadline_tick=50,
                retries=2, retry_of="next", shot_tick=tick, elapsed_ticks=tick - 40,
                deadline_elapsed=tick >= 50))
        no_stop = [row for row in delivery("last") if row["event"] != "stop"]
        session = parse(events + no_stop + [exposure(49, request="last")])
        self.assertEqual(replay(session)["s"], "pending")
        self.assertEqual(snapshot(session)[0], "incomplete_trace")

    def test_stock_retries_after_snap_cutoff_remain_reviewable_and_inactive(self):
        prefixes = {
            "afl_on": [submit(), event("afl_on", 1, tick=41)],
            "invalidate": [submit(), event("invalidate", 1, tick=41)],
            "cancel": [submit(), event("cancel", 1, tick=41, request_id="r")],
            "pending": [event("afl_on", 0, tick=39), submit(seq=1)],
        }
        for reason, clear, tick in product(prefixes, (False, True), (49, 50, 51)):
            with self.subTest(reason=reason, clear=clear, tick=tick):
                rows = list(prefixes[reason])
                if clear:
                    rows.append(event("focus_clear", 2, tick=42))
                rows.extend([event("submit", 3, tick=43, request_id="next", retry_of="r", preset_mm=2000),
                             event("submit", 4, tick=44, request_id="last", retry_of="next", preset_mm=2000),
                             *delivery("last"), exposure(tick, request="last")])
                other = [dict(row, session="two") for row in [submit(), *delivery(), exposure(49)]]
                session, control = read_events(encode_events(rows + other)).values()
                self.assertEqual(replay(control), {"s": "ready"})
                original, retry, last = timed_attempts(session)
                self.assertEqual(original["cutoff"], "afl_on" if reason == "pending" else reason)
                self.assertEqual(original["post_cutoff_events"], 1)
                for attempt in (retry, last):
                    self.assertEqual(attempt["cutoff"], "post_cutoff_retry")
                    self.assertEqual(attempt["deadline_tick"], 50)
                    self.assertEqual(attempt["shots"], [])
                self.assertEqual(last["post_cutoff_events"], 7)
                issue, detail = snapshot(session)
                self.assertEqual(issue, "invalidated_request")
                self.assertEqual(detail["timing"]["retries"], 2)
                self.assertEqual(replay(session), {"s": "unavailable"})

    def test_obsolete_retry_cannot_replace_an_independent_live_selection(self):
        stale = event("submit", 2, tick=42, request_id="stale", retry_of="r", preset_mm=2000)
        session = parse([submit(), submit("new", 1, 41, 60), stale, *delivery("new"),
                         event("activate", 150, tick=48, request_id="stale", query_id="old"),
                         exposure(49, request="stale", query="old", shot="old"),
                         exposure(51, request="new", seq=201)])
        self.assertEqual(replay(session), {"old": "unavailable", "s": "ready"})
        self.assertEqual(snapshot(session, "old")[0], "superseded_request")
        self.assertIsNone(snapshot(session)[0])
        original, current, retired = timed_attempts(session)
        self.assertEqual((original["cutoff"], current["shots"], retired["shots"]),
                         ("replacement", ["s"], []))

    def test_invalid_clocks_retry_chains_and_field_placement_fail(self):
        retry = event("submit", 2, tick=42, request_id="next", retry_of="r", preset_mm=2000)
        for events in (
            [dict(submit(), tick="")], [dict(submit(), tick="NaN")], [submit(deadline=40)],
            [dict(submit(), deadline_tick="")], [submit(), dict(retry, tick="39")],
            [submit(), dict(retry, preset_mm="1500")], [submit(), dict(retry, deadline_tick="50")],
            [submit(), dict(retry, retry_of="absent")],
            [submit(), event("invalidate", 1, tick=41), dict(retry, preset_mm="1500")],
            [submit(), event("cancel", 1, tick=41, request_id="r"), dict(retry, deadline_tick="55")],
            [submit(), event("a3", 1, tick=41, request_id="r", status=0), retry],
            [submit(), event("stop", 1, tick=41, request_id="r", deadline_tick=52)],
            [submit(), event("stop", 1, tick=41, request_id="r", retry_of="r")],
            [submit(), retry, dict(retry, sequence="3", request_id="last")],
        ):
            with self.subTest(events=events), self.assertRaisesRegex(ValueError, "Event row"):
                parse(events)
        session = SessionEvents()
        session.record(submit())
        with self.assertRaisesRegex(ValueError, "clock format"):
            session.record(event("invalidate", 1))

    def test_interleaved_sessions_have_independent_clocks(self):
        rows = [submit(), *delivery(), exposure(49)]
        other = [dict(row, session="two", tick=str(int(row["tick"]) - 40)) for row in rows]
        other[0]["deadline_tick"] = "9"
        sessions = read_events(encode_events([row for pair in zip(rows, other) for row in pair]))
        self.assertEqual({key[-1]: snapshot(session)[0] for key, session in sessions.items()},
                         {"one": None, "two": "deadline_elapsed"})

    def test_late_retry_and_genuine_new_selection_have_different_deadlines(self):
        retry = event("submit", 1, tick=50, request_id="new", retry_of="r", preset_mm=2000)
        for row, expected in ((retry, "timeout"), (submit("new", 1, 50, 60), "ready")):
            session = parse([submit(), row, *delivery("new", tick=51), exposure(52, request="new")])
            self.assertEqual(replay(session)["s"], expected)

    def test_old_writer_invalidates_replacement_but_old_timer_does_not(self):
        original = delivery()
        rows = [submit(), *original[:3], *delivery(query="new", tick=47)[2:]]
        rows[4:] = [dict(row, sequence=str(i)) for i, row in enumerate(rows[4:], 110)]
        rows.extend([event("timer_expire", 120, tick=48, request_id="r", query_id="q", timer_handle=257),
                     exposure(48, query="new", shot="before", seq=121),
                     event("slot_write", 122, tick=49, request_id="r", query_id="q", pulse=101),
                     exposure(49, query="new")])
        session = parse(rows)
        self.assertEqual(replay(session), {"before": "ready", "s": "pending"})
        self.assertEqual(snapshot(session)[0], "slot_write_mismatch")

    def test_replay_never_accepts_a_late_or_contradictory_event(self):
        for kind, change, expected in (
            ("enqueue", {"status": "1"}, "pending"), ("a3", {"status": "1"}, "transfer_error"),
            ("copy", {"upper_count": "3"}, "pending"), ("copy", {"pulse": "101"}, "pending"),
            ("callback", {"status": "1"}, "pending"),
            ("copy", {"reply_hex": "66004700"}, "out_of_tolerance"),
        ):
            with self.subTest(kind=kind, change=change):
                rows = [dict(row, **change) if row["event"] == kind else row for row in delivery()]
                self.assertEqual(replay(parse([submit(), *rows, exposure(49)]))["s"], expected)
        for interrupt in (event("cancel", 160, tick=48, request_id="r"), event("invalidate", 160, tick=48),
                          submit("other", 160, 48, 60)):
            self.assertEqual(replay(parse([submit(), *delivery(), interrupt, exposure(49)]))["s"],
                             "unavailable")

    def test_interruptions_queue_rejection_and_expiry_at_three_clock_boundaries(self):
        cases = product((0, 1), (0, 4), (0, 1), ("before", "after", None),
                        (False, True), (49, 50, 51), ("cancel", "invalidate", None))
        count = accepted = 0
        for status, copied, queue, expiry, stopped, tick, interrupt in cases:
            rows = delivery()
            rows[0]["status"] = str(status)
            rows[3]["copied_bytes"] = str(copied)
            rows[4]["status"] = str(queue)
            if not stopped:
                rows.pop(1)
            if expiry:
                index = len(rows) - 1 if expiry == "before" else len(rows)
                rows.insert(index, event("timer_expire", 0, tick=46, request_id="r",
                                         query_id="q", timer_handle=257))
            if interrupt:
                fields = {"request_id": "r"} if interrupt == "cancel" else {}
                rows.append(event(interrupt, 0, tick=47, **fields))
            for i, row in enumerate(rows, 1):
                row["sequence"] = str(i)
            session = parse([submit(), *rows, exposure(tick)])
            valid = (status == queue == 0 and copied == 4 and stopped and expiry != "before"
                     and tick < 50 and interrupt is None)
            self.assertEqual(replay(session)["s"] == "ready", valid)
            self.assertEqual(snapshot(session)[0] is None, valid)
            count += 1
            accepted += valid
        self.assertEqual((count, accepted), (432, 2))

    def test_exposure_order_sweep_at_three_clock_boundaries(self):
        count = accepted = 0
        for order in permutations(("a3", "stop", "activate", "copy", "callback", "shot")):
            if any(order.index(k) < order.index("activate") for k in ("copy", "callback", "shot")):
                continue
            for a3, query, copied, tick in product((0, 1), (0, 1), (0, 4), (49, 50, 51)):
                session = SessionEvents()
                session.record(submit())
                payloads = {
                    "a3": dict(status=a3), "stop": {}, "activate": dict(query_id="q"),
                    "copy": dict(query_id="q", copied_bytes=copied, pulse=100),
                    "callback": dict(query_id="q", status=query), "shot": dict(query_id="q", shot="s"),
                }
                for n, kind in enumerate(order):
                    now = tick if n >= order.index("shot") else 45
                    session.record(event(kind, n + 100, tick=now, request_id="r", **payloads[kind]))
                valid = (tick < 50 and order == ("a3", "stop", "activate", "copy", "callback", "shot")
                         and a3 == query == 0 and copied == 4)
                self.assertEqual(snapshot(session)[0] is None, valid)
                self.assertEqual(replay(session)["s"] == "ready", valid)
                count += 1
                accepted += valid
        self.assertEqual((count, accepted), (4320, 1))


if __name__ == "__main__":
    unittest.main()
