"""
Comprehensive Syllabus Regression Suite — covers all 168 (program, regulation, sem)
matrix entries, Roman-numeral / punctuation / spacing / typo variations, partial
inputs, confirmation follow-ups, conversation_history recovery, session isolation,
invalid combinations, topic switches, verified local PDF assets, and Groq 429
resilience.
"""
import asyncio
import os
import re
import sys
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("LIVE_WEB_ENABLED", "false")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import main as api_main
from chatbot import CollegeAssistant

ROOT = Path(__file__).resolve().parent.parent


class ComprehensiveSyllabusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assistant = CollegeAssistant()
        if getattr(cls.assistant, "live_website", None):
            cls.assistant.live_website.enabled = False
        api_main.assistant = cls.assistant
        cls.client = TestClient(api_main.app)

    def _chat(self, message: str, session_id: str, history=None) -> dict:
        payload = {"message": message, "session_id": session_id}
        if history is not None:
            payload["conversation_history"] = history
        resp = self.client.post("/chat", json=payload)
        self.assertEqual(resp.status_code, 200, f"HTTP {resp.status_code} for {message!r}: {resp.text}")
        return resp.json()

    def test_01_all_168_matrix_combinations_and_local_pdfs(self):
        si = self.assistant.syllabus_index
        combo_count = 0
        pdf_files_checked = set()

        async def _run_matrix():
            nonlocal combo_count
            for prog in sorted(si.get_programs()):
                for reg in sorted(si.get_regulations(prog)):
                    for sem in sorted(si.data[prog][reg].keys()):
                        yr = (sem + 1) // 2
                        s_in_yr = 1 if sem % 2 == 1 else 2
                        sem_code = f"{yr}-{s_in_yr}"
                        q = f"{reg.upper()} {prog.upper()} {sem_code} syllabus"
                        res = await self.assistant.chat(q, session_id=f"syl_mat_{prog}_{reg}_{sem}")
                        ans = res.get("answer", "")
                        sui = res.get("syllabus_ui") or {}
                        sel = sui.get("selected") or {}

                        self.assertEqual(sui.get("step"), "result", f"{prog}/{reg}/{sem_code}: {ans[:160]}")
                        self.assertEqual(sel.get("regulation"), reg, f"{prog}/{reg}/{sem_code}")
                        self.assertEqual(sel.get("department"), prog, f"{prog}/{reg}/{sem_code}")
                        self.assertEqual(sel.get("sem"), sem, f"{prog}/{reg}/{sem_code}")
                        self.assertIn(f"/departments/syllabus/{prog}/{reg}", ans)
                        self.assertIn("/examinations/syllabus", ans)

                        for m in re.finditer(r"\((/syllabus/[^)#]+\.pdf)(?:#page=\d+)?\)", ans):
                            pdf_rel = m.group(1).lstrip("/")
                            pdf_files_checked.add(pdf_rel)
                            self.assertTrue(
                                (ROOT / "public" / pdf_rel).is_file(),
                                f"Missing local syllabus PDF on disk: public/{pdf_rel}",
                            )
                        combo_count += 1

        asyncio.run(_run_matrix())

        self.assertGreaterEqual(combo_count, 168)
        self.assertGreater(len(pdf_files_checked), 0)

    def test_02_roman_numerals_punctuation_orders_and_typos(self):
        eq_inputs = [
            "R22 CSE 3-1",
            "R22 , III- 1 CSE",
            "R22 III-I CSE",
            "R22 III-1 CSE",
            "CSE R22 3-1",
            "CSE 3-1 R22",
            "R22, CSE, 3-1",
            "R22 CSE 3rd year 1st semester",
            "R22 CSE third year first semester",
            "R22 CSE 3 - 1",
            "R22 CSE III year I semester",
            "r22 cse 3-1",
            "r22 cse 3-1 sylabus",
            "R22 CSE III-I syallabus",
        ]
        for q in eq_inputs:
            res = self._chat(q, f"syl_eq_{abs(hash(q))}")
            sui = res.get("syllabus_ui") or {}
            sel = sui.get("selected") or {}
            self.assertEqual(sui.get("step"), "result", f"Failed for {q!r}: {res['answer'][:160]}")
            self.assertEqual(sel.get("regulation"), "r22", f"Failed reg for {q!r}")
            self.assertEqual(sel.get("department"), "cse", f"Failed dept for {q!r}")
            self.assertEqual(sel.get("sem"), 5, f"Failed sem for {q!r}")
            self.assertIn("A6CS15", res.get("answer", ""))
            self.assertIn("/syllabus/cse-r22-syllabus.pdf", res.get("answer", ""))

    def test_03_partial_inputs_confirmations_history_and_isolation(self):
        sid = "syl_mt_partial"
        r1 = self._chat("I need help finding out the syllabus copies.", sid)
        self.assertIn("regulation", r1["answer"].lower())

        r2 = self._chat("R22", sid)
        self.assertIn("r22", r2["answer"].lower())
        self.assertIn("department", r2["answer"].lower())

        r3 = self._chat("okay share it", sid)
        self.assertIn("department", r3["answer"].lower())
        self.assertIn("semester", r3["answer"].lower())
        self.assertNotIn("admissions", r3["answer"].lower())

        r4 = self._chat("ECE", sid)
        self.assertIn("ece", r4["answer"].lower())
        self.assertIn("semester", r4["answer"].lower())

        r5 = self._chat("III-II", sid)
        self.assertEqual(
            (r5.get("syllabus_ui") or {}).get("selected"),
            {"regulation": "r22", "department": "ece", "year": 3, "sem": 6},
        )

        # Follow-up confirmations AFTER delivery must re-surface the resolved syllabus cleanly
        for c_phrase in ("okay share it", "send it", "give me the pdf", "yes", "open it", "show me"):
            rc = self._chat(c_phrase, sid)
            self.assertEqual((rc.get("syllabus_ui") or {}).get("selected", {}).get("sem"), 6)
            self.assertIn("/syllabus/ece-r22-syllabus.pdf", rc.get("answer", ""))

        # Explicit conversation_history recovery even with fresh session_id
        hist = [
            {"role": "user", "content": "syllabus"},
            {"role": "assistant", "content": "Sure! Please provide your regulation, department, and semester."},
            {"role": "user", "content": "R22"},
            {"role": "assistant", "content": "Got it — R22. Please share department and semester."},
        ]
        rh = self._chat("CSE III-1", "syl_brand_new_sess", history=hist)
        self.assertEqual((rh.get("syllabus_ui") or {}).get("selected", {}).get("sem"), 5)

        # Exact multi-turn repro sequence ("I need help..." -> "R22 , III- 1 CSE" -> "okay share it")
        repro_sid = "syl_repro_seq"
        self._chat("I need help finding out the syllabus copies.", repro_sid)
        t2 = self._chat("R22 , III- 1 CSE", repro_sid)
        self.assertEqual((t2.get("syllabus_ui") or {}).get("step"), "result")
        self.assertEqual(
            (t2.get("syllabus_ui") or {}).get("selected"),
            {"regulation": "r22", "department": "cse", "year": 3, "sem": 5},
        )
        t3 = self._chat("okay share it", repro_sid)
        self.assertEqual((t3.get("syllabus_ui") or {}).get("step"), "result")
        self.assertIn("/syllabus/cse-r22-syllabus.pdf", t3["answer"])

        # Independent concurrent session isolation
        self._chat("syllabus", "syl_iso_a")
        self._chat("R25 CSE", "syl_iso_a")
        self._chat("syllabus", "syl_iso_b")
        self._chat("R22 Mechanical", "syl_iso_b")
        ra = self._chat("1-1", "syl_iso_a")
        rb = self._chat("II-2", "syl_iso_b")
        self.assertEqual(
            (ra.get("syllabus_ui") or {}).get("selected"),
            {"regulation": "r25", "department": "cse", "year": 1, "sem": 1},
        )
        self.assertEqual(
            (rb.get("syllabus_ui") or {}).get("selected"),
            {"regulation": "r22", "department": "mechanical", "year": 2, "sem": 4},
        )

    def test_04_invalid_combos_topic_switches_and_groq_429_resilience(self):
        for inv_q in (
            "R24 CSE 2-1 syllabus",
            "R24 syllabus",
            "MLR18 AIML 1-1 syllabus",
            "R22 CSE 5-1 syllabus",
            "R22 CSE 3-5 syllabus",
        ):
            ri = self._chat(inv_q, f"syl_inv_{abs(hash(inv_q))}")
            self.assertNotEqual((ri.get("syllabus_ui") or {}).get("step"), "result", inv_q)
            self.assertTrue(
                "isn't" in ri.get("answer", "").lower() or "valid" in ri.get("answer", "").lower(),
                f"Unexpected invalid-combo reply for {inv_q!r}: {ri.get('answer')}",
            )

        # Clean topic switching out of syllabus flow
        self._chat("syllabus", "syl_sw_1")
        self._chat("R22", "syl_sw_1")
        r_sw_club = self._chat("Tell me about SCOPE club", "syl_sw_1")
        self.assertIn("scope", r_sw_club["answer"].lower())
        self.assertIsNotNone(r_sw_club.get("clubs_ui"))

        self._chat("syllabus", "syl_sw_2")
        r_sw_fee = self._chat("What are the CSE fees?", "syl_sw_2")
        self.assertIn("1,10,000", r_sw_fee["answer"])

        # Explicit Groq 429 simulation must not affect deterministic syllabus lookup
        class _Fail429:
            def invoke(self, *a, **kw):
                raise RuntimeError("Error code: 429 - RESOURCE_EXHAUSTED")

        orig_llm = self.assistant.rag_engine.llm if self.assistant.rag_engine else None
        try:
            if self.assistant.rag_engine:
                self.assistant.rag_engine.llm = _Fail429()
            r429 = self._chat("R22 , III- 1 CSE syllabus", "syl_429")
            self.assertEqual((r429.get("syllabus_ui") or {}).get("step"), "result")
            self.assertIn("A6CS15", r429["answer"])
        finally:
            if self.assistant.rag_engine:
                self.assistant.rag_engine.llm = orig_llm


if __name__ == "__main__":
    unittest.main(verbosity=2)
