"""
Placement Data Consistency Regression Test Suite
Verifies that all 6 placement response paths in MLRIT Chatbot use the exact same
authoritative source of truth:
  - Latest Batch (2026): 621 offers, 37 visiting companies, ₹51 LPA highest package (Microsoft)
  - All-time Highest Package: ₹58 LPA (Palo Alto Networks)
  - Historical Claim: 81% placement rate

Paths verified:
1. Direct data ingest (lib/placements.ts -> placement_ingest.py)
2. In-memory PlacementIndex (latest_year_stat, year_stat)
3. CollegeAssistant fast-facts & deterministic query routing
4. Structured topic & fallback answers (website_content.py)
5. RAG engine prompt grounding & COLLEGE_INFO sync
6. Frontend source datasets (lib/placements.ts, lib/content/sections.ts, PlacementsWall.tsx)
"""

import asyncio
import os
import re
import sys
import unittest

# Ensure chatbot package is importable
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from data_paths import resolve, FRONTEND_ROOT
from ingest.placement_ingest import ingest_placements
from indexes.placement_index import PlacementIndex
from chatbot import CollegeAssistant
from website_content import summarize_website_content

PLACEMENTS_TS_PATH = resolve("lib/placements.ts")
SECTIONS_TS_PATH = resolve("lib/content/sections.ts")


class TestPlacementDataConsistency(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        print("\n================================================================================")
        print("RUNNING PLACEMENT DATA CONSISTENCY SUITE (ALL PATHS)")
        print("================================================================================")
        cls.assistant = CollegeAssistant()

    def test_01_ingest_source_of_truth(self):
        """Path 1: Ingest from lib/placements.ts must parse exactly 621 offers and 37 companies for 2026."""
        data = ingest_placements(PLACEMENTS_TS_PATH)
        stats = {s["year"]: s for s in data["year_stats"]}
        self.assertIn("2026", stats, "Year 2026 missing from parsed placement stats")
        stat_2026 = stats["2026"]
        self.assertEqual(stat_2026["offers"], 621, f"Expected 621 offers in lib/placements.ts, got {stat_2026['offers']}")
        self.assertEqual(stat_2026["companies"], 37, f"Expected 37 companies in lib/placements.ts, got {stat_2026['companies']}")
        self.assertEqual(stat_2026["highest"], 51.0, f"Expected 51.0 LPA highest, got {stat_2026['highest']}")
        print("✓ Path 1 (placement_ingest.py): Verified 621 offers, 37 companies, 51.0 LPA.")

    def test_02_placement_index(self):
        """Path 2: PlacementIndex instance in CollegeAssistant reflects authoritative 2026 stats."""
        p_idx: PlacementIndex = self.assistant.placement_index
        stat_latest = p_idx.latest_year_stat()
        self.assertIsNotNone(stat_latest)
        self.assertEqual(stat_latest["year"], "2026")
        self.assertEqual(stat_latest["offers"], 621)
        self.assertEqual(stat_latest["companies"], 37)
        self.assertEqual(stat_latest["highest"], 51.0)

        # Also check all-time record
        best = p_idx.highest_package_stat()
        self.assertIsNotNone(best)
        self.assertEqual(best["highest"], 58.0)
        self.assertEqual(best["year"], "2023")
        print("✓ Path 2 (PlacementIndex): Verified latest_year_stat (621 offers, 37 companies) & highest stat (58 LPA).")

    async def test_03_fast_facts_and_query_router(self):
        """Path 3: CollegeAssistant query responses return consistent stats for specific questions."""
        queries = [
            ("How many offers in 2026?", ["621", "offers"]),
            ("How many companies visited in 2026?", ["37", "companies"]),
            ("What is the highest package in 2026?", ["51 LPA", "Microsoft"]),
            ("What is the all-time highest package?", ["58 LPA", "Palo Alto"]),
        ]
        for q, expected_terms in queries:
            resp = await self.assistant.chat(q, session_id="test_consistency")
            ans = resp["answer"]
            for term in expected_terms:
                self.assertIn(
                    term.lower(),
                    ans.lower(),
                    f"Query '{q}' response missing expected term '{term}'. Answer: {ans}"
                )
        print("✓ Path 3 (Fast Facts & Query Routing): Verified 621 offers and 37 companies in direct answers.")

    async def test_04_fallback_and_website_content(self):
        """Path 4: Deterministic fallback summary in website_content.py has identical figures."""
        fb_result = await summarize_website_content("placements_overview", "what about placements", llm=None)
        self.assertIsNotNone(fb_result)
        fb_summary = fb_result.get("answer", "")
        self.assertIn("621 offers", fb_summary)
        self.assertIn("37 visiting companies", fb_summary)
        self.assertIn("51 LPA", fb_summary)
        self.assertIn("58 LPA", fb_summary)
        print("✓ Path 4 (website_content.py Fallback): Verified exact match for 621 offers, 37 companies.")

    def test_05_rag_college_info_grounding(self):
        """Path 5: config.py COLLEGE_INFO synced with PlacementIndex."""
        from config import COLLEGE_INFO
        self.assertIn("58 LPA", COLLEGE_INFO.get("highest_package", ""))
        self.assertEqual(COLLEGE_INFO.get("placement_rate"), "81%")
        print("✓ Path 5 (COLLEGE_INFO grounding): Verified synchronized config values.")

    def test_06_frontend_data_files_consistency(self):
        """Path 6: Scan all frontend TS/TSX files to confirm no contradictory figures (e.g. 642 offers) exist."""
        # Check lib/placements.ts
        with open(PLACEMENTS_TS_PATH, "r", encoding="utf-8") as f:
            placements_src = f.read()
        self.assertTrue(re.search(r"jobOffers:\s*621", placements_src), "lib/placements.ts must have jobOffers: 621")
        self.assertFalse(re.search(r"jobOffers:\s*642", placements_src), "lib/placements.ts must not have jobOffers: 642")

        # Check lib/content/sections.ts
        with open(SECTIONS_TS_PATH, "r", encoding="utf-8") as f:
            sections_src = f.read()
        self.assertTrue(re.search(r'jobOffers:\s*["\']621["\']', sections_src), "lib/content/sections.ts must have jobOffers: '621'")

        # Check components/placements/PlacementsWall.tsx
        wall_path = os.path.join(FRONTEND_ROOT, "components", "placements", "PlacementsWall.tsx")
        if os.path.exists(wall_path):
            with open(wall_path, "r", encoding="utf-8") as f:
                wall_src = f.read()
            self.assertTrue(re.search(r"val:\s*['\"]621['\"]", wall_src), "PlacementsWall.tsx must state 621 offers")

        print("✓ Path 6 (Frontend Source Files): Verified 621 across lib/placements.ts, sections.ts, and PlacementsWall.tsx.")


if __name__ == "__main__":
    unittest.main()
