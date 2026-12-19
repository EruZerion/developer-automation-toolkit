"""Audit a repository directory for common problems.

Checks performed:
* required files (README, LICENSE, .gitignore by default),
* oversized files,
* obviously hard-coded credentials (AWS key IDs, private keys, generic
  ``api_key =`` style assignments, GitHub/Slack tokens).

Matched secret values are redacted before they end up in a report.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_REQUIRED_FILES: tuple[str, ...] = ("README.md", "LICENSE", ".gitignore")
DEFAULT_MAX_FILE_BYTES = 1024 * 1024
MAX_SECRET_SCAN_BYTES = 5 * 1024 * 1024

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv", "env",
    "dist", "build", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".tox",
    ".idea", ".vscode", "site-packages", ".eggs",
}

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
FAILING_SEVERITIES = ("critical", "high", "medium")

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str], str, str], ...] = (
    (
        "aws-access-key-id",
        re.compile(r"\b(?:AKIA|ASIA|AIDA|AROA)[0-9A-Z]{16}\b"),
        "high",
        "Possible AWS access key ID",
    ),
    (
        "private-key",
        re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"),
        "critical",
        "Private key material",
    ),
    (
        "github-token",
        re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
        "high",
        "Possible GitHub token",
    ),
    (
        "slack-token",
        re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"),
        "high",
        "Possible Slack token",
    ),
    (
        "generic-api-key",
        re.compile(
            r"(?i)\b(?:api[_-]?key|apikey|secret[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)"
            r"\b\s*[:=]\s*['\"]?([A-Za-z0-9_\-]{12,})"
        ),
        "medium",
        "Generic credential assignment",
    ),
    (
        "password-assignment",
        re.compile(r"(?i)\bpassword\b\s*[:=]\s*['\"]([^'\"\s]{8,})['\"]"),
        "medium",
        "Hard-coded password",
    ),
)


class AuditError(Exception):
    """Raised when a directory cannot be audited."""


@dataclass(frozen=True)
class Finding:
    """A single audit finding."""

    severity: str
    category: str
    path: str
    message: str
    line: int | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "severity": self.severity,
            "category": self.category,
            "path": self.path,
            "message": self.message,
            "line": self.line,
        }


def _redact(value: str) -> str:
    if len(value) <= 4:
        return "*" * len(value)
    return value[:4] + "*" * max(4, len(value) - 4)


def _iter_repo_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        base = Path(dirpath)
        dirnames[:] = sorted(
            dirname
            for dirname in dirnames
            if dirname not in SKIP_DIRS and not (base / dirname).is_symlink()
        )
        for filename in sorted(filenames):
            path = base / filename
            if path.is_symlink() or not path.is_file():
                continue
            yield path


def scan_secrets(path: str | os.PathLike[str], root: str | os.PathLike[str]) -> list[Finding]:
    """Scan a single text file for credential patterns."""
    file_path = Path(path)
    root_path = Path(root)
    try:
        raw = file_path.read_bytes()
    except OSError:
        return []
    if b"\x00" in raw[:8192]:
        return []
    try:
        relative = file_path.relative_to(root_path).as_posix()
    except ValueError:
        relative = file_path.as_posix()
    text = raw.decode("utf-8", errors="replace")
    findings: list[Finding] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        for pattern_name, pattern, severity, message in SECRET_PATTERNS:
            match = pattern.search(line)
            if match is None:
                continue
            matched_value = match.group(1) if match.lastindex else match.group(0)
            findings.append(
                Finding(
                    severity=severity,
                    category="secret",
                    path=relative,
                    line=line_number,
                    message=f"{message} ({pattern_name}): {_redact(matched_value)}",
                )
            )
    return findings


def audit_repo(
    root: str | os.PathLike[str],
    *,
    required_files: tuple[str, ...] | list[str] | None = None,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    secret_scan: bool = True,
) -> dict[str, object]:
    """Audit *root* and return a JSON-serializable report."""
    root_path = Path(root)
    if not root_path.is_dir():
        raise AuditError(f"not a directory: {root_path}")
    if max_file_bytes < 0:
        raise AuditError("max_file_bytes must be zero or positive")
    required = tuple(DEFAULT_REQUIRED_FILES if required_files is None else required_files)
    findings: list[Finding] = []
    for name in required:
        if not (root_path / name).exists():
            findings.append(
                Finding("medium", "missing-file", name, f"Required file is missing: {name}")
            )
    files = list(_iter_repo_files(root_path))
    for path in files:
        relative = path.relative_to(root_path).as_posix()
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size > max_file_bytes:
            severity = "medium" if size > max_file_bytes * 10 else "low"
            findings.append(
                Finding(
                    severity,
                    "large-file",
                    relative,
                    f"File is {size} bytes (limit {max_file_bytes})",
                )
            )
        if secret_scan and size <= min(max_file_bytes, MAX_SECRET_SCAN_BYTES):
            findings.extend(scan_secrets(path, root_path))
    findings.sort(key=lambda finding: (SEVERITY_ORDER[finding.severity], finding.path, finding.line or 0))
    summary = {
        severity: sum(1 for finding in findings if finding.severity == severity)
        for severity in SEVERITY_ORDER
    }
    summary["total"] = len(findings)
    ok = all(summary.get(severity, 0) == 0 for severity in FAILING_SEVERITIES)
    return {
        "root": str(root_path),
        "files_scanned": len(files),
        "findings": [finding.to_dict() for finding in findings],
        "summary": summary,
        "ok": ok,
    }
