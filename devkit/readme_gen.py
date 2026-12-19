"""Generate a README from a small ``project.json`` specification."""

from __future__ import annotations

import json
from pathlib import Path

REQUIRED_FIELDS = ("name",)


class SpecError(ValueError):
    """Raised when a project specification is missing or invalid."""


def load_spec(path: str | Path) -> dict:
    """Load and minimally validate a project specification."""
    spec_path = Path(path)
    try:
        raw = spec_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise SpecError(f"spec not found: {spec_path}") from exc
    try:
        spec = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SpecError(f"invalid JSON in {spec_path}: {exc}") from exc
    if not isinstance(spec, dict):
        raise SpecError(f"{spec_path}: project spec must be a JSON object")
    for field in REQUIRED_FIELDS:
        if not str(spec.get(field, "")).strip():
            raise SpecError(f"{spec_path}: missing required field '{field}'")
    return spec


def _as_list(value: object) -> list[object]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [item for item in value if item is not None and item != ""]
    return [value]


def _bullets(items: object) -> str:
    return "\n".join(f"- {item}" for item in _as_list(items))


def render_readme(spec: dict) -> str:
    """Render *spec* as Markdown and return the README text."""
    name = str(spec.get("name", "")).strip()
    if not name:
        raise SpecError("spec has no 'name'")
    lines: list[str] = [f"# {name}", ""]

    description = str(spec.get("description", "")).strip()
    if description:
        lines += [description, ""]

    features = _as_list(spec.get("features"))
    if features:
        lines += ["## Features", "", _bullets(features), ""]

    requirements = _as_list(spec.get("requirements"))
    if requirements:
        lines += ["## Requirements", "", _bullets(requirements), ""]

    install = spec.get("install")
    if install:
        lines += ["## Installation", ""]
        text = str(install).strip()
        if isinstance(install, (list, tuple)) or "\n" in text or text.startswith(
            ("git ", "pip ", "npm ", "python ", "$ ")
        ):
            lines += ["```bash", text, "```", ""]
        else:
            lines += [text, ""]

    commands = _as_list(spec.get("commands"))
    if commands:
        lines += ["## Usage", ""]
        for command in commands:
            if isinstance(command, dict):
                title = str(command.get("name", "")).strip()
                if title:
                    lines += [f"### {title}", ""]
                if command.get("description"):
                    lines += [str(command["description"]).strip(), ""]
                if command.get("example"):
                    lines += ["```bash", str(command["example"]).strip(), "```", ""]
            else:
                lines += ["```bash", str(command).strip(), "```", ""]

    usage = _as_list(spec.get("usage"))
    if usage:
        if not commands:
            lines += ["## Usage", ""]
        for block in usage:
            lines += ["```bash", str(block).strip(), "```", ""]

    structure = _as_list(spec.get("structure"))
    if structure:
        lines += ["## Project structure", "", "```", *[str(item) for item in structure], "```", ""]

    testing = str(spec.get("testing", "")).strip()
    if testing:
        lines += ["## Testing", "", "```bash", testing, "```", ""]

    roadmap = _as_list(spec.get("roadmap"))
    if roadmap:
        lines += ["## Roadmap", "", _bullets(roadmap), ""]

    contributing = str(spec.get("contributing", "")).strip()
    if contributing:
        lines += ["## Contributing", "", contributing, ""]

    license_name = str(spec.get("license", "MIT")).strip() or "MIT"
    author = str(spec.get("author", "")).strip()
    license_line = f"Released under the {license_name} License. See [LICENSE](LICENSE) for details."
    if author:
        license_line += f" Copyright (c) {author}."
    lines += ["## License", "", license_line, ""]

    return "\n".join(lines).rstrip("\n") + "\n"


def generate_readme(spec_path: str | Path, output_path: str | Path | None = None) -> Path:
    """Render the spec at *spec_path* and write it to *output_path*."""
    spec = load_spec(spec_path)
    text = render_readme(spec)
    destination = Path(output_path) if output_path else Path(spec_path).with_name("README.md")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8", newline="\n")
    return destination
