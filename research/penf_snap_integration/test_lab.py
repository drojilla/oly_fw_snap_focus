"""Exercise the file-free console, display projection and report safeguards."""

from pathlib import Path
import tempfile
import unittest

from evidence import hsl_sources, summary
from lab import DEMO, Lab, describe
from preview import display_checks, original, replace_once
from verify import compare, write_report


class Console(unittest.TestCase):
    def test_demo_covers_all_display_states(self):
        lab = Lab()
        for command in DEMO:
            lab.step(command)
        self.assertEqual(len(lab.frames), len(DEMO) + 1)
        self.assertEqual(set(frame["status"] for frame in lab.frames),
                         {"Off", "Focusing", "Unavailable", "Ready", "Timed out",
                          "Focus error", "Out of tolerance"})
        self.assertEqual((lab.body.distance, lab.body.assigned, lab.body.status), (2500, False, "off"))
        self.assertEqual(lab.replay(), {"Interactive session": lab.frames})

    def test_first_sample_after_stop(self):
        lab = Lab()
        states = [lab.step(cmd)["status"] for cmd in ("fn1", "ack", "sample", "stop", "sample")]
        self.assertEqual(states, ["Focusing"] * 4 + ["Ready"])

    def test_unavailable_lens_needs_fresh_clearance(self):
        lab = Lab()
        lab.step("fn1")
        self.assertEqual(lab.step("remove")["status"], "Unavailable")
        with self.assertRaises(ValueError):
            lab.step("clear")
        lab.step("attach")
        self.assertEqual(lab.step("fn1")["status"], "Unavailable")
        lab.step("clear")
        self.assertEqual(lab.step("fn1")["status"], "Focusing")
        self.assertEqual(lab.step("manual")["status"], "Unavailable")

    def test_setup_after_restart(self):
        lab = Lab()
        lab.step("restart")
        self.assertIn("passed through", lab.step("fn1")["event"])
        self.assertIn("Editing", lab.step("setup")["event"])
        for command in ("up", "right", "ok"):
            lab.step(command)
        self.assertTrue(lab.body.assigned)
        self.assertEqual(lab.step("fn1")["status"], "Unavailable")
        lab.step("attach")
        lab.step("clear")
        self.assertEqual(lab.step("fn1")["status"], "Focusing")

    def test_invalid_steps_are_not_recorded(self):
        lab = Lab()
        for cmd in ("ack", "retry", "move", "miss", "bad", ""):
            with self.assertRaises(ValueError):
                lab.step(cmd)
        self.assertEqual(len(lab.frames), 1)
        lab.step("fn1")
        with self.assertRaises(ValueError):
            lab.step("sample")
        lab.step("ack")
        with self.assertRaises(ValueError):
            lab.step("ack")
        self.assertEqual(len(lab.frames), 3)

    def test_infinity_description(self):
        lab = Lab()
        for _ in range(4):
            row = lab.step("fn2")
        self.assertIsNone(row["mm"])
        self.assertIn("∞", describe(row))

    def test_non_photo_inputs_pass_through(self):
        lab = Lab()
        for ctx in ("hsl", "playback", "video", "sleep"):
            lab.step(ctx)
            self.assertIn("passed through", lab.step("fn1")["event"])
            self.assertFalse(lab.body.active)


class Projection(unittest.TestCase):
    def test_all_presets_and_statuses(self):
        screens = display_checks()
        self.assertEqual(len(screens), 7)
        for group in screens.values():
            self.assertEqual(len(group), 10)
            self.assertEqual(sum(f["status"] == "Ready" for f in group), 1)
            self.assertEqual(group[0]["label"], "")
            self.assertEqual(len({f["label"] for f in group[1:]}), 1)
            self.assertEqual(group[-1]["status"], "Unavailable")

    def test_ui_rejects_modified_source_before_rendering(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "local.html"
            path.write_text("<html>Different UI</html>")
            with self.assertRaises(ValueError):
                original(path)

    def test_unique_template_replacement(self):
        self.assertEqual(replace_once("abc", "b", "B"), "aBc")
        for text in ("aa", "abb"):
            with self.assertRaises(ValueError):
                replace_once(text, "b", "B")


class Reports(unittest.TestCase):
    def test_preserve_existing_output(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "test.json"
            write_report(path, {"a": 1})
            before = path.read_bytes()
            with self.assertRaises(FileExistsError):
                write_report(path, {"b": 2})
            self.assertEqual(path.read_bytes(), before)

    def test_compare_reports_names_mismatched_paths(self):
        with self.assertRaisesRegex(AssertionError, r"case\.data\.x"):
            compare({"data": {"x": 1}}, {"data": {"x": 2}}, "case")
        with self.assertRaisesRegex(AssertionError, "missing"):
            compare({}, {"missing": 1}, "case")

    def test_canonical_rows(self):
        self.assertEqual(summary([{"b": 1, "a": 2}]), summary([{"a": 2, "b": 1}]))
        self.assertNotEqual(summary([1, 2]), summary([2, 1]))
        with self.assertRaises(ValueError):
            summary([float("nan")])

    def test_hsl_manifest(self):
        self.assertEqual(len(hsl_sources()), 24)


if __name__ == "__main__":
    unittest.main()
