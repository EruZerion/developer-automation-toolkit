"""Command line interface for the Developer Automation Toolkit.

Run ``python -m devkit --help`` (or ``devkit --help`` when installed) to see
the available subcommands.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, audit, backup, envcheck, organizer, readme_gen, scaffold


def _parse_version_option(text: str) -> tuple[int, ...] | None:
    parts = [part for part in text.split(".") if part]
    try:
        version = tuple(int(part) for part in parts)
    except ValueError:
        return None
    return version or None


def _print_organize_report(report: organizer.OrganizeReport) -> None:
    if report.dry_run:
        print("DRY RUN - no files were moved. Re-run with --apply to move files.")
        for item in report.planned:
            verb = "Overwrite" if item.action == "overwrite" else "Move"
            print(f"{verb}: {item.source.name} -> {item.destination}")
        for item in report.skipped:
            print(f"Skip (collision): {item.source.name} -> {item.destination} (use --force to overwrite)")
    else:
        for path in report.moved:
            print(f"Moved: {path}")
        for path in report.overwritten:
            print(f"Overwritten: {path}")
        for item in report.skipped:
            print(f"Skipped (collision): {item.source.name} -> {item.destination}")
        if not report.moved and not report.overwritten and not report.skipped:
            print("Nothing to organize.")
    for error in report.errors:
        print(f"Error: {error}", file=sys.stderr)


def _print_audit_report(report: dict) -> None:
    print(f"Audit of {report['root']} ({report['files_scanned']} file(s) scanned)")
    findings = report["findings"]
    if not findings:
        print("No findings.")
    for finding in findings:
        location = str(finding["path"])
        if finding.get("line"):
            location += f":{finding['line']}"
        print(f"[{str(finding['severity']).upper():<8}] {str(finding['category']):<12} {location}: {finding['message']}")
    summary = report["summary"]
    print(
        "Summary: {total} finding(s) - critical={critical} high={high} medium={medium} low={low} info={info}".format(
            **summary
        )
    )


def cmd_organize(args: argparse.Namespace) -> int:
    try:
        report = organizer.organize(
            args.directory,
            apply=args.apply,
            force=args.force,
            include_hidden=args.include_hidden,
        )
    except organizer.OrganizerError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        _print_organize_report(report)
    return 1 if report.errors else 0


def cmd_scaffold(args: argparse.Namespace) -> int:
    if args.list_templates:
        for template in scaffold.list_templates():
            print(f"{template['name']:<12} {template['description']}")
        return 0
    if not args.template or not args.target:
        print("error: TEMPLATE and TARGET are required unless --list is used", file=sys.stderr)
        return 2
    try:
        created = scaffold.scaffold(
            args.template,
            args.target,
            project_name=args.name,
            force=args.force,
        )
    except scaffold.ScaffoldError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    target = Path(args.target)
    print(f"Created {len(created)} file(s) in {target.resolve()}:")
    for path in created:
        print(f"  {path.relative_to(target)}")
    return 0


def cmd_envcheck(args: argparse.Namespace) -> int:
    minimum = _parse_version_option(args.min_python)
    if minimum is None:
        print(f"error: invalid --min-python value: {args.min_python}", file=sys.stderr)
        return 2
    report = envcheck.check_environment(required_commands=args.require, min_python=minimum)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(envcheck.format_report(report))
    return 0 if report["ok"] else 1


def cmd_backup(args: argparse.Namespace) -> int:
    try:
        result = backup.create_backup(args.source, args.output)
    except (backup.BackupError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(
            json.dumps(
                {
                    "archive": result["archive"],
                    "file_count": result["file_count"],
                    "total_bytes": result["total_bytes"],
                    "skipped": result["skipped"],
                },
                indent=2,
            )
        )
    else:
        print(f"Backup written: {result['archive']}")
        print(f"Files: {result['file_count']} ({result['total_bytes']} bytes)")
        if result["skipped"]:
            print(f"Skipped symlinks: {len(result['skipped'])}")
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    try:
        result = backup.restore_backup(args.archive, args.destination, overwrite=args.force)
    except (backup.BackupError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Restored {len(result['restored'])} file(s) into {result['destination']}")
        if result["skipped"]:
            print(f"Skipped existing: {len(result['skipped'])} (use --force to overwrite)")
        for item in result["rejected"]:
            print(f"Rejected {item['path']}: {item['reason']}", file=sys.stderr)
        for path in result["corrupted"]:
            print(f"Corrupted (checksum mismatch, not restored): {path}", file=sys.stderr)
    return 1 if result["rejected"] or result["corrupted"] else 0


def cmd_readme(args: argparse.Namespace) -> int:
    try:
        spec = readme_gen.load_spec(args.spec)
        text = readme_gen.render_readme(spec)
    except readme_gen.SpecError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.stdout:
        print(text, end="")
        return 0
    output = Path(args.output) if args.output else Path(args.spec).with_name("README.md")
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8", newline="\n")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {output}")
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    try:
        report = audit.audit_repo(
            args.directory,
            required_files=args.require,
            max_file_bytes=args.max_size,
            secret_scan=not args.no_secrets,
        )
    except audit.AuditError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        _print_audit_report(report)
    return 0 if report["ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    """Build the argparse parser with every subcommand."""
    parser = argparse.ArgumentParser(
        prog="devkit",
        description="Developer Automation Toolkit - offline helpers for everyday repository chores.",
        epilog="Run 'devkit <command> --help' for command specific options.",
    )
    parser.add_argument("--version", action="version", version=f"devkit {__version__}")
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")

    organize_parser = subparsers.add_parser(
        "organize",
        help="Sort files into category folders (dry-run by default).",
        description=(
            "Group the files of a directory into per-category folders based on their "
            "extension. Nothing is moved unless --apply is given."
        ),
    )
    organize_parser.add_argument("directory", help="Directory whose files should be organized.")
    organize_parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually move files (without this flag the command only prints a plan).",
    )
    organize_parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing destination files instead of skipping them.",
    )
    organize_parser.add_argument(
        "--include-hidden",
        action="store_true",
        help="Also organize dotfiles.",
    )
    organize_parser.add_argument("--json", action="store_true", help="Print the report as JSON.")
    organize_parser.set_defaults(handler=cmd_organize)

    scaffold_parser = subparsers.add_parser(
        "scaffold",
        help="Generate a project skeleton from a template.",
        description="Create a ready-to-run project skeleton. Use --list to see the templates.",
    )
    scaffold_parser.add_argument("template", nargs="?", help="Template name (see --list).")
    scaffold_parser.add_argument("target", nargs="?", help="Directory to create the project in.")
    scaffold_parser.add_argument(
        "--name",
        help="Project name used inside the generated files (defaults to the target folder name).",
    )
    scaffold_parser.add_argument(
        "--list",
        action="store_true",
        dest="list_templates",
        help="List available templates and exit.",
    )
    scaffold_parser.add_argument(
        "--force",
        action="store_true",
        help="Write into a non-empty directory and overwrite existing files.",
    )
    scaffold_parser.set_defaults(handler=cmd_scaffold)

    envcheck_parser = subparsers.add_parser(
        "envcheck",
        help="Check python/node/git versions and required commands.",
        description="Inspect the local toolchain and print a structured report (text or JSON).",
    )
    envcheck_parser.add_argument(
        "--require",
        action="append",
        default=[],
        metavar="COMMAND",
        help="Command that must be available (repeatable).",
    )
    envcheck_parser.add_argument(
        "--min-python",
        default="3.10",
        metavar="VERSION",
        help="Minimum supported Python version (default: 3.10).",
    )
    envcheck_parser.add_argument("--json", action="store_true", help="Print the report as JSON.")
    envcheck_parser.set_defaults(handler=cmd_envcheck)

    backup_parser = subparsers.add_parser(
        "backup",
        help="Zip a directory with a SHA-256 manifest.",
        description="Create a zip archive of a directory plus manifest.json containing a SHA-256 digest per file.",
    )
    backup_parser.add_argument("source", help="Directory to back up.")
    backup_parser.add_argument("-o", "--output", required=True, help="Path of the zip archive to write.")
    backup_parser.add_argument("--json", action="store_true", help="Print the result as JSON.")
    backup_parser.set_defaults(handler=cmd_backup)

    restore_parser = subparsers.add_parser(
        "restore",
        help="Restore a devkit backup archive safely.",
        description=(
            "Extract a backup archive into a directory. Absolute paths, '..' entries and "
            "symlinks are rejected, and files are verified against the manifest."
        ),
    )
    restore_parser.add_argument("archive", help="Backup archive created by 'devkit backup'.")
    restore_parser.add_argument("destination", help="Directory to restore into.")
    restore_parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite files that already exist in the destination.",
    )
    restore_parser.add_argument("--json", action="store_true", help="Print the result as JSON.")
    restore_parser.set_defaults(handler=cmd_restore)

    readme_parser = subparsers.add_parser(
        "readme",
        help="Generate a README from a project.json spec.",
        description="Render a README.md from a small JSON specification.",
    )
    readme_parser.add_argument("spec", help="Path to project.json.")
    readme_parser.add_argument(
        "-o",
        "--output",
        help="Output file (default: README.md next to the spec).",
    )
    readme_parser.add_argument(
        "--stdout",
        action="store_true",
        help="Print the README instead of writing a file.",
    )
    readme_parser.set_defaults(handler=cmd_readme)

    audit_parser = subparsers.add_parser(
        "audit",
        help="Audit a repository for missing files, large files and secrets.",
        description=(
            "Scan a repository directory for required files, oversized files and "
            "common hard-coded credential patterns. Secret values are redacted."
        ),
    )
    audit_parser.add_argument("directory", help="Repository directory to audit.")
    audit_parser.add_argument(
        "--require",
        action="append",
        default=None,
        metavar="FILE",
        help="Required file (repeatable; default: README.md, LICENSE, .gitignore).",
    )
    audit_parser.add_argument(
        "--max-size",
        type=int,
        default=audit.DEFAULT_MAX_FILE_BYTES,
        metavar="BYTES",
        help=f"Large file threshold in bytes (default: {audit.DEFAULT_MAX_FILE_BYTES}).",
    )
    audit_parser.add_argument(
        "--no-secrets",
        action="store_true",
        help="Skip the secret pattern scan.",
    )
    audit_parser.add_argument("--json", action="store_true", help="Print the report as JSON.")
    audit_parser.set_defaults(handler=cmd_audit)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point used by ``python -m devkit`` and the console script."""
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_help()
        return 0
    return int(handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
