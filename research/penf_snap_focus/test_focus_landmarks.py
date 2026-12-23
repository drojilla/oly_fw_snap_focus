from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from check_focus_landmarks import BASE, MAIN_SHA256, check, verify_preimages


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STOCK_SHA256 = "77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c"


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
                    self.assertIn("Skipping deferred switch checks", result.stderr)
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
                    self.assertCountEqual(
                        [c for c in calls if "test_evidence.py" in c],
                        [f"-B -S {folder}/test_evidence.py -v" for folder in (
                            "deferred_switches", "fn_release", "storage", "clutch_source",
                            "../penf_snap_integration/coexistence_stock",
                            "../penf_snap_integration/afl_assignments",
                        )],
                    )
                    self.assertCountEqual(
                        [c for c in calls if "probe.py" in c],
                        ["-B -S deferred_switches/probe.py --compare", "-B -S fn_release/probe.py --compare"]
                        if mode == "--compare" else [],
                    )
                    self.assertEqual(any("check_focus_native.py" in c for c in calls), mode == "--compare")
                    self.assertEqual("-B -S phase4_arguments.py --compare" in calls, mode == "--compare")


class SavedEvidenceTests(unittest.TestCase):
    """Audit the local records without loading vendor data or invoking an emulator."""

    def test_exact_stock_and_release_records(self):
        manifest = json.loads((HERE / "firmware-decode-manifest.json").read_bytes())
        self.assertEqual(manifest["source"], "OLY_E_122_3101_0000_0000.BIN")
        self.assertEqual(manifest["source_sha256"], STOCK_SHA256)
        self.assertEqual(manifest["roundtrip_sha256"], STOCK_SHA256)
        self.assertIs(manifest["roundtrip_identical"], True)
        self.assertEqual(manifest["blocks"][0]["decoded_sha256"], MAIN_SHA256)
        self.assertEqual(int(manifest["block0_analysis_base"], 16), BASE)

        hsl = ROOT / "patches/hsl/pen-f"
        release = json.loads((hsl / "patch.json").read_bytes())
        build = json.loads((HERE / "hsl-reproduction.json").read_bytes())
        self.assertEqual(build["stock_sha256"], STOCK_SHA256)
        self.assertIs(build["exact_release_match"], True)
        for key in ("release", "stock_sha256", "main_sha256", "osd_sha256", "package_sha256", "package_bytes"):
            self.assertEqual(build[key], release[key], key)
        self.assertEqual(build["restore_sha256"], release["stock_restore_sha256"])
        self.assertEqual(len(build["source_sha256"]), 24)
        for path, digest in build["source_sha256"].items():
            self.assertEqual(sha256((hsl / path).read_bytes()).hexdigest(), digest, path)

    def test_pinned_engine_sources_and_saved_results(self):
        engine = json.loads((HERE / "penf-build-verified.json").read_bytes())
        for name in ("mn103_runner.c", "prepare_mn103_sim.py", "mn103_strict.patch"):
            path = f"tools/{name}"
            self.assertEqual(sha256((ROOT / path).read_bytes()).hexdigest(), engine["sha256"][path])
        report = (HERE / "focus-native-results.json").read_bytes()
        self.assertEqual(sha256(report).hexdigest(),
                         "f74917ec3fc8f46f9e80382ef20e7250a84fda04882b5994169cf22ef48ae79c")
        cases = json.loads(report)
        self.assertEqual(sum(map(len, cases.values())), 1105)
        self.assertEqual(cases["d1_timer_countdown"][0]["engine_sha256"],
                         engine["sha256"]["toolchains/mn103-gnu-build/penf-mn103"])
        windows = (HERE / "focus-preimages.json").read_bytes()
        self.assertEqual(sha256(windows).hexdigest(),
                         "b67290eac38f83cd560d5d57d3c98981fbb9248083742b761a47a1b7c659fec6")
        self.assertEqual(len(json.loads(windows)), 130)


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


if __name__ == "__main__":
    unittest.main()
