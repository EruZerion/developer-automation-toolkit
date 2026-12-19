# Security Policy

## Supported versions

The latest release on the `main` branch is supported with security fixes.

| Version | Supported |
| --- | --- |
| 1.x | Yes |
| < 1.0 | No |

## Reporting a vulnerability

Please **do not** open a public issue for security problems.

Use GitHub's private vulnerability reporting on this repository
("Security" tab -> "Report a vulnerability"), or email the maintainer at a
private address published on the GitHub profile
[EruZerion](https://github.com/EruZerion).

Please include:

- a description of the issue and its impact,
- the command or archive that triggers it,
- steps to reproduce, ideally with a minimal example,
- the `devkit` version (`python -m devkit --version`) and your Python version.

## What to expect

- Acknowledgement within 7 days.
- An assessment (accepted / needs info / declined) within 14 days.
- A fix or mitigation plan for accepted reports, with credit in the release
  notes unless you prefer to stay anonymous.

## Scope

Areas of particular interest:

- `devkit/backup.py` - archive extraction and path traversal protection,
  symlink handling, manifest validation.
- `devkit/organizer.py` - file moves and collision handling.
- `devkit/audit.py` - secret detection and redaction in reports.
- `devkit/scaffold.py` - path handling when writing generated files.

Out of scope: vulnerabilities that require the attacker to already control the
user's account, machine or local files with the user's privileges; findings in
dependencies (there are none); social engineering.

## Safety notes for users

`devkit audit` is a heuristic scanner, not a guarantee. A clean report does not
mean a repository contains no secrets. Treat restore archives as untrusted input
even though `devkit` validates them, and keep backups of important data before
restoring over existing files.
