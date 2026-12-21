"""Check PEN-F workflow coverage and optional browser startup without a browser."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import ci_offline as ci


class OfflineChecks(unittest.TestCase):
    def test_workflow_runs_the_same_steps_as_the_default_command(self):
        source = (ci.ROOT / ".github/workflows/offline-checks.yml").read_text()
        steps = [line.split()[-1] for line in source.splitlines()
                 if line.strip().startswith("run: python3 -B tools/ci_offline.py ")]
        self.assertEqual(steps, [check.__name__ for check in ci.WORKFLOW])
        self.assertNotIn("browser", steps)

    def test_each_tracked_evidence_suite_has_a_named_step(self):
        suites = subprocess.check_output(
            ["git", "ls-files", "--", "research/penf_snap_*/*/test_evidence.py"],
            cwd=ci.ROOT, text=True,
        ).splitlines()
        self.assertTrue(suites)
        steps = {check.__name__: check for check in ci.WORKFLOW}
        for path in map(Path, suites):
            with self.subTest(path=path), patch.object(ci, "python") as run:
                steps[path.parent.name]()
                run.assert_called_once_with("-S", path, "-v")

    def test_pinned_helpers_direct_users_to_their_runners(self):
        helpers = ("a3", "callbacks", "display", "signals", "status", "transport")
        runner = "sh research/penf_snap_focus/run_focus_checks.sh --compare"
        commands = {ci.FOCUS / f"check_focus_{name}.py": runner for name in helpers}
        commands[ci.LAB / "interruption_order.py"] = "python3 -B tools/ci_offline.py interruption_order"
        for path, command in commands.items():
            with self.subTest(path=path):
                result = subprocess.run([sys.executable, "-B", "-S", path], cwd=ci.ROOT,
                                        capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stderr.strip(), f"Usage: {command}")

    def test_missing_or_unstartable_browser_reports_a_skip(self):
        for shell, failure in ((None, None), ("chrome", PermissionError()),
                               ("chrome", subprocess.CalledProcessError(1, "chrome")),
                               ("chrome", subprocess.TimeoutExpired("chrome", 15))):
            with (self.subTest(failure=failure), patch.object(ci.shutil, "which", return_value=shell),
                  patch.object(ci.subprocess, "run", side_effect=failure),
                  patch.object(ci, "python") as verify, redirect_stdout(StringIO()) as output):
                ci.browser()
                verify.assert_not_called()
                self.assertIn("SKIP browser", output.getvalue())

    def test_layout_failure_after_startup_is_fatal(self):
        with (patch.object(ci.shutil, "which", return_value="chrome"),
              patch.object(ci.subprocess, "run"),
              patch.object(ci, "python", side_effect=subprocess.CalledProcessError(1, "verify.py")) as verify,
              self.assertRaises(subprocess.CalledProcessError)):
            ci.browser()
        verify.assert_called_once_with(ci.LAB / "verify.py", "--browser", "chrome")


if __name__ == "__main__":
    unittest.main()
