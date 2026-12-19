"""Tests for devkit.backup."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path

from devkit import backup


def _rewrite_entry(archive: Path, name: str, data: bytes) -> None:
    """Replace the payload of one archive entry, keeping the manifest intact."""
    with zipfile.ZipFile(archive) as source:
        entries = [(info, source.read(info.filename)) for info in source.infolist()]
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as target:
        for info, payload in entries:
            target.writestr(info, data if info.filename == name else payload)


class BackupTests(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)
        self.source = self.root / "source"
        self.source.mkdir()
        (self.source / "a.txt").write_text("alpha", encoding="utf-8")
        (self.source / "sub").mkdir()
        (self.source / "sub" / "b.bin").write_bytes(b"\x00\x01\x02binary")
        self.archive = self.root / "backup.zip"

    def _make_backup(self) -> Path:
        backup.create_backup(self.source, self.archive)
        return self.archive

    def test_manifest_contains_sha256_for_every_file(self) -> None:
        result = backup.create_backup(self.source, self.archive)
        self.assertEqual(result["file_count"], 2)
        manifest = backup.read_manifest(self.archive)
        entries = {entry["path"]: entry for entry in manifest["files"]}
        self.assertEqual(set(entries), {"a.txt", "sub/b.bin"})
        for relative, entry in entries.items():
            expected = hashlib.sha256((self.source / relative).read_bytes()).hexdigest()
            self.assertEqual(entry["sha256"], expected)
            self.assertEqual(entry["size"], (self.source / relative).stat().st_size)

    def test_manifest_is_inside_archive(self) -> None:
        self._make_backup()
        with zipfile.ZipFile(self.archive) as archive:
            self.assertIn(backup.MANIFEST_NAME, archive.namelist())

    def test_verify_backup_ok(self) -> None:
        self._make_backup()
        report = backup.verify_backup(self.archive)
        self.assertTrue(report["ok"])
        self.assertEqual(report["checked"], 2)
        self.assertEqual(report["mismatched"], [])

    def test_verify_detects_tampering(self) -> None:
        self._make_backup()
        _rewrite_entry(self.archive, "a.txt", b"tampered")
        report = backup.verify_backup(self.archive)
        self.assertFalse(report["ok"])
        self.assertEqual(report["mismatched"], ["a.txt"])

    def test_restore_round_trip(self) -> None:
        self._make_backup()
        destination = self.root / "restored"
        result = backup.restore_backup(self.archive, destination)
        self.assertEqual(sorted(result["restored"]), ["a.txt", "sub/b.bin"])
        self.assertEqual((destination / "a.txt").read_text(encoding="utf-8"), "alpha")
        self.assertEqual((destination / "sub" / "b.bin").read_bytes(), b"\x00\x01\x02binary")
        self.assertFalse((destination / backup.MANIFEST_NAME).exists())

    def test_restore_skips_existing_files_without_overwrite(self) -> None:
        self._make_backup()
        destination = self.root / "restored"
        destination.mkdir()
        (destination / "a.txt").write_text("old", encoding="utf-8")
        result = backup.restore_backup(self.archive, destination)
        self.assertIn("a.txt", result["skipped"])
        self.assertEqual((destination / "a.txt").read_text(encoding="utf-8"), "old")
        result = backup.restore_backup(self.archive, destination, overwrite=True)
        self.assertIn("a.txt", result["restored"])
        self.assertEqual((destination / "a.txt").read_text(encoding="utf-8"), "alpha")

    def test_restore_rejects_path_traversal(self) -> None:
        self._make_backup()
        with zipfile.ZipFile(self.archive, "a") as archive:
            archive.writestr("../escape.txt", "owned")
            archive.writestr("nested/../../escape2.txt", "owned")
            archive.writestr("/absolute.txt", "owned")
        destination = self.root / "safe" / "restored"
        result = backup.restore_backup(self.archive, destination)
        rejected = {item["path"] for item in result["rejected"]}
        self.assertEqual(
            rejected, {"../escape.txt", "nested/../../escape2.txt", "/absolute.txt"}
        )
        self.assertFalse((destination.parent / "escape.txt").exists())
        self.assertFalse((destination / "absolute.txt").exists())
        self.assertTrue((destination / "a.txt").is_file())

    def test_restore_rejects_symlink_entries(self) -> None:
        self._make_backup()
        info = zipfile.ZipInfo("link.txt")
        info.external_attr = 0o120777 << 16
        with zipfile.ZipFile(self.archive, "a") as archive:
            archive.writestr(info, "target")
        result = backup.restore_backup(self.archive, self.root / "restored")
        self.assertEqual([item["path"] for item in result["rejected"]], ["link.txt"])
        self.assertFalse((self.root / "restored" / "link.txt").exists())

    def test_restore_reports_corrupted_entries(self) -> None:
        self._make_backup()
        _rewrite_entry(self.archive, "a.txt", b"tampered")
        destination = self.root / "restored"
        result = backup.restore_backup(self.archive, destination)
        self.assertEqual(result["corrupted"], ["a.txt"])
        self.assertFalse((destination / "a.txt").exists())
        self.assertTrue((destination / "sub" / "b.bin").is_file())

    def test_restore_strict_raises_on_unsafe_entries(self) -> None:
        self._make_backup()
        with zipfile.ZipFile(self.archive, "a") as archive:
            archive.writestr("../escape.txt", "owned")
        with self.assertRaises(backup.UnsafeArchiveError):
            backup.restore_backup(self.archive, self.root / "restored", strict=True)

    def test_missing_manifest_raises(self) -> None:
        with zipfile.ZipFile(self.archive, "w") as archive:
            archive.writestr("a.txt", "alpha")
        with self.assertRaises(backup.BackupError):
            backup.read_manifest(self.archive)

    def test_invalid_archive_raises(self) -> None:
        self.archive.write_text("not a zip", encoding="utf-8")
        with self.assertRaises(backup.BackupError):
            backup.read_manifest(self.archive)
        with self.assertRaises(backup.BackupError):
            backup.read_manifest(self.root / "missing.zip")

    def test_source_must_be_directory(self) -> None:
        with self.assertRaises(backup.BackupError):
            backup.create_backup(self.source / "a.txt", self.archive)

    def test_output_inside_source_is_excluded(self) -> None:
        archive = self.source / "backup.zip"
        backup.create_backup(self.source, archive)
        backup.create_backup(self.source, archive)
        manifest = backup.read_manifest(archive)
        self.assertEqual(manifest["file_count"], 2)
        with zipfile.ZipFile(archive) as handle:
            self.assertNotIn("backup.zip", handle.namelist())

    def test_empty_directory(self) -> None:
        empty = self.root / "empty"
        empty.mkdir()
        result = backup.create_backup(empty, self.root / "empty.zip")
        self.assertEqual(result["file_count"], 0)
        self.assertEqual(backup.read_manifest(self.root / "empty.zip")["files"], [])


if __name__ == "__main__":
    unittest.main()
