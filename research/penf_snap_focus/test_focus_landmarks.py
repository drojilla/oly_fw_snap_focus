from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from check_focus_landmarks import BASE, check, verify_preimages


HERE = Path(__file__).resolve().parent


class RunnerTests(unittest.TestCase):
    def test_runner_includes_supplemental_checks_in_the_right_modes(self):
        # Record the runner's invocations in isolation without recursively running this suite.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            work = root / "research" / "focus"
            work.mkdir(parents=True)
            runner = work / "run_focus_checks.sh"
            runner.write_bytes((HERE / runner.name).read_bytes())
            (work / "focus-native-results.json").touch()
            fake = root / "python3"
            fake.write_text('#!/bin/sh\necho "$*" >> "$CALLS"\n')
            fake.chmod(0o700)
            supplement = work / "deferred_switches"
            supplement.mkdir()
            log = root / "core.log"
            env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"], CALLS=str(log))
            for mode in ("--offline", "--compare"):
                with self.subTest(mode=mode, supplement="absent"):
                    result = subprocess.run(["sh", str(runner), mode], env=env, text=True,
                                            capture_output=True, check=True)
                    self.assertIn("core checks only", result.stderr)
                    self.assertNotIn("deferred_switches/", log.read_text())
            for name in ("test_evidence.py", "probe.py"):
                (supplement / name).touch()
                with self.subTest(supplement="partial", added=name):
                    result = subprocess.run(["sh", str(runner), "--offline"], env=env,
                                            text=True, capture_output=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("Incomplete deferred switch supplement", result.stderr)
            (supplement / "evidence.json").touch()
            for mode in ("--offline", "--compare"):
                with self.subTest(mode=mode):
                    log = root / (mode + ".log")
                    env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"], CALLS=str(log))
                    subprocess.run(["sh", str(runner), mode], env=env, capture_output=True, check=True)
                    calls = log.read_text().splitlines()
                    self.assertEqual(sum("deferred_switches/test_evidence.py" in c for c in calls), 1)
                    self.assertEqual(sum("deferred_switches/probe.py --compare" in c for c in calls),
                                     int(mode == "--compare"))
                    self.assertEqual(any("check_focus_native.py" in c for c in calls), mode == "--compare")


class StockPreimageTests(unittest.TestCase):
    def setUp(self):
        self.image = b"prefix-window-suffix"
        self.window = dict(
            name="synthetic window", start=hex(BASE + 7), end=hex(BASE + 13),
            sha256=sha256(b"window").hexdigest(),
        )

    def test_rejects_changed_window_bytes(self):
        verify_preimages(self.image, [self.window])
        with self.assertRaisesRegex(ValueError, "Unexpected preimage"):
            verify_preimages(b"prefix-wind0w-suffix", [self.window])

    def test_rejects_invalid_ranges_and_wrong_main_image(self):
        for start, end in ((BASE - 1, BASE + 13), (BASE, BASE), (BASE, BASE + 100)):
            with self.subTest(start=start, end=end), self.assertRaisesRegex(ValueError, "range"):
                verify_preimages(self.image, [dict(self.window, start=hex(start), end=hex(end))])
        with self.assertRaisesRegex(ValueError, "exact PEN-F 3101"):
            check(self.image)
