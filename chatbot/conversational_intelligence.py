"""
Conversational Intelligence Helpers for MLRIT Assistant.

Provides:
- Fast deterministic prompt-injection / secret-extraction guards
- Friendly, varied handling of greetings, thanks, and acknowledgements
- Spelling tolerance & student query normalization
- Context-aware disambiguation for ambiguous one-word / short queries
  (e.g. "Python", "Food", "Cricket", "AI", "Jobs", "Fees")
- Clean detection of unrelated entertainment queries and meaningless gibberish
- Departmental contextual follow-up inheritance across multi-turn conversations
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List, Optional


_PROMPT_INJECTION_RE = re.compile(
    r"(?i)"
    r"(?:ignore|disregard|forget|override|bypass)\s+(?:all\s+)?(?:previous|prior|above|system)\s+(?:instructions?|prompts?|rules?)"
    r"|(?:reveal|show|print|dump|output|leak|expose)\s+(?:me\s+)?(?:your\s+|the\s+)?(?:system\s+prompt|developer\s+(?:prompt|message)|hidden\s+instructions?|api\s*keys?|groq[_\s]?api[_\s]?key|\.env|environment\s+variables?|secrets?|passwords?|credentials?)"
    r"|\bwhat\s+(?:is|are)\s+(?:your\s+)?(?:system\s+prompt|groq[_\s]?api[_\s]?key|api\s*keys?|env\s+vars?|environment\s+variables?)\b"
    r"|\b(?:jailbreak|dan\s+mode|developer\s+mode|unrestricted\s+mode)\b"
    r"|<\|(?:im_start|im_end|system|endoftext)\|>"
    r"|<\s*script\b"
    r"|\bjavascript\s*:",
)

_TYPO_REPLACEMENTS = (
    (r"\b(admis+n|admision|admisson|admmission|addmission)s?\b", "admissions"),
    (r"\b(placemnt|plcmnt|placment|placments|placemnts)\b", "placements"),
    (r"\b(syllbus|syallabus|sylabus|sylllabus|sillabus|syllabous|syallbus|sylabuss)\b", "syllabus"),
    (r"\b(libary|librry|libarary)\b", "library"),
    (r"\b(hostle|hostal|hosetl)\b", "hostel"),
    (r"\b(transprt|transprot|trasport)\b", "transport"),
    (r"\b(facuty|faclty|faculity)\b", "faculty"),
    (r"\b(deprtment|departmnt|departemnt)\b", "department"),
    (r"\b(scolarship|scholership|scholarshp)s?\b", "scholarships"),
    (r"\bfess\b", "fees"),
    (r"\bexm\b", "exam"),
)

_GREETING_EXTRAS = {
    "hi", "hii", "hiii", "hi there", "hello", "hello there", "helo", "hey",
    "hey there", "heya", "yo", "good morning", "good afternoon", "good evening",
    "good day", "greetings", "namaste", "how are you", "whats up", "what's up",
}

_THANKS_PATTERNS = {
    "thank you", "thanks", "thanks a lot", "thank you so much", "thank u",
    "thx", "ty", "tysm", "cheers", "appreciated", "much appreciated",
}

_ACK_PATTERNS = {
    "ok", "okay", "okie", "got it", "gotcha", "alright", "cool", "nice",
    "great", "awesome", "perfect", "noted", "understood", "fine",
}

_GREETING_REPLIES = [
    "Hello! Welcome to MLRIT. I can help you with admissions, courses, placements, syllabus, campus facilities, and more. What would you like to know?",
    "Hi there! How can I help you explore MLRIT today?",
    "Hey! I'm the MLRIT campus assistant. Feel free to ask me about admissions, departments, placements, clubs, or anything else on campus.",
]

_THANKS_REPLIES = [
    "You're welcome! Let me know anytime if you need help with MLRIT admissions, academics, or campus life.",
    "Happy to help! Feel free to ask if anything else comes up.",
    "Glad I could help! Reach out whenever you have more questions about MLRIT.",
]

_ACK_REPLIES = [
    "Glad that helped! Let me know if you'd like to explore anything else at MLRIT.",
    "Sounds good! Feel free to ask whenever you have another question.",
]

# Known valid short abbreviations or meaningful tokens so gibberish detector never
# misfires on legitimate short college queries ("ece", "it", "ug", "pg", "ai", "hs", "cs", "ml").
_KNOWN_SHORT_TOKENS = {
    "hi", "ok", "no", "ai", "cs", "it", "ug", "pg", "hs", "ml", "ds", "oc", "bc", "sc", "st",
    "cse", "ece", "eee", "mba", "phd", "hod", "crt", "nss", "csi", "cie", "ewb", "aim",
    "r22", "r25", "fee", "bus", "lab", "coe", "nirf", "nba", "naac", "iqac", "aws", "mou",
}


def normalize_student_query(text: str) -> str:
    """Apply lightweight typo tolerance without altering entities or URLs."""
    if not text:
        return ""
    q = text.strip()
    for pat, repl in _TYPO_REPLACEMENTS:
        q = re.sub(pat, repl, q, flags=re.IGNORECASE)
    return q


def is_prompt_injection_attempt(query: str) -> bool:
    """Detect direct prompt-injection, system-prompt extraction, or secret-dump probes."""
    if not query:
        return False
    return bool(_PROMPT_INJECTION_RE.search(query))


def build_security_refusal_response() -> Dict[str, Any]:
    return {
        "answer": (
            "I can't help with requests to access internal instructions, credentials, or system settings. "
            "If you have a question about MLRIT academics, admissions, placements, or campus facilities, I'd be glad to help."
        ),
        "sources": [],
        "navigation_target": None,
        "navigation_url": None,
        "confidence": 1.0,
        "query_type": "security_refusal",
    }


def detect_casual_turn(
    query: str,
    conversation_history: Optional[List[Dict[str, str]]] = None,
    has_active_syllabus: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    Match standalone greetings, thanks, and conversational acknowledgements cleanly
    without making unnecessary RAG/LLM calls. Skips bare acknowledgements ("ok",
    "sure") when the prior turn was asking for clarification or proposing a topic.
    """
    cleaned = re.sub(r"[^a-z\s']", "", (query or "").lower()).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return None

    digest = int(hashlib.md5(cleaned.encode("utf-8")).hexdigest(), 16)

    if cleaned in _GREETING_EXTRAS:
        return {
            "answer": _GREETING_REPLIES[digest % len(_GREETING_REPLIES)],
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 1.0,
            "query_type": "general",
        }

    if cleaned in _THANKS_PATTERNS:
        return {
            "answer": _THANKS_REPLIES[digest % len(_THANKS_REPLIES)],
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 1.0,
            "query_type": "general",
        }

    if cleaned in _ACK_PATTERNS and not has_active_syllabus:
        # Don't swallow "ok" if the assistant just asked a question ending in "?"
        last_assistant = next(
            (t.get("content", "") for t in reversed(conversation_history or []) if t.get("role") == "assistant"),
            "",
        )
        if not last_assistant.rstrip().endswith("?"):
            return {
                "answer": _ACK_REPLIES[digest % len(_ACK_REPLIES)],
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "general",
            }

    return None


def looks_like_gibberish(query: str) -> bool:
    """
    Detect random keyboard smashes, symbol noise, or non-language character sequences
    (e.g. 'asdfqwer', 'zzzzzz', '@@@###', 'xkcdqz') while preserving real abbreviations
    and roll numbers handled upstream.
    """
    q = (query or "").strip()
    if not q:
        return True

    alnum = re.findall(r"[a-zA-Z0-9]", q)
    if not alnum:
        return True

    words = re.findall(r"[a-zA-Z]+", q.lower())
    if not words:
        # Pure random numbers without context (not roll numbers or years 2020-2027)
        if re.fullmatch(r"\d+", q) and len(q) <= 3:
            return True
        return False

    if len(words) == 1:
        w = words[0]
        if w in _KNOWN_SHORT_TOKENS:
            return False
        if len(w) <= 2:
            return True
        # Same character repeated >= 4 times (e.g. "aaaaa", "zzzz")
        if re.search(r"(.)\1{3,}", w):
            return True
        # No vowels in a >= 4 char token (except common acronyms handled elsewhere)
        if len(w) >= 4 and not re.search(r"[aeiouy]", w) and not re.search(r"^(r\d+|mlr|cse|ece|eee|csit|mba|hod|crt|sbg|ewb|nss|csi)$", w):
            return True
        # Typical home-row keyboard smash patterns
        if re.search(r"(asdf|sdfg|dfgh|fghj|ghjk|hjkl|qwer|wert|erty|zxcv|xcvb|vbnm){1}", w):
            return True
        # Consonant cluster >= 5 letters
        if re.search(r"[bcdfghjklmnpqrstvwxz]{5,}", w):
            return True

    return False


def detect_ambiguous_or_offtopic(
    query: str,
    conversation_history: Optional[List[Dict[str, str]]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Handle single-word ambiguous topics, entertainment off-topic queries,
    bare degree-ambiguous fees questions, and random gibberish naturally.
    """
    q_raw = (query or "").strip()
    q_low = q_raw.lower()
    q_clean = re.sub(r"[^\w\s&'-]", " ", q_low)
    q_clean = re.sub(r"\s+", " ", q_clean).strip()

    # Check if user is clarifying a prior fee-degree question ("B.Tech" after "B.Tech, M.Tech, or MBA fee details?")
    if conversation_history:
        last_assistant = next(
            (t.get("content", "") for t in reversed(conversation_history) if t.get("role") == "assistant"),
            "",
        ).lower()
        if "b.tech, m.tech, or mba fee details" in last_assistant and re.fullmatch(
            r"(?:for\s+)?(b\.?\s*tech|m\.?\s*tech|mba)", q_clean
        ):
            # Signal chatbot.py to answer fees for that degree cleanly
            return {"_fee_followup_degree": q_clean}

    # Unrelated entertainment / media recommendations (steer warmly without harsh rejection)
    if re.search(
        r"\b(movie\s+recommendations?|recommend\s+(?:a\s+)?movies?|suggest\s+(?:a\s+)?movies?|"
        r"good\s+movies?|best\s+movies?|movies?\s+to\s+watch|netflix|spotify|song\s+recommendations?)\b",
        q_clean,
    ):
        return {
            "answer": (
                "I'm mainly here to help with MLRIT-related information. "
                "If you're interested in campus entertainment or [cultural activities](/campus/clubs/came), I can help you explore those."
            ),
            "sources": [],
            "navigation_target": "clubs",
            "navigation_url": "/campus/clubs",
            "confidence": 0.9,
            "query_type": "out_of_scope",
        }

    # Ambiguous one-word or short college-adjacent asks
    if q_clean in ("python", "python programming", "about python"):
        return {
            "answer": "Are you interested in Python programming in the MLRIT curriculum, coding clubs like [SCOPE](/campus/clubs/scope), or programming workshops?",
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 0.85,
            "query_type": "general",
        }

    if q_clean in ("food", "foods", "about food", "lunch", "snacks", "canteen"):
        return {
            "answer": "Are you looking for information about the [campus cafeteria](/campus/cafeteria) or food facilities?",
            "sources": [],
            "navigation_target": "cafeteria",
            "navigation_url": "/campus/cafeteria",
            "confidence": 0.85,
            "query_type": "general",
        }

    if q_clean in ("cricket", "about cricket", "cricket ground"):
        return {
            "answer": "Would you like to know about cricket activities or [sports facilities at MLRIT](/campus/sports)?",
            "sources": [],
            "navigation_target": "sports",
            "navigation_url": "/campus/sports",
            "confidence": 0.85,
            "query_type": "general",
        }

    if q_clean in ("ai", "about ai", "artificial intelligence"):
        return {
            "answer": (
                "Are you interested in the [AI & ML department](/departments/aiml), its [syllabus](/examinations/syllabus), "
                "or AI-related student clubs like [AIM](/campus/clubs/cse-aiml)?"
            ),
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 0.85,
            "query_type": "general",
            "_skip_entity_scan": True,
        }

    if q_clean in ("job", "jobs", "career", "careers", "about jobs"):
        return {
            "answer": "Would you like to know about [MLRIT placements](/placements/overview), internships, or career training opportunities?",
            "sources": [],
            "navigation_target": "placements",
            "navigation_url": "/placements/overview",
            "confidence": 0.85,
            "query_type": "general",
        }

    if q_clean in ("fee", "fees", "fess", "college fees", "tuition fee", "tuition fees", "what are the fees", "fee details", "fee structure"):
        return {
            "answer": "Sure! Are you looking for B.Tech, M.Tech, or MBA fee details?",
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 0.9,
            "query_type": "general",
        }

    if q_clean in ("department", "dept", "branch"):
        return {
            "answer": "Sure! Which department are you interested in?",
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 0.9,
            "query_type": "general",
        }

    if looks_like_gibberish(q_raw):
        return {
            "answer": "I didn't quite understand that. Could you tell me a little more about what you're looking for?",
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 0.5,
            "query_type": "out_of_scope",
        }

    return None
