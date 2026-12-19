"""Inspect the local toolchain and report structured results.

The report is a plain dictionary so it can be printed as text or serialized
as JSON by the CLI.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass

_VERSION_RE = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?")


@dataclass
class CheckResult:
    """Result of a single environment check."""

    name: str
    required: bool = True
    found: bool = False
    path: str | None = None
    version: str | None = None
    ok: bool = False
    detail: str = ""

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def parse_version(text: str | None) -> tuple[int, ...]:
    """Return the first version tuple found in *text*, or ``()``."""
    if not text:
        return ()
    match = _VERSION_RE.search(text)
    if not match:
        return ()
    return tuple(int(part) for part in match.groups() if part is not None)


def version_at_least(found: tuple[int, ...], minimum: tuple[int, ...]) -> bool:
    """Compare two version tuples, padding the shorter one with zeros."""
    if not found:
        return False
    length = max(len(found), len(minimum))
    padded_found = tuple(found) + (0,) * (length - len(found))
    padded_minimum = tuple(minimum) + (0,) * (length - len(minimum))
    return padded_found >= padded_minimum


def check_command(
    name: str,
    *,
    required: bool = True,
    version_args: tuple[str, ...] = ("--version",),
    timeout: float = 15.0,
) -> CheckResult:
    """Check that *name* is on PATH and that it reports a version."""
    executable = shutil.which(name)
    if executable is None:
        return CheckResult(
            name=name,
            required=required,
            found=False,
            ok=False,
            detail="not found on PATH",
        )
    try:
        completed = subprocess.run(
            [executable, *version_args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return CheckResult(
            name=name,
            required=required,
            found=True,
            path=executable,
            ok=False,
            detail=f"could not run: {exc}",
        )
    output = (completed.stdout or "").strip() or (completed.stderr or "").strip()
    parsed = parse_version(output)
    version = ".".join(str(part) for part in parsed) if parsed else None
    first_line = output.splitlines()[0][:160] if output else ""
    ok = completed.returncode == 0
    detail = first_line
    if not ok and not detail:
        detail = f"exited with code {completed.returncode}"
    return CheckResult(
        name=name,
        required=required,
        found=True,
        path=executable,
        version=version,
        ok=ok,
        detail=detail,
    )


def check_python(*, required: bool = True, minimum: tuple[int, ...] = (3, 10)) -> CheckResult:
    """Check the running Python interpreter against *minimum*."""
    current = tuple(sys.version_info[:3])
    text = ".".join(str(part) for part in current)
    ok = version_at_least(current, minimum)
    detail = f"Python {text}"
    if not ok:
        detail += f" is older than required {'.'.join(str(part) for part in minimum)}"
    return CheckResult(
        name="python",
        required=required,
        found=True,
        path=sys.executable,
        version=text,
        ok=ok,
        detail=detail,
    )


def check_environment(
    required_commands: list[str] | tuple[str, ...] | None = None,
    *,
    min_python: tuple[int, ...] = (3, 10),
    optional_commands: tuple[str, ...] = ("node", "git"),
) -> dict[str, object]:
    """Run every check and return a JSON-serializable report.

    ``required_commands`` are commands that must exist for the report to be
    considered OK. ``node`` and ``git`` are reported but optional by default.
    """
    checks: list[CheckResult] = [check_python(minimum=min_python)]
    seen = {"python", *optional_commands}
    for name in optional_commands:
        checks.append(check_command(name, required=False))
    for name in required_commands or ():
        if name in seen:
            continue
        seen.add(name)
        checks.append(check_command(name, required=True))
    summary = {
        "total": len(checks),
        "ok": sum(1 for check in checks if check.ok),
        "failed": sum(1 for check in checks if not check.ok),
    }
    required_failures = [check.name for check in checks if check.required and not check.ok]
    return {
        "checks": [check.to_dict() for check in checks],
        "summary": summary,
        "ok": not required_failures,
        "required_failures": required_failures,
    }


def format_report(report: dict[str, object]) -> str:
    """Render a report from :func:`check_environment` as text."""
    lines = ["Environment check", "================="]
    for check in report.get("checks", []):  # type: ignore[union-attr]
        name = str(check.get("name", "?"))
        found = bool(check.get("found"))
        ok = bool(check.get("ok"))
        status = "OK" if ok else ("MISSING" if not found else "FAIL")
        role = "required" if check.get("required") else "optional"
        version = str(check.get("version") or "-")
        lines.append(f"[{status:<7}] {name:<12} {version:<14} ({role})")
        detail = str(check.get("detail") or "")
        if detail and not ok:
            lines.append(f"          {detail}")
    summary = report.get("summary", {})
    lines.append("")
    lines.append(
        f"{summary.get('ok', 0)}/{summary.get('total', 0)} checks passed; "
        f"overall: {'PASS' if report.get('ok') else 'FAIL'}"
    )
    return "\n".join(lines)
