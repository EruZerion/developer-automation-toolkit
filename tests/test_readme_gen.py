"""Tests for devkit.readme_gen."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from devkit import readme_gen


class ReadmeGenTests(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)

    def write_spec(self, data: object) -> Path:
        path = self.root / "project.json"
        if isinstance(data, str):
            path.write_text(data, encoding="utf-8")
        else:
            path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_load_spec_requires_name(self) -> None:
        path = self.write_spec({"description": "no name"})
        with self.assertRaises(readme_gen.SpecError):
            readme_gen.load_spec(path)

    def test_load_spec_invalid_json(self) -> None:
        path = self.write_spec("{not json")
        with self.assertRaises(readme_gen.SpecError):
            readme_gen.load_spec(path)

    def test_load_spec_missing_file(self) -> None:
        with self.assertRaises(readme_gen.SpecError):
            readme_gen.load_spec(self.root / "nope.json")

    def test_load_spec_not_object(self) -> None:
        path = self.write_spec("[1, 2]")
        with self.assertRaises(readme_gen.SpecError):
            readme_gen.load_spec(path)

    def test_render_full_spec(self) -> None:
        spec = {
            "name": "demo-tool",
            "description": "A demo tool.",
            "features": ["Fast", "Offline"],
            "requirements": ["Python 3.10+"],
            "install": "pip install demo-tool",
            "commands": [
                {
                    "name": "organize",
                    "description": "Sort files.",
                    "example": "python -m demo organize .",
                }
            ],
            "structure": ["devkit/", "tests/"],
            "testing": "python -m unittest",
            "roadmap": ["Plugins"],
            "license": "MIT",
            "author": "EruZerion",
        }
        text = readme_gen.render_readme(spec)
        for expected in (
            "# demo-tool",
            "A demo tool.",
            "## Features",
            "- Fast",
            "## Installation",
            "pip install demo-tool",
            "### organize",
            "python -m demo organize .",
            "## Project structure",
            "devkit/",
            "## Testing",
            "## Roadmap",
            "- Plugins",
            "MIT License",
            "EruZerion",
        ):
            self.assertIn(expected, text)
        self.assertTrue(text.endswith("\n"))
        self.assertFalse(text.endswith("\n\n"))

    def test_render_minimal_spec(self) -> None:
        text = readme_gen.render_readme({"name": "tiny"})
        self.assertIn("# tiny", text)
        self.assertIn("## License", text)
        self.assertIn("MIT License", text)
        self.assertNotIn("## Features", text)

    def test_render_requires_name(self) -> None:
        with self.assertRaises(readme_gen.SpecError):
            readme_gen.render_readme({})

    def test_generate_readme_writes_file(self) -> None:
        path = self.write_spec({"name": "demo", "description": "Hello."})
        output = readme_gen.generate_readme(path)
        self.assertEqual(output, path.with_name("README.md"))
        self.assertIn("# demo", output.read_text(encoding="utf-8"))
        custom = self.root / "out" / "CUSTOM.md"
        readme_gen.generate_readme(path, custom)
        self.assertTrue(custom.is_file())

    def test_usage_blocks_and_list_install(self) -> None:
        spec = {
            "name": "demo",
            "install": ["git clone repo", "cd repo"],
            "usage": ["python -m demo --help"],
        }
        text = readme_gen.render_readme(spec)
        self.assertIn("git clone repo", text)
        self.assertIn("python -m demo --help", text)


if __name__ == "__main__":
    unittest.main()
