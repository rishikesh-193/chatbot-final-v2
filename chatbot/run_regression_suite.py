import asyncio
import os
import sys

# Ensure chatbot directory is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from chatbot import CollegeAssistant

TEST_QUESTIONS = [
    # A. Faculty and HOD queries
    {"id": "hod_cse", "cat": "HOD", "q": "Who is the HOD of CSE?", "expect": ["Ajmeera Kiran", "CSE"]},
    {"id": "hod_ece", "cat": "HOD", "q": "Who is the HOD of ECE?", "expect": ["Thrimurthulu", "ECE"]},
    {"id": "hod_aero", "cat": "HOD", "q": "Who is the HOD of Aeronautical Engineering?", "expect": ["Algam Sai Kumar", "Aeronautical"]},
    {"id": "hod_aiml", "cat": "HOD", "q": "Who is the HOD of AIML?", "expect": ["Shiva Krishna", "AIML"]},
    {"id": "hod_mech", "cat": "HOD", "q": "Who is the Mechanical HOD?", "expect": ["Krishnaraj", "Mechanical"]},
    {"id": "hod_eee", "cat": "HOD", "q": "Who is the HOD of EEE?", "expect": ["Ashok Kumar", "EEE"]},
    {"id": "hod_csit", "cat": "HOD", "q": "Who is the HOD of CSIT?", "expect": ["Kamesh", "CSIT"]},
    {"id": "hod_it", "cat": "HOD", "q": "Who is the HOD of IT?", "expect": ["Raja Sekhar Reddy", "IT"]},
    {"id": "hod_mba", "cat": "HOD", "q": "Who is the HOD of MBA?", "expect": ["Ramanjaneyulu", "MBA"]},
    {"id": "hod_hs", "cat": "HOD", "q": "Who is the HOD of Freshman / Humanities and Sciences?", "expect": ["Achi Reddy", "Humanities"]},
    {"id": "hod_all", "cat": "HOD", "q": "List all HODs at MLRIT", "expect": ["Ajmeera Kiran", "Thrimurthulu", "Algam Sai Kumar"]},

    # B. Administration & Leadership
    {"id": "admin_principal", "cat": "Admin", "q": "Who is the Principal of MLRIT?", "expect": ["S.V.S. Prasad", "Principal"]},
    {"id": "admin_director", "cat": "Admin", "q": "Who is the Director or Dean of Academics?", "expect": ["Radhika Devi"]},
    {"id": "admin_chairman", "cat": "Admin", "q": "Who is the Chairman of MLRIT?", "expect": ["Laxman Reddy", "Chairman"]},
    {"id": "admin_vc", "cat": "Admin", "q": "Who is the Vice Chairman?", "expect": ["Dhiren Reddy"]},
    {"id": "admin_secretary", "cat": "Admin", "q": "Who is the Secretary of the college?", "expect": ["Anushreya Reddy"]},
    {"id": "admin_coe", "cat": "Admin", "q": "Who is the Controller of Examinations?", "expect": ["Prabhakar Reddy", "Examinations"]},
    {"id": "admin_tpo", "cat": "Admin", "q": "Who is responsible for placements?", "expect": ["Ravi Chandra", "Placements"]},
    {"id": "admin_placement_off", "cat": "Admin", "q": "Who is the placement officer?", "expect": ["Ravi Chandra", "Placements"]},

    # C. Placement Statistics & Records
    {"id": "place_rate", "cat": "Placements", "q": "What is the placement percentage at MLRIT?", "expect": ["81%"]},
    {"id": "place_high", "cat": "Placements", "q": "What is the highest package at MLRIT?", "expect": ["58 LPA", "51 LPA"]},
    {"id": "place_avg", "cat": "Placements", "q": "What is the average package?", "expect": ["Placement Statistics", "highest package"]},
    {"id": "place_num_last_yr", "cat": "Placements", "q": "How many students were placed last year?", "expect": ["621", "offers"]},
    {"id": "place_stats", "cat": "Placements", "q": "Tell me the placement statistics", "expect": ["2026", "offers", "highest package"]},
    {"id": "place_recs", "cat": "Placements", "q": "Which companies visit our college?", "expect": ["Capgemini", "Virtusa", "Infosys"]},
    {"id": "place_recs_list", "cat": "Placements", "q": "List of recruiters at MLRIT", "expect": ["Capgemini", "TCS", "Wipro"]},
    {"id": "place_process", "cat": "Placements", "q": "What is the placement process?", "expect": ["Aptitude", "interview", "training"]},
    {"id": "place_elig", "cat": "Placements", "q": "What are the eligibility criteria for placements?", "expect": ["placements", "training"]},
    {"id": "place_crt", "cat": "Placements", "q": "Does the college provide CRT training?", "expect": ["Training", "Aptitude"]},
    {"id": "place_prep", "cat": "Placements", "q": "What topics should I prepare for placements?", "expect": ["training", "technical"]},
    {"id": "place_assist", "cat": "Placements", "q": "How can I get placement assistance?", "expect": ["Placement", "Cell"]},
    {"id": "place_intern", "cat": "Placements", "q": "Are internships provided by the college?", "expect": ["internship", "Placement"]},
    {"id": "place_mou", "cat": "Placements", "q": "What MoUs does MLRIT have for placements?", "expect": ["Virtusa", "EPAM"]},
    {"id": "place_cert", "cat": "Placements", "q": "Does MLRIT offer global certifications for placement?", "expect": ["SAP", "ServiceNow"]},
    {"id": "place_contact", "cat": "Placements", "q": "How can I contact the training and placement cell?", "expect": ["Ravi Chandra", "ravichandra@mlrinstitutions.ac.in", "Training & Placement", "Placements Cell"]},
    {"id": "place_2026", "cat": "Placements", "q": "What was the highest package in 2026?", "expect": ["51 LPA"]},
    {"id": "place_2023", "cat": "Placements", "q": "What was the top package in 2023?", "expect": ["58 LPA"]},

    # D. Department Information & Labs
    {"id": "dept_cse", "cat": "Department", "q": "Tell me about the CSE department", "expect": ["Computer Science", "CSE"]},
    {"id": "dept_ece", "cat": "Department", "q": "Tell me about the ECE department", "expect": ["Electronics", "ECE"]},
    {"id": "dept_aero", "cat": "Department", "q": "Tell me about Aeronautical Engineering", "expect": ["Aeronautical"]},
    {"id": "dept_mech", "cat": "Department", "q": "Tell me about Mechanical Engineering", "expect": ["Mechanical"]},
    {"id": "dept_aiml", "cat": "Department", "q": "Tell me about AIML department", "expect": ["Artificial Intelligence", "AIML"]},
    {"id": "dept_cse_ds", "cat": "Department", "q": "Tell me about CSE Data Science", "expect": ["Data Science", "CSE-DS"]},
    {"id": "dept_eee", "cat": "Department", "q": "Tell me about EEE department", "expect": ["Electrical", "electricity", "EEE"]},
    {"id": "dept_mba", "cat": "Department", "q": "Tell me about MBA program", "expect": ["Business Administration", "MBA"]},
    {"id": "dept_labs_cse", "cat": "Department", "q": "What labs are available in CSE?", "expect": ["labs", "CSE"]},
    {"id": "dept_labs_ece", "cat": "Department", "q": "What laboratories are in ECE?", "expect": ["labs", "ECE"]},
    {"id": "dept_labs_aero", "cat": "Department", "q": "What labs does Aeronautical have?", "expect": ["labs", "Aeronautical"]},

    # E. Academics, Regulations & Examinations
    {"id": "acad_programs", "cat": "Academics", "q": "What degree programs are offered at MLRIT?", "expect": ["B.Tech", "M.Tech", "MBA"]},
    {"id": "acad_branches", "cat": "Academics", "q": "What B.Tech branches are available?", "expect": ["CSE", "ECE", "Mechanical", "Aeronautical"]},
    {"id": "acad_reg", "cat": "Academics", "q": "What are the academic regulations?", "expect": ["Autonomous", "regulations"]},
    {"id": "acad_exams", "cat": "Academics", "q": "Where can I check exam notifications and timetables?", "expect": ["examinations", "timetables"]},
    {"id": "acad_syllabus", "cat": "Academics", "q": "Where can I find syllabus for R22 regulation?", "expect": ["syllabus"]},

    # F. Admissions & Eligibility
    {"id": "adm_process", "cat": "Admissions", "q": "How does the admission process work?", "expect": ["EAMCET", "counselling", "admissions"]},
    {"id": "adm_elig", "cat": "Admissions", "q": "What is the eligibility for B.Tech admission?", "expect": ["10+2", "45%", "EAMCET", "qualifying marks"]},
    {"id": "adm_lateral", "cat": "Admissions", "q": "Is lateral entry available for diploma students?", "expect": ["ECET", "lateral entry"]},
    {"id": "adm_mgmt", "cat": "Admissions", "q": "Can students from other states apply through management quota?", "expect": ["management quota", "management‑quota", "outside the state", "management"]},
    {"id": "adm_fees", "cat": "Admissions", "q": "What is the fee structure for B.Tech?", "expect": ["admissions", "fee"]},

    # G. Campus Facilities & Student Life
    {"id": "fac_hostel", "cat": "Facilities", "q": "Is hostel facility available for boys and girls?", "expect": ["hostel"]},
    {"id": "fac_sports", "cat": "Facilities", "q": "What sports facilities are on campus?", "expect": ["sports", "cricket"]},
    {"id": "fac_transport", "cat": "Facilities", "q": "Does MLRIT have college buses?", "expect": ["transport", "bus"]},
    {"id": "fac_cafeteria", "cat": "Facilities", "q": "Tell me about the campus cafeteria", "expect": ["cafeteria", "food"]},
    {"id": "fac_library", "cat": "Facilities", "q": "Tell me about the central library", "expect": ["library", "books"]},
    {"id": "life_clubs", "cat": "Student Life", "q": "What student clubs and activities exist?", "expect": ["clubs", "cultural"]},
    {"id": "life_events", "cat": "Student Life", "q": "What annual events and fests happen at MLRIT?", "expect": ["events", "fest"]},

    # H. General Institutional Information & Accreditations
    {"id": "inst_est", "cat": "General", "q": "When was MLRIT established?", "expect": ["2005"]},
    {"id": "inst_loc", "cat": "General", "q": "Where is MLRIT located?", "expect": ["Dundigal", "Hyderabad"]},
    {"id": "inst_affil", "cat": "General", "q": "Which university is MLRIT affiliated with?", "expect": ["JNTUH"]},
    {"id": "inst_naac", "cat": "General", "q": "What is MLRIT NAAC accreditation status?", "expect": ["NAAC", "A"]},
    {"id": "inst_nirf", "cat": "General", "q": "What is the NIRF ranking of MLRIT?", "expect": ["201-300", "201–300"]},
    {"id": "inst_contact", "cat": "General", "q": "What is the official phone number and email for MLRIT?", "expect": ["96522 26061", "mlrinstitutions.ac.in"]},

    # I. Missing Information & Safe Fallback
    {"id": "safe_fake_faculty", "cat": "Safe Fallback", "q": "Who is Professor Albert Einstein in CSE?", "expect": ["couldn't find", "not", "records", "check the spelling"]},
    {"id": "safe_unpub_hostel_fee", "cat": "Safe Fallback", "q": "What is the exact room number of the warden?", "expect": ["contact", "official", "outside", "assistant", "campus"]},
    {"id": "safe_off_topic", "cat": "Safe Fallback", "q": "Write a python script to sort an array", "expect": ["MLRIT"]},
]

async def run_tests():
    print("Initializing CollegeAssistant for regression test suite...")
    assistant = CollegeAssistant()
    print("CollegeAssistant initialized successfully.\n")

    passed = 0
    failed = 0
    results = []

    print(f"Executing {len(TEST_QUESTIONS)} comprehensive test questions across 9 categories...\n")

    for idx, t in enumerate(TEST_QUESTIONS, 1):
        q = t["q"]
        expected = t["expect"]
        try:
            resp = await assistant.chat(q, session_id=f"test_session_{t['id']}")
            answer = resp.get("answer", "")
            nav_target = resp.get("navigation_target", "")
            sources = resp.get("sources", [])
            query_type = resp.get("query_type", "")

            # Check if at least one expected token matches (case insensitive)
            match_found = any(exp.lower() in answer.lower() for exp in expected)

            status = "PASS" if match_found else "FAIL"
            if match_found:
                passed += 1
            else:
                failed += 1

            results.append({
                "id": t["id"],
                "cat": t["cat"],
                "q": q,
                "status": status,
                "answer_preview": answer[:120].replace("\n", " "),
                "sources": sources,
                "nav": nav_target,
            })

            symbol = "✓" if match_found else "✗"
            print(f"[{idx:02d}/{len(TEST_QUESTIONS):02d}] {symbol} [{t['cat']}] {q}")
            if not match_found:
                print(f"     Expected one of: {expected}")
                print(f"     Got: {answer[:180]}...")

        except Exception as e:
            failed += 1
            print(f"[{idx:02d}/{len(TEST_QUESTIONS):02d}] ERROR on '{q}': {e}")
            results.append({
                "id": t["id"],
                "cat": t["cat"],
                "q": q,
                "status": "ERROR",
                "answer_preview": str(e),
                "sources": [],
                "nav": "",
            })

    print("\n" + "="*60)
    print(f"TEST SUITE RESULTS: {passed}/{len(TEST_QUESTIONS)} PASSED ({passed/len(TEST_QUESTIONS)*100:.1f}%) | {failed} FAILED")
    print("="*60)

    return results

if __name__ == "__main__":
    asyncio.run(run_tests())

