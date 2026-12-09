import sys, os
sys.path.insert(0, os.path.abspath('chatbot'))
sys.path.insert(0, os.path.abspath('.'))
from website_content import _extract_legacy_content
c = _extract_legacy_content()
print("Extracted len:", len(c) if c else 0)
print("Preview:\n", c[:500] if c else "None")
