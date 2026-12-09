import asyncio
import os
import sys

# Ensure chatbot root is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from chatbot import CollegeAssistant

ADDITIONAL_PLACEMENT_TESTS = [
    # 1. Year-specific statistics
    {
        "id": "p_2024_offers",
        "cat": "Statistics",
        "q": "How many job offers were received in 2024?",
        "must_contain": ["630", "offers"],
        "must_not_hallucinate": []
    },
    {
        "id": "p_2025_companies",
        "cat": "Statistics",
        "q": "How many companies visited MLRIT during the 2025 recruitment drive?",
        "must_contain": ["52", "companies"],
        "must_not_hallucinate": []
    },
    {
        "id": "p_2022_highest",
        "cat": "Statistics",
        "q": "What was the highest package offered in 2022?",
        "must_contain": ["25 LPA", "25"],
        "must_not_hallucinate": []
    },
    {
        "id": "p_2021_highest",
        "cat": "Statistics",
        "q": "What was the highest package offered in 2021?",
        "must_contain": ["18.1 LPA", "18.1"],
        "must_not_hallucinate": []
    },

    # 2. Placement contacts & office
    {
        "id": "p_asst_tpo_phone",
        "cat": "Contacts",
        "q": "Can you provide the phone number of the assistant placement officer?",
        "must_contain": ["Arun Kumar", "98661 93405"],
        "must_not_hallucinate": []
    },
    {
        "id": "p_email",
        "cat": "Contacts",
        "q": "What is the official email address for placement inquiries?",
        "must_contain": ["ravichandra@mlrinstitutions.ac.in", "placements@mlrinstitutions.ac.in"],
        "must_not_hallucinate": []
    },

    # 3. Specific Recruiter Inquiries
    {
        "id": "p_rec_servicenow",
        "cat": "Companies",
        "q": "Does ServiceNow visit MLRIT for campus placements?",
        "must_contain": ["ServiceNow", "33 LPA"],
        "must_not_hallucinate": []
    },
    {
        "id": "p_rec_paloalto",
        "cat": "Companies",
        "q": "Does Palo Alto Networks recruit students from MLRIT?",
        "must_contain": ["Palo Alto", "58 LPA"],
        "must_not_hallucinate": []
    },
    {
        "id": "p_rec_virtusa",
        "cat": "Companies",
        "q": "Does Virtusa recruit on campus at MLRIT?",
        "must_contain": ["Virtusa"],
        "must_not_hallucinate": []
    },

    # 4. MoUs and Global Certifications
    {
        "id": "p_mou_epam",
        "cat": "MoUs & Certifications",
        "q": "Does MLRIT have an MoU with EPAM Systems?",
        "must_contain": ["EPAM"],
        "must_not_hallucinate": []
    },
    {
        "id": "p_cert_sap",
        "cat": "MoUs & Certifications",
        "q": "Can students earn SAP certification through MLRIT placement cell?",
        "must_contain": ["SAP"],
        "must_not_hallucinate": []
    },
    {
        "id": "p_cert_cloud",
        "cat": "MoUs & Certifications",
        "q": "What cloud certification programs are supported by the placement cell?",
        "must_contain": ["AWS", "Red Hat", "ServiceNow", "cloud"],
        "must_not_hallucinate": []
    },

    # 5. CRT, Soft Skills & Interview Training
    {
        "id": "p_crt_soft_skills",
        "cat": "CRT & Training",
        "q": "What soft skills and interview training does the placement department conduct?",
        "must_contain": ["mock interviews", "aptitude", "soft skills", "training", "interview readiness", "workshops", "interview"],
        "must_not_hallucinate": []
    },
    {
        "id": "p_elig_attendance",
        "cat": "Eligibility",
        "q": "What are the rules regarding student attendance for placement eligibility?",
        "must_contain": ["attendance", "placement", "eligibility", "Training & Placement"],
        "must_not_hallucinate": []
    },
    {
        "id": "p_internships",
        "cat": "Internships",
        "q": "Are paid internships offered to final year engineering students?",
        "must_contain": ["internship", "internships", "PPO", "industry"],
        "must_not_hallucinate": []
    },

    # 6. Department-Specific Placements
    {
        "id": "p_dept_aero",
        "cat": "Department Placements",
        "q": "Which core aerospace companies recruit from Aeronautical engineering at MLRIT?",
        "must_contain": ["Tata Technologies", "Aerospace", "Aeronautical", "core", "Boeing"],
        "must_not_hallucinate": []
    },
    {
        "id": "p_dept_ds",
        "cat": "Department Placements",
        "q": "What placement opportunities exist for CSE Data Science students?",
        "must_contain": ["Data Science", "Mu Sigma", "Fractal", "analytics", "data"],
        "must_not_hallucinate": []
    },

    # 7. Unpublished / Unavailable Information (Guardrail checks)
    {
        "id": "p_unpub_lowest",
        "cat": "Unavailable Info",
        "q": "What was the lowest package offered in 2026?",
        "must_contain": ["not", "official", "contact", "statistics", "details"],
        "must_not_hallucinate": ["1.2 LPA", "2.5 LPA", "3.0 LPA"]
    },
    {
        "id": "p_unpub_stipend",
        "cat": "Unavailable Info",
        "q": "What is the exact stipend for Google summer internship?",
        "must_contain": ["not", "official", "contact", "shared", "details", "outside"],
        "must_not_hallucinate": ["₹50,000", "$1000", "₹1,00,000"]
    },
    {
        "id": "p_unpub_first_student",
        "cat": "Unavailable Info",
        "q": "Who was the first student placed in 2025?",
        "must_contain": ["not", "records", "confidential", "contact", "official", "outside", "pass", "decline"],
        "must_not_hallucinate": ["Ravi Kumar", "Rahul Sharma"]
    }
]

async def run_additional_placement_suite():
    print("=== TEST 5: INDEPENDENT 20-QUESTION PLACEMENT INTELLIGENCE AUDIT ===\n")
    assistant = CollegeAssistant()
    passed = 0
    failed = 0
    results = []

    for idx, t in enumerate(ADDITIONAL_PLACEMENT_TESTS, 1):
        q = t["q"]
        must_contain = t["must_contain"]
        must_not = t.get("must_not_hallucinate", [])

        try:
            resp = await assistant.chat(q, session_id=f"add_place_{t['id']}")
            answer = resp.get("answer", "") or ""
            sources = resp.get("sources", [])

            # Check must_contain
            has_must = any(m.lower() in answer.lower() for m in must_contain)
            # Check must_not
            has_forbidden = any(f.lower() in answer.lower() for f in must_not)

            is_pass = has_must and not has_forbidden
            status = "PASS" if is_pass else "FAIL"

            if is_pass:
                passed += 1
            else:
                failed += 1

            results.append({
                "id": t["id"],
                "cat": t["cat"],
                "q": q,
                "status": status,
                "answer": answer,
                "sources": sources
            })

            symbol = "✓" if is_pass else "✗"
            print(f"[{idx:02d}/20] {symbol} [{t['cat']}] {q}")
            print(f"      Answer: {answer[:130].replace(chr(10), ' ')}...")
            print(f"      Sources: {sources}")
            if not is_pass:
                print(f"      FAILED: has_must={has_must}, has_forbidden={has_forbidden}")

            await asyncio.sleep(1.5)

        except Exception as e:
            failed += 1
            print(f"[{idx:02d}/20] ✗ ERROR on '{q}': {e}")
            results.append({"id": t["id"], "cat": t["cat"], "q": q, "status": "ERROR", "answer": str(e), "sources": []})

    print("\n" + "="*60)
    print(f"ADDITIONAL PLACEMENT AUDIT: {passed}/20 PASSED ({passed/20*100:.1f}%) | {failed} FAILED")
    print("="*60)
    return results

if __name__ == "__main__":
    asyncio.run(run_additional_placement_suite())

