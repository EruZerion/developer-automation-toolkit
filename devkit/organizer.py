"""Organize the files of a directory into category folders by extension.

Safety model
------------
* Dry-run by default: nothing is moved unless ``apply=True``.
* Existing destination files are never overwritten unless ``force=True``.
* Every collision is reported, whether it was skipped or overwritten.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


class OrganizerError(Exception):
    """Raised when a directory cannot be organized."""


CATEGORIES: dict[str, set[str]] = {
    "images": {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".svg", ".webp", ".ico", ".tif", ".tiff", ".heic"},
    "documents": {".pdf", ".doc", ".docx", ".txt", ".md", ".rst", ".rtf", ".odt", ".tex", ".epub"},
    "spreadsheets": {".csv", ".tsv", ".xls", ".xlsx", ".ods"},
    "presentations": {".ppt", ".pptx", ".key", ".odp"},
    "audio": {".mp3", ".wav", ".flac", ".ogg", ".oga", ".m4a", ".aac", ".wma"},
    "video": {".mp4", ".mkv", ".mov", ".avi", ".webm", ".wmv", ".flv"},
    "archives": {".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar"},
    "code": {
        ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".java", ".kt", ".c", ".h",
        ".cpp", ".hpp", ".cs", ".go", ".rs", ".rb", ".php", ".swift", ".sh", ".bash",
        ".ps1", ".bat", ".sql", ".ipynb",
    },
    "data": {
        ".json", ".jsonl", ".yaml", ".yml", ".xml", ".toml", ".ini", ".cfg", ".conf",
        ".db", ".sqlite", ".parquet",
    },
    "executables": {".exe", ".msi", ".dll", ".so", ".dylib", ".bin", ".jar", ".apk", ".deb", ".rpm"},
    "fonts": {".ttf", ".otf", ".woff", ".woff2"},
}

EXTENSION_CATEGORY: dict[str, str] = {
    extension: category for category, extensions in CATEGORIES.items() for extension in extensions
}

OTHER_CATEGORY = "other"


@dataclass(frozen=True)
class PlanItem:
    """A single planned file operation."""

    source: Path
    destination: Path
    action: str  # "move", "overwrite" or "skip"

    def to_dict(self) -> dict[str, str]:
        return {
            "source": str(self.source),
            "destination": str(self.destination),
            "action": self.action,
        }


@dataclass
class OrganizeReport:
    """Outcome of :func:`organize`."""

    root: Path
    dry_run: bool
    plan: list[PlanItem] = field(default_factory=list)
    moved: list[Path] = field(default_factory=list)
    overwritten: list[Path] = field(default_factory=list)
    skipped: list[PlanItem] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def planned(self) -> list[PlanItem]:
        """Plan entries that would move or overwrite a file."""
        return [item for item in self.plan if item.action != "skip"]

    def to_dict(self) -> dict[str, object]:
        return {
            "root": str(self.root),
            "dry_run": self.dry_run,
            "planned": [item.to_dict() for item in self.planned],
            "skipped": [item.to_dict() for item in self.skipped],
            "moved": [str(path) for path in self.moved],
            "overwritten": [str(path) for path in self.overwritten],
            "errors": list(self.errors),
        }


def category_for(path: str | os.PathLike[str]) -> str:
    """Return the category folder for *path* based on its extension."""
    return EXTENSION_CATEGORY.get(Path(path).suffix.lower(), OTHER_CATEGORY)


def plan_organize(
    root: str | os.PathLike[str],
    *,
    force: bool = False,
    include_hidden: bool = False,
) -> list[PlanItem]:
    """Build the list of operations for *root* without touching the filesystem."""
    root_path = Path(root)
    if not root_path.is_dir():
        raise OrganizerError(f"not a directory: {root_path}")
    plan: list[PlanItem] = []
    for entry in sorted(root_path.iterdir(), key=lambda item: item.name.lower()):
        if not entry.is_file() or entry.is_symlink():
            continue
        if not include_hidden and entry.name.startswith("."):
            continue
        destination = root_path / category_for(entry) / entry.name
        if destination.exists():
            action = "overwrite" if force else "skip"
        else:
            action = "move"
        plan.append(PlanItem(source=entry, destination=destination, action=action))
    return plan


def organize(
    root: str | os.PathLike[str],
    *,
    apply: bool = False,
    force: bool = False,
    include_hidden: bool = False,
) -> OrganizeReport:
    """Plan (and optionally apply) organizing *root* by file extension.

    With ``apply=False`` (the default) the report only contains the plan; no
    file is touched. With ``apply=True`` files are moved into their category
    folder. Existing files are skipped unless ``force=True``.
    """
    root_path = Path(root)
    plan = plan_organize(root_path, force=force, include_hidden=include_hidden)
    report = OrganizeReport(root=root_path, dry_run=not apply, plan=plan)
    for item in plan:
        if item.action == "skip":
            report.skipped.append(item)
            continue
        if not apply:
            continue
        try:
            item.destination.parent.mkdir(parents=True, exist_ok=True)
            if item.action == "overwrite":
                if item.destination.is_dir():
                    raise IsADirectoryError(f"destination is a directory: {item.destination}")
                os.replace(item.source, item.destination)
                report.overwritten.append(item.destination)
            else:
                item.source.rename(item.destination)
                report.moved.append(item.destination)
        except OSError as exc:
            report.errors.append(f"{item.source}: {exc}")
    return report
