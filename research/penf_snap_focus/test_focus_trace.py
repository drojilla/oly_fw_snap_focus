"""Check exposure attribution without firmware, camera files or image libraries."""

from collections import Counter
import csv
from io import StringIO
from itertools import combinations, permutations, product
import json
from pathlib import Path
import unittest

from analyze_focus_measurements import event_report, trace_issue
from focus_trace import (
    COPY_COLUMNS, EVENT_COLUMNS, IDENTITY, LEGACY_COLUMNS, TIMED_COLUMNS, TRACE,
    SessionEvents, match_exposure, read_events,
)


FIXTURE = dict(source="synthetic", body="E122", build="3101", lens_id="fixture",
               lens_firmware="test", session="one")


def event(kind, sequence, **data):
    row = dict.fromkeys(EVENT_COLUMNS, "")
    row.update(FIXTURE, event=kind, sequence=str(sequence))
    row.update({k: str(v) for k, v in data.items()})
    return row


def encode_events(rows):
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=TIMED_COLUMNS if rows and "tick" in rows[0] else EVENT_COLUMNS)
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


class EventTraceTests(unittest.TestCase):
    def test_template_and_session_boundaries(self):
        template = Path(__file__).with_name("focus-events.csv")
        self.assertEqual(template.read_text().strip(), ",".join(EVENT_COLUMNS))
        submit = event("submit", 0, request_id="r", preset_mm="inf")
        sessions = read_events(encode_events([
            submit, dict(submit, session="two"), dict(submit, source="observed"),
            event("cancel", 1, request_id="r"),
        ]))
        self.assertEqual(3, len(sessions))
        key = tuple(FIXTURE[k] for k in IDENTITY)
        self.assertIsNone(sessions[key].active)
        self.assertIsNone(sessions[key].requests["r"]["preset_mm"])
        self.assertEqual("r", sessions[key[:-1] + ("two",)].active)

    def test_rejects_malformed_and_misattributed_events(self):
        submit = event("submit", 0, request_id="r", preset_mm=2000)
        activate = event("activate", 1, request_id="r", query_id="q")
        copy = event("copy", 2, request_id="r", query_id="q", copied_bytes=4, pulse=100)
        for bad in (dict(submit, sequence="3"), dict(activate, sequence="3"),
                    dict(copy, sequence="3"), dict(copy, sequence="3", pulse="65536"),
                    event("unknown", 3), event("invalidate", 3, request_id="r"),
                    event("a3", 3, request_id="r", status="0x0"),
                    event("stop", 3, request_id="missing"), event("invalidate", 2),
                    event("invalidate", -1), event("invalidate", 3, body="other"),
                    event("invalidate", 3, build=3100), event("invalidate", 3, source=""),
                    event("stop", 3, session="other", request_id="r")):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "Event row"):
                read_events(encode_events([submit, activate, copy, bad]))
        with self.assertRaisesRegex(ValueError, "does not belong"):
            read_events(encode_events([
                submit, activate, event("submit", 2, request_id="new", preset_mm=3000),
                event("callback", 3, request_id="new", query_id="q", status=0),
            ]))
        for raw in (b"bad header\n", encode_events([]), encode_events([submit]) + b"bad,row\n"):
            with self.assertRaises(ValueError):
                read_events(raw)

    def test_original_event_header_still_accepts_pulse_observations(self):
        rows = [event("submit", 0, request_id="r", preset_mm=2000),
                event("activate", 1, request_id="r", query_id="q"),
                event("copy", 2, request_id="r", query_id="q", copied_bytes=4, pulse=100)]
        stream = StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=LEGACY_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        old = read_events(stream.getvalue().encode())
        self.assertEqual(old, read_events(encode_events(rows)))
        self.assertEqual(next(iter(old.values())).queries["q"]["pulse"], 100)

    def test_expiry_and_dispatch_have_independent_cutoffs_and_query_identity(self):
        old, new = (dict(request_id="r", query_id=q) for q in ("old", "new"))
        start = [event("submit", 0, request_id="r", preset_mm=2000),
                 event("a3", 1, request_id="r", status=0), event("stop", 2, request_id="r"),
                 event("activate", 3, **old, timer_handle=257),
                 event("timer_expire", 4, **old, timer_handle=257),
                 event("timer_cancel", 5, **old, timer_handle=257),
                 event("activate", 6, **new, timer_handle=513),
                 event("timer_dispatch", 7, **old),
                 event("copy", 8, **new, copied_bytes=4, pulse=102)]
        for seq, expected in ((9, "timer_expired"), (11, None), (13, None)):
            events = [event("timer_expire", seq, **new, timer_handle=513),
                      event("callback", 10, **new, status=0), event("shot", 12, **new, shot="s")]
            log = start + sorted(events, key=lambda x: int(x["sequence"]))
            session = next(iter(read_events(encode_events(log)).values()))
            row = dict.fromkeys(TRACE, "")
            row["shot"] = "s"
            self.assertIsNone(match_exposure(session, row, 2000))
            fields = {k: int(row[k]) for k in TRACE[2:] if row[k]}
            issue = trace_issue(row, fields)
            self.assertEqual(issue, expected)
            detail = event_report(row, fields, issue)
            first, last = detail["query_history"]
            snapshot = first["at_replacement"]["timer"]
            self.assertEqual(snapshot["expiry"]["sequence"], 4)
            self.assertNotIn("dispatch_seq", snapshot)
            self.assertTrue(snapshot["cancellations"][0]["after_expiry"])
            self.assertEqual(first["timer"]["dispatch_seq"], 7)
            self.assertEqual(last["timer"], detail["timer"])
            self.assertNotIn("dispatch_seq", last["timer"])
            self.assertEqual("expiry" in last["timer"], seq < 12)

    def test_remote_timer_stages_are_optional_and_frozen_at_exposure(self):
        q = dict(request_id="r", query_id="q")
        rows = [event("submit", 0, request_id="r", preset_mm=2000),
                event("activate", 1, **q), event("timer_publish", 2, **q),
                event("timer_ack", 3, **q), event("shot", 4, **q, shot="s"),
                event("timer_dispatch", 5, **q)]
        session, = read_events(encode_events(rows)).values()
        row = dict.fromkeys(TRACE, "")
        row["shot"] = "s"
        self.assertIsNone(match_exposure(session, row, 2000))
        fields = {k: int(row[k]) for k in TRACE[2:] if row[k]}
        issue = trace_issue(row, fields)
        self.assertEqual(issue, "incomplete_trace")
        self.assertEqual(event_report(row, fields, issue)["timer"], {"publish_seq": 2, "ack_seq": 3})
        self.assertEqual(session.queries["q"]["timer_dispatch_seq"], 5)

    def test_remote_timer_delivery_order_cannot_run_backwards(self):
        q = dict(request_id="r", query_id="q")
        start = [event("submit", 0, request_id="r", preset_mm=2000), event("activate", 1, **q)]
        stages = ("timer_expire", "timer_publish", "timer_ack", "timer_dispatch")
        for earlier, later in combinations(stages, 2):
            extra = {"timer_handle": 257} if earlier == "timer_expire" else {}
            with self.subTest(earlier=earlier, later=later), self.assertRaisesRegex(ValueError, "Timer"):
                read_events(encode_events(start + [event(later, 2, **q), event(earlier, 3, **q, **extra)]))

    def test_timer_expiry_requires_consistent_evidence_and_cannot_repeat(self):
        q = dict(request_id="r", query_id="q")
        start = [event("submit", 0, request_id="r", preset_mm=2000),
                 event("activate", 1, **q, timer_handle=257)]
        for handle in ("", 0, 77, 513, 65536):
            with self.subTest(handle=handle), self.assertRaisesRegex(ValueError, "Event row"):
                read_events(encode_events(start + [event("timer_expire", 2, **q, timer_handle=handle)]))
        expiry = event("timer_expire", 2, **q, timer_handle=257)
        with self.assertRaisesRegex(ValueError, "Duplicate timer expiry"):
            read_events(encode_events(start + [expiry, dict(expiry, sequence="3")]))
        for handle in (0, 33, 257, 288):
            log = start[:1] + [event("activate", 1, **q), dict(expiry, timer_handle=str(handle))]
            if handle in (0, 33):
                with self.assertRaisesRegex(ValueError, "slot"):
                    read_events(encode_events(log))
            else:
                session = next(iter(read_events(encode_events(log)).values()))
                self.assertEqual(session.queries["q"]["timer_expiry"]["handle"], handle)

    def test_copy_header_without_timer_fields_remains_compatible(self):
        query = dict(request_id="r", query_id="q")
        rows = [event("submit", 0, request_id="r", preset_mm=2000), event("activate", 1, **query),
                event("copy", 2, **query, copied_bytes=4, upper_count=4, reply_hex="66004700")]
        stream = StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=COPY_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        old = read_events(stream.getvalue().encode())
        self.assertEqual(old, read_events(encode_events(rows)))
        self.assertEqual(next(iter(old.values())).queries["q"]["pulse"], 102)

    def test_timer_observations_require_valid_fields_and_query_identity(self):
        query = dict(request_id="r", query_id="q")
        start = [event("submit", 0, request_id="r", preset_mm=2000), event("activate", 1, **query)]
        for value in ("-1", "65536", "0x101", "1.0", "True"):
            for kind in ("activate", "timer_cancel"):
                base = start[:1] if kind == "activate" else start
                with self.subTest(value=value, kind=kind), self.assertRaisesRegex(ValueError, "timer_handle|Timer"):
                    read_events(encode_events(base + [event(kind, 2, **query, timer_handle=value)]))
        for bad in (event("timer_cancel", 2, **query),
                    event("timer_cancel", 2, request_id="r", query_id="unknown", timer_handle=257),
                    event("callback", 2, **query, status=0, timer_handle=257),
                    event("cancel", 2, request_id="r", timer_handle=257)):
            with self.assertRaisesRegex(ValueError, "Event row"):
                read_events(encode_events(start + [bad]))

    def test_timer_snapshots_preserve_identity_across_reuse_and_late_cancellation(self):
        old, new = (dict(request_id="r", query_id=q) for q in ("old", "new"))
        log = [event("submit", 0, request_id="r", preset_mm=2000),
               event("activate", 1, **old, timer_handle=257),
               event("timer_cancel", 2, **old, timer_handle=257),
               event("activate", 3, **new, timer_handle=257),
               event("timer_cancel", 4, **old, timer_handle=513),
               event("timer_cancel", 5, **new, timer_handle=77),
               event("shot", 6, **new, shot="s"),
               event("timer_cancel", 7, **new, timer_handle=257)]
        session = next(iter(read_events(encode_events(log)).values()))
        row = dict.fromkeys(TRACE, "")
        row["shot"] = "s"
        self.assertIsNone(match_exposure(session, row, 2000))
        fields = {k: int(row[k]) for k in TRACE[2:] if row[k]}
        issue = trace_issue(row, fields)
        self.assertEqual(issue, "incomplete_trace")
        report = event_report(row, fields, issue)
        prior, current = report["query_history"]
        before = prior["at_replacement"]["timer"]["cancellations"]
        self.assertEqual([c["sequence"] for c in before], [2])
        self.assertEqual([c["sequence"] for c in prior["timer"]["cancellations"]], [2, 4])
        self.assertEqual(current["timer"], report["timer"])
        self.assertEqual(current["timer"]["registration"], prior["timer"]["registration"])
        cancel, = current["timer"]["cancellations"]
        self.assertEqual(cancel["sequence"], 5)
        self.assertFalse(cancel["same_handle"])
        self.assertFalse(cancel["slot_in_range"])

    def test_copy_details_reject_malformed_values_and_unrelated_events(self):
        start = [event("submit", 0, request_id="r", preset_mm=2000),
                 event("activate", 1, request_id="r", query_id="q")]
        copy = event("copy", 2, request_id="r", query_id="q", copied_bytes=4)
        for bad in (dict(copy, reply_hex="0x7d024883"), dict(copy, reply_hex="7d0248"),
                    dict(copy, reply_hex="7d02 883"), dict(copy, reply_hex="gg024883"),
                    dict(copy, upper_count="65536"), dict(copy, upper_count="-1"),
                    event("stop", 2, request_id="r", upper_count=4)):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "Event row"):
                read_events(encode_events(start + [bad]))

    def test_descriptor_reads_require_a_query_and_an_unsigned_slot_value(self):
        start = [event("submit", 0, request_id="r", preset_mm=2000),
                 event("activate", 1, request_id="r", query_id="q")]
        read = event("descriptor", 2, request_id="r", query_id="q", pulse=0)
        for change in (dict(pulse=""), dict(pulse="-1"), dict(pulse="65536"),
                       dict(query_id="missing"), dict(copied_bytes="4"),
                       dict(upper_count="4"), dict(reply_hex="66004902")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "Event row"):
                read_events(encode_events(start + [dict(read, **change)]))
        sessions = read_events(encode_events(start + [read, dict(read, sequence="3", pulse="65535")]))
        query = next(iter(sessions.values())).queries["q"]
        self.assertEqual([x["pulse"] for x in query["descriptor_reads"]], [0, 65535])
        self.assertNotIn("pulse", query)
        self.assertNotIn("copy_seq", query)

    def test_descriptor_reads_stay_with_their_query_and_freeze_at_exposure(self):
        old = dict(request_id="r", query_id="old")
        new = dict(request_id="r", query_id="new")
        events = [event("submit", 0, request_id="r", preset_mm=2000),
                  event("activate", 1, **old), event("activate", 2, **new),
                  event("descriptor", 3, **new, pulse=102),
                  event("descriptor", 4, **old, pulse=100),
                  event("shot", 5, **new, shot="s"),
                  event("descriptor", 6, **new, pulse=104)]
        session = next(iter(read_events(encode_events(events)).values()))
        snapshot, issue = session.shots["s"]
        self.assertIsNone(issue)
        self.assertEqual(snapshot["descriptor_reads"], (dict(sequence=3, pulse=102),))
        self.assertNotIn("pulse", snapshot)
        self.assertEqual([r["pulse"] for r in session.queries["new"]["descriptor_reads"]], [102, 104])
        self.assertEqual(session.queries["old"]["descriptor_reads"], [dict(sequence=4, pulse=100)])

    def test_query_history_freezes_in_activation_order_and_is_local_to_the_attempt(self):
        def q(kind, n, query, **fields):
            return event(kind, n, request_id="r", query_id=query, **fields)

        log = [event("submit", 0, request_id="other", preset_mm=2000),
               event("activate", 1, request_id="other", query_id="unrelated"),
               event("submit", 2, request_id="r", preset_mm=2000),
               event("a3", 3, request_id="r", status=0), event("stop", 4, request_id="r"),
               q("activate", 5, "old"), q("copy", 6, "old", copied_bytes=4, pulse=100),
               q("activate", 7, "middle"), q("copy", 8, "middle", copied_bytes=4, pulse=101),
               q("callback", 9, "middle", status=0), q("descriptor", 10, "middle", pulse=102),
               q("activate", 11, "last"), q("callback", 12, "old", status=0),
               q("descriptor", 13, "middle", pulse=110), q("descriptor", 14, "old", pulse=111),
               q("shot", 15, "last", shot="s"), q("copy", 16, "last", copied_bytes=4, pulse=102),
               q("callback", 17, "last", status=0), q("descriptor", 18, "old", pulse=112),
               q("activate", 19, "future")]
        session = next(iter(read_events(encode_events(log)).values()))
        row = dict.fromkeys(TRACE, "")
        row["shot"] = "s"
        self.assertIsNone(match_exposure(session, row, 2000))
        fields = {k: int(row[k]) for k in TRACE[2:] if row[k]}
        issue = trace_issue(row, fields)
        self.assertEqual(issue, "incomplete_trace")
        history = event_report(row, fields, issue)["query_history"]
        self.assertEqual([q["query_id"] for q in history], ["old", "middle", "last"])
        old, middle, last = history
        self.assertEqual((old["superseded_seq"], old["callback_seq"]), (7, 12))
        self.assertEqual(old["descriptor_reads"], [dict(sequence=14, pulse=111)])
        self.assertNotIn("descriptor_comparison", old)
        self.assertEqual(middle["superseded_seq"], 11)
        self.assertEqual(middle["descriptor_comparison"],
                         dict(samples=1, max_abs_pulse_delta=1, first_mismatch_seq=10))
        self.assertEqual(len(middle["descriptor_reads"]), 2)
        self.assertEqual(last, dict(query_id="last", query_seq=11, recorded_pulse=None))

    def test_replacement_snapshot_excludes_late_evidence_in_every_event_order(self):
        old = dict(request_id="r", query_id="old")
        new = dict(request_id="r", query_id="new")
        base = [event("submit", 0, request_id="r", preset_mm=2000),
                event("a3", 1, request_id="r", status=0), event("stop", 2, request_id="r"),
                event("activate", 3, **old)]
        steps = [event("copy", 0, **old, copied_bytes=4, pulse=102),
                 event("enqueue", 0, **old, status=1), event("enqueue", 0, **old, status=0),
                 event("callback", 0, **old, status=0), event("activate", 0, **new)]
        for order in permutations(range(len(steps))):
            seq = {key: n for n, key in enumerate(order, 4)}
            log = base + [dict(steps[k], sequence=str(seq[k])) for k in order]
            log.append(event("shot", 9, **new, shot="s"))
            session = next(iter(read_events(encode_events(log)).values()))
            row = dict.fromkeys(TRACE, "")
            row["shot"] = "s"
            self.assertIsNone(match_exposure(session, row, 2000))
            fields = {k: int(row[k]) for k in TRACE[2:] if row[k]}
            issue = trace_issue(row, fields)
            self.assertEqual(issue, "incomplete_trace")
            prior, current = event_report(row, fields, issue)["query_history"]
            state = prior["at_replacement"]
            self.assertNotIn("at_replacement", current)
            self.assertEqual(state["callback_observed"], seq[3] < seq[4])
            self.assertEqual(state.get("copied_bytes"), 4 if seq[0] < seq[4] else None)
            self.assertEqual("queue_summary" in state, min(seq[1], seq[2]) < seq[4])
            if "queue_summary" in state:
                end = min(seq[3], seq[4])
                self.assertEqual(state["queue_summary"]["accepted"], int(seq[0] < seq[2] < end))
                self.assertEqual(state["queue_summary"]["rejected"], int(seq[0] < seq[1] < end))
            self.assertEqual(prior["queue_summary"]["accepted"], int(seq[0] < seq[2] < seq[3]))
            self.assertEqual(prior["queue_summary"]["rejected"], int(seq[0] < seq[1] < seq[3]))

    def test_late_old_query_events_never_supply_or_erase_replacement_evidence(self):
        counts = Counter()
        old = dict(request_id="r", query_id="old")
        new = dict(request_id="r", query_id="new")
        start = [event("submit", 0, request_id="r", preset_mm=2000),
                 event("a3", 1, request_id="r", status=0), event("stop", 2, request_id="r"),
                 event("activate", 3, **old)]
        for slots, previous, copied, status, pulse in product(
                combinations(range(4, 12), 3), (0, 4), (0, 4), (0, 1), (102, 103)):
            other = [n for n in range(4, 12) if n not in slots]
            old_events = [event("copy", slots[0], **old, copied_bytes=previous, reply_hex="66004700"),
                          event("callback", slots[1], **old, status=0),
                          event("descriptor", slots[2], **old, pulse=101)]
            new_events = [event("activate", other[0], **new),
                          event("copy", other[1], **new, copied_bytes=copied, reply_hex="66004700"),
                          event("callback", other[2], **new, status=status),
                          event("descriptor", other[3], **new, pulse=pulse),
                          event("shot", other[4], **new, shot="s")]
            session = SessionEvents()
            for entry in start + sorted(old_events + new_events, key=lambda x: int(x["sequence"])):
                session.record(entry)
            row = dict.fromkeys(TRACE, "")
            row["shot"] = "s"
            mismatch = match_exposure(session, row, 2000)
            fields = {k: int(row[k]) for k in TRACE[2:] if row[k]}
            issue = mismatch or trace_issue(row, fields)
            self.assertEqual(issue is None, copied == 4 and status == 0 and pulse == 102)
            prior, current = event_report(row, fields, issue)["query_history"]
            self.assertEqual(prior["superseded_seq"], other[0])
            self.assertEqual(current["recorded_pulse"], 102 if copied else None)
            self.assertEqual(current["descriptor_reads"], [dict(sequence=other[3], pulse=pulse)])
            for seq, key in zip(slots, ("copy_seq", "callback_seq", "descriptor_reads")):
                self.assertEqual(key in prior, seq < other[4])
            counts[issue] += 1
        self.assertEqual(counts, {"unconfirmed_copy": 448, "transfer_failed": 224,
                                  "descriptor_mismatch": 112, None: 112})

    def test_all_sampling_subsets_of_the_native_pulse_histories(self):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        query = dict(request_id="r", query_id="q")
        counts = Counter()
        for case in report["d1_lv_history"]:
            transfer = case["d1"]["transfer"]
            start = [event("submit", 0, request_id="r", preset_mm=2000),
                     event("a3", 1, request_id="r", status=0),
                     event("stop", 2, request_id="r"),
                     event("activate", 3, **query),
                     event("copy", 4, **query, copied_bytes=transfer["copied"],
                           reply_hex=transfer["buffer"], upper_count=transfer["upper_count"]),
                     event("callback", 5, **query, status=transfer["status"])]
            updates = case["updates"]
            changed = {i for i, step in enumerate(updates) if step["pulse"] != case["d1"]["pulse"]}
            for mask in range(16):
                indices = [i for i in range(4) if mask & (1 << i)]
                reads = [event("descriptor", 6 + i, **query, pulse=updates[i]["pulse"]) for i in indices]
                log = start + reads + [event("shot", 10, **query, shot="s")]
                session = next(iter(read_events(encode_events(log)).values()))
                row = dict.fromkeys(TRACE, "")
                row["shot"] = "s"
                self.assertIsNone(match_exposure(session, row, 2000))
                fields = {k: int(row[k]) for k in TRACE[2:]}
                self.assertEqual(fields["pulse"], 102)
                seen = bool(changed.intersection(indices))
                self.assertEqual(trace_issue(row, fields), "descriptor_mismatch" if seen else None)
                counts["detected" if seen else "missed" if changed else "constant"] += 1
        self.assertEqual(counts, {"detected": 240, "missed": 112, "constant": 16})

    def test_verified_slot_writes_follow_the_session_and_freeze_at_exposure(self):
        old = dict(request_id="old", query_id="first")
        new = dict(request_id="new", query_id="last")
        log = [event("submit", 0, request_id="old", preset_mm=2000),
               event("activate", 1, **old), event("slot_write", 2, **old, pulse=103),
               event("submit", 3, request_id="new", preset_mm=2000),
               event("a3", 4, request_id="new", status=0), event("stop", 5, request_id="new"),
               event("activate", 6, **new), event("copy", 7, **new, copied_bytes=4, pulse=102),
               event("slot_write", 8, **new, pulse=102), event("callback", 9, **new, status=0),
               event("slot_write", 10, **old, pulse=101), event("slot_write", 11, **new, pulse=102),
               event("shot", 12, **new, shot="s"), event("slot_write", 13, **old, pulse=100)]
        session = next(iter(read_events(encode_events(log)).values()))
        row = dict.fromkeys(TRACE, "")
        row["shot"] = "s"
        self.assertIsNone(match_exposure(session, row, 2000))
        fields = {k: int(row[k]) for k in TRACE[2:]}
        issue = trace_issue(row, fields)
        self.assertEqual(issue, "slot_write_mismatch")
        events = event_report(row, fields, issue)
        self.assertEqual([w["sequence"] for w in events["slot_writes"]], [8, 10, 11])
        self.assertEqual(events["slot_writes"][1]["request_id"], "old")
        self.assertEqual(events["slot_write_comparison"],
                         dict(samples=2, max_abs_pulse_delta=1, first_mismatch_seq=10))
        self.assertNotIn("query_history", events)
        for change in (dict(pulse="65536"), dict(pulse="-1"), dict(request_id="new"),
                       dict(copied_bytes="4"), dict(reply_hex="66004700"), dict(session="other")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "Event row"):
                read_events(encode_events(log[:10] + [dict(log[10], **change)]))

    def test_enqueue_evidence_is_frozen_at_exposure_and_requires_ordered_acceptance(self):
        query = dict(request_id="r", query_id="q")
        base = [event("submit", 0, request_id="r", preset_mm=2000),
                event("a3", 1, request_id="r", status=0), event("stop", 2, request_id="r"),
                event("activate", 3, **query), event("copy", 5, **query, copied_bytes=4, pulse=102),
                event("shot", 10, **query, shot="s")]
        for attempts, callback, expected in (
                ([(4, 0)], True, "unverified_order"),
                ([(6, 0)], False, "incomplete_trace"),
                ([(6, 1)], False, "queue_full"),
                ([(6, 1), (7, 0)], True, None),
                ([(6, 1), (9, 0)], True, "queue_conflict"),
                ([(6, 1), (11, 0)], True, "queue_conflict"),
                ([(6, 0), (9, 1)], True, None)):
            additions = [event("enqueue", seq, **query, status=status) for seq, status in attempts]
            if callback:
                additions.append(event("callback", 8, **query, status=0))
            log = sorted(base + additions, key=lambda x: int(x["sequence"]))
            session = next(iter(read_events(encode_events(log)).values()))
            row = dict.fromkeys(TRACE, "")
            row["shot"] = "s"
            self.assertIsNone(match_exposure(session, row, 2000))
            fields = {k: int(row[k]) for k in TRACE[2:] if row[k]}
            self.assertEqual(trace_issue(row, fields), expected)
            self.assertEqual([(a["sequence"], a["status"]) for a in row["enqueues"]],
                             [item for item in attempts if item[0] < 10])
            summary = event_report(row, fields, expected)["queue_summary"]
            eligible = [(s, status) for s, status in attempts if 5 < s < (8 if callback else 10)]
            self.assertEqual(summary["accepted"], sum(status == 0 for _, status in eligible))
            self.assertEqual(summary["rejected"], sum(status for _, status in eligible))
            self.assertEqual(summary["first_accepted_seq"], next((s for s, v in eligible if v == 0), None))
        for status in ("", "2", "-1", "0x0", "True"):
            bad = event("enqueue", 6, **query, status=status)
            with self.subTest(status=status), self.assertRaisesRegex(ValueError, "Event row"):
                read_events(encode_events(base[:-1] + [bad]))

    def test_later_callbacks_are_frozen_per_query_and_do_not_reopen_the_queue_window(self):
        old = dict(request_id="r", query_id="old")
        new = dict(request_id="r", query_id="new")
        log = [event("submit", 0, request_id="r", preset_mm=2000),
               event("a3", 1, request_id="r", status=0), event("stop", 2, request_id="r"),
               event("activate", 3, **old), event("enqueue", 4, **old, status=0),
               event("callback", 5, **old, status=1),
               event("activate", 6, **new), event("copy", 7, **new, copied_bytes=4, pulse=102),
               event("enqueue", 8, **new, status=1), event("callback", 9, **new, status=0),
               event("enqueue", 10, **new, status=0), event("callback", 11, **new, status=0),
               event("callback", 12, **old, status=0), event("shot", 13, **new, shot="s"),
               event("callback", 14, **new, status=1), event("callback", 15, **old, status=1)]
        session = next(iter(read_events(encode_events(log)).values()))
        row = dict.fromkeys(TRACE, "")
        row["shot"] = "s"
        self.assertIsNone(match_exposure(session, row, 2000))
        fields = {k: int(row[k]) for k in TRACE[2:] if row[k]}
        issue = trace_issue(row, fields)
        self.assertEqual(issue, "queue_conflict")
        report = event_report(row, fields, issue)
        prior, current = report["query_history"]
        self.assertEqual(prior["queue_issue"], "incomplete_trace")
        self.assertEqual(prior["queue_summary"]["accepted"], 0)
        self.assertEqual(prior["query_status"], 1)
        self.assertEqual(prior["later_callbacks"], [dict(sequence=12, status=0)])
        self.assertEqual(current["queue_issue"], issue)
        self.assertEqual(report["callback_seq"], 9)
        self.assertEqual(report["later_callbacks"], [dict(sequence=11, status=0)])
        self.assertEqual(report["queue_summary"], dict(accepted=0, rejected=1, first_accepted_seq=None,
                                                      rejected_before_first_acceptance=False,
                                                      duplicate_acceptances=0))
        for key in ("enqueues", "later_callbacks", "queue_summary"):
            self.assertEqual(report[key], current[key])

    def test_only_a_complete_pre_exposure_sequence_qualifies(self):
        count = accepted = 0
        for order in permutations(("a3", "stop", "activate", "copy", "callback", "shot")):
            if any(order.index(k) < order.index("activate") for k in ("copy", "callback", "shot")):
                continue
            for a3, query, copied in product((0, 1), (0, 1), (0, 4)):
                session = SessionEvents()
                session.record(event("submit", 0, request_id="r", preset_mm=2000))
                payloads = {
                    "a3": dict(status=a3), "stop": {}, "activate": dict(query_id="q"),
                    "copy": dict(query_id="q", copied_bytes=copied, pulse=100),
                    "callback": dict(query_id="q", status=query), "shot": dict(query_id="q", shot="s"),
                }
                for n, kind in enumerate(order, 1):
                    session.record(event(kind, n, request_id="r", **payloads[kind]))
                row = dict.fromkeys(TRACE, "")
                row["shot"] = "s"
                self.assertIsNone(match_exposure(session, row, 2000))
                fields = {k: int(row[k]) for k in TRACE[2:] if row[k]}
                valid = trace_issue(row, fields) is None
                expected = (order == ("a3", "stop", "activate", "copy", "callback", "shot")
                            and a3 == query == 0 and copied == 4)
                self.assertEqual(expected, valid, (order, a3, query, copied))
                count += 1
                accepted += valid
        self.assertEqual((1440, 1), (count, accepted))


if __name__ == "__main__":
    unittest.main()
