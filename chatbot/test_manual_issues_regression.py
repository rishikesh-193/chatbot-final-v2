"""
Regression suite for manual testing fixes:
1. Removal of user-facing source metadata & citations (while keeping internal `sources` tracking)
2. Interactive syllabus selection flow (Regulation -> Department -> Semester -> PDF button) & typos
3. Syllabus vs EAMCET closing rank routing precedence ("1 st year syllabus", genuine EAMCET cutoffs)
4. Clean deterministic RAG/live website fallbacks & structured department overviews ("tell about cse")
   under both normal execution, simulated Groq HTTP 429, and offline website fallback.
"""
import asyncio
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import main as api_main
from chatbot import CollegeAssistant
from live_faculty import LiveFacultyResolver
from live_website import LiveWebsiteManager


METADATA_FORBIDDEN = [
    "[Source 1",
    "[Source 2",
    "Verified from live website",
    "Verified live from",
    "CACHED FALLBACK",
    "LIVE WEBSITE |",
    "Fetched:",
    "*Source: Official MLRIT Knowledge Base*",
    "Fallback notice:",
]

BOILERPLATE_FORBIDDEN = [
    "Contact the Institute",
    "Home/",
    "← Academics",
    "Explore →",
    "Source: mlrit.ac.in",
    "\\'s",
    "Current **Head(s) of Department (HOD)** for",
]


def _assert_clean_user_text(testcase: unittest.TestCase, answer: str, query_label: str) -> None:
    testcase.assertTrue(bool(answer and answer.strip()), f"Empty answer for '{query_label}'")
    for marker in METADATA_FORBIDDEN:
        testcase.assertNotIn(
            marker.lower(),
            answer.lower(),
            f"Leaked source metadata '{marker}' in answer for '{query_label}':\n{answer}",
        )
    for noise in BOILERPLATE_FORBIDDEN:
        testcase.assertNotIn(
            noise.lower(),
            answer.lower(),
            f"Leaked raw website boilerplate '{noise}' in answer for '{query_label}':\n{answer}",
        )
    # Check no raw markdown headings (e.g. '## Title') remain unformatted
    for line in answer.splitlines():
        testcase.assertFalse(
            line.lstrip().startswith("#"),
            f"Unrendered markdown heading in answer for '{query_label}': {line}",
        )


class ManualIssuesRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assistant = CollegeAssistant()
        api_main.assistant = cls.assistant
        cls.client = TestClient(api_main.app)

    def _post_chat(self, message: str, session_id: str) -> dict:
        resp = self.client.post("/chat", json={"message": message, "session_id": session_id})
        self.assertEqual(resp.status_code, 200, f"/chat failed for '{message}': {resp.text}")
        return resp.json()

    # ── 1. Exact Manual Queries via FastAPI POST /chat ──────────────────────
    def test_01_exact_manual_queries_via_fastapi(self):
        # A. Tell me about admissions.
        adm = self._post_chat("Tell me about admissions.", "reg_manual_adm")
        _assert_clean_user_text(self, adm["answer"], "Tell me about admissions.")
        self.assertTrue(
            any(k in adm["answer"].lower() for k in ("eapcet", "eamcet", "admission", "eligibility", "counselling")),
            f"Admissions response lacked expected admission content: {adm['answer']}",
        )
        self.assertIsInstance(adm.get("sources"), list)

        # B. 1 st year syllabus -> MUST route to syllabus (NOT EAMCET closing ranks!)
        s1 = self._post_chat("1 st year syllabus", "reg_manual_1st")
        _assert_clean_user_text(self, s1["answer"], "1 st year syllabus")
        self.assertNotIn("closing rank", s1["answer"].lower())
        self.assertNotIn("eamcet", s1["answer"].lower())
        self.assertEqual(s1.get("navigation_target"), "syllabus")
        ui1 = s1.get("syllabus_ui")
        self.assertIsNotNone(ui1)
        self.assertEqual(ui1["step"], "prompt")
        self.assertEqual(ui1["selected"].get("year"), 1)
        self.assertIn("regulation", s1["answer"].lower())
        self.assertIn("department", s1["answer"].lower())
        self.assertIn("1-1", s1["answer"].lower())

        # C. 3rd year syallabus (misspelled) -> MUST route to consolidated syllabus prompt & preserve year 3
        s3 = self._post_chat("3rd year syallabus", "reg_manual_3rd")
        _assert_clean_user_text(self, s3["answer"], "3rd year syallabus")
        self.assertEqual(s3.get("navigation_target"), "syllabus")
        ui3 = s3.get("syllabus_ui")
        self.assertIsNotNone(ui3)
        self.assertEqual(ui3["step"], "prompt")
        self.assertEqual(ui3["selected"].get("year"), 3)
        self.assertIn("3-1", s3["answer"].lower())

        # D. Tell about CSE -> clean structured overview, no raw chunk dump
        cse = self._post_chat("Tell about CSE", "reg_manual_cse")
        _assert_clean_user_text(self, cse["answer"], "Tell about CSE")
        self.assertIn("computer science", cse["answer"].lower())
        self.assertIn("programme", cse["answer"].lower())
        self.assertIn("head of department", cse["answer"].lower())
        self.assertIn("laboratories", cse["answer"].lower())
        self.assertEqual(cse.get("navigation_target"), "cse")
        self.assertEqual(cse.get("navigation_url"), "/departments/cse")

    # ── 2. Year-wise, Misspelled, & Single-Exchange Consolidated Prompts ────
    def test_02_syllabus_variants_and_single_exchange(self):
        # Partial syllabus requests consolidate missing fields into one prompt while preserving supplied params
        for q, expected_yr, expected_reg, expected_dept, expected_sem in [
            ("syllabus", None, None, None, None),
            ("I need my syllabus.", None, None, None, None),
            ("B.Tech syllabus", None, None, None, None),
            ("1st year syllabus", 1, None, None, None),
            ("1 st year syllabus", 1, None, None, None),
            ("2nd year syllabus", 2, None, None, None),
            ("3rd year syllabus", 3, None, None, None),
            ("4th year syllabus", 4, None, None, None),
            ("3rd year syallabus", 3, None, None, None),
            ("3-1 syllabus", 3, None, None, 5),
            ("CSE syllabus", None, None, "cse", None),
            ("R22 syllabus", None, "r22", None, None),
        ]:
            res = self._post_chat(q, f"reg_syl_{abs(hash(q))}")
            _assert_clean_user_text(self, res["answer"], q)
            self.assertEqual(res.get("navigation_target"), "syllabus", f"Wrong target for '{q}'")
            self.assertNotEqual(res.get("navigation_target"), "examinations", f"Should not trigger ExamSelector for '{q}'")
            ui = res.get("syllabus_ui")
            self.assertIsNotNone(ui, f"Missing syllabus_ui for '{q}'")
            self.assertEqual(ui["step"], "prompt", f"'{q}' must use consolidated prompt")
            self.assertEqual(ui["selected"].get("year"), expected_yr, f"Year mismatch for '{q}'")
            self.assertEqual(ui["selected"].get("regulation"), expected_reg, f"Reg mismatch for '{q}'")
            self.assertEqual(ui["selected"].get("department"), expected_dept, f"Dept mismatch for '{q}'")
            self.assertEqual(ui["selected"].get("sem"), expected_sem, f"Sem mismatch for '{q}'")

        # Complete single-message variations resolve immediately without extra turns
        for complete_q in [
            "R22 CSE 3-1",
            "CSE R22 3-1",
            "R22 CSE third year first semester",
            "R22 CSE 3rd year 1st sem syllabus",
        ]:
            res = self._post_chat(complete_q, f"reg_syl_full_{abs(hash(complete_q))}")
            _assert_clean_user_text(self, res["answer"], complete_q)
            ui = res.get("syllabus_ui")
            self.assertIsNotNone(ui, f"Missing syllabus_ui for '{complete_q}'")
            self.assertEqual(ui["step"], "result", f"Expected direct result for '{complete_q}'")
            self.assertEqual(ui["selected"].get("regulation"), "r22")
            self.assertEqual(ui["selected"].get("department"), "cse")
            self.assertEqual(ui["selected"].get("sem"), 5)
            self.assertEqual(ui["complete_pdf"]["url"], "/syllabus/cse-r22-syllabus.pdf")
            self.assertIn("(/syllabus/cse-r22-syllabus.pdf)", res["answer"])

    # ── 3. Single-Exchange Follow-Up & Year Constraint Flows ────────────────
    def test_03_single_exchange_followup_flows(self):
        # Flow A: "I need my syllabus." -> single prompt -> "R22 CSE 3-1" -> immediate PDF + courses
        sid = "reg_single_1"
        t1 = self._post_chat("I need my syllabus.", sid)
        self.assertEqual(t1["syllabus_ui"]["step"], "prompt")
        self.assertIn("r22", t1["answer"].lower())
        t2 = self._post_chat("R22 CSE 3-1", sid)
        ui2 = t2["syllabus_ui"]
        self.assertEqual(ui2["step"], "result")
        self.assertEqual(ui2["complete_pdf"]["url"], "/syllabus/cse-r22-syllabus.pdf")
        self.assertGreater(len(ui2.get("courses", [])), 3)
        self.assertTrue(any(c.get("pdf", "").startswith("https://files.mlrit.ac.in/") for c in ui2["courses"]))

        # Flow B: "3rd year syallabus" -> user replies "R22 CSE 1st semester" -> constrained to year 3 (3-1 = Sem 5)
        sid_b = "reg_single_yr3"
        b1 = self._post_chat("3rd year syallabus", sid_b)
        self.assertEqual(b1["syllabus_ui"]["selected"]["year"], 3)
        b2 = self._post_chat("R22 CSE 1st semester", sid_b)
        self.assertEqual(b2["syllabus_ui"]["step"], "result")
        self.assertEqual(b2["syllabus_ui"]["selected"]["sem"], 5)
        self.assertEqual(b2["syllabus_ui"]["complete_pdf"]["url"], "/syllabus/cse-r22-syllabus.pdf")

        # Flow C: "R22 syllabus" -> user replies "CSE 3-1" -> skips asking R22 again and resolves immediately
        sid_c = "reg_single_r22"
        c1 = self._post_chat("R22 syllabus", sid_c)
        self.assertEqual(c1["syllabus_ui"]["selected"]["regulation"], "r22")
        self.assertNotIn("- **regulation:**", c1["answer"].lower())
        c2 = self._post_chat("CSE 3-1", sid_c)
        self.assertEqual(c2["syllabus_ui"]["step"], "result")
        self.assertEqual(c2["syllabus_ui"]["selected"]["sem"], 5)
        self.assertEqual(c2["syllabus_ui"]["complete_pdf"]["url"], "/syllabus/cse-r22-syllabus.pdf")

    # ── 4. Genuine EAMCET Cutoff Queries Must Still Work ────────────────────
    def test_04_genuine_eamcet_cutoffs_preserved(self):
        q1 = self._post_chat("What is the EAMCET cutoff rank for CSE BC-B?", "reg_eamcet_1")
        self.assertIn("cutoff ranks", q1["answer"].lower())
        self.assertIn("25773", q1["answer"])
        self.assertEqual(q1.get("navigation_target"), "admissions")

        q2 = self._post_chat("I got 18000 rank in EAMCET. Can I get CSE?", "reg_eamcet_2")
        self.assertIn("cse", q2["answer"].lower())

        q3 = self._post_chat("What is the ST category cutoff rank for ECE?", "reg_eamcet_3")
        self.assertIn("cutoff ranks", q3["answer"].lower())
        self.assertIn("110379", q3["answer"])

    # ── 5. Department Overview Across All MLRIT Departments ─────────────────
    def test_05_all_department_overviews_clean(self):
        for dept_q, expected_word, expected_nav in [
            ("Tell about CSE", "computer science", "cse"),
            ("Tell about CSE-DS", "data science", "cse-ds"),
            ("Tell about AIML", "artificial intelligence", "aiml"),
            ("Tell about CSE-CS", "cyber security", None),
            ("Tell about ECE", "electronics", "ece"),
            ("Tell about EEE", "electrical", "eee"),
            # IT and CSIT were restored in lib/departments.ts with active /departments/it and /departments/csit routes
            ("Tell about IT", "information technology", "it"),
            ("Tell about CSIT", "computer science", "csit"),
            ("Tell about Mechanical", "mechanical", "mechanical"),
            ("Tell about Aeronautical", "aeronautical", "aeronautical"),
            ("Tell about MBA", "business administration", "mba"),
        ]:
            res = self._post_chat(dept_q, f"reg_dept_{expected_nav or 'none'}")
            _assert_clean_user_text(self, res["answer"], dept_q)
            self.assertIn(expected_word, res["answer"].lower(), f"Missing '{expected_word}' for '{dept_q}'")
            self.assertEqual(res.get("navigation_target"), expected_nav)

    # ── 6. Simulated Groq HTTP 429 & Offline Live Website Fallback ──────────
    def test_06_groq_429_and_offline_fallbacks_remain_clean(self):
        async def _mock_429(*args, **kwargs):
            raise RuntimeError("Error code: 429 - RESOURCE_EXHAUSTED (rate_limit_exceeded)")

        orig_lw = self.assistant.live_website
        orig_fr = self.assistant.live_faculty_resolver
        orig_hr_lw = self.assistant.hybrid_retriever.live_website

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            def err_transport(request: httpx.Request) -> httpx.Response:
                raise httpx.ConnectError("Simulated offline", request=request)

            offline_mgr = LiveWebsiteManager(
                base_url="https://mlrit.ac.in",
                index_dir=tmp,
                embeddings=None,
                http_transport=httpx.MockTransport(err_transport),
            )
            try:
                self.assistant.live_website = offline_mgr
                self.assistant.live_faculty_resolver = LiveFacultyResolver(offline_mgr, self.assistant.faculty_index)
                self.assistant.hybrid_retriever.live_website = offline_mgr
                self.assistant._response_cache.clear()

                with patch("website_content.call_groq", side_effect=_mock_429), \
                     patch("rag_engine.call_groq", side_effect=_mock_429):
                    for q in [
                        "Tell me about admissions.",
                        "Tell about CSE",
                        "3rd year syallabus",
                        "1 st year syllabus",
                        "What are NAAC and NIRF rankings at MLRIT?",
                        "What are the OBE program educational objectives in CSE?",
                    ]:
                        res = self._post_chat(q, f"reg_429_{abs(hash(q))}")
                        _assert_clean_user_text(self, res["answer"], f"[429+offline] {q}")
                        self.assertGreater(len(res["answer"]), 40, f"Fallback too short for '{q}'")
            finally:
                self.assistant.live_website = orig_lw
                self.assistant.live_faculty_resolver = orig_fr
                self.assistant.hybrid_retriever.live_website = orig_hr_lw
                self.assistant._response_cache.clear()


if __name__ == "__main__":
    unittest.main(verbosity=2)
