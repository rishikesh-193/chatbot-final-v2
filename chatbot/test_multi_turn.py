import asyncio
import os
import sys

# Ensure chatbot root is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from chatbot import CollegeAssistant

CONVERSATIONS = [
    {
        "name": "Conversation 1: HOD & Qualifications",
        "turns": [
            {
                "user": "Who is the HOD of ECE?",
                "expect": ["Thrimurthulu", "ECE"]
            },
            {
                "user": "What are their qualifications?",
                "expect": ["Ph.D", "Professor", "Thrimurthulu", "ECE"]
            }
        ]
    },
    {
        "name": "Conversation 2: Highest Package & Company",
        "turns": [
            {
                "user": "What is the highest package?",
                "expect": ["58 LPA", "51 LPA"]
            },
            {
                "user": "Which company offered it?",
                "expect": ["Palo Alto", "Microsoft"]
            }
        ]
    },
    {
        "name": "Conversation 3: CRT Training & Languages",
        "turns": [
            {
                "user": "Does MLRIT provide CRT training?",
                "expect": ["CRT", "training", "aptitude", "technical"]
            },
            {
                "user": "What programming languages should I prepare?",
                "expect": ["Python", "Java", "C++", "SQL"]
            }
        ]
    },
    {
        "name": "Conversation 4: Placement Eligibility & Contact",
        "turns": [
            {
                "user": "What is the placement eligibility?",
                "expect": ["eligibility", "60%", "CGPA", "backlogs", "attendance"]
            },
            {
                "user": "Where can I contact the placement cell?",
                "expect": ["Ravi Chandra", "ravichandra@mlrinstitutions.ac.in", "98499"]
            }
        ]
    }
]

async def run_dialogues():
    print("=== TEST 4: MULTI-TURN REALISTIC CONVERSATIONS AUDIT ===")
    assistant = CollegeAssistant()
    all_passed = True

    for conv in CONVERSATIONS:
        print(f"\n--- {conv['name']} ---")
        history = []
        session_id = f"sess_{conv['name'].split(':')[0].replace(' ', '_')}"

        for i, turn in enumerate(conv["turns"], 1):
            user_msg = turn["user"]
            expected = turn["expect"]
            print(f"\n[Turn {i}] Student: {user_msg}")

            resp = await assistant.chat(user_msg, session_id=session_id, conversation_history=history)
            ans = resp.get("answer", "") or ""
            print(f"Assistant: {ans[:200]}...")

            # Check match
            match = any(e.lower() in ans.lower() for e in expected)
            status = "✓ PASS" if match else "✗ FAIL"
            print(f"Result: {status} (Expected any of: {expected})")
            if not match:
                all_passed = False

            # Update history for next turn
            history.append({"role": "user", "content": user_msg})
            history.append({"role": "assistant", "content": ans})

            # Small delay to keep Groq RPM safe
            await asyncio.sleep(2)

    print("\n" + "="*60)
    print(f"MULTI-TURN AUDIT STATUS: {'ALL CONVERSATIONS PASSED' if all_passed else 'SOME CONVERSATIONS FAILED'}")
    print("="*60)
    return all_passed

if __name__ == "__main__":
    asyncio.run(run_dialogues())

