import asyncio
import os
import sys

# Ensure chatbot folder is in python path
CHATBOT_DIR = os.path.dirname(os.path.abspath(__file__))
if CHATBOT_DIR not in sys.path:
    sys.path.insert(0, CHATBOT_DIR)

from chatbot import CollegeAssistant

async def main():
    print("=== TESTING FOUNDER, GOVERNANCE & NEW WEBSITE COVERAGE ===")
    assistant = CollegeAssistant()

    test_cases = [
        # 1. Founder & Leadership
        {
            "query": "Who is Marri Laxman Reddy?",
            "must_contain": ["Marri Laxman Reddy", "Founder", "Chairman"],
            "expected_url": "/about/legacy",
        },
        {
            "query": "Who founded MLRIT?",
            "must_contain": ["Marri Laxman Reddy", "Founder"],
            "expected_url": "/about/legacy",
        },
        {
            "query": "Who is the founder of MLRIT?",
            "must_contain": ["Marri Laxman Reddy", "Founder"],
            "expected_url": "/about/legacy",
        },
        {
            "query": "Who is Sri Marri Rajashekhar Reddy?",
            "must_contain": ["Rajashekhar Reddy", "Secretary", "Patron"],
            "expected_url": "/about/legacy",
        },
        # 2. Internal Governance
        {
            "query": "Tell me about internal governance",
            "must_contain": ["Governing Body", "Governance", "MLRIT"],
            "expected_url": "/about/internal-governance",
        },
        {
            "query": "Who is the Director of MLRIT?",
            "must_contain": ["Radhika Devi", "Director"],
            "expected_url": "/about/internal-governance",
        },
        {
            "query": "Who is on the governing body of MLRIT?",
            "must_contain": ["Governing Body", "KMR Educational Society"],
            "expected_url": "/about/internal-governance",
        },
        # 3. Newly Covered Website Pages
        {
            "query": "What is the vision and mission of MLRIT?",
            "must_contain": ["Vision", "Mission"],
            "expected_url": "/about/vision-mission/vision-mission",
        },
        {
            "query": "What rankings and awards does MLRIT have?",
            "must_contain": ["NAAC", "NBA", "NIRF"],
            "expected_url": "/about/rankings-awards",
        },
        {
            "query": "What facilities are available on campus?",
            "must_contain": ["Library", "Campus", "Hospital"],
            "expected_url": "/student-life/facilities",
        },
        {
            "query": "Tell me about mandatory disclosures",
            "must_contain": ["AICTE", "Mandatory Disclosure"],
            "expected_url": "/mandatory-disclosures",
        },
        {
            "query": "Where can I find examination timetables?",
            "must_contain": ["Timetable", "Examination"],
            "expected_url": "/examinations",
        },
    ]

    passed = 0
    failed = 0

    for i, tc in enumerate(test_cases, 1):
        q = tc["query"]
        res = await assistant.chat(message=q, session_id=f"test_sess_{i}")
        answer = res.get("answer", "")
        url = res.get("navigation_url", "")
        qtype = res.get("query_type", "")

        checks = []
        for kw in tc["must_contain"]:
            checks.append(kw.lower() in answer.lower())

        content_ok = all(checks)
        url_ok = (not tc.get("expected_url")) or (tc["expected_url"] in (url or ""))

        if content_ok and url_ok:
            passed += 1
            print(f"[{i}/{len(test_cases)}] PASS: '{q}' -> Target: {url}")
        else:
            failed += 1
            print(f"[{i}/{len(test_cases)}] FAIL: '{q}'")
            print(f"   Expected keywords: {tc['must_contain']}")
            print(f"   Expected URL: {tc.get('expected_url')} (Got: {url})")
            print(f"   Answer preview: {answer[:150]}...")

    print(f"\nRESULTS: {passed}/{len(test_cases)} PASSED, {failed} FAILED.")
    if failed > 0:
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
