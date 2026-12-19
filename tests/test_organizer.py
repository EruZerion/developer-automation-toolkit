"""Tests for devkit.organizer."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from devkit import organizer


class OrganizerTests(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)

    def touch(self, relative: str, text: str = "x") -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_category_for_known_and_unknown_extensions(self) -> None:
        self.assertEqual(organizer.category_for("photo.PNG"), "images")
        self.assertEqual(organizer.category_for("archive.tar.gz"), "archives")
        self.assertEqual(organizer.category_for("mystery.xyz"), "other")
        self.assertEqual(organizer.category_for("README"), "other")

    def test_dry_run_does_not_move_anything(self) -> None:
        source = self.touch("notes.txt")
        self.touch("image.png")
        report = organizer.organize(self.root)
        self.assertTrue(report.dry_run)
        self.assertTrue(source.exists())
        self.assertFalse((self.root / "documents").exists())
        actions = {item.source.name: item.action for item in report.plan}
        self.assertEqual(actions, {"notes.txt": "move", "image.png": "move"})
        self.assertEqual(report.moved, [])

    def test_apply_moves_files_into_category_folders(self) -> None:
        self.touch("notes.txt")
        self.touch("image.png")
        self.touch("weird.xyz")
        self.touch(".hidden.txt")
        report = organizer.organize(self.root, apply=True)
        self.assertFalse(report.dry_run)
        self.assertTrue((self.root / "documents" / "notes.txt").is_file())
        self.assertTrue((self.root / "images" / "image.png").is_file())
        self.assertTrue((self.root / "other" / "weird.xyz").is_file())
        self.assertTrue((self.root / ".hidden.txt").is_file())
        self.assertFalse((self.root / "notes.txt").exists())
        self.assertEqual(len(report.moved), 3)
        self.assertEqual(report.errors, [])

    def test_collision_is_skipped_without_force(self) -> None:
        self.touch("documents/notes.txt", "keep me")
        self.touch("notes.txt", "new content")
        report = organizer.organize(self.root, apply=True)
        self.assertEqual(
            (self.root / "documents" / "notes.txt").read_text(encoding="utf-8"), "keep me"
        )
        self.assertTrue((self.root / "notes.txt").exists())
        self.assertEqual(len(report.skipped), 1)
        self.assertEqual(report.overwritten, [])

    def test_collision_is_overwritten_with_force(self) -> None:
        self.touch("documents/notes.txt", "old")
        self.touch("notes.txt", "new")
        report = organizer.organize(self.root, apply=True, force=True)
        self.assertEqual(
            (self.root / "documents" / "notes.txt").read_text(encoding="utf-8"), "new"
        )
        self.assertFalse((self.root / "notes.txt").exists())
        self.assertEqual(len(report.overwritten), 1)

    def test_hidden_files_can_be_included(self) -> None:
        self.touch(".env.example")
        report = organizer.organize(self.root, apply=True, include_hidden=True)
        self.assertTrue((self.root / "other" / ".env.example").is_file())
        self.assertEqual(len(report.moved), 1)

    def test_missing_directory_raises(self) -> None:
        with self.assertRaises(organizer.OrganizerError):
            organizer.organize(self.root / "nope")

    def test_empty_directory_has_empty_plan(self) -> None:
        report = organizer.organize(self.root, apply=True)
        self.assertEqual(report.plan, [])
        self.assertEqual(report.moved, [])

    def test_report_is_json_serializable(self) -> None:
        self.touch("a.txt")
        report = organizer.organize(self.root)
        payload = json.dumps(report.to_dict())
        self.assertIn("a.txt", payload)
        self.assertIn("documents", payload)


if __name__ == "__main__":
    unittest.main()
