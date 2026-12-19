"""Tests for devkit.cli."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from devkit import __version__, cli


def run_cli(*argv: str) -> tuple[int, str, str]:
    stdout, stderr = io.StringIO(), io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        code = cli.main(list(argv))
    return code, stdout.getvalue(), stderr.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)

    def test_no_command_prints_help(self) -> None:
        code, out, _ = run_cli()
        self.assertEqual(code, 0)
        self.assertIn("usage: devkit", out)
        self.assertIn("organize", out)

    def test_help_exits_zero(self) -> None:
        with self.assertRaises(SystemExit) as raised:
            with redirect_stdout(io.StringIO()):
                cli.main(["--help"])
        self.assertEqual(raised.exception.code, 0)

    def test_version(self) -> None:
        buffer = io.StringIO()
        with self.assertRaises(SystemExit) as raised:
            with redirect_stdout(buffer):
                cli.main(["--version"])
        self.assertEqual(raised.exception.code, 0)
        self.assertIn(__version__, buffer.getvalue())

    def test_unknown_command_exits_two(self) -> None:
        with self.assertRaises(SystemExit) as raised:
            with redirect_stderr(io.StringIO()):
                cli.main(["nope"])
        self.assertEqual(raised.exception.code, 2)

    def test_organize_dry_run_then_apply(self) -> None:
        (self.root / "notes.txt").write_text("hello", encoding="utf-8")
        code, out, _ = run_cli("organize", str(self.root), "--json")
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertTrue(report["dry_run"])
        self.assertEqual(len(report["planned"]), 1)
        self.assertTrue((self.root / "notes.txt").exists())
        code, _, _ = run_cli("organize", str(self.root), "--apply", "--json")
        self.assertEqual(code, 0)
        self.assertTrue((self.root / "documents" / "notes.txt").is_file())

    def test_organize_missing_directory(self) -> None:
        code, _, err = run_cli("organize", str(self.root / "nope"))
        self.assertEqual(code, 1)
        self.assertIn("error:", err)

    def test_scaffold_list(self) -> None:
        code, out, _ = run_cli("scaffold", "--list")
        self.assertEqual(code, 0)
        for name in ("python-cli", "node-cli", "docs-only"):
            self.assertIn(name, out)

    def test_scaffold_requires_arguments(self) -> None:
        code, _, err = run_cli("scaffold")
        self.assertEqual(code, 2)
        self.assertIn("TEMPLATE and TARGET", err)

    def test_scaffold_creates_project(self) -> None:
        target = self.root / "new-project"
        code, out, _ = run_cli("scaffold", "python-cli", str(target))
        self.assertEqual(code, 0)
        self.assertTrue((target / "src" / "new_project" / "cli.py").is_file())
        self.assertIn("Created", out)

    def test_scaffold_non_empty_target_fails(self) -> None:
        target = self.root / "busy"
        target.mkdir()
        (target / "keep.txt").write_text("x", encoding="utf-8")
        code, _, err = run_cli("scaffold", "docs-only", str(target))
        self.assertEqual(code, 1)
        self.assertIn("not empty", err)

    def test_envcheck_json(self) -> None:
        code, out, _ = run_cli("envcheck", "--json", "--min-python", "3.8")
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertTrue(report["ok"])
        self.assertTrue(any(check["name"] == "python" for check in report["checks"]))

    def test_envcheck_required_missing_command(self) -> None:
        code, out, _ = run_cli("envcheck", "--json", "--require", "devkit-missing-command-xyz")
        self.assertEqual(code, 1)
        report = json.loads(out)
        self.assertFalse(report["ok"])

    def test_envcheck_invalid_min_python(self) -> None:
        code, _, err = run_cli("envcheck", "--min-python", "three.ten")
        self.assertEqual(code, 2)
        self.assertIn("invalid --min-python", err)

    def test_backup_and_restore(self) -> None:
        source = self.root / "source"
        source.mkdir()
        (source / "a.txt").write_text("alpha", encoding="utf-8")
        archive = self.root / "backup.zip"
        code, out, _ = run_cli("backup", str(source), "-o", str(archive), "--json")
        self.assertEqual(code, 0)
        self.assertTrue(archive.is_file())
        self.assertEqual(json.loads(out)["file_count"], 1)
        destination = self.root / "restored"
        code, _, _ = run_cli("restore", str(archive), str(destination), "--json")
        self.assertEqual(code, 0)
        self.assertEqual((destination / "a.txt").read_text(encoding="utf-8"), "alpha")

    def test_restore_missing_archive(self) -> None:
        code, _, err = run_cli("restore", str(self.root / "nope.zip"), str(self.root / "out"))
        self.assertEqual(code, 1)
        self.assertIn("error:", err)

    def test_readme_writes_file_and_stdout(self) -> None:
        spec = self.root / "project.json"
        spec.write_text(
            json.dumps({"name": "demo", "description": "Demo project."}), encoding="utf-8"
        )
        output = self.root / "README.md"
        code, _, _ = run_cli("readme", str(spec), "-o", str(output))
        self.assertEqual(code, 0)
        self.assertTrue(output.is_file())
        self.assertIn("# demo", output.read_text(encoding="utf-8"))
        code, out, _ = run_cli("readme", str(spec), "--stdout")
        self.assertEqual(code, 0)
        self.assertIn("Demo project.", out)

    def test_readme_invalid_spec(self) -> None:
        spec = self.root / "project.json"
        spec.write_text("{broken", encoding="utf-8")
        code, _, err = run_cli("readme", str(spec))
        self.assertEqual(code, 1)
        self.assertIn("error:", err)

    def test_audit_exit_codes(self) -> None:
        code, out, _ = run_cli("audit", str(self.root), "--json")
        self.assertEqual(code, 1)
        self.assertEqual(len(json.loads(out)["findings"]), 3)
        for name in ("README.md", "LICENSE", ".gitignore"):
            (self.root / name).write_text("x", encoding="utf-8")
        code, out, _ = run_cli("audit", str(self.root), "--json")
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["ok"])

    def test_audit_missing_directory(self) -> None:
        code, _, err = run_cli("audit", str(self.root / "nope"))
        self.assertEqual(code, 1)
        self.assertIn("error:", err)


if __name__ == "__main__":
    unittest.main()
