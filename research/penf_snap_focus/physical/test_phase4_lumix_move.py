"""Offline tests for the guarded phase 4 Lumix move helper. No network, no camera.

Every test injects a fake sender or exercises pure helpers, so no socket is ever
opened. The tests prove the SF-006 A3 encoding, the whitelist enforcement, the
approval requirement and the structural one-shot / no-chain guarantee.
"""

import contextlib
import io
import unittest

if __package__:
    from . import phase4_lumix_move as mv
else:
    import phase4_lumix_move as mv


class RecordingSender:
    """Fake sender: records every argv it is handed and returns a fixed code."""

    def __init__(self, code=0):
        self.calls = []
        self.code = code

    def __call__(self, argv):
        self.calls.append(list(argv))
        return self.code


# SF-006 "Lens focus diagnostic arguments": finite rows and their descriptor
# bytes (low byte first), plus the infinity sentinel and the -10 control.
FINITE_ROWS = (
    (2000, 0x0190, b"\x90\x01"),
    (1000, 0x00C8, b"\xc8\x00"),
    (3000, 0x0258, b"\x58\x02"),
    (500,  0x0064, b"\x64\x00"),
    (5000, 0x03E8, b"\xe8\x03"),
)


class A3EncodingTests(unittest.TestCase):
    def test_every_finite_row_matches_sf006_field_and_bytes(self):
        for mm, field, little_endian in FINITE_ROWS:
            with self.subTest(mm=mm):
                self.assertEqual(mv.a3_field(mm), field)
                self.assertEqual(mv.a3_bytes(mv.a3_field(mm)), little_endian)

    def test_each_finite_unit_is_five_millimetres(self):
        # The defining property: one A3 unit represents 5 mm.
        for mm, field, _ in FINITE_ROWS:
            self.assertEqual(field, mm // 5)

    def test_infinity_sentinel_encodes_to_ffff(self):
        # FFFFFFFF == -1 takes the special branch, not division.
        self.assertEqual(mv.a3_field(-1), 0xFFFF)
        self.assertEqual(mv.a3_field(0xFFFFFFFF), 0xFFFF)
        self.assertEqual(mv.a3_bytes(0xFFFF), b"\xff\xff")

    def test_negative_ten_divides_instead_of_taking_the_sentinel(self):
        # FFFFFFF6 == -10 -> -2 -> 0xfffe, proving -1 alone is special.
        self.assertEqual(mv.a3_field(-10), 0xFFFE)
        self.assertEqual(mv.a3_field(0xFFFFFFF6), 0xFFFE)

    def test_truncation_is_toward_zero(self):
        # 7 mm and 9 mm both truncate to 1 unit; 3 mm truncates to 0.
        self.assertEqual(mv.a3_field(7), 0x0001)
        self.assertEqual(mv.a3_field(9), 0x0001)
        self.assertEqual(mv.a3_field(3), 0x0000)
        # -12 mm truncates toward zero to -2 units -> 0xfffe (not -3).
        self.assertEqual(mv.a3_field(-12), 0xFFFE)

    def test_parser_trap_arithmetic_matches_sf006(self):
        # 3 2000 means 0x2000 = 8192 mm -> 0x0666 in the builder (doc table).
        self.assertEqual(mv.a3_field(8192), 0x0666)

    def test_a3_field_rejects_non_int(self):
        for bad in ("2000", 2000.0, True, None):
            with self.subTest(bad=bad):
                with self.assertRaises(TypeError):
                    mv.a3_field(bad)


class WhitelistTests(unittest.TestCase):
    def test_whitelist_holds_exactly_the_reviewed_steps(self):
        self.assertEqual(
            set(mv.WHITELIST),
            {"4.1", "4.2", "4.3", "4.4", "4.5", "later-0.5m", "later-5m", "last-inf"})

    def test_reviewed_lines_are_the_exact_doc_strings(self):
        expected = {
            "4.1": "lens focus 0003 000007D0",
            "4.2": "lens focus 0003 000003E8",
            "4.3": "lens focus 0003 000007D0",
            "4.4": "lens focus 0003 00000BB8",
            "4.5": "lens focus 0003 000007D0",
            "later-0.5m": "lens focus 0003 000001F4",
            "later-5m": "lens focus 0003 00001388",
            "last-inf": "lens focus 0003 FFFFFFFF",
        }
        for step_id, line in expected.items():
            self.assertEqual(mv.WHITELIST[step_id].line, line)

    def test_each_whitelisted_line_encodes_to_its_stored_field(self):
        for step in mv.WHITELIST.values():
            self.assertEqual(mv.a3_field(step.mm), step.field)

    def test_the_excluded_03m_row_has_no_step_and_no_line(self):
        with self.assertRaises(ValueError):
            mv.lookup_step("0.3m")
        # No reviewed line encodes the 0.3 m target (field 0x003c, 300 mm).
        self.assertNotIn("lens focus 0003 0000012C", mv.REVIEWED_LINES)

    def test_lookup_rejects_unknown_ids(self):
        for bad in ("4.6", "", "0003", "later", "0.3", "infinity"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    mv.lookup_step(bad)


class RejectionTests(unittest.TestCase):
    def test_ensure_sendable_accepts_a_reviewed_line(self):
        step = mv.ensure_sendable("lens focus 0003 000003E8")
        self.assertEqual(step.step_id, "4.2")

    def test_ensure_sendable_rejects_hand_typed_values(self):
        for line in ("lens focus 0003 00000001", "lens focus 0003 0000012C",
                     "lens focus 0003 deadbeef"):
            with self.subTest(line=line):
                with self.assertRaises(ValueError):
                    mv.ensure_sendable(line)

    def test_ensure_sendable_rejects_a_0x_prefix_on_either_token(self):
        for line in ("lens focus 0x0003 0x07d0", "lens focus 0003 0x07D0",
                     "lens focus 0X0003 07D0"):
            with self.subTest(line=line):
                with self.assertRaises(ValueError) as caught:
                    mv.ensure_sendable(line)
                self.assertIn("0x prefix", str(caught.exception))

    def test_ensure_sendable_rejects_the_short_selector_trap(self):
        # "3 2000" supplies 8192 mm; it is not a reviewed line.
        with self.assertRaises(ValueError):
            mv.ensure_sendable("lens focus 3 2000")


class ApprovalFlagTests(unittest.TestCase):
    def run_main(self, argv, sender=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mv.main(argv, sender=sender)
        return code, out.getvalue()

    def test_preview_without_approval_prints_the_line_and_sends_nothing(self):
        fake = RecordingSender()
        code, text = self.run_main(["--step", "4.2"], sender=fake)
        self.assertEqual(code, 0)
        self.assertIn("lens focus 0003 000003E8", text)
        self.assertIn("Required before any movement", text)
        self.assertIn("Stop and close", text)
        self.assertEqual(fake.calls, [])

    def test_approved_step_without_host_sends_nothing(self):
        fake = RecordingSender()
        code, text = self.run_main(["--approved-step", "4.2"], sender=fake)
        self.assertEqual(code, 2)
        self.assertIn("requires --host", text)
        self.assertEqual(fake.calls, [])

    def test_unknown_approved_step_sends_nothing(self):
        fake = RecordingSender()
        code, text = self.run_main(
            ["--approved-step", "0.3m", "--host", "198.51.100.9"], sender=fake)
        self.assertEqual(code, 2)
        self.assertIn("not a reviewed phase 4 step", text)
        self.assertEqual(fake.calls, [])

    def test_mismatched_step_and_approval_sends_nothing(self):
        fake = RecordingSender()
        code, text = self.run_main(
            ["--step", "4.1", "--approved-step", "4.2", "--host", "198.51.100.9"],
            sender=fake)
        self.assertEqual(code, 2)
        self.assertIn("does not match", text)
        self.assertEqual(fake.calls, [])


class OneShotTests(unittest.TestCase):
    def run_main(self, argv, sender=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mv.main(argv, sender=sender)
        return code, out.getvalue()

    def test_an_approved_step_sends_exactly_one_line(self):
        fake = RecordingSender(code=0)
        code, _ = self.run_main(
            ["--approved-step", "4.2", "--host", "198.51.100.9"], sender=fake)
        self.assertEqual(code, 0)
        self.assertEqual(len(fake.calls), 1)
        argv = fake.calls[0]
        self.assertIn("--command", argv)
        self.assertEqual(argv[argv.index("--command") + 1], "lens focus 0003 000003E8")
        self.assertIn("--host", argv)
        self.assertEqual(argv[argv.index("--host") + 1], "198.51.100.9")

    def test_single_shot_refuses_a_second_send(self):
        fake = RecordingSender()
        shot = mv.SingleShot(fake)
        self.assertEqual(shot(["--command", "lens focus 0003 000007D0"]), 0)
        with self.assertRaises(RuntimeError):
            shot(["--command", "lens focus 0003 000003E8"])
        self.assertEqual(len(fake.calls), 1)

    def test_send_step_fires_the_sender_once(self):
        fake = RecordingSender()
        step = mv.WHITELIST["4.4"]
        code = mv.send_step(step, "198.51.100.9", sender=fake)
        self.assertEqual(code, 0)
        self.assertEqual(len(fake.calls), 1)
        self.assertEqual(fake.calls[0][-1], "lens focus 0003 00000BB8")

    def test_approval_flag_takes_a_single_value_so_steps_cannot_be_chained(self):
        # Two ids after --approved-step is an argparse error, never two sends.
        fake = RecordingSender()
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            mv.main(["--approved-step", "4.1", "4.2", "--host", "198.51.100.9"],
                    sender=fake)
        self.assertEqual(fake.calls, [])

    def test_send_step_revalidates_and_refuses_a_tampered_line(self):
        fake = RecordingSender()
        bad = mv.Step("x", "x", "00000001", 5, 0x0001,
                      "lens focus 0003 00000001", "hand typed")
        with self.assertRaises(ValueError):
            mv.send_step(bad, "198.51.100.9", sender=fake)
        self.assertEqual(fake.calls, [])


if __name__ == "__main__":
    unittest.main()
