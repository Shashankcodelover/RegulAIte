"""Tests for the RegulAIte CLI (`regulaite audit`)."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.cli import main


HAZARDOUS_CONTRACT = (
    "1.1 Vendor shall indemnify Client regardless of fault for all losses.\n"
    "1.2 Client may terminate at any time without cause on 5 days notice.\n"
    "2.1 All data must be permanently destroyed within 30 days of termination.\n"
    "2.2 Vendor shall retain complete backups of all records for 3 years.\n"
    "3.1 Vendor agrees to a perpetual non-compete following termination.\n"
)

CLEAN_CONTRACT = (
    "1.1 Vendor shall provide cloud hosting services in a professional manner.\n"
    "2.1 Either party may terminate upon thirty days prior written notice.\n"
    "3.1 Confidentiality obligations apply equally to both parties.\n"
)


class TestRegulAIteCLI(unittest.TestCase):
    def _run_cli(self, argv, stdin_text=""):
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with (
            patch.object(sys, "stdin", io.StringIO(stdin_text)),
            contextlib.redirect_stdout(stdout_buf),
            contextlib.redirect_stderr(stderr_buf),
        ):
            code = main(argv)
        return code, stdout_buf.getvalue(), stderr_buf.getvalue()

    def test_audit_hazardous_file_json_and_gate_flags(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "risky.txt"
            path.write_text(HAZARDOUS_CONTRACT, encoding="utf-8")

            code, out, err = self._run_cli(["audit", str(path), "--json"])
            self.assertEqual(code, 0, msg=err)
            payload = json.loads(out)
            self.assertGreaterEqual(payload["overall_risk_score"], 50)
            self.assertGreaterEqual(len(payload["logic_conflicts"]), 1)

            code_risk, _, _ = self._run_cli(["audit", str(path), "--json", "--max-risk", "40"])
            self.assertEqual(code_risk, 1)

            code_z3, _, _ = self._run_cli(["audit", str(path), "--json", "--fail-on-contradiction"])
            self.assertEqual(code_z3, 1)

    def test_audit_clean_file_passes_strict_gates(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "clean.txt"
            path.write_text(CLEAN_CONTRACT, encoding="utf-8")

            code, out, err = self._run_cli(
                ["audit", str(path), "--json", "--max-risk", "30", "--fail-on-contradiction"]
            )
            self.assertEqual(code, 0, msg=err)
            payload = json.loads(out)
            self.assertLessEqual(payload["overall_risk_score"], 30)
            self.assertEqual(len(payload["logic_conflicts"]), 0)

    def test_audit_stdin_and_missing_file(self):
        code, out, err = self._run_cli(["audit", "-", "--json"], stdin_text=CLEAN_CONTRACT)
        self.assertEqual(code, 0, msg=err)
        payload = json.loads(out)
        self.assertEqual(payload["filename"], "stdin.txt")

        bad_code, _, bad_err = self._run_cli(["audit", "does_not_exist_12345.txt"])
        self.assertEqual(bad_code, 1)
        self.assertIn("not found", bad_err.lower())


if __name__ == "__main__":
    unittest.main()
