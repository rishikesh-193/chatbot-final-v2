import difflib, re

def is_marri_typo(w: str) -> bool:
    w = w.lower()
    return w in {"marri", "mari", "marry", "maree", "marr", "m"} or difflib.SequenceMatcher(None, w, "marri").ratio() >= 0.75

def is_reddy_typo(w: str) -> bool:
    w = w.lower()
    return w in {"reddy", "redy", "redi", "reddey", "reddi", "redddy"} or difflib.SequenceMatcher(None, w, "reddy").ratio() >= 0.75

def is_laxman_typo(w: str) -> bool:
    w = w.lower()
    if w.endswith(("mi", "my", "me", "mii")) or w in {"laxmi", "lakshmi", "laksmi"}:
        return False
    if w in {
        "laxman", "lakshman", "laksman", "lxman", "laxmn", "laxam", "laxnam",
        "laxmen", "lakshmen", "laxmann", "lakshmann", "laksmon", "laxmon",
        "luxman", "lukshman", "lasman", "lashman", "lakshma", "laxma", "lakhsman",
        "laxmaan", "lakshmaan", "laxmin", "lakshmin", "laxmain", "lakshmain",
        "laxmanreddy", "lakshmanreddy", "marilaxman", "marrilaxman",
    }:
        return True
    sim = max(
        difflib.SequenceMatcher(None, w, "laxman").ratio(),
        difflib.SequenceMatcher(None, w, "lakshman").ratio(),
        difflib.SequenceMatcher(None, w, "laksman").ratio(),
        difflib.SequenceMatcher(None, w, "lxman").ratio(),
    )
    return sim >= 0.72

def is_founder_query(query: str) -> bool:
    q = query.lower()
    # Check concatenated
    q_compact = re.sub(r"[^\w]", "", q)
    if "laxman" in q_compact or "lakshman" in q_compact or "laksman" in q_compact or "lxman" in q_compact or "laxmn" in q_compact:
        if any(m in q_compact for m in ["mari", "marri", "redy", "reddi", "reddy", "found", "chair"]):
            return True

    words = re.findall(r"\w+", q)
    has_marri = any(is_marri_typo(w) for w in words)
    has_reddy = any(is_reddy_typo(w) for w in words)
    has_laxman = any(is_laxman_typo(w) for w in words)

    if has_marri and has_laxman:
        return True
    if has_laxman and has_reddy:
        return True
    if has_laxman and any(w in q for w in ["founder", "found", "chairman", "chair", "who", "abt", "about", "tell", "mlrit", "college", "started", "established"]):
        return True
    if has_laxman and len(words) <= 2:
        return True
    return False

test_queries = [
    # Typos in Marri
    "mari laxman reddy",
    "marry laxman reddy",
    "m laxman reddy",
    # Typos in Laxman
    "marri lakshman reddy",
    "marri laksman reddy",
    "marri lxman reddy",
    "marri laxmn reddy",
    "marri laxam reddy",
    "marri laxnam reddy",
    "marri laxmen reddy",
    "marri laxma reddy",
    "marri lakshmn reddy",
    "marri lakshma reddy",
    "marri laxmin reddy",
    # Typos in Reddy
    "marri laxman redy",
    "marri laxman redi",
    "marri laxman reddey",
    # Multiple typos combined
    "mari laxman redy",
    "mari lakshman redy",
    "mari laksman reddey",
    "mari lxman redi",
    "marry lakshmn redy",
    "m laksman redi",
    # Conversational phrasing
    "who is mari laxman redy",
    "abt mari laxmn redy",
    "tell me abt mari lakshman redi",
    "founder mari laxman redi",
    "what about laxman redy",
    "who founded mlrit - is it mari laxman redi?",
    "laxman reddy",
    "lakshman redy",
    "laksman redi",
    "lxmn rdy",
    # Concatenated
    "marrilaxmanreddy",
    "marilaxmanredy",
    "laxmanreddy",
    # Should NOT match:
    "Dr. Lakshmi",
    "tell me about Lakshmi Devi",
    "who is jetti sri lakshmi",
    "what are the admission fees",
    "where is cse lab"
]

all_passed = True
for t in test_queries:
    res = is_founder_query(t)
    expected = not any(neg in t.lower() for neg in ["lakshmi", "fees", "cse lab"])
    matched = (res == expected)
    if not matched:
        all_passed = False
    print(f"[{'PASS' if matched else 'FAIL'}] {t:45} -> Match: {res} (Expected: {expected})")

print("\nOverall Result:", "ALL PASSED" if all_passed else "SOME FAILED")
