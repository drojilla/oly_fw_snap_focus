"""Cross-check saved 3101 probes without a stock image or a simulator process."""

from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))

import check_focus_callbacks as callbacks
from check_focus_native import check_unmodeled_access
from check_focus_status import checked, evidence
from check_focus_transport import check_feedback


RING = 0x04060053
PAIRS = ((0x7FFF, 0x8000, RING), (0xFFFF, 0, None), (0xFFFE, 0, RING))
EDGES = {(first, last): event for left, right, event in PAIRS
         for first, last in ((left, right), (right, left))}


class ProbePredictions(unittest.TestCase):
    def test_preimage_audit_counts_unique_bytes_and_exclusive_ends(self):
        from audit_focus_windows import uncovered

        requests = [(9, 15), (3, 10), (4, 8), (16, 20), (20, 23), (3, 10)]
        pins = [(7, 9), (0, 4), (6, 8), (12, 14), (22, 24), (15, 16)]
        self.assertEqual(uncovered(requests, pins), [(4, 6), (9, 12), (14, 15), (16, 22)])
        self.assertEqual(uncovered(requests, [(0, 23)]), [])
        self.assertEqual(uncovered(requests, []), [(3, 15), (16, 23)])
        with self.assertRaises(ValueError):
            uncovered([(4, 4)], pins)

    def test_preimage_audit_requires_the_entire_supplement(self):
        from audit_focus_windows import require_supplement

        for missing in ("probe.py", "test_evidence.py", "evidence.json"):
            with (self.subTest(missing=missing), patch.object(Path, "is_file", lambda p: p.name != missing),
                  self.assertRaisesRegex(FileNotFoundError, missing)):
                require_supplement(HERE / "deferred_switches")

    def test_display_label_alone_cannot_validate_the_wrong_stop(self):
        import check_focus_display as display
        result = dict(registers=dict(pc=0x60B96F12, a1=0x60DA13E5), inputs={}, engine_sha256="fixture")
        with (patch.object(display, "checked", return_value=result),
              patch.object(display, "image_region"), patch.object(display, "label", return_value="evf display on"),
              self.assertRaises(AssertionError)):
            display.display_branch(6, 0x60DA13E5, "evf display on")

    def test_signed_halfwords_before_subtraction(self):
        for pair, event in EDGES.items():
            self.assertEqual(callbacks.ring_event(*pair), event)
        for previous in (0, 1, 0x7FFE, 0x7FFF, 0x8000, 0x8001, 0xFFFE, 0xFFFF):
            for delta in (-2, -1, 0, 1, 2):
                current = (previous + delta) & 0xFFFF
                signed = [int.from_bytes(x.to_bytes(2, "little"), "little", signed=True)
                          for x in (previous, current)]
                expected = RING if abs(signed[0] - signed[1]) > 1 else None
                self.assertEqual(callbacks.ring_event(previous, current), expected)

    def test_feedback_requires_four_copied_bytes_even_when_both_pulses_fit(self):
        for pulse, count in product((100, 102), range(6)):
            with self.subTest(pulse=pulse, copied=count):
                row = {"irq": {"copied": count}, "queue": {"callback_status": 0}}
                self.assertEqual(check_feedback(row, pulse), {
                    "no_stop": "pending", "synthetic_stop": "ready" if count == 4 else "pending",
                })

    def test_stop_reason_and_engine_are_part_of_the_observation(self):
        for status, pc in (("limit", 1), ("returned", 2), ("breakpoint", 1)):
            run = dict(status=status, fault=None, registers=dict(pc=pc))
            with patch("check_focus_status.execute", return_value=run), self.assertRaises(AssertionError):
                checked([], {}, 1, breakpoints=(2,))
        with self.assertRaises(AssertionError):
            evidence(dict(inputs={}, engine_sha256="a"), dict(inputs={}, engine_sha256="b"))

    def test_mmio_fault_width_and_both_pcs_must_match(self):
        for pc, size in ((1, 2), (2, 4)):
            run = dict(status="memory_fault", registers={"pc": 1}, engine_sha256="a", inputs={},
                       fault=dict(pc=pc, size=size, address=3, access="write"))
            with self.assertRaises(AssertionError):
                check_unmodeled_access(run, 1, 3, "write", 4)

    def test_timer_service_rejects_bad_cancellation_and_missing_exhaustion_log(self):
        from check_focus_timers import SLOTS, STRIDE, TimerTable
        timers = TimerTable(bytes(SLOTS * STRIDE), 0, occupied=SLOTS)
        timers.calls.append(dict(logs=163, diagnostic=None))
        with patch.object(timers, "run", return_value={"registers": {"d0": 0}}):
            with self.assertRaises(AssertionError):
                timers.register(None, {})
        with patch.object(timers, "run", return_value={"registers": {"d0": 1}}):
            with self.assertRaises(AssertionError):
                timers.cancel(None, {"d1": 77})


class ProbeRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((HERE / "focus-native-results.json").read_bytes())

    def test_phase4_arguments_match_checklist_and_both_preset_runs(self):
        raw = (HERE / "phase4-arguments.json").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),
                         "51df4a2935d4cb863521968524f5dca5050a2d522d14a9027f28bfe2c3c4da02")
        report = json.loads(raw)
        main = json.loads((HERE / "firmware-decode-manifest.json").read_bytes())["blocks"][0]
        self.assertEqual(report["firmware_sha256"], main["decoded_sha256"])
        moves = (HERE / "physical/PHASE4-LUMIX-FIRST-MOVES.md").read_text()
        rows = report["lens_focus_arguments"]
        self.assertEqual([r["decoded_value"] for r in rows], [1000, 3000, 500, 5000])
        for row in rows:
            mm, field = row["decoded_value"], row["encoded"]
            self.assertEqual((row["command"], row["decoded_command"], row["value"], field),
                             ("0003", 3, f"{mm:08X}", mm // 5))
            self.assertIn(f"`lens focus 0003 {mm:08X}` | `{field:04X}`", moves)
            presets = [p for p in self.rows["a3_presets"] if p["mm"] == mm]
            self.assertEqual([p["register_bytes"] for p in presets],
                             [prefix + "a3" + field.to_bytes(2, "little").hex() for prefix in ("b0", "b1")])
            for preset in presets:
                inputs = json.dumps(preset["inputs"][:2], sort_keys=True, separators=(",", ":"))
                self.assertEqual(sha256(inputs.encode()).hexdigest(), row["inputs_sha256"])
                self.assertEqual(preset["engine_sha256"], row["engine_sha256"])

    def test_preset_fields_and_both_packet_prefixes(self):
        fields = [(300, 0x003C), (500, 0x0064), (1000, 0x00C8), (2000, 0x0190),
                  (3000, 0x0258), (5000, 0x03E8), (None, 0xFFFF)]
        self.assertEqual([(r["value"], r["encoded"]) for r in self.rows["encoding"][:7]],
                         fields[:-1] + [(-1, 0xFFFF)])
        self.assertEqual([(r["mm"], r["register_bytes"]) for r in self.rows["a3_presets"]],
                         [(mm, prefix + "a3" + field.to_bytes(2, "little").hex())
                          for mm, field in fields for prefix in ("b0", "b1")])

    def test_display_selectors_and_diagnostic_order(self):
        selectors = self.rows["display_selection"]
        self.assertEqual([(r["selector"], r["destination"]) for r in selectors],
                         [(6, "0x60b96eeb"), (5, "0x60b96f12")])
        records = self.rows["live_view_records"]
        self.assertEqual(len(records), 4)
        for row in records:
            self.assertEqual(row["diagnostics"], {
                "count": 24, "first": "0x60f80052",
                "order_sha256": "5fdd58836f2be29a15be1fee1d00b0611ce13f7c993cd9be28b8f9d48512b12b",
            })

    def test_ring_windows_agree_on_both_sides_of_each_boundary(self):
        short = {(r["previous"], r["current"]): r for r in self.rows["ring_delta"]
                 if not r["inhibited"]}
        long = {(r["previous"], r["current"]): r for r in self.rows["d1_ring_boundaries"]}
        self.assertEqual(long.keys(), EDGES.keys())
        for pair, event in EDGES.items():
            for rows, quiet in ((short, "0x601636db"), (long, "0x6015d523")):
                self.assertEqual(rows[pair]["event"], event)
                self.assertEqual(rows[pair]["destination"], "0x6015e0e5" if event else quiet)
            self.assertEqual(int.from_bytes(bytes.fromhex(long[pair]["source"]["reply"])[:2],
                                            "little"), pair[1])

    def test_gate_arguments_and_captured_selection(self):
        gates = []
        for row in self.rows["ring_controls"]:
            setup = row["setup"]
            if "gate" in setup:
                gates.append((setup["argument"], setup["gate"]))
            if "second" in row:
                first, second = row["first"], row["second"]
                self.assertEqual(first["next_selected"], first["selected"])
                self.assertEqual(second["selected"], first["next_selected"])
                self.assertEqual(second["previous"], first["next_baseline"])
        self.assertCountEqual(gates, [(0, 1), (1, 2), (1, 2)])

    def test_history_distance_survives_each_observation(self):
        histories = self.rows["d1_lv_history"]
        observations = [histories[0]["d1"], *(s for row in histories for s in row["updates"])]
        self.assertEqual([row["distance"] for row in observations], [2000] * 93)

    def test_upper_nibble_cannot_change_the_context_decision(self):
        rows = [r for r in self.rows["lv_stop_decisions"] if r["state"] == 2 and r["present"]]
        self.assertCountEqual([r["code"] for r in rows],
                              [(n << 12) | low for n, low in product(range(16), (0x500, 0x600))])
        for r in rows:
            expected = "0x6046dda9" if r["code"] % 4096 == 0x500 else "0x6046dd22"
            self.assertEqual(r["destinations"], ["0x6046d6de", expected])
        forced = [r for r in self.rows["lv_stop_decisions"] if r["state"] == 0x102]
        self.assertTrue(any(r["code"] == 0x600 and r["destinations"][1] == "0x6046dda9"
                            for r in forced))

    def test_invalid_reply_retains_prior_slots_unless_explicitly_overwritten(self):
        parsed = [r for r in self.rows["lv_stop_decisions"] if r["valid"] == 0]
        self.assertEqual([r["slots"] for r in parsed], [[0x7654, 0x3456]] * 2)
        forced, = self.rows["forced_stop_slots"]
        self.assertEqual(forced["slots"], [0x8000, 0x8000])
        self.assertEqual(forced["prior_slots"], parsed[-1]["slots"])
        self.assertNotEqual(forced["inputs_sha256"], parsed[-1]["inputs_sha256"])
        for row in [*parsed, forced]:
            self.assertEqual((row["state"], row["valid"], row["return_values"]), (0, 0, [0, 0]))

    def test_same_bytes_with_and_without_a_copy(self):
        controls = self.rows["d1_copy_controls"]
        self.assertCountEqual([(r["stop"]["slots"][0], r["irq"]["copied"]) for r in controls],
                              product((100, 102), (0, 4)))
        for r in controls:
            pulse = r["stop"]["slots"][0]
            self.assertEqual(r["previous"], r["offered"])
            self.assertEqual(bytes.fromhex(r["offered"]), bytes([pulse, 0, 0x47, 0x81]))
            self.assertEqual((r["stop"]["state"], r["stop"]["return_values"]), (0x181, [0, 0]))
            self.assertEqual((r["notification"]["upper_count"], r["queue"]["callback_status"]), (4, 0))
            self.assertEqual(r["model"], {"no_stop": "pending", "synthetic_stop":
                                          "ready" if r["irq"]["copied"] == 4 else "pending"})
        for pulse in (100, 102):
            a, b = [r for r in controls if r["stop"]["slots"][0] == pulse]
            for field in ("activation", "parser", "stop", "previous", "offered"):
                self.assertEqual(a[field], b[field])
            # The IRQ leaves different stack and loop-register inputs to the
            # notification and producer. Compare all their reported outputs.
            for field in ("queue", "notification"):
                left, right = dict(a[field]), dict(b[field])
                self.assertNotEqual(left.pop("inputs_sha256"), right.pop("inputs_sha256"))
                self.assertEqual(left, right)

    def test_af_setters_start_opposite_and_supply_the_captured_level(self):
        replies = self.rows["ad_replies"]
        self.assertCountEqual([row["raw_flag"] for row in replies], (0, 1, 128, 129))
        for row in replies:
            bit = row["raw_flag"] & 1
            self.assertEqual((row["selector"], row["af_before"], row["forwarded_bit"],
                              row["af_level"], row["destination"]),
                             (0x1002, bit ^ 1, bit, bit, "0x60172925"))
        rows = [r for r in self.rows["af_switch_updates"] if r["d1_byte"] is not None]
        self.assertEqual(len(rows), 8)
        for row in rows:
            source = row["source"]
            self.assertEqual((source["af_before"], source["af_level"]),
                             (row["previous"] ^ 1, row["previous"]))
            self.assertEqual(row["previous"], row["d1_byte"] & 1)

    def test_level_changes_are_independent_of_queue_slot_for_both_workers(self):
        rows = self.rows["switch_deliveries"]
        self.assertEqual(sum(r["service_result"] for r in rows), 4)
        workers = [r for r in rows if not r["service_result"]]
        events = (("0x2001516", 1), ("0x2011516", 0), ("0x2021519", 0), ("0x2021519", 1))
        self.assertCountEqual([(r["event"], r["initial"], r["slot"], r["level_at_delivery"])
                               for r in workers],
                              [(*case, slot, level) for case, slot, level in product(events, (0, 31), (0, 1))])
        for (event, initial), slot in product(events, (0, 31)):
            pair = [r for r in workers if (r["event"], r["initial"], r["slot"]) == (event, initial, slot)]
            zero, one = sorted(pair, key=lambda r: r["level_at_delivery"])
            self.assertEqual(zero["producer_sha256"], one["producer_sha256"])
            self.assertEqual(zero["worker_fixed_sha256"], one["worker_fixed_sha256"])
            self.assertNotEqual(zero["inputs_sha256"], one["inputs_sha256"])
            if event == "0x2021519":
                self.assertEqual((zero["argument"], one["argument"]), (1, 0))
            else:
                self.assertEqual((zero["event_at_delivery"], one["event_at_delivery"]),
                                 ("0x2011516", "0x2001516"))

    def test_isolated_conversion_is_separate_from_preloaded_completion(self):
        rows = self.rows["irq_error_conversion"]
        bits = (1, 2, 0x100, 0x1000)
        expected = {(extra | sum(bit for i, bit in enumerate(bits) if code & (1 << i)), code)
                    for extra, code in product((0, 0x100004), range(16))}
        self.assertCountEqual([(r["status"], r["result"]) for r in rows], expected)
        for row in rows:
            self.assertEqual((row["entry"], row["stop"]), ("0x6017d0ba", "0x6017d0e0"))
            self.assertEqual((row["d2"], row["d3"]), (0, row["status"]))
        for status, register in ((0x100000, 0), (0x100001, 1)):
            pairs = [(r["preloaded"], r["completion_code"]) for r in self.rows["d1_completion_dispatch"]
                     if (r["status"], r["controller_state"]) == (status, register)]
            self.assertCountEqual(pairs, [(0, 0), (1, 1)])
        self.assertEqual([(r["pc"], r["address"], r["size"]) for r in self.rows["irq_error_boundaries"]],
                         [("0x6017d4cd", "0x9bb00034", 4)] * 2)

    def test_receive_gate_stops_at_the_specific_disposition(self):
        expected = ["0x6017d0fc", "0x6017d0fc", "0x6017dd81",
                    "0x6017d111", "0x6017dd81", "0x6017dd81"]
        self.assertEqual([r["destination"] for r in self.rows["d1_receive_gate"]], expected)

    def test_a3_retry_status_captured_at_callback_entry(self):
        lengths = []
        for record in self.rows["a3_retries"]:
            steps = record["steps"]
            lengths.append(len(steps))
            self.assertEqual(record["attempted_errors"], len(steps))
            for step in steps:
                self.assertEqual(step["callback"], "0x60172799")
                expected = {None: 0x650A, 1: 0x6C21, 0x6CF0: 0x6CF0}[step["transport_input"]]
                self.assertEqual(step["status"], expected)
        self.assertCountEqual(lengths, [1, 2, 3, 3, 1, 1] * 2)

    def test_diagnostic_label_pointers_and_bounded_fields(self):
        dump, = self.rows["lens_dump_fields"]
        self.assertEqual(dump["labels"], dict(state="0x601bade1", zm_enc="0x601badf5",
                                             fc_enc="0x601bae09", obj_dst="0x601bae1d",
                                             state_time="0x601baecf", status_private="0x601baee3"))
        self.assertEqual(dump["mapped_bytes"], dict(state=4, zm_enc=1, fc_enc=1, obj_dst=4,
                                                   state_time=4, status_private=4))

    def test_timer_table_observation_requires_both_mappings(self):
        for group, expected in (("d1_timer_expiry", "unchanged"),
                                ("d1_timer_cross_cpu", "unmapped"), ("d1_timer_cpu2", "unmapped")):
            boundaries = [r["boundary"] for r in self.rows[group] if "boundary" in r]
            self.assertTrue(boundaries)
            for row in boundaries:
                self.assertEqual(row["timer_table"], expected)

    def test_stop_callers_use_different_sources_and_the_saved_marker_is_live(self):
        callers = self.rows["stop_callers"]
        self.assertEqual([(r["a2"], r["sp_plus_8"], r["service_context"]) for r in callers],
                         [(0x18001000, 0, 0x18001000), (0, 0x18001000, 0x18001000)])
        self.assertEqual([r["destination"] for r in callers], ["0x6046d9b0", "0x6046deca"])
        markers = self.rows["stop_saved_marker"]
        self.assertEqual([(r["lens_marker"], r["saved"], r["injected"], r["diagnostic"],
                           r["result"]) for r in markers],
                         [(0x47, 0x47, marker, marker, 0) for marker in (0x48, 0x4A)])
        self.assertNotEqual(markers[0]["inputs_sha256"], markers[1]["inputs_sha256"])

    def test_wait_selector_varies_independently_of_order_and_status(self):
        rows = self.rows["wait_notifications"]
        sources = ("D1 active", "D1 inhibited", "D1 clear", "D1 null", "LV", "cancel")
        self.assertCountEqual([(r["source"], tuple(w["check"] for w in r["waiters"]), r["signal"])
                               for r in rows], product(sources, ((1,), (2,), (1, 2), (2, 1)),
                                                       ("0x60470363", "0x6047036e")))
        for row in [*rows, *self.rows["wait_reentries"]]:
            count = len(row["waiters"]) if "waiters" in row else row["registrations"]
            self.assertEqual(row["status_before"], [0x5AA5] * count)
            self.assertEqual(row["signals"], count)

    def test_guard_patterns_distinguish_preservation_from_a_write(self):
        gates = self.rows["gates"]
        self.assertEqual(len(gates), 10)
        for initial in (0, 0xA55A):
            decisions = [r["decision"] for r in gates if r["inputs"]["registers"]["d2"] == initial]
            self.assertEqual(decisions, [initial, initial, 1, 1, 1])
        for r in self.rows["lens_status"]:
            fields = r["fields"]
            current, other = ("alternate status", "main status") if r["channel_argument"] else (
                "main status", "alternate status")
            self.assertEqual((fields[current], fields[other]), (r["raw"] | 0x8000, 0x12345AA5))
        for r in self.rows["feedback_dispatch"]:
            self.assertEqual(r["result_bytes"], "4701" if r["selector"] == 0x1002 else "a55a")
        for r in self.rows["d1_receive_copy"]:
            self.assertEqual(r["inputs"]["registers"]["a3"], 0x5AA5)
            self.assertEqual(r["copied_count"], 0 if r["copy_inhibited"] else 4)
        for group in ("decoding", "d1_reply_pointer_binding"):
            for row in self.rows[group]:
                self.assertEqual(row["seed"], 0x12345AA5)

    def test_token_cutoffs_and_caller_initialization(self):
        parsed = {row["value"]: (row["decoded_value"], row["encoded"])
                  for row in self.rows["lens_focus_arguments"]}
        self.assertEqual(parsed["000007D01"], (2000, 400))
        self.assertEqual(parsed["7xD0"], (7, 1))
        self.assertEqual(parsed["fFfFfFfF0"], (0xFFFFFFFF, 0xFFFF))
        self.assertEqual(parsed["FFFFFFF6"], (0xFFFFFFF6, 0xFFFE))
        row, = self.rows["a3_initialization"]
        self.assertEqual((row["before"], row["after"], row["destination"]),
                         (0x5AA5A55A, 0, "0x6017e4dc"))


if __name__ == "__main__":
    unittest.main()
