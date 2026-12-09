import difflib

def max_sim(w):
    w = w.lower()
    return max(
        difflib.SequenceMatcher(None, w, "laxman").ratio(),
        difflib.SequenceMatcher(None, w, "lakshman").ratio(),
        difflib.SequenceMatcher(None, w, "laksman").ratio()
    )

tests = [
    "laxman", "lakshman", "laksman", "lxman", "laxmn", "laxam", "laxnam", 
    "laxmen", "laxma", "lakshmn", "mari", "marry", "redy", "redi", "reddey", 
    "lakshmi", "laxmi", "lakshmi Devi", "reddy"
]

for t in tests:
    print(f"{t:15}: {max_sim(t):.3f}")
