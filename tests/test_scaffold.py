"""Tests for devkit.scaffold."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from devkit import scaffold


class ScaffoldTests(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)

    def test_list_templates(self) -> None:
        templates = scaffold.list_templates()
        names = [template["name"] for template in templates]
        self.assertEqual(sorted(names), ["docs-only", "node-cli", "python-cli"])
        for template in templates:
            self.assertTrue(template["description"])

    def test_python_cli_template_creates_valid_python(self) -> None:
        target = self.root / "demo"
        created = scaffold.scaffold("python-cli", target)
        self.assertTrue(created)
        for path in created:
            self.assertTrue(path.is_file())
            self.assertTrue(str(path.resolve()).startswith(str(target.resolve())))
        python_files = list(target.rglob("*.py"))
        self.assertGreaterEqual(len(python_files), 3)
        for path in python_files:
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
        self.assertTrue((target / "src" / "demo" / "cli.py").is_file())
        self.assertIn("Quick start", (target / "README.md").read_text(encoding="utf-8"))

    def test_python_cli_project_name_is_sanitized(self) -> None:
        target = self.root / "x"
        scaffold.scaffold("python-cli", target, project_name="My Cool-App")
        self.assertTrue((target / "src" / "my_cool_app" / "cli.py").is_file())
        self.assertIn("My Cool-App", (target / "README.md").read_text(encoding="utf-8"))

    def test_node_cli_template_has_valid_package_json(self) -> None:
        target = self.root / "node-demo"
        scaffold.scaffold("node-cli", target)
        package = json.loads((target / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(package["name"], "node-demo")
        self.assertIn("bin", package)
        for path in target.rglob("*.js"):
            self.assertTrue(path.read_text(encoding="utf-8").strip())
        node = shutil.which("node")
        if node:
            for path in target.rglob("*.js"):
                result = subprocess.run(
                    [node, "--check", str(path)],
                    capture_output=True,
                    text=True,
                    cwd=target,
                )
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_docs_only_template(self) -> None:
        target = self.root / "docs-demo"
        scaffold.scaffold("docs-only", target)
        self.assertTrue((target / "docs" / "index.md").is_file())
        self.assertTrue((target / "docs" / "getting-started.md").is_file())
        self.assertTrue((target / "mkdocs.yml").is_file())

    def test_unknown_template_raises(self) -> None:
        with self.assertRaises(scaffold.ScaffoldError):
            scaffold.scaffold("does-not-exist", self.root / "t")

    def test_refuses_non_empty_target_without_force(self) -> None:
        target = self.root / "busy"
        target.mkdir()
        (target / "keep.txt").write_text("keep", encoding="utf-8")
        with self.assertRaises(scaffold.ScaffoldError):
            scaffold.scaffold("docs-only", target)
        self.assertEqual((target / "keep.txt").read_text(encoding="utf-8"), "keep")

    def test_force_writes_into_non_empty_target(self) -> None:
        target = self.root / "busy"
        target.mkdir()
        (target / "README.md").write_text("old", encoding="utf-8")
        scaffold.scaffold("docs-only", target, force=True)
        self.assertNotEqual((target / "README.md").read_text(encoding="utf-8"), "old")

    def test_target_that_is_a_file_raises(self) -> None:
        target = self.root / "file.txt"
        target.write_text("x", encoding="utf-8")
        with self.assertRaises(scaffold.ScaffoldError):
            scaffold.scaffold("docs-only", target)


if __name__ == "__main__":
    unittest.main()
