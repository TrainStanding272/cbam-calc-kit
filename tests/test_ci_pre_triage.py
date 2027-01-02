"""Unit tests for deterministic 0-token CI failure pre-triage."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import ci_pre_triage as cpt  # noqa: E402


class TestCiPreTriage(unittest.TestCase):
    def test_redacts_secrets_and_emails(self):
        raw = "API_KEY=supersecretvalue ghp_123456789012345678901234 user@example.com"
        out = cpt.redact_sensitive_text(raw)
        self.assertNotIn("supersecretvalue", out)
        self.assertNotIn("ghp_1234567890", out)
        self.assertNotIn("user@example.com", out)

    def test_deterministic_unittest_failure_uses_zero_api_calls(self):
        log = (
            "FAIL: test_demo (test_suite.Demo)\n"
            "Traceback (most recent call last):\n"
            "AssertionError: 1 != 2\n"
        )
        with tempfile.NamedTemporaryFile("w", delete=False) as tf:
            tf.write(log)
            path = tf.name
        try:
            with mock.patch("urllib.request.urlopen") as mocked_http:
                res = subprocess.run(
                    [sys.executable, str(REPO_ROOT / "scripts" / "ci_pre_triage.py"), "--log-file", path],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(res.returncode, 0, res.stderr)
                data = json.loads(res.stdout)
                self.assertEqual(data["mode"], "deterministic")
                self.assertTrue(data["needs_code_fix"])
                self.assertIn("AssertionError", data["error_line"])
                mocked_http.assert_not_called()
        finally:
            Path(path).unlink(missing_ok=True)

    def test_deterministic_formula_and_node_syntax(self):
        fe = cpt.extract_deterministic_triage("Workbook cell D4 evaluated to #REF!")
        self.assertIsNotNone(fe)
        self.assertEqual(fe["step"], "workbook_formula_check")
        ns = cpt.extract_deterministic_triage("SyntaxError: Unexpected token '}'")
        self.assertIsNotNone(ns)
        self.assertEqual(ns["step"], "node_syntax_check")


if __name__ == "__main__":
    unittest.main()
