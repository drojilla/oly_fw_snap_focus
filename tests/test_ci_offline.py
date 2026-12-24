"""Check PEN-F workflow coverage and optional browser startup without a browser."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import subprocess
import sys
import unittest
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import ci_offline as ci
from check_snap_counts import check
sys.path.insert(0, str(ci.ROOT / ci.LAB))
from snap_flow import check as flow


class OfflineChecks(unittest.TestCase):
    def test_published_counts_reject_stale_numbers_and_links(self):
        with TemporaryDirectory() as directory:
            page = Path(directory) / "summary.md"
            page.write_text("[1,312 main\ntests](integration-r46.json)")
            check(page, "1,312 main tests", "](integration-r46.json)")
            for stale in ("312 main tests", "1,311 main tests", "](integration-r47.json)"):
                with self.subTest(stale=stale), self.assertRaisesRegex(SystemExit, "summary.md"):
                    check(page, stale)

    def test_native_probes_are_excluded_from_input_free_checks(self):
        with redirect_stdout(StringIO()) as output:
            ci.exclusions()
        for command in ("menu_trace/probe.py --compare", "menu_trace/overlay.py --gnu"):
            self.assertIn(f"SKIP {command}", output.getvalue())
        self.assertIn("SKIP code_space/link_layout.py --compare (GNU MN10300 simulator required)",
                      output.getvalue().splitlines())
        self.assertIn("SKIP code_space/native_sizes.py --build ... --compare (GNU MN10300 binutils required)",
                      output.getvalue().splitlines())

    def test_workflow_runs_the_same_steps_as_the_default_command(self):
        source = (ci.ROOT / ".github/workflows/offline-checks.yml").read_text()
        steps = [line.split()[-1] for line in source.splitlines()
                 if line.strip().startswith("run: python3 -B tools/ci_offline.py ")]
        self.assertEqual(steps, [check.__name__ for check in ci.WORKFLOW])
        self.assertNotIn("browser", steps)
        # Integration discovery already runs these suites.
        for suite in ("lock_sequences", "contract_oracle"):
            self.assertNotIn(suite, steps)
            self.assertTrue((ci.ROOT / ci.LAB / f"test_{suite}.py").is_file())

    def test_every_tracked_research_test_has_a_workflow_step(self):
        suites = subprocess.check_output(
            ["git", "ls-files", "-z", "--", ":(glob)research/**/test_*.py"],
            cwd=ci.ROOT, text=True,
        ).split("\0")[:-1]
        self.assertTrue(suites)
        steps = {check.__name__: check for check in ci.WORKFLOW}
        # Both runners discover test_*.py directly in their own directory.
        # Nested directories without __init__.py need an explicit invocation.
        with patch.object(ci.subprocess, "run") as run:
            steps["focus"]()
            run.assert_called_with(["sh", ci.FOCUS / "run_focus_checks.sh", "--offline"],
                                   cwd=ci.ROOT, check=True)
        with patch.object(ci, "python") as run:
            steps["integration"]()
            run.assert_called_once_with(ci.LAB / "verify.py", "--source", ci.UI)
        for path in map(Path, suites):
            if path.parent in (ci.FOCUS, ci.LAB):
                continue
            with self.subTest(path=path), patch.object(ci, "python") as run:
                self.assertIn(path.parent.name, steps, f"No workflow step for {path}")
                steps[path.parent.name]()
                run.assert_any_call("-S", path, "-v")

    def test_direct_focus_tests_invoke_unittest(self):
        for path in sorted((ci.ROOT / ci.FOCUS).glob("test_*.py")):
            with self.subTest(path=path.name):
                result = subprocess.run([sys.executable, "-B", "-S", path, "--help"], cwd=ci.ROOT,
                                        capture_output=True, text=True, check=True)
                self.assertIn("--failfast", result.stdout)

    def test_pinned_helpers_direct_users_to_their_runners(self):
        helpers = ("a3", "callbacks", "cross_cpu", "display", "expiry", "native", "pending",
                   "queue", "signals", "status", "stop", "timers", "transport", "wait")
        runner = "sh research/penf_snap_focus/run_focus_checks.sh --compare"
        commands = {ci.FOCUS / f"check_focus_{name}.py": runner for name in helpers}
        commands[ci.LAB / "interruption_order.py"] = "python3 -B tools/ci_offline.py interruption_order"
        for path, command in commands.items():
            with self.subTest(path=path):
                result = subprocess.run([sys.executable, "-B", "-E", "-S", path], cwd=ci.ROOT,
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
                self.assertIn("snap-flow.html and historical index.html", output.getvalue())

    def test_layout_failure_after_startup_is_fatal(self):
        checks = [call(ci.LAB / "verify.py", "--browser", "chrome"),
                  call("-S", ci.LAB / "snap_flow/check.py", "--browser", "chrome")]
        for index, command in enumerate(checks):
            failure = subprocess.CalledProcessError(1, command.args)
            with (self.subTest(command=command), patch.object(ci.shutil, "which", return_value="chrome"),
                  patch.object(ci.subprocess, "run"), redirect_stdout(StringIO()),
                  patch.object(ci, "python", side_effect=[None] * index + [failure]) as verify,
                  self.assertRaises(subprocess.CalledProcessError)):
                ci.browser()
            self.assertEqual(verify.call_args_list, checks[:index + 1])

    @unittest.skipUnless(shutil.which("node"), "Node.js required for the standalone script check")
    def test_snap_flow_script_uses_the_standalone_page_and_model_labels(self):
        source = flow.PAGE.read_text(encoding="utf-8")
        page = flow.instrument(source)
        self.assertIn("default-src 'none'", page)
        self.assertIn(source.split("<script>")[1].split("</script>")[0], page)
        script = page.rsplit("<script>", 1)[1].split("</script>")[0]
        self.assertIn('"2.0 m"', script)
        self.assertIn('"INF"', script)
        subprocess.run(["node", "--check"], input=script, text=True, check=True)

    def test_snap_flow_rejects_missing_failed_or_incomplete_views(self):
        page = flow.PAGE.read_text(encoding="utf-8")
        short = dict(flow.EXPECTED, Ready=flow.EXPECTED["Ready"] - 1)
        for result in ("", "FAIL zone", json.dumps(dict(width=420, views=flow.EXPECTED)),
                       json.dumps(dict(width=320, views=short))):
            output = f'<pre id="snap-flow-check">{result}</pre>' if result else ""
            proc = subprocess.CompletedProcess(["chrome"], 0, stdout=output, stderr="")
            with (self.subTest(result=result), patch.object(flow.subprocess, "run", return_value=proc),
                  self.assertRaisesRegex((RuntimeError, AssertionError), "320px")):
                flow.check_page("chrome", page)


if __name__ == "__main__":
    unittest.main()
