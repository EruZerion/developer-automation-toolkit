"""Tests for devkit.envcheck."""

from __future__ import annotations

import json
import unittest

from devkit import envcheck

MISSING_COMMAND = "devkit-command-that-does-not-exist-xyz"


class VersionHelperTests(unittest.TestCase):
    def test_parse_version(self) -> None:
        self.assertEqual(envcheck.parse_version("Python 3.12.4"), (3, 12, 4))
        self.assertEqual(envcheck.parse_version("v20.11.1"), (20, 11, 1))
        self.assertEqual(envcheck.parse_version("git version 2.43.0.windows.1"), (2, 43, 0))
        self.assertEqual(envcheck.parse_version("no version here"), ())
        self.assertEqual(envcheck.parse_version(""), ())
        self.assertEqual(envcheck.parse_version(None), ())

    def test_version_at_least(self) -> None:
        self.assertTrue(envcheck.version_at_least((3, 10, 1), (3, 10)))
        self.assertTrue(envcheck.version_at_least((4,), (3, 10)))
        self.assertFalse(envcheck.version_at_least((3, 9), (3, 10)))
        self.assertFalse(envcheck.version_at_least((), (3, 10)))


class CheckTests(unittest.TestCase):
    def test_missing_command_is_reported(self) -> None:
        result = envcheck.check_command(MISSING_COMMAND)
        self.assertFalse(result.found)
        self.assertFalse(result.ok)
        self.assertIsNone(result.path)
        self.assertIn("not found", result.detail)

    def test_python_check_passes(self) -> None:
        result = envcheck.check_python(minimum=(3, 8))
        self.assertTrue(result.found)
        self.assertTrue(result.ok)
        self.assertEqual(result.name, "python")
        self.assertTrue(result.version)

    def test_python_check_fails_for_impossible_minimum(self) -> None:
        result = envcheck.check_python(minimum=(99, 0))
        self.assertFalse(result.ok)
        self.assertIn("older than required", result.detail)

    def test_environment_report_is_ok(self) -> None:
        report = envcheck.check_environment(min_python=(3, 8))
        self.assertTrue(report["ok"])
        self.assertEqual(report["required_failures"], [])
        names = [check["name"] for check in report["checks"]]
        self.assertIn("python", names)
        self.assertIn("node", names)
        self.assertIn("git", names)
        self.assertEqual(report["summary"]["total"], len(report["checks"]))

    def test_required_missing_command_fails_report(self) -> None:
        report = envcheck.check_environment(
            required_commands=[MISSING_COMMAND], min_python=(3, 8)
        )
        self.assertFalse(report["ok"])
        self.assertIn(MISSING_COMMAND, report["required_failures"])

    def test_report_is_json_serializable(self) -> None:
        report = envcheck.check_environment(min_python=(3, 8))
        payload = json.dumps(report)
        self.assertIn("python", payload)

    def test_format_report_contains_summary(self) -> None:
        report = envcheck.check_environment(min_python=(3, 8))
        text = envcheck.format_report(report)
        self.assertIn("Environment check", text)
        self.assertIn("overall: PASS", text)


if __name__ == "__main__":
    unittest.main()
