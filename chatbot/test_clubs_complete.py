"""
Comprehensive test suite covering all 16 official MLRIT student clubs & societies:
1. Exact names & acronyms across all 16 clubs via POST /chat
2. Spelling mistakes & aliases ("scope cl;ub", "scpoe", "apxe club", "literatti", "EWB-IUCEE-IEEE", etc.)
3. Focused queries: activities, workshops, events, achievements, coordinators, joining procedures
4. Category-wise club listings & "all clubs" directory with interactive options
5. Multi-turn follow-up questions ("Tell me about SCOPE" -> "How can I join?" / "What activities?") + topic switch safety
6. Live website updates & brand-new 17th club automatic discovery on /campus/clubs
7. Live HTML inline word-spacing extraction verification (/campus/clubs/eee, /campus/clubs/nss)
8. Offline website fallback & simulated Groq HTTP 429 cleanly returning readable content with zero leaked source metadata.
"""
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
from clubs_resolver import ClubsResolver
from live_website import LiveWebsiteManager

FORBIDDEN_META = [
    "[Source",
    "Verified from live website",
    "Verified live from",
    "CACHED FALLBACK",
    "LIVE WEBSITE |",
    "Fetched:",
    "*Source: Official MLRIT Knowledge Base*",
    "Fallback notice:",
]


def _assert_clean_answer(tc: unittest.TestCase, ans: str, label: str) -> None:
    tc.assertTrue(bool(ans and ans.strip()), f"Empty answer for '{label}'")
    for bad in FORBIDDEN_META:
        tc.assertNotIn(bad.lower(), ans.lower(), f"Leaked '{bad}' in '{label}':\n{ans}")
    for line in ans.splitlines():
        tc.assertFalse(line.lstrip().startswith("#"), f"Unrendered markdown heading in '{label}': {line}")


class TestAllMLRITClubs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assistant = CollegeAssistant()
        api_main.assistant = cls.assistant
        cls.client = TestClient(api_main.app)

    def _chat(self, message: str, session_id: str) -> dict:
        resp = self.client.post("/chat", json={"message": message, "session_id": session_id})
        self.assertEqual(resp.status_code, 200, f"HTTP {resp.status_code} for '{message}': {resp.text}")
        return resp.json()

    # ── 1. All 16 Official Clubs Individually ──────────────────────────────
    def test_01_all_16_clubs_individually(self):
        expected_16 = [
            ("scope", "SCOPE", "scope", ["scope", "programming", "technical"]),
            ("apex", "APEX Club", "apex", ["apex", "esports", "game"]),
            ("cie", "CIE", "cie", ["cie", "innovation", "entrepreneurship"]),
            ("ewb", "EWB-IUCEE-IEEE", "ewb", ["ewb", "iucee", "ieee"]),
            ("came", "CAME Club", "came", ["came", "cultural", "elevation"]),
            ("aws-sbg", "AWS Student Builder Group", "aws-sbg", ["aws", "cloud"]),
            ("robotics", "Robotics Club", "robotics", ["robotics", "ece"]),
            ("cse-ds", "CSE-DS Society", "cse-ds", ["data science", "cse"]),
            ("cse-aiml", "AIM — Aspiring Intellectual Minds", "cse-aiml", ["aim", "intellectual", "ai"]),
            ("code", "CODE Club", "code", ["code", "programming"]),
            ("mech", "Mechanical Engineering Society", "mech", ["mechanical"]),
            ("eee", "EEE Department Society", "eee", ["eee", "electrical"]),
            ("aero", "Aeronautical Engineering Society", "aero", ["aeronautical", "aeromodelling"]),
            ("lit", "Club Literati", "lit", ["literati", "literary"]),
            ("nss", "NSS Unit", "nss", ["nss", "national service scheme"]),
            ("csi", "CSI Student Chapter", "csi", ["csi", "computer society of india"]),
        ]

        clubs_map, _ = self.assistant.clubs_resolver.get_all_clubs()
        self.assertEqual(len(clubs_map), 16, f"Expected 16 clubs, got {list(clubs_map.keys())}")

        for cid, query, expected_slug, expect_words in expected_16:
            res = self._chat(query, f"club_16_{cid}")
            ans = res["answer"]
            _assert_clean_answer(self, ans, query)
            self.assertEqual(res.get("navigation_target"), "clubs")
            self.assertEqual(res.get("navigation_url"), f"/campus/clubs/{expected_slug}")
            self.assertIsNotNone(res.get("clubs_ui"), f"Missing clubs_ui for '{query}'")
            self.assertEqual(res["clubs_ui"]["club_id"], expected_slug)
            low = ans.lower()
            self.assertTrue(
                all(w in low for w in expect_words),
                f"Expected {expect_words} in answer for '{query}', got:\n{ans}",
            )

    # ── 2. Misspellings, Acronyms, Punctuation Variants ────────────────────
    def test_02_misspellings_acronyms_and_variants(self):
        variants = [
            ("SCOPE club", "scope"),
            ("scope cl;ub", "scope"),
            ("scpoe club", "scope"),
            ("Tell me about SCOPE", "scope"),
            ("apxe club", "apex"),
            ("EWB", "ewb"),
            ("IEEE student chapter club", "ewb"),
            ("literatti club", "lit"),
            ("National Service Scheme", "nss"),
            ("AWS SBG", "aws-sbg"),
            ("Data Science club", "cse-ds"),
            ("AIML club", "cse-aiml"),
            ("Mechanical club", "mech"),
            ("Aero club", "aero"),
            ("EEE club", "eee"),
            ("CSI club", "csi"),
        ]
        for query, expected_id in variants:
            res = self._chat(query, f"club_var_{abs(hash(query))}")
            _assert_clean_answer(self, res["answer"], query)
            self.assertIsNotNone(res.get("clubs_ui"), f"Missing clubs_ui for '{query}': {res['answer']}")
            self.assertEqual(res["clubs_ui"]["club_id"], expected_id, f"Wrong club matched for '{query}'")

        # Non-club queries with words like "code" or "aim" must NOT hijack into clubs!
        non_club = self._chat("course code A6CS15", "club_guard_code")
        self.assertIsNone(non_club.get("clubs_ui"))
        self.assertIn("design and analysis of algorithms", non_club["answer"].lower())

    # ── 3. Focused Queries: Activities, Events, Coordinators & Joining ─────
    def test_03_activities_events_coordinators_and_joining(self):
        act = self._chat("What activities does SCOPE conduct?", "club_sub_act")
        _assert_clean_answer(self, act["answer"], "activities")
        self.assertIn("scope", act["answer"].lower())
        self.assertTrue(any(w in act["answer"].lower() for w in ["workshop", "hackathon", "codestats", "coding"]))

        join_scope = self._chat("How can I join SCOPE?", "club_sub_join_scope")
        _assert_clean_answer(self, join_scope["answer"], "join scope")
        self.assertIn("scopeclub.vercel.app", join_scope["answer"])
        self.assertEqual(join_scope["clubs_ui"].get("join_url"), "https://scopeclub.vercel.app/")

        coord_cie = self._chat("How do I contact CIE club coordinators?", "club_sub_coord_cie")
        _assert_clean_answer(self, coord_cie["answer"], "cie contact")
        self.assertIn("ciemlrit@mlrit.ac.in", coord_cie["answer"].lower())

        coord_nss = self._chat("Who is the coordinator of NSS Unit?", "club_sub_coord_nss")
        _assert_clean_answer(self, coord_nss["answer"], "nss coord")
        self.assertIn("programme officer", coord_nss["answer"].lower())

        evt_came = self._chat("What events does CAME Club conduct?", "club_sub_evt_came")
        _assert_clean_answer(self, evt_came["answer"], "came events")
        self.assertIn("hellenic", evt_came["answer"].lower())
        self.assertIn("navrat naveli", evt_came["answer"].lower())

    # ── 4. Category-Wise & All-Clubs Directory ─────────────────────────────
    def test_04_categories_and_all_clubs_directory(self):
        all_res = self._chat("What student clubs and activities exist?", "club_dir_all")
        _assert_clean_answer(self, all_res["answer"], "all clubs")
        for cat in ("Technical", "Department", "Cultural", "Social Service", "Society"):
            self.assertIn(cat, all_res["answer"])
        self.assertIn("SCOPE", all_res["answer"])
        self.assertIn("CSI Student Chapter", all_res["answer"])
        self.assertEqual(all_res.get("navigation_target"), "clubs")
        self.assertEqual(all_res.get("navigation_url"), "/campus/clubs")
        self.assertEqual(all_res["clubs_ui"]["mode"], "directory")
        self.assertGreaterEqual(len(all_res["clubs_ui"]["options"]), 16)

        for cat_query, cat_name, must_contain in [
            ("Show technical clubs at MLRIT", "Technical", "APEX"),
            ("List cultural clubs", "Cultural", "CAME"),
            ("What department clubs are available?", "Department", "CODE Club"),
            ("Tell me about social service clubs", "Social Service", "NSS Unit"),
            ("Which society clubs exist?", "Society", "CSI"),
        ]:
            cat_res = self._chat(cat_query, f"club_cat_{cat_name.replace(' ', '_')}")
            _assert_clean_answer(self, cat_res["answer"], cat_query)
            self.assertIn(cat_name, cat_res["answer"])
            self.assertIn(must_contain, cat_res["answer"])

    # ── 5. Multi-Turn Follow-up & Clean Topic Switching ────────────────────
    def test_05_multiturn_followup_and_topic_switch(self):
        sid = "club_multi_1"
        t1 = self._chat("Tell me about SCOPE", sid)
        self.assertEqual(t1["clubs_ui"]["club_id"], "scope")

        # Turn 2 without naming SCOPE
        t2 = self._chat("How can I join?", sid)
        self.assertEqual(t2["clubs_ui"]["club_id"], "scope")
        self.assertIn("scopeclub.vercel.app", t2["answer"])

        # Turn 3 still on SCOPE
        t3 = self._chat("What activities do they conduct?", sid)
        self.assertEqual(t3["clubs_ui"]["club_id"], "scope")

        # Turn 4 anaphoric coordinator follow-up stays on SCOPE without dumping directory
        t3b = self._chat("Who coordinates this club?", sid)
        self.assertEqual(t3b["clubs_ui"]["club_id"], "scope")

        # Turn 5 switching to APEX resolves apex cleanly
        t3c = self._chat("What about APEX?", sid)
        self.assertEqual(t3c["clubs_ui"]["club_id"], "apex")

        # Topic switch to non-club query must NOT stay trapped on APEX
        t4 = self._chat("Tell about CSE", sid)
        self.assertIsNone(t4.get("clubs_ui"))
        self.assertEqual(t4.get("navigation_target"), "cse")

    # ── 6. Live HTML Inline Spacing + Dynamic Live Discovery/Updates ───────
    def test_06_live_html_spacing_and_dynamic_club_discovery(self):
        # Verify live HTML inline word-span extraction now preserves spaces cleanly
        rec_eee = self.assistant.live_website.fetch_page("/campus/clubs/eee", force=True)
        if rec_eee and rec_eee.verified_live:
            self.assertIn("EEE Department Society", rec_eee.text)
            self.assertNotIn("TheEEEDepartmentSociety", rec_eee.text)

        # Simulate live website adding a brand-new 17th club AND updating APEX description
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            def handler(request: httpx.Request) -> httpx.Response:
                p = request.url.path
                if p == "/robots.txt":
                    return httpx.Response(200, text="User-agent: *\nAllow: /\n")
                if p == "/campus/clubs":
                    return httpx.Response(
                        200,
                        text=(
                            "<html><body><main>"
                            "<section><a href='/campus/clubs/quantum-builders'><span>Technical</span>"
                            "<h2>Quantum Builders Club</h2><p>Student chapter exploring quantum circuits and Qiskit workshops.</p>"
                            "<span>Explore club</span></a>"
                            "<a href='/campus/clubs/apex'><span>Technical</span>"
                            "<h2>APEX Club</h2><p>Updated live Esports and Unreal Engine 5 studio community.</p>"
                            "<span>Explore club</span></a></section>"
                            "</main></body></html>"
                        ),
                        headers={"content-type": "text/html"},
                    )
                if p == "/campus/clubs/quantum-builders":
                    return httpx.Response(
                        200,
                        text=(
                            "<html><head><title>Quantum Builders Club | MLRIT</title></head>"
                            "<body><main><p>MLRIT · QUANTUM · Quantum Computing Community</p>"
                            "<h2>What is Quantum Builders Club?</h2>"
                            "<p>Quantum Builders Club hosts Qiskit hackathons, quantum gate simulations, and weekly peer study circles at MLRIT.</p>"
                            "</main></body></html>"
                        ),
                        headers={"content-type": "text/html"},
                    )
                if p == "/campus/clubs/apex":
                    return httpx.Response(
                        200,
                        text=(
                            "<html><head><title>APEX | MLRIT</title></head>"
                            "<body><main><p>MLRIT · APEX · Esports & Game Development</p>"
                            "<h2>What is APEX?</h2>"
                            "<p>Updated live Esports and Unreal Engine 5 tournament community founded March 2024.</p>"
                            "</main></body></html>"
                        ),
                        headers={"content-type": "text/html"},
                    )
                return httpx.Response(404)

            live_mgr = LiveWebsiteManager(
                base_url="https://mlrit.ac.in",
                index_dir=tmp,
                embeddings=None,
                http_transport=httpx.MockTransport(handler),
            )
            orig_cr = self.assistant.clubs_resolver
            try:
                self.assistant.clubs_resolver = ClubsResolver(live_mgr)
                res_new = self._chat("Tell me about Quantum Builders Club", "club_live_new")
                _assert_clean_answer(self, res_new["answer"], "Quantum Builders Club")
                self.assertIn("qiskit", res_new["answer"].lower())
                self.assertEqual(res_new["navigation_url"], "/campus/clubs/quantum-builders")
                self.assertTrue(res_new["sources"][0]["verified_live"])

                res_upd = self._chat("Tell me about APEX Club", "club_live_upd")
                self.assertIn("unreal engine 5", res_upd["answer"].lower())
                self.assertTrue(res_upd["sources"][0]["verified_live"])
            finally:
                self.assistant.clubs_resolver = orig_cr

    # ── 7. Offline Website Fallback & Simulated Groq HTTP 429 ──────────────
    def test_07_offline_fallback_and_groq_429(self):
        async def _mock_429(*args, **kwargs):
            raise RuntimeError("Error code: 429 - RESOURCE_EXHAUSTED")

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            def offline(request: httpx.Request) -> httpx.Response:
                raise httpx.ConnectError("Simulated offline", request=request)

            off_mgr = LiveWebsiteManager(
                base_url="https://mlrit.ac.in",
                index_dir=tmp,
                embeddings=None,
                http_transport=httpx.MockTransport(offline),
            )
            orig_cr = self.assistant.clubs_resolver
            try:
                self.assistant.clubs_resolver = ClubsResolver(off_mgr)
                with patch("website_content.call_groq", side_effect=_mock_429), \
                     patch("rag_engine.call_groq", side_effect=_mock_429):
                    r1 = self._chat("SCOPE club", "club_off_scope")
                    _assert_clean_answer(self, r1["answer"], "offline scope")
                    self.assertIn("codestats", r1["answer"].lower())
                    self.assertFalse(r1["sources"][0]["verified_live"])

                    r2 = self._chat("All clubs at MLRIT", "club_off_all")
                    _assert_clean_answer(self, r2["answer"], "offline all clubs")
                    self.assertIn("16 Active Clubs", r2["answer"])
            finally:
                self.assistant.clubs_resolver = orig_cr


if __name__ == "__main__":
    unittest.main(verbosity=2)
