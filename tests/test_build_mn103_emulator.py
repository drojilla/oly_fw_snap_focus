"""Offline checks for pristine binutils source provenance."""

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
