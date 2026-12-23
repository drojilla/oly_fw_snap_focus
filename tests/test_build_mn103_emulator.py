"""Offline checks for GNU source provenance, module generation and engine installation."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import build_mn103_emulator as builder


# git write-tree with tool/run, tool.txt and current staged as below.
FIXTURE_TREE = "d966980f3085b0dc9c7eb3acdaff4401e8621a1b"

# nm -g on the five harness archives after rebuilding modules.o on Darwin arm64.
# Keep only sim_install_* rows. The first three are references from modules.o.
INSTALLERS_NM = """\
                 U _sim_install_engine
                 U _sim_install_profile
                 U _sim_install_trace
0000000000000374 T _sim_install_engine
0000000000000318 T _sim_install_profile
0000000000000000 T _sim_install_trace
"""


class ModuleTests(unittest.TestCase):
    def test_engine_pin_matches_research_record(self):
        record = builder.ROOT / "research/penf_snap_focus/penf-build-verified.json"
        self.assertEqual(builder.ENGINE_SHA256, json.loads(record.read_text())["sha256"][
            "toolchains/mn103-gnu-build/penf-mn103"])

    def test_recorded_symbols_reproduce_pinned_modules(self):
        record = builder.ROOT / "research/penf_snap_focus/penf-build-verified.json"
        expected = json.loads(record.read_text())["sha256"][
            "toolchains/mn103-gnu-build/sim/mn10300/modules.c"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "modules.c"
            path.write_text("empty registry\n")
            for symbols, first in ((INSTALLERS_NM, True), (INSTALLERS_NM.replace("_sim_", "sim_"), False)):
                # Exercise GNU and Darwin spelling, archive order and duplicates.
                output = "\n".join(reversed(symbols.splitlines())) + "\n" + symbols
                names, changed = builder.regenerate_modules(path, output + "    U sim_install_absent\n")
                self.assertEqual(changed, first)
                self.assertEqual(names, ["sim_install_engine", "sim_install_profile", "sim_install_trace"])
                self.assertEqual(builder.sha(path), expected)

    def test_unexpected_definitions_leave_previous_file_intact(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "modules.c"
            path.write_text("previous\n")
            for symbols in ("", INSTALLERS_NM.replace(" T _sim_install_trace", " U _sim_install_trace"),
                            INSTALLERS_NM + "0000 T sim_install_extra\n"):
                with self.subTest(symbols=symbols), self.assertRaisesRegex(ValueError, "definitions"):
                    builder.regenerate_modules(path, symbols)
                self.assertEqual(path.read_text(), "previous\n")


class InstallationTests(unittest.TestCase):
    """Run the CLI with temporary files and stand-ins for preparation, make and nm."""

    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        src = root / "source"
        (src / "sim/mn10300").mkdir(parents=True)
        for name in ("interp.c", "mn10300.igen"):
            (src / "sim/mn10300" / name).write_text("fixture")
        (src / ".penf-source.json").write_text(json.dumps(
            dict(revision=builder.REVISION, archive_sha256=builder.ARCHIVE_SHA256)))
        self.build = root / "alternate/build"
        self.modules = self.build / "sim/mn10300/modules.c"
        self.modules.parent.mkdir(parents=True)
        self.engine = self.build / "penf-mn103"
        self.engine.write_bytes(b"verified")
        self.manifest = self.build / "penf-build.json"
        self.manifest.write_bytes(b"previous")
        self.enterContext(patch.object(builder, "SRC", src))
        self.enterContext(patch.object(builder, "BUILD", root / "default"))
        self.enterContext(patch.object(builder, "ENGINE_SHA256", builder.sha(self.engine)))
        self.prepare = self.enterContext(patch.object(builder.subprocess, "run"))
        self.enterContext(patch.object(builder.subprocess, "check_output", return_value=INSTALLERS_NM))
        self.make = self.enterContext(patch.object(builder, "run", side_effect=self.fake_build))

    def fake_build(self, args, log, cwd=None):
        self.assertEqual(log.parent, self.build)
        if log.name == "archives.log":
            (cwd / "penf-archives.txt").write_text("mn10300/libsim.a\n")
        elif log.name == "harness-build.log":
            makefile = (cwd / "penf-harness.mk").read_text()
            self.assertIn("mn10300/modules.c: ;", makefile)
            self.assertIn(f"{args[-2]}: mn10300/penf_runner.o", makefile)
            self.assertEqual(builder.sha(self.modules), builder.MODULES_SHA256)
            self.staged = (cwd / args[-2]).resolve()
            self.assertNotEqual(self.staged, self.engine.resolve())
            self.staged.write_bytes(b"new")

    def cli(self, *options, error=None):
        argv = ["builder", "--build-dir", str(self.build), *options]
        with patch.object(sys, "argv", argv), redirect_stderr(StringIO()) as err, redirect_stdout(StringIO()):
            if error is None:
                builder.main()
            else:
                with self.assertRaises(SystemExit) as exc:
                    builder.main()
                self.assertEqual(exc.exception.code, 2)
                self.assertIn(error, err.getvalue())

    def test_verified_engine_stops_before_preparation_and_requires_full_option(self):
        self.cli(error="--overwrite-verified")
        self.cli("--overwrite", error="unrecognized")
        self.prepare.assert_not_called()
        self.make.assert_not_called()
        self.assertEqual(self.engine.read_bytes(), b"verified")
        self.assertEqual(self.manifest.read_bytes(), b"previous")

    def test_override_and_subsequent_unpinned_rebuild_record_actual_paths(self):
        self.cli("--overwrite-verified")
        self.assertEqual(self.engine.read_bytes(), b"new")
        self.cli()
        self.assertFalse(self.staged.exists())
        self.assertFalse(builder.BUILD.exists())
        hashes = json.loads(self.manifest.read_text())["sha256"]
        for path in (self.engine, self.modules):
            self.assertEqual(hashes[os.path.relpath(path, builder.ROOT)], builder.sha(path))

    def test_module_change_during_link_preserves_engine_even_with_override(self):
        def change_registry(args, log, cwd=None):
            self.fake_build(args, log, cwd)
            if log.name == "harness-build.log":
                self.modules.write_text("empty registry\n")

        self.make.side_effect = change_registry
        self.cli("--overwrite-verified", error="modules.c changed")
        self.assertFalse(self.staged.exists())
        self.assertEqual(self.engine.read_bytes(), b"verified")
        self.assertEqual(self.manifest.read_bytes(), b"previous")

    def test_verified_engine_appearing_during_link_blocks_installation(self):
        self.engine.write_bytes(b"unverified")

        def restore_verified(args, log, cwd=None):
            self.fake_build(args, log, cwd)
            if log.name == "harness-build.log":
                self.engine.write_bytes(b"verified")

        self.make.side_effect = restore_verified
        self.cli(error="--overwrite-verified")
        self.assertFalse(self.staged.exists())
        self.assertEqual(self.engine.read_bytes(), b"verified")
        self.assertEqual(self.manifest.read_bytes(), b"previous")


class SourceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "source"
        (self.src / "tool").mkdir(parents=True)
        self.script = self.src / "tool/run"
        self.script.write_bytes(b"executable\n")
        self.script.chmod(0o755)
        (self.src / "tool.txt").write_bytes(b"plain\n")
        (self.src / "current").symlink_to("tool/run")

    def archive(self, name):
        path = self.root / name
        with tarfile.open(path, "w:gz") as tar:
            for file in self.src.iterdir():
                tar.add(file, arcname=file.name)
        return path

    @patch.object(builder, "GIT_TREE", FIXTURE_TREE)
    def test_repack_keeps_tree_and_records_actual_archive(self):
        self.assertEqual(builder.git_tree(self.src), FIXTURE_TREE)
        digests = set()
        for index in (1, 2):
            self.script.touch()
            self.script.chmod(0o755 if index == 1 else 0o775)
            archive = self.archive(f"{index}.tar.gz")
            dest = self.root / str(index)
            builder.extract_source(archive, dest)
            stamp = json.loads((dest / ".penf-source.json").read_text())
            self.assertTrue(builder.verified_source(stamp))
            self.assertEqual(stamp["archive_sha256"], builder.sha(archive))
            self.assertEqual(stamp["git_tree"], FIXTURE_TREE)
            digests.add(stamp["archive_sha256"])
        self.assertEqual(len(digests), 2)

    @patch.object(builder, "GIT_TREE", FIXTURE_TREE)
    def test_content_and_executable_bit_are_checked_before_publication(self):
        dest = self.root / "build-source"
        for mode, data in ((0o644, b"executable\n"), (0o755, b"changed\n")):
            self.script.write_bytes(data)
            self.script.chmod(mode)
            with self.assertRaisesRegex(ValueError, "Unexpected source Git tree"):
                builder.extract_source(self.archive("changed.tar.gz"), dest)
            self.assertFalse(dest.exists())

    def test_legacy_marker_requires_original_archive_and_revision(self):
        stamp = dict(revision=builder.REVISION, archive_sha256=builder.ARCHIVE_SHA256)
        self.assertTrue(builder.verified_source(stamp))
        self.assertFalse(builder.verified_source(dict(stamp, revision="wrong")))
        self.assertFalse(builder.verified_source(dict(stamp, git_tree="wrong")))
        self.assertFalse(builder.verified_source(dict(stamp, archive_sha256="0" * 64)))


if __name__ == "__main__":
    unittest.main()
