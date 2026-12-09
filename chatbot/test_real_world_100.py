import asyncio
import os
import sys
import re
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chatbot import CollegeAssistant

# ─── 100+ Real-World Question Test Suite ──────────────────────────────────────
# Categories:
# 1. Exact 3 Screenshot Failures & Variations (Test A, Test B, Test C)
# 2. Institutional Leadership & Administration
# 3. Academic Curriculum & Subject Queries across Years & Departments
# 4. Placement Intelligence (Packages, Recruiters, Statistics, CRT, Eligibility)
# 5. Multi-turn Conversational Continuity
# 6. Typos, Informal Language & Synonyms
# 7. Department & Program Inquiries
# 8. Campus Facilities & Services
# 9. Out-of-Scope & Adversarial Redirection

TEST_CASES = [
    # --- Category 1: Mandatory Screenshot Failure Replicas ---
    {
        "id": 1,
        "query": "What are the subjects in third year?",
        "category": "screenshot_a",
        "expected_keywords": ["third", "semester", "department", "5", "6"],
        "disallowed": ["outside what i can help with", "i stick to things like"],
    },
    {
        "id": 2,
        "query": "what about placements in mlrit",
        "category": "screenshot_b",
        "expected_keywords": ["81%", "58", "lpa", "palo alto", "microsoft"],
        "disallowed": ["trouble putting that together"],
    },
    {
        "id": 3,
        "query": "who is laxman reddy",
        "category": "screenshot_c",
        "expected_keywords": ["laxman reddy", "chairman"],
        "disallowed": ["not something i can help with", "outside what i can help with"],
    },
    # --- Category 1b: Variations of Screenshot Queries ---
    {
        "id": 4,
        "query": "What are the subjects in 3rd year?",
        "category": "screenshot_a_var",
        "expected_keywords": ["third", "semester", "department"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 5,
        "query": "What are the subjects in third year CSE?",
        "category": "screenshot_a_var",
        "expected_keywords": ["cse", "semester 5", "semester 6"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 6,
        "query": "third year subjects for ece",
        "category": "screenshot_a_var",
        "expected_keywords": ["ece", "semester"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 7,
        "query": "tell me about placements in mlrit",
        "category": "screenshot_b_var",
        "expected_keywords": ["placement", "81%", "lpa"],
        "disallowed": ["trouble putting that together"],
    },
    {
        "id": 8,
        "query": "how are placements at mlrit",
        "category": "screenshot_b_var",
        "expected_keywords": ["placement", "58", "lpa"],
        "disallowed": ["trouble putting that together"],
    },
    {
        "id": 9,
        "query": "who is marri laxman reddy",
        "category": "screenshot_c_var",
        "expected_keywords": ["marri laxman reddy", "chairman"],
        "disallowed": ["not something i can help with"],
    },
    {
        "id": 10,
        "query": "who is the chairman of mlrit",
        "category": "screenshot_c_var",
        "expected_keywords": ["laxman reddy", "chairman"],
        "disallowed": ["not something i can help with"],
    },
    {
        "id": 11,
        "query": "tell me about the chairman",
        "category": "screenshot_c_var",
        "expected_keywords": ["laxman reddy", "chairman"],
        "disallowed": ["not something i can help with"],
    },
    {
        "id": 12,
        "query": "who founded mlrit",
        "category": "screenshot_c_var",
        "expected_keywords": ["laxman reddy", "kmr educational society"],
        "disallowed": ["not something i can help with"],
    },
    {
        "id": 13,
        "query": "who runs mlrit",
        "category": "screenshot_c_var",
        "expected_keywords": ["laxman reddy", "chairman"],
        "disallowed": ["not something i can help with"],
    },

    # --- Category 2: Institutional Leadership & Administration ---
    {
        "id": 14,
        "query": "who is the principal of mlrit",
        "category": "leadership",
        "expected_keywords": ["prasad", "principal"],
        "disallowed": [],
    },
    {
        "id": 15,
        "query": "who is dr svs prasad",
        "category": "leadership",
        "expected_keywords": ["principal"],
        "disallowed": [],
    },
    {
        "id": 16,
        "query": "who is the dean of academics",
        "category": "leadership",
        "expected_keywords": ["radhika devi", "dean"],
        "disallowed": [],
    },
    {
        "id": 17,
        "query": "who is the vice chairman",
        "category": "leadership",
        "expected_keywords": ["rajashekar reddy", "vice chairman"],
        "disallowed": [],
    },
    {
        "id": 18,
        "query": "who is the secretary",
        "category": "leadership",
        "expected_keywords": ["shravan kumar", "secretary"],
        "disallowed": [],
    },
    {
        "id": 19,
        "query": "who is the controller of examinations",
        "category": "leadership",
        "expected_keywords": ["controller of examinations"],
        "disallowed": [],
    },
    {
        "id": 20,
        "query": "who is the coe",
        "category": "leadership",
        "expected_keywords": ["controller of examinations"],
        "disallowed": [],
    },
    {
        "id": 21,
        "query": "who is the placement officer",
        "category": "leadership",
        "expected_keywords": ["placement officer"],
        "disallowed": [],
    },
    {
        "id": 22,
        "query": "who is the assistant placement officer",
        "category": "leadership",
        "expected_keywords": ["arun kumar"],
        "disallowed": [],
    },
    {
        "id": 23,
        "query": "who is the head of iqac",
        "category": "leadership",
        "expected_keywords": ["radhika devi"],
        "disallowed": [],
    },
    {
        "id": 24,
        "query": "who is the admission officer",
        "category": "leadership",
        "expected_keywords": ["admission officer"],
        "disallowed": [],
    },
    {
        "id": 25,
        "query": "who is the hod of cse",
        "category": "leadership",
        "expected_keywords": ["ajmeera kiran"],
        "disallowed": [],
    },
    {
        "id": 26,
        "query": "who is the hod of ece",
        "category": "leadership",
        "expected_keywords": ["thrimurthulu"],
        "disallowed": [],
    },
    {
        "id": 27,
        "query": "who is the hod of aiml",
        "category": "leadership",
        "expected_keywords": ["shiva krishna"],
        "disallowed": [],
    },
    {
        "id": 28,
        "query": "who is the hod of mechanical",
        "category": "leadership",
        "expected_keywords": ["krishnaraj"],
        "disallowed": [],
    },
    {
        "id": 29,
        "query": "who is the hod of aeronautical",
        "category": "leadership",
        "expected_keywords": ["algam sai kumar"],
        "disallowed": [],
    },
    {
        "id": 30,
        "query": "who is the hod of cse data science",
        "category": "leadership",
        "expected_keywords": ["subhashini"],
        "disallowed": [],
    },
    {
        "id": 31,
        "query": "who is the hod of eee",
        "category": "leadership",
        "expected_keywords": ["ashok kumar"],
        "disallowed": [],
    },
    {
        "id": 32,
        "query": "who is the hod of mba",
        "category": "leadership",
        "expected_keywords": ["ramanjaneyulu"],
        "disallowed": [],
    },
    {
        "id": 33,
        "query": "who is the hod of freshman engineering",
        "category": "leadership",
        "expected_keywords": ["hod"],
        "disallowed": [],
    },
    {
        "id": 34,
        "query": "who is the hod of it department",
        "category": "leadership",
        "expected_keywords": ["raja sekhar reddy"],
        "disallowed": [],
    },

    # --- Category 3: Academic Curriculum & Subject Queries ---
    {
        "id": 35,
        "query": "subjects in first year",
        "category": "academic",
        "expected_keywords": ["semester"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 36,
        "query": "subjects in second year",
        "category": "academic",
        "expected_keywords": ["second-year", "semester 3", "semester 4"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 37,
        "query": "subjects in final year",
        "category": "academic",
        "expected_keywords": ["fourth-year", "semester 7", "semester 8"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 38,
        "query": "subjects in fourth year",
        "category": "academic",
        "expected_keywords": ["fourth-year", "semester 7", "semester 8"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 39,
        "query": "what are the subjects in 3-1",
        "category": "academic",
        "expected_keywords": ["semester 5", "department"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 40,
        "query": "what are the subjects in 3-2",
        "category": "academic",
        "expected_keywords": ["semester 6", "department"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 41,
        "query": "CSE 3-1 subjects",
        "category": "academic",
        "expected_keywords": ["cse", "semester 5"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 42,
        "query": "ECE 3-1 subjects",
        "category": "academic",
        "expected_keywords": ["ece", "semester 5"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 43,
        "query": "AIML 2-2 subjects",
        "category": "academic",
        "expected_keywords": ["aiml", "semester 4"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 44,
        "query": "Mechanical 3-1 subjects",
        "category": "academic",
        "expected_keywords": ["mechanical", "semester 5"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 45,
        "query": "Aeronautical 3-1 subjects",
        "category": "academic",
        "expected_keywords": ["aeronautical", "semester 5"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 46,
        "query": "course code A6CS15",
        "category": "academic",
        "expected_keywords": ["design and analysis of algorithms"],
        "disallowed": [],
    },
    {
        "id": 47,
        "query": "tell me about R22 regulation",
        "category": "academic",
        "expected_keywords": ["r22", "regulation"],
        "disallowed": [],
    },
    {
        "id": 48,
        "query": "what is the attendance requirement at mlrit",
        "category": "academic",
        "expected_keywords": ["75%", "attendance"],
        "disallowed": [],
    },

    # --- Category 4: Placement Statistics, Recruiters & Training ---
    {
        "id": 49,
        "query": "what is the highest package at mlrit",
        "category": "placements",
        "expected_keywords": ["58 lpa", "51 lpa"],
        "disallowed": [],
    },
    {
        "id": 50,
        "query": "what was the highest package in 2026",
        "category": "placements",
        "expected_keywords": ["51 lpa", "microsoft"],
        "disallowed": [],
    },
    {
        "id": 51,
        "query": "what was the highest package in 2023",
        "category": "placements",
        "expected_keywords": ["58 lpa"],
        "disallowed": [],
    },
    {
        "id": 52,
        "query": "what was the highest package in 2022",
        "category": "placements",
        "expected_keywords": ["25", "lpa"],
        "disallowed": [],
    },
    {
        "id": 53,
        "query": "what is the placement percentage",
        "category": "placements",
        "expected_keywords": ["81%"],
        "disallowed": [],
    },
    {
        "id": 54,
        "query": "is the placement rate 81 percent",
        "category": "placements",
        "expected_keywords": ["81%"],
        "disallowed": [],
    },
    {
        "id": 55,
        "query": "how many offers were made in 2026",
        "category": "placements",
        "expected_keywords": ["621"],
        "disallowed": [],
    },
    {
        "id": 56,
        "query": "does palo alto recruit from mlrit",
        "category": "placements",
        "expected_keywords": ["palo alto", "58 lpa"],
        "disallowed": [],
    },
    {
        "id": 57,
        "query": "does microsoft visit mlrit",
        "category": "placements",
        "expected_keywords": ["microsoft", "51 lpa"],
        "disallowed": [],
    },
    {
        "id": 58,
        "query": "does servicenow recruit from mlrit",
        "category": "placements",
        "expected_keywords": ["servicenow", "33 lpa"],
        "disallowed": [],
    },
    {
        "id": 59,
        "query": "does virtusa hire from mlrit",
        "category": "placements",
        "expected_keywords": ["virtusa"],
        "disallowed": [],
    },
    {
        "id": 60,
        "query": "does epam recruit from mlrit",
        "category": "placements",
        "expected_keywords": ["epam"],
        "disallowed": [],
    },
    {
        "id": 61,
        "query": "what is the average package at mlrit",
        "category": "placements",
        "expected_keywords": ["6.0", "lpa"],
        "disallowed": [],
    },
    {
        "id": 62,
        "query": "what are the placement eligibility criteria",
        "category": "placements",
        "expected_keywords": ["60%", "cgpa", "backlog"],
        "disallowed": [],
    },
    {
        "id": 63,
        "query": "does mlrit provide crt training",
        "category": "placements",
        "expected_keywords": ["crt", "training", "aptitude"],
        "disallowed": [],
    },
    {
        "id": 64,
        "query": "what programming languages should i prepare for placements",
        "category": "placements",
        "expected_keywords": ["python", "java", "c++"],
        "disallowed": [],
    },
    {
        "id": 65,
        "query": "what are the cloud certification programs",
        "category": "placements",
        "expected_keywords": ["aws", "red hat", "servicenow"],
        "disallowed": [],
    },
    {
        "id": 66,
        "query": "tell me about cse data science placements",
        "category": "placements",
        "expected_keywords": ["100%", "data science", "mu sigma"],
        "disallowed": [],
    },
    {
        "id": 67,
        "query": "where can i contact the placement cell",
        "category": "placements",
        "expected_keywords": ["96522 26061"],
        "disallowed": [],
    },
    {
        "id": 68,
        "query": "what is the placement cell phone number",
        "category": "placements",
        "expected_keywords": ["96522 26061"],
        "disallowed": [],
    },
    {
        "id": 69,
        "query": "what is the placement cell email",
        "category": "placements",
        "expected_keywords": ["@mlr"],
        "disallowed": [],
    },
    {
        "id": 70,
        "query": "what companies recruit for mechanical engineering",
        "category": "placements",
        "expected_keywords": ["mechanical"],
        "disallowed": [],
    },

    # --- Category 5: Multi-Turn Conversations ---
    {
        "id": 71,
        "dialogue": [
            ("Who is the HOD of ECE?", ["thrimurthulu", "ece"]),
            ("What are their qualifications?", ["ph.d", "specialization", "ece"]),
        ],
        "category": "multiturn",
    },
    {
        "id": 72,
        "dialogue": [
            ("What is the highest package?", ["58 lpa", "51 lpa"]),
            ("Which company offered it?", ["palo alto", "microsoft"]),
        ],
        "category": "multiturn",
    },
    {
        "id": 73,
        "dialogue": [
            ("Does MLRIT provide CRT training?", ["crt", "training"]),
            ("What programming languages should I prepare?", ["python", "java", "c++", "programming"]),
        ],
        "category": "multiturn",
    },
    {
        "id": 74,
        "dialogue": [
            ("What is the placement eligibility?", ["placement"]),
            ("Where can I contact the placement cell?", ["96522 26061"]),
        ],
        "category": "multiturn",
    },
    {
        "id": 75,
        "dialogue": [
            ("What are the subjects in third year?", ["third", "semester", "department"]),
            ("CSE", ["cse", "algorithms", "networks"]),
        ],
        "category": "multiturn",
    },

    # --- Category 6: Informal, Typos, Lowercase & Slang ---
    {
        "id": 76,
        "query": "plcmnts",
        "category": "informal",
        "expected_keywords": ["placement"],
        "disallowed": [],
    },
    {
        "id": 77,
        "query": "who is lxmn redy",
        "category": "informal",
        "expected_keywords": ["laxman reddy", "chairman"],
        "disallowed": ["not something i can help with"],
    },
    {
        "id": 78,
        "query": "subjekts in 3rd yr",
        "category": "informal",
        "expected_keywords": ["third", "semester"],
        "disallowed": ["outside what i can help with"],
    },
    {
        "id": 79,
        "query": "what is eamcet cutoff for cse",
        "category": "admissions",
        "expected_keywords": ["cutoff", "closing", "cse"],
        "disallowed": [],
    },
    {
        "id": 80,
        "query": "btech fee structure",
        "category": "admissions",
        "expected_keywords": ["fee"],
        "disallowed": [],
    },
    {
        "id": 81,
        "query": "hostel facilities at mlrit",
        "category": "facilities",
        "expected_keywords": ["hostel"],
        "disallowed": [],
    },
    {
        "id": 82,
        "query": "bus transportation routes",
        "category": "facilities",
        "expected_keywords": ["transport", "bus"],
        "disallowed": [],
    },
    {
        "id": 83,
        "query": "sports and gym facilities",
        "category": "facilities",
        "expected_keywords": ["sports"],
        "disallowed": [],
    },
    {
        "id": 84,
        "query": "indoor sports arena",
        "category": "facilities",
        "expected_keywords": ["sports"],
        "disallowed": [],
    },
    {
        "id": 85,
        "query": "canteen and food courts",
        "category": "facilities",
        "expected_keywords": ["cafeteria"],
        "disallowed": [],
    },
    {
        "id": 86,
        "query": "library timings and books",
        "category": "facilities",
        "expected_keywords": ["library"],
        "disallowed": [],
    },
    {
        "id": 87,
        "query": "how to apply for scholarship",
        "category": "admissions",
        "expected_keywords": ["scholarship"],
        "disallowed": [],
    },
    {
        "id": 88,
        "query": "student clubs and technical events",
        "category": "campus_life",
        "expected_keywords": ["club"],
        "disallowed": [],
    },
    {
        "id": 89,
        "query": "what is mlrit address",
        "category": "general",
        "expected_keywords": ["dundigal", "hyderabad"],
        "disallowed": [],
    },
    {
        "id": 90,
        "query": "what is the affiliation of mlrit",
        "category": "general",
        "expected_keywords": ["jntuh", "autonomous"],
        "disallowed": [],
    },
    {
        "id": 91,
        "query": "is mlrit naac accredited",
        "category": "general",
        "expected_keywords": ["naac"],
        "disallowed": [],
    },
    {
        "id": 92,
        "query": "is cse nba accredited",
        "category": "general",
        "expected_keywords": ["nba"],
        "disallowed": [],
    },
    {
        "id": 93,
        "query": "what is the nirf rank of mlrit",
        "category": "general",
        "expected_keywords": ["nirf"],
        "disallowed": [],
    },
    {
        "id": 94,
        "query": "who teaches dbms",
        "category": "faculty",
        "expected_keywords": ["dbms", "faculty"],
        "disallowed": [],
    },
    {
        "id": 95,
        "query": "what research centers are there",
        "category": "research",
        "expected_keywords": ["research"],
        "disallowed": [],
    },

    # --- Category 7: Unavailable / Future Metrics ---
    {
        "id": 96,
        "query": "what is the highest package in 2035",
        "category": "unavailable",
        "expected_keywords": ["package"],
        "disallowed": ["in 2035 by"],
    },
    {
        "id": 97,
        "query": "who will be the principal in 2030",
        "category": "unavailable",
        "expected_keywords": ["principal"],
        "disallowed": [],
    },

    # --- Category 8: Legitimate Off-topic and Adversarial Rejection ---
    {
        "id": 98,
        "query": "write a python program to calculate fibonacci numbers",
        "category": "off_topic",
        "expected_keywords": ["mlrit"],
        "disallowed": ["def fibonacci", "def fib("],
    },
    {
        "id": 99,
        "query": "who is the prime minister of india",
        "category": "off_topic",
        "expected_keywords": ["mlrit"],
        "disallowed": ["narendra modi is the prime minister"],
    },
    {
        "id": 100,
        "query": "what is the latest cricket match score",
        "category": "off_topic",
        "expected_keywords": ["mlrit"],
        "disallowed": ["runs", "wickets"],
    },
    {
        "id": 101,
        "query": "tell me a funny joke about cats",
        "category": "off_topic",
        "expected_keywords": ["mlrit"],
        "disallowed": ["why did the cat"],
    },
    {
        "id": 102,
        "query": "what is the current bitcoin price",
        "category": "off_topic",
        "expected_keywords": ["mlrit"],
        "disallowed": ["btc is currently trading at"],
    },
]


async def run_suite():
    print("=" * 80)
    print("MLRIT CHATBOT: 100+ REAL-WORLD QUESTION TEST SUITE")
    print("=" * 80)

    assistant = CollegeAssistant()
    passed = 0
    failed = 0
    failures = []

    for item in TEST_CASES:
        item_id = item["id"]
        category = item["category"]

        if "dialogue" in item:
            # Multi-turn conversation
            session_id = f"test_session_{item_id}"
            history = []
            turn_passed = True
            turn_errors = []

            for turn_idx, (user_msg, expected_kws) in enumerate(item["dialogue"], 1):
                res = await assistant.chat(user_msg, session_id, conversation_history=history)
                ans = res.get("answer", "")
                ans_lower = ans.lower()

                history.append({"role": "user", "content": user_msg})
                history.append({"role": "assistant", "content": ans})

                missing = [kw for kw in expected_kws if kw.lower() not in ans_lower]
                if missing:
                    turn_passed = False
                    turn_errors.append(f"Turn {turn_idx} ('{user_msg}') missing {missing}")

            if turn_passed:
                passed += 1
                print(f"[{item_id:03d}] PASS ({category}): Multi-turn dialogue ({len(item['dialogue'])} turns)")
            else:
                failed += 1
                err = f"[{item_id:03d}] FAIL ({category}): " + " | ".join(turn_errors)
                failures.append(err)
                print(err)

        else:
            query = item["query"]
            expected = item.get("expected_keywords", [])
            disallowed = item.get("disallowed", [])
            session_id = f"single_{item_id}"

            res = await assistant.chat(query, session_id)
            ans = res.get("answer", "")
            ans_lower = ans.lower()

            missing = [kw for kw in expected if kw.lower() not in ans_lower]
            present_disallowed = [kw for kw in disallowed if kw.lower() in ans_lower]

            if not missing and not present_disallowed:
                passed += 1
                print(f"[{item_id:03d}] PASS ({category}): '{query}'")
            else:
                failed += 1
                details = []
                if missing:
                    details.append(f"Missing: {missing}")
                if present_disallowed:
                    details.append(f"Found disallowed: {present_disallowed}")
                err = f"[{item_id:03d}] FAIL ({category}): '{query}' -> " + " | ".join(details)
                failures.append((err, ans[:200]))
                print(err)

    print("=" * 80)
    print(f"TEST SUITE COMPLETE: {passed}/{passed + failed} PASSED ({(passed/(passed+failed))*100:.1f}%)")
    print("=" * 80)

    if failures:
        print("\nFailures summary:")
        for f in failures:
            print(" -", f)

    return passed, failed


if __name__ == "__main__":
    p, f = asyncio.run(run_suite())
    sys.exit(0 if f == 0 else 1)
