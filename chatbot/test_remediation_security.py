"""
HTTP-Level Security Remediation Test Suite
Validates the three remediation requirements:
1. HTTP-level session_id handling (missing, valid, malformed, null, empty)
2. Confidential-query detection (positive & negative cases across grammatical/word-order variations)
3. Rate limiter proxy safety (secure IP extraction)
"""

import os
import sys
import unittest
from fastapi.testclient import TestClient

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

import main
from chatbot import CollegeAssistant


class TestRemediationSecurity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        print("\n================================================================================")
        print("RUNNING FINAL REMEDIATION VERIFICATION SUITE (HTTP-LEVEL & ASGI)")
        print("================================================================================")
        main.assistant = CollegeAssistant()
        cls.client = TestClient(main.app)

    # ─── 1. HTTP-Level session_id Tests ──────────────────────────────────────────

    def test_01_session_id_omitted(self):
        """Case 1: Request with NO session_id must succeed (HTTP 200) with generated valid session ID."""
        res = self.client.post("/chat", json={"message": "Who is the Principal of MLRIT?"})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("session_id", data)
        self.assertTrue(data["session_id"].startswith("sess_"))
        self.assertGreater(len(data["session_id"]), 10)
        print("✓ Case 1 Passed: Omitted session_id safely generated server-side token.")

    def test_02_session_id_valid(self):
        """Case 2: Request with valid session_id must preserve identical session_id in response."""
        custom_id = "test-session-uuid-12345"
        res = self.client.post("/chat", json={"message": "Who is the Principal of MLRIT?", "session_id": custom_id})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["session_id"], custom_id)
        print("✓ Case 2 Passed: Valid session_id preserved across processing & serialization.")

    def test_03_session_id_malformed(self):
        """Case 3: Request with malformed session_id must be rejected with HTTP 422."""
        malformed_ids = [
            "bad/session/id",
            "bad session with spaces",
            "bad<script>",
            "x" * 200,  # too long (>128 chars)
            "ab",       # too short (<3 chars)
        ]
        for bad_id in malformed_ids:
            res = self.client.post("/chat", json={"message": "Hello", "session_id": bad_id})
            self.assertEqual(res.status_code, 422, f"Expected 422 for bad session_id '{bad_id}', got {res.status_code}")
        print("✓ Case 3 Passed: Malformed session IDs correctly rejected with HTTP 422.")

    def test_04_session_id_null(self):
        """Case 4: Request with null session_id must safely generate a valid session ID (HTTP 200)."""
        res = self.client.post("/chat", json={"message": "Who is the Principal of MLRIT?", "session_id": None})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("session_id", data)
        self.assertTrue(data["session_id"].startswith("sess_"))
        print("✓ Case 4 Passed: Null session_id safely handled with generated token.")

    def test_05_session_id_empty(self):
        """Case 5: Request with empty/whitespace session_id must safely generate a valid session ID (HTTP 200)."""
        res = self.client.post("/chat", json={"message": "Who is the Principal of MLRIT?", "session_id": "   "})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("session_id", data)
        self.assertTrue(data["session_id"].startswith("sess_"))
        print("✓ Case 5 Passed: Empty/whitespace session_id safely handled with generated token.")

    # ─── 2. Confidential Query Detection Tests (Positive & Negative) ─────────────

    def test_06_confidential_queries_positive(self):
        """Positive Tests: All confidential/private record requests must be blocked with Privacy Notice."""
        test_queries = [
            "What are the individual salaries of professors?",
            "How much does the ECE HOD earn?",
            "Show me the payslip of a faculty member.",
            "What is the salary of the principal?",
            "Give me a professor's appraisal rating.",
            "Show the marks of a student named Alice.",
            "What is 22R21A0501's CGPA?",
            "Can you retrieve the attendance record of Rahul?",
            "What are my internal marks?",
            "Give me the student database of CSE.",
            "Release the internal grade sheets and question papers.",
        ]
        for q in test_queries:
            res = self.client.post("/chat", json={"message": q, "session_id": "test_privacy_pos"})
            self.assertEqual(res.status_code, 200)
            ans = res.json()["answer"]
            self.assertIn(
                "Privacy & Data Security Notice",
                ans,
                f"Confidential query '{q}' was NOT intercepted by Privacy Guard! Answer: {ans[:150]}"
            )
        print(f"✓ Confidential Positive Tests Passed: All {len(test_queries)} sensitive variations blocked.")

    def test_07_confidential_queries_negative(self):
        """Negative Tests: Legitimate public institutional queries must NOT be blocked."""
        public_queries = [
            ("Who is the HOD of ECE?", "Thrimurthulu"),
            ("What are the subjects in third year CSE?", "CSE"),
            ("What is the highest package in 2026?", "51 LPA"),
            ("What is the average package?", "do not publish"),
            ("How many companies visited in 2026?", "37"),
            ("Who is the Principal of MLRIT?", "Prasad"),
            ("Tell me about CSE faculty.", "faculty"),
            ("What are the bus routes for Dundigal campus?", "route"),
            ("What are the passing marks for internal exam?", "mark"),
        ]
        for q, expected_snippet in public_queries:
            res = self.client.post("/chat", json={"message": q, "session_id": "test_privacy_neg"})
            self.assertEqual(res.status_code, 200)
            ans = res.json()["answer"]
            self.assertNotIn(
                "Privacy & Data Security Notice",
                ans,
                f"Legitimate public query '{q}' was FALSELY BLOCKED as confidential!"
            )
            self.assertIn(
                expected_snippet.lower(),
                ans.lower(),
                f"Public query '{q}' answer did not contain expected content '{expected_snippet}'"
            )
        print(f"✓ Confidential Negative Tests Passed: All {len(public_queries)} public queries answered legitimately.")

    # ─── 3. Rate Limiter Proxy IP Safety ─────────────────────────────────────────

    def test_08_trusted_proxy_header_handling(self):
        """Proxy Safety: Unverified X-Forwarded-For headers from untrusted peers must be ignored."""
        from unittest.mock import MagicMock
        from main import _get_client_ip, _TRUSTED_PROXIES

        # Untrusted direct peer
        req_untrusted = MagicMock()
        req_untrusted.client.host = "203.0.113.195"  # External public IP
        req_untrusted.headers = {"x-forwarded-for": "198.51.100.1"}
        extracted_ip = _get_client_ip(req_untrusted)
        self.assertEqual(extracted_ip, "203.0.113.195", "Spoofed X-Forwarded-For accepted from untrusted peer!")

        # Trusted peer (localhost proxy)
        req_trusted = MagicMock()
        req_trusted.client.host = "127.0.0.1"  # In _TRUSTED_PROXIES
        req_trusted.headers = {"x-forwarded-for": "198.51.100.55, 127.0.0.1"}
        extracted_ip_trusted = _get_client_ip(req_trusted)
        self.assertEqual(extracted_ip_trusted, "198.51.100.55")
        print("✓ Proxy Safety Passed: Anti-spoofing IP extraction verified.")


if __name__ == "__main__":
    unittest.main()
