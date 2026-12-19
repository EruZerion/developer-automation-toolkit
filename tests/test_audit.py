"""Tests for devkit.audit."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from devkit import audit


def fake_credential_line(key: str, value: str) -> str:
    """Build a clearly fake credential line at runtime.

    The pieces are kept separate so the toolkit's own secret scan does not
    flag this test file when the repository audits itself.
    """
    return f'{key} = "{value}"\n'


class AuditTests(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)

    def write(self, relative: str, text: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_clean_repository_passes(self) -> None:
        self.write("README.md", "# demo\n")
        self.write("LICENSE", "MIT\n")
        self.write(".gitignore", "__pycache__/\n")
        self.write("app.py", "print('hello')\n")
        report = audit.audit_repo(self.root)
        self.assertTrue(report["ok"])
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["files_scanned"], 4)
        self.assertEqual(report["summary"]["total"], 0)

    def test_missing_required_files_reported(self) -> None:
        report = audit.audit_repo(self.root)
        missing = [f for f in report["findings"] if f["category"] == "missing-file"]
        self.assertEqual(len(missing), 3)
        self.assertEqual(
            {f["path"] for f in missing}, {"README.md", "LICENSE", ".gitignore"}
        )
        self.assertFalse(report["ok"])
        self.assertTrue(all(f["severity"] == "medium" for f in missing))

    def test_custom_required_files(self) -> None:
        self.write("pyproject.toml", "[project]\n")
        report = audit.audit_repo(self.root, required_files=("pyproject.toml", "README.md"))
        missing = [f for f in report["findings"] if f["category"] == "missing-file"]
        self.assertEqual([f["path"] for f in missing], ["README.md"])

    def test_large_file_reported(self) -> None:
        self.write("big.bin", "x" * 5000)
        report = audit.audit_repo(self.root, required_files=(), max_file_bytes=1000)
        large = [f for f in report["findings"] if f["category"] == "large-file"]
        self.assertEqual(len(large), 1)
        self.assertEqual(large[0]["path"], "big.bin")
        self.assertEqual(large[0]["severity"], "low")
        self.assertTrue(report["ok"])

    def test_very_large_file_is_medium(self) -> None:
        self.write("huge.bin", "x" * 20000)
        report = audit.audit_repo(self.root, required_files=(), max_file_bytes=1000)
        large = [f for f in report["findings"] if f["category"] == "large-file"]
        self.assertEqual(large[0]["severity"], "medium")
        self.assertFalse(report["ok"])

    def test_secret_scan_flags_dummy_credentials(self) -> None:
        aws_key = "AKIA" + "IOSFODNN7EXAMPLE"
        api_value = "fake_test_key_" + "do_not_use_1234567890"
        private_key_header = "-----BEGIN " + "RSA PRIVATE KEY-----"
        self.write(
            "config/settings.py",
            "\n".join(
                [
                    "# clearly fake test data - not real credentials",
                    f'AWS_ACCESS_KEY_ID = "{aws_key}"',
                    f'api_key = "{api_value}"',
                    private_key_header,
                    "FAKEFAKEFAKE",
                    "-----END RSA PRIVATE KEY-----",
                ]
            )
            + "\n",
        )
        report = audit.audit_repo(self.root, required_files=())
        secrets = [f for f in report["findings"] if f["category"] == "secret"]
        self.assertGreaterEqual(len(secrets), 3)
        severities = {f["severity"] for f in secrets}
        self.assertIn("high", severities)
        self.assertIn("critical", severities)
        self.assertEqual({f["path"] for f in secrets}, {"config/settings.py"})
        for finding in secrets:
            self.assertNotIn(aws_key, finding["message"])
            self.assertNotIn(api_value, finding["message"])
        self.assertIn("AKIA", " ".join(f["message"] for f in secrets))
        self.assertFalse(report["ok"])
        self.assertTrue(all(f["line"] for f in secrets))

    def test_secret_scan_can_be_disabled(self) -> None:
        self.write("app.py", fake_credential_line("api_key", "abcdefghijklmnop"))
        report = audit.audit_repo(self.root, required_files=(), secret_scan=False)
        self.assertEqual([f for f in report["findings"] if f["category"] == "secret"], [])

    def test_skipped_directories_are_not_scanned(self) -> None:
        self.write("node_modules/pkg/index.js", fake_credential_line("api_key", "abcdefghijklmnop"))
        self.write(".git/config", fake_credential_line("api_key", "abcdefghijklmnop"))
        report = audit.audit_repo(self.root, required_files=())
        self.assertEqual(report["findings"], [])

    def test_binary_files_are_not_secret_scanned(self) -> None:
        (self.root / "blob.bin").write_bytes(b"\x00\x01api_key = 'abcdefghijklmnop'\x00")
        report = audit.audit_repo(self.root, required_files=())
        self.assertEqual([f for f in report["findings"] if f["category"] == "secret"], [])

    def test_findings_sorted_by_severity(self) -> None:
        aws_key = "AKIA" + "IOSFODNN7EXAMPLE"
        self.write("a.py", f'AWS_KEY = "{aws_key}"\n')
        self.write("huge.bin", "x" * 20000)
        report = audit.audit_repo(self.root, max_file_bytes=1000)
        ranks = [audit.SEVERITY_ORDER[f["severity"]] for f in report["findings"]]
        self.assertEqual(ranks, sorted(ranks))

    def test_report_is_json_serializable(self) -> None:
        self.write("app.py", fake_credential_line("password", "hunter2hunter2"))
        report = audit.audit_repo(self.root)
        json.dumps(report)

    def test_missing_directory_raises(self) -> None:
        with self.assertRaises(audit.AuditError):
            audit.audit_repo(self.root / "nope")

    def test_negative_max_size_raises(self) -> None:
        with self.assertRaises(audit.AuditError):
            audit.audit_repo(self.root, max_file_bytes=-1)

    def test_scan_secrets_directly(self) -> None:
        path = self.write("t.txt", fake_credential_line("access_token", "abcdefghijklmnop"))
        findings = audit.scan_secrets(path, self.root)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].path, "t.txt")
        self.assertEqual(findings[0].line, 1)


if __name__ == "__main__":
    unittest.main()
