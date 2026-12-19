"""Create, verify and restore zip backups with a SHA-256 manifest.

A backup archive contains the selected files plus ``manifest.json`` at the
root, which records the SHA-256 digest and size of every file. Restoring is
protected against path traversal and symlink entries.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

MANIFEST_NAME = "manifest.json"
MANIFEST_FORMAT = "devkit-backup"
MANIFEST_VERSION = 1
_CHUNK_SIZE = 1024 * 1024
_DRIVE_RE = re.compile(r"^[A-Za-z]:")


class BackupError(Exception):
    """Raised when a backup cannot be created, read or restored."""


class UnsafeArchiveError(BackupError):
    """Raised when an archive contains entries that are unsafe to restore."""


def sha256_file(path: str | os.PathLike[str], chunk_size: int = _CHUNK_SIZE) -> str:
    """Return the hex SHA-256 digest of *path*."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _collect_files(source: Path, exclude: set[Path]) -> tuple[list[Path], list[str]]:
    files: list[Path] = []
    skipped: list[str] = []
    for dirpath, dirnames, filenames in os.walk(source, followlinks=False):
        base = Path(dirpath)
        kept: list[str] = []
        for dirname in sorted(dirnames):
            candidate = base / dirname
            if candidate.resolve() in exclude:
                continue
            if candidate.is_symlink():
                skipped.append(candidate.relative_to(source).as_posix())
                continue
            kept.append(dirname)
        dirnames[:] = kept
        for filename in sorted(filenames):
            path = base / filename
            if path.resolve() in exclude:
                continue
            if path.is_symlink():
                skipped.append(path.relative_to(source).as_posix())
                continue
            if path.is_file():
                files.append(path)
    return files, skipped


def create_backup(
    source: str | os.PathLike[str],
    output: str | os.PathLike[str],
    *,
    compression: int = zipfile.ZIP_DEFLATED,
) -> dict[str, object]:
    """Zip *source* into *output* and write ``manifest.json`` inside it."""
    source_path = Path(source)
    if not source_path.is_dir():
        raise BackupError(f"source is not a directory: {source_path}")
    output_path = Path(output)
    excluded = {output_path.resolve()}
    files, skipped = _collect_files(source_path, excluded)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, object]] = []
    with zipfile.ZipFile(output_path, "w", compression=compression, allowZip64=True) as archive:
        for path in files:
            data = path.read_bytes()
            arcname = path.relative_to(source_path).as_posix()
            info = zipfile.ZipInfo.from_file(path, arcname)
            info.compress_type = compression
            archive.writestr(info, data)
            entries.append(
                {"path": arcname, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            )
        manifest = {
            "format": MANIFEST_FORMAT,
            "version": MANIFEST_VERSION,
            "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": source_path.name,
            "file_count": len(entries),
            "total_bytes": sum(int(entry["size"]) for entry in entries),
            "files": entries,
            "skipped": skipped,
        }
        archive.writestr(MANIFEST_NAME, json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return {
        "archive": str(output_path),
        "file_count": manifest["file_count"],
        "total_bytes": manifest["total_bytes"],
        "skipped": skipped,
        "manifest": manifest,
    }


def read_manifest(archive: str | os.PathLike[str]) -> dict:
    """Read and validate ``manifest.json`` from *archive*."""
    archive_path = Path(archive)
    if not archive_path.is_file():
        raise BackupError(f"archive not found: {archive_path}")
    try:
        with zipfile.ZipFile(archive_path) as handle:
            try:
                raw = handle.read(MANIFEST_NAME)
            except KeyError as exc:
                raise BackupError(f"{archive_path} does not contain {MANIFEST_NAME}") from exc
    except zipfile.BadZipFile as exc:
        raise BackupError(f"not a valid zip archive: {archive_path}") from exc
    try:
        manifest = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BackupError(f"invalid manifest in {archive_path}: {exc}") from exc
    if not isinstance(manifest, dict) or manifest.get("format") != MANIFEST_FORMAT:
        raise BackupError(f"unsupported manifest format in {archive_path}")
    if not isinstance(manifest.get("files"), list):
        raise BackupError(f"manifest in {archive_path} has no file list")
    return manifest


def verify_backup(archive: str | os.PathLike[str]) -> dict[str, object]:
    """Compare every archived file against the digest in its manifest."""
    manifest = read_manifest(archive)
    expected = {
        str(entry["path"]): str(entry["sha256"])
        for entry in manifest["files"]
        if isinstance(entry, dict) and "path" in entry and "sha256" in entry
    }
    missing: list[str] = []
    mismatched: list[str] = []
    with zipfile.ZipFile(archive) as handle:
        names = {
            name
            for name in handle.namelist()
            if name != MANIFEST_NAME and not name.endswith("/")
        }
        for path, digest in expected.items():
            if path not in names:
                missing.append(path)
                continue
            if hashlib.sha256(handle.read(path)).hexdigest() != digest:
                mismatched.append(path)
    unexpected = sorted(names - set(expected))
    return {
        "ok": not missing and not mismatched and not unexpected,
        "checked": len(expected),
        "missing": missing,
        "mismatched": mismatched,
        "unexpected": unexpected,
    }


def _safe_member_path(name: str) -> PurePosixPath:
    """Validate an archive member name and return it as a POSIX path."""
    normalized = name.replace("\\", "/").strip()
    if not normalized:
        raise ValueError("empty entry name")
    if normalized.endswith("/"):
        raise ValueError("directory entry")
    if normalized.startswith("/") or _DRIVE_RE.match(normalized):
        raise ValueError("absolute path")
    pure = PurePosixPath(normalized)
    if not pure.parts:
        raise ValueError("empty entry name")
    for part in pure.parts:
        if part == "..":
            raise ValueError("path traversal")
        if ":" in part:
            raise ValueError("drive or stream separator in name")
    return pure


def _is_symlink(info: zipfile.ZipInfo) -> bool:
    return stat.S_ISLNK((info.external_attr >> 16) & 0o170000)


def restore_backup(
    archive: str | os.PathLike[str],
    destination: str | os.PathLike[str],
    *,
    overwrite: bool = False,
    strict: bool = False,
) -> dict[str, object]:
    """Extract *archive* into *destination* after validating every entry.

    Entries that are absolute, contain ``..``, are symlinks or resolve outside
    *destination* are rejected. Existing files are skipped unless
    ``overwrite`` is true, and files whose digest does not match the manifest
    are reported as corrupted and not written.
    """
    manifest = read_manifest(archive)
    expected = {
        str(entry["path"]): str(entry["sha256"])
        for entry in manifest["files"]
        if isinstance(entry, dict) and "path" in entry and "sha256" in entry
    }
    destination_path = Path(destination)
    destination_path.mkdir(parents=True, exist_ok=True)
    root = destination_path.resolve()
    restored: list[str] = []
    skipped: list[str] = []
    rejected: list[dict[str, str]] = []
    corrupted: list[str] = []
    with zipfile.ZipFile(archive) as handle:
        for info in handle.infolist():
            if info.filename == MANIFEST_NAME or info.is_dir():
                continue
            try:
                relative = _safe_member_path(info.filename)
            except ValueError as exc:
                rejected.append({"path": info.filename, "reason": str(exc)})
                continue
            if _is_symlink(info):
                rejected.append(
                    {"path": info.filename, "reason": "symbolic link entries are not restored"}
                )
                continue
            target = destination_path.joinpath(*relative.parts)
            resolved = target.resolve()
            if resolved != root and root not in resolved.parents:
                rejected.append({"path": info.filename, "reason": "escapes destination directory"})
                continue
            if target.is_dir():
                rejected.append({"path": info.filename, "reason": "destination is a directory"})
                continue
            if target.exists() and not overwrite:
                skipped.append(relative.as_posix())
                continue
            data = handle.read(info)
            digest = expected.get(relative.as_posix())
            if digest is not None and hashlib.sha256(data).hexdigest() != digest:
                corrupted.append(relative.as_posix())
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            restored.append(relative.as_posix())
    if strict and rejected:
        raise UnsafeArchiveError(f"{len(rejected)} unsafe archive entry/entries rejected")
    return {
        "destination": str(destination_path),
        "restored": restored,
        "skipped": skipped,
        "rejected": rejected,
        "corrupted": corrupted,
    }
