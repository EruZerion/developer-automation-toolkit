"""Project scaffolding from built-in templates.

Templates are plain dictionaries of ``relative path -> file content`` so the
generator needs no third-party packages and works fully offline.
"""

from __future__ import annotations

import re
from pathlib import Path

TEMPLATE_NAMES = ("python-cli", "node-cli", "docs-only")

_TEMPLATE_DESCRIPTIONS = {
    "python-cli": "Python package with a src layout, argparse CLI entry point and unittest suite.",
    "node-cli": "Node.js ESM command line package with a bin entry point and node:test suite.",
    "docs-only": "Documentation repository with a docs/ folder and an optional mkdocs.yml.",
}


class ScaffoldError(Exception):
    """Raised when a project skeleton cannot be created."""


def _module_name(name: str) -> str:
    module = re.sub(r"[^0-9a-zA-Z_]", "_", name.strip().lower())
    module = re.sub(r"_+", "_", module).strip("_") or "app"
    if module[0].isdigit():
        module = f"app_{module}"
    return module


def _slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "app"


def _render(files: dict[str, str], project_name: str) -> dict[str, str]:
    module = _module_name(project_name)
    slug = _slug(project_name)
    rendered: dict[str, str] = {}
    for relative, content in files.items():
        path = relative.replace("__MODULE__", module)
        rendered[path] = (
            content.replace("__MODULE__", module)
            .replace("__SLUG__", slug)
            .replace("__NAME__", project_name)
        )
    return rendered


_PYTHON_CLI: dict[str, str] = {
    ".gitignore": """__pycache__/
*.py[cod]
.venv/
venv/
.env
dist/
build/
*.egg-info/
.pytest_cache/
.mypy_cache/
.ruff_cache/
""",
    "README.md": """# __NAME__

A Python command line application scaffolded with **devkit**.

## Quick start

```bash
python src/__MODULE__/cli.py --help
python src/__MODULE__/cli.py devkit
```

## Test

```bash
python -m unittest discover -s tests -v
```
""",
    "pyproject.toml": """[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "__SLUG__"
version = "0.1.0"
description = "A Python CLI scaffolded with devkit."
requires-python = ">=3.10"

[project.scripts]
__SLUG__ = "__MODULE__.cli:main"

[tool.setuptools.packages.find]
where = ["src"]
""",
    "src/__MODULE__/__init__.py": '''"""__NAME__ package."""

__version__ = "0.1.0"

__all__ = ["__version__"]
''',
    "src/__MODULE__/cli.py": '''"""Command line entry point for __NAME__."""

from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="__SLUG__",
        description="__NAME__ command line interface.",
    )
    parser.add_argument("--version", action="version", version="__NAME__ 0.1.0")
    parser.add_argument("name", nargs="?", default="world", help="Name to greet (default: world).")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    print(f"Hello, {args.name}!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
''',
    "tests/test_cli.py": '''"""Tests for __MODULE__.cli."""

from __future__ import annotations

import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from __MODULE__.cli import build_parser, main  # noqa: E402


class CliTests(unittest.TestCase):
    def test_default_greeting(self) -> None:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            exit_code = main([])
        self.assertEqual(exit_code, 0)
        self.assertEqual(buffer.getvalue().strip(), "Hello, world!")

    def test_custom_name(self) -> None:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            exit_code = main(["devkit"])
        self.assertEqual(exit_code, 0)
        self.assertEqual(buffer.getvalue().strip(), "Hello, devkit!")

    def test_parser_prog_name(self) -> None:
        self.assertEqual(build_parser().prog, "__SLUG__")


if __name__ == "__main__":
    unittest.main()
''',
}

_NODE_CLI: dict[str, str] = {
    ".gitignore": """node_modules/
coverage/
dist/
.env
*.log
.DS_Store
""",
    "README.md": """# __NAME__

A Node.js command line application scaffolded with **devkit**.

## Quick start

```bash
node bin/index.js --help
node bin/index.js devkit
```

## Test

```bash
npm test
```
""",
    "package.json": """{
  "name": "__SLUG__",
  "version": "0.1.0",
  "description": "A Node.js CLI scaffolded with devkit.",
  "type": "module",
  "bin": {
    "__SLUG__": "./bin/index.js"
  },
  "scripts": {
    "start": "node bin/index.js",
    "test": "node --test"
  },
  "engines": {
    "node": ">=18"
  },
  "license": "MIT"
}
""",
    "bin/index.js": """#!/usr/bin/env node
import { pathToFileURL } from "node:url";
import { parseArgs } from "node:util";

export function greet(name = "world") {
  return `Hello, ${name}!`;
}

export function main(argv = process.argv.slice(2)) {
  const { values, positionals } = parseArgs({
    args: argv,
    allowPositionals: true,
    options: {
      help: { type: "boolean", short: "h", default: false },
      version: { type: "boolean", short: "v", default: false },
    },
  });

  if (values.help) {
    console.log("Usage: __SLUG__ [name] [--help] [--version]");
    return 0;
  }

  if (values.version) {
    console.log("__SLUG__ 0.1.0");
    return 0;
  }

  console.log(greet(positionals[0]));
  return 0;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  process.exitCode = main();
}
""",
    "test/index.test.js": """import assert from "node:assert/strict";
import test from "node:test";

import { greet } from "../bin/index.js";

test("greet uses the provided name", () => {
  assert.equal(greet("devkit"), "Hello, devkit!");
});

test("greet defaults to world", () => {
  assert.equal(greet(), "Hello, world!");
});
""",
}

_DOCS_ONLY: dict[str, str] = {
    ".gitignore": """site/
.DS_Store
""",
    "README.md": """# __NAME__

Documentation project scaffolded with **devkit**.

- `docs/index.md` - landing page
- `docs/getting-started.md` - first steps
- `docs/style-guide.md` - writing conventions
- `mkdocs.yml` - optional site configuration
""",
    "docs/index.md": """# __NAME__

Welcome to the documentation for __NAME__.

## Contents

- [Getting started](getting-started.md)
- [Style guide](style-guide.md)
""",
    "docs/getting-started.md": """# Getting started

1. Clone the repository.
2. Read `docs/index.md`.
3. Add your own pages next to this one.
""",
    "docs/style-guide.md": """# Style guide

- Use one `#` heading per page.
- Prefer short sentences and fenced code blocks with a language tag.
- Keep lines under 120 characters.
""",
    "mkdocs.yml": """site_name: __NAME__
nav:
  - Home: index.md
  - Getting started: getting-started.md
  - Style guide: style-guide.md
""",
}

_TEMPLATES: dict[str, dict[str, str]] = {
    "python-cli": _PYTHON_CLI,
    "node-cli": _NODE_CLI,
    "docs-only": _DOCS_ONLY,
}


def list_templates() -> list[dict[str, str]]:
    """Return the available templates with a short description."""
    return [
        {"name": name, "description": _TEMPLATE_DESCRIPTIONS[name]}
        for name in TEMPLATE_NAMES
    ]


def render_template(template: str, project_name: str) -> dict[str, str]:
    """Render *template* for *project_name* and return ``path -> content``."""
    try:
        files = _TEMPLATES[template]
    except KeyError:
        available = ", ".join(TEMPLATE_NAMES)
        raise ScaffoldError(f"unknown template '{template}'; available: {available}") from None
    return _render(files, project_name)


def scaffold(
    template: str,
    target: str | Path,
    *,
    project_name: str | None = None,
    force: bool = False,
) -> list[Path]:
    """Create the *template* skeleton in *target* and return created files.

    Refuses to write into an existing non-empty directory unless ``force`` is
    true. Individual files are only overwritten when ``force`` is true.
    """
    target_path = Path(target)
    name = project_name or target_path.name or "app"
    files = render_template(template, name)
    if target_path.exists():
        if not target_path.is_dir():
            raise ScaffoldError(f"target exists and is not a directory: {target_path}")
        if any(target_path.iterdir()) and not force:
            raise ScaffoldError(
                f"target directory is not empty: {target_path} (use --force to write anyway)"
            )
    created: list[Path] = []
    for relative, content in sorted(files.items()):
        destination = target_path / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8", newline="\n")
        created.append(destination)
    return created
