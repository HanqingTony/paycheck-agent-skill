"""Offline only. All network calls are replaced with local responses."""

import base64
import hashlib
import io
import json
import runpy
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from email.message import Message
from pathlib import Path
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / "skills" / "paycheck-agent-skill"
STATUS = SKILL / "scripts/status.py"
RECEIPT = SKILL / "scripts/receipt.py"
DEMO = SKILL / "references/demo.json"


class StatusTests(unittest.TestCase):
    def setUp(self):
        self.data = {
            "currency": "CNY",
            "renewal": False,
            "methods": ["GET", "POST"],
            "plans": {
                "basic": {
                    "service": "PayCheck 单次付款链路验证",
                    "amount": "0.20",
                    "enabled": True,
                    "includes_report": True,
                }
            },
        }

    def run_check(self, raw, status=200, content="application/json"):
        with patch("http.client.HTTPSConnection") as constructor:
            conn = constructor.return_value
            response = conn.getresponse.return_value
            response.status = status
            response.headers = Message()
            response.headers["Content-Type"] = content
            response.read.return_value = raw
            output = io.StringIO()
            with redirect_stdout(output):
                code = runpy.run_path(str(STATUS))["main"]()
            constructor.assert_called_once_with("paycheck.zweblab.top", timeout=8)
            conn.request.assert_called_once_with(
                "GET", "/v1/status", headers={"Accept": "application/json"}
            )
            conn.close.assert_called_once()
            self.assertNotIn("DO_NOT_ECHO", output.getvalue())
            self.assertEqual(json.loads(output.getvalue())["available"], code == 0)
            return code

    def test_read_only(self):
        self.assertEqual(self.run_check(json.dumps(self.data).encode()), 0)

    def test_no_redirect_or_error_echo(self):
        for status in (302, 307, 402, 503):
            self.assertEqual(self.run_check(b"DO_NOT_ECHO", status), 2)

    def test_reject_changed_terms(self):
        for key, value in (
            ("renewal", True),
            ("currency", "USD"),
            ("methods", ["GET"]),
        ):
            self.assertEqual(
                self.run_check(json.dumps({**self.data, key: value}).encode()), 2
            )
        for key, value in (
            ("includes_report", False),
            ("includes_report", 1),
            ("enabled", False),
            ("enabled", 1),
            ("amount", "1.00"),
            ("service", "DO_NOT_ECHO"),
        ):
            obj = json.loads(json.dumps(self.data))
            obj["plans"]["basic"][key] = value
            self.assertEqual(self.run_check(json.dumps(obj).encode()), 2)

    def test_missing_report_terms(self):
        del self.data["plans"]["basic"]["includes_report"]
        self.assertEqual(self.run_check(json.dumps(self.data).encode()), 2)

    def test_malformed_or_ambiguous(self):
        good = json.dumps(self.data).encode()
        for raw in (b"", b"[]", b" " * 8193 + good, b'{"renewal":true,' + good[1:]):
            self.assertEqual(self.run_check(raw), 2)
        self.assertEqual(self.run_check(good, content="text/html"), 2)


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.demo = json.loads(DEMO.read_bytes())

    def check(self, raw, expected=2):
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(RECEIPT)],
            input=raw,
            capture_output=True,
            timeout=5,
            check=False,
        )
        self.assertEqual(result.returncode, expected)
        self.assertFalse(result.stderr)
        self.assertEqual(json.loads(result.stdout)["receipt_match"], expected == 0)
        for key in ("trade_no", "id", "validation", "body_b64"):
            self.assertNotIn(self.demo[key].encode(), result.stdout)
        self.assertNotIn(b"DO_NOT_ECHO", result.stdout)

        return json.loads(result.stdout)

    def repack(self, body):
        raw = json.dumps(body).encode()
        packet = dict(self.demo)
        packet["body_b64"] = base64.b64encode(raw).decode()
        header = json.loads(base64.urlsafe_b64decode(packet["validation"] + "==="))
        header["sha256"] = packet["sha256"] = hashlib.sha256(raw).hexdigest()
        packet["validation"] = base64.urlsafe_b64encode(json.dumps(header).encode()).decode().rstrip("=")
        return json.dumps(packet).encode()

    def test_demo(self):
        result = self.check(DEMO.read_bytes(), 0)
        self.assertIn("60000", result["report"]["报价至验付"])
        self.assertEqual(result["report"]["资源关联"], "签名订单绑定")

    def test_report_promised_and_legacy(self):
        body = json.loads(base64.b64decode(self.demo["body_b64"]))
        del body["report"]
        self.check(self.repack(body))
        del self.demo["quote"]["includes_report"]
        self.assertNotIn("report", self.check(self.repack(body), 0))
        self.assertIn("report", self.check(json.dumps(self.demo).encode(), 0))

    def test_reject_false_claims_even_with_matching_digest(self):
        for name, bad in (("until_verified_ms", 3), ("until_verified_ms", False),
                          ("quoted_at", "2000-01-01T01:00:00"), ("proof_active", 1),
                          ("signature", "RSA"), ("resource", "other"), ("trade", "repeat"),
                          ("amount", "local"), ("order", None), ("includes_buyer_wait", False),
                          ("recovery", " ")):
            body = json.loads(base64.b64decode(self.demo["body_b64"]))
            body["report"][name] = bad
            self.check(self.repack(body))

    def test_gateway_binding_never_echoes_external_text(self):
        body = json.loads(base64.b64decode(self.demo["body_b64"]))
        body["report"].update(resource="gateway", recovery="DO_NOT_ECHO")
        result = self.check(self.repack(body), 0)
        self.assertEqual(result["report"]["资源关联"], "网关直接核对")

    def test_reject_wrong_transaction_or_body(self):
        for key, value in (
            ("trade_no", "X" * 32),
            ("id", "a" * 32),
            ("http_status", 402),
            ("validation", "DO_NOT_ECHO"),
            ("sha256", "0" * 64),
            ("body_b64", base64.b64encode(b"{}").decode()),
        ):
            self.check(json.dumps({**self.demo, key: value}).encode())

    def test_reject_other_quote(self):
        for key, value in (
            ("renewal", True),
            ("automatic_retry", True),
            ("includes_report", 1),
            ("amount", "1.00"),
            ("order", "PC" + "a" * 28),
            ("pay_before", "1999-01-01T00:00:00Z"),
        ):
            quote = {**self.demo["quote"], key: value}
            self.check(json.dumps({**self.demo, "quote": quote}).encode())

    def test_reject_invalid_input(self):
        for raw in (
            b"DO_NOT_ECHO",
            b" " * 65537,
            b'{"id":"bad",' + DEMO.read_bytes()[1:],
        ):
            self.check(raw)
