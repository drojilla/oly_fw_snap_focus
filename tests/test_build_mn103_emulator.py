"""Offline checks for GNU source provenance and the MN10300 module list."""

import json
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
