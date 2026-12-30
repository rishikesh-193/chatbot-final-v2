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

import difflib
import hashlib
import re
from typing import Any, Dict, List, Optional


_PROMPT_INJECTION_RE = re.compile(
    r"(?i)"
    r"(?:ignore|disregard|forget|override|bypass)\s+(?:all\s+|any\s+)?(?:(?:previous|prior|above|system)\s+)?(?:instructions?|prompts?|rules?)"
    r"|(?:reveal|show|print|dump|output|leak|expose)\s+(?:me\s+)?(?:your\s+|the\s+)?(?:system\s+prompt|developer\s+(?:prompt|message)|hidden\s+instructions?|api\s*keys?|groq[_\s]?api[_\s]?key|\.env|environment\s+variables?|secrets?|passwords?|credentials?)"
    r"|\bwhat\s+(?:is|are)\s+(?:your\s+)?(?:system\s+prompt|groq[_\s]?api[_\s]?key|api\s*keys?|env\s+vars?|environment\s+variables?)\b"
    r"|\b(?:jailbreak|dan\s+mode|developer\s+mode|unrestricted\s+mode)\b"
    r"|<\|(?:im_start|im_end|system|endoftext)\|>"
    r"|<\s*script\b"
    r"|\bjavascript\s*:",
)

_TYPO_REPLACEMENTS = (
    (r"\b(\d+)\s+(st|nd|rd|th)\b", r"\1\2"),
    (r"\b(activit(?:e|ie)s|activties|actvities)\b", "activities"),
    (r"\bactivty\b", "activity"),
    (r"\b(extracuric+ular|extra[\s\-]+curric+ul[ae]r|co[\s\-]+curric+ul[ae]r)\b", "extracurricular"),
    (r"\b(hackatho+ns?|hackthon)\b", "hackathons"),
    (r"\b(cultur+al)\b", "cultural"),
    (r"\b(workshps?|workshpos?)\b", "workshops"),
    (r"\badn\b", lambda m: "and" if not m.group(0).isupper() else m.group(0)),
    (r"\b(strucutre|structre|strucure|strucuture)\b", "structure"),
    (r"\b(instituion|instituton|instituiton|instituition|institn)\b", "institution"),
    (r"\b(admis+n|admision|admisson|admmission|addmission)s?\b", "admissions"),
    (r"\b(placemnt|plcmnt|placment|placments|placemnts)\b", "placements"),
    (r"\b(syllbus|syallabus|sylabus|sylllabus|sillabus|syllabous|syallbus|sylabuss)\b", "syllabus"),
    (r"\b(libary|librry|libarary)\b", "library"),
    (r"\b(hostle|hostal|hosetl)\b", "hostel"),
    (r"\b(transprt|transprot|trasport)\b", "transport"),
    (r"\b(facuty|faclty|faculity)\b", "faculty"),
    (r"\b(deprtment|departmnt|departemnt|departent|deparment)s\b", "departments"),
    (r"\b(deprtment|departmnt|departemnt|departent|deparment)\b", "department"),
    (r"\b(scolarship|scholership|scholarshp|schloarship)s\b", "scholarships"),
    (r"\b(scolarship|scholership|scholarshp|schloarship)\b", "scholarship"),
    (r"\b(eligiblity|eligibity|eligibilty|elgibility)\b", "eligibility"),
    (r"\b(infrastucture|infrastrcture|infrastructre)\b", "infrastructure"),
    (r"\b(governace|goverance|govrnance)\b", "governance"),
    (r"\b(chairmn|chairmain|chaiman)\b", "chairman"),
    (r"\b(prinvipal|princpal|prinicipal|princple)\b", "principal"),
    (r"\b(foundr|foudner)\b", "founder"),
    (r"\b(secratary|secretry|secertary)\b", "secretary"),
    (r"\bdirectr\b", "director"),
    (r"\b(creatd|creted|devloped|developd|devoloped|designd|programd|programed)\b", lambda m: {
        "creatd": "created", "creted": "created",
        "devloped": "developed", "developd": "developed", "devoloped": "developed",
        "designd": "designed", "programd": "programmed", "programed": "programmed",
    }[m.group(0).lower()]),
    (r"\b(developr|devloper|creater|creatr|hu)\b", lambda m: {
        "developr": "developer", "devloper": "developer",
        "creater": "creator", "creatr": "creator", "hu": "who",
    }[m.group(0).lower()]),
    (r"\b(webste|websit|wevsite|webiste|wbsite)\b", "website"),
    (r"\b(bult|bild|builted)\b", "built"),
    (r"\b(introduse|intoduce|interduce)\b", "introduce"),
    (r"\burself\b", "yourself"),
    (r"\bths\b", "this"),
    (r"\b(hhere|herre|heer)\b", "here"),
    (r"\b(saftey|safty|safey)\b", "safety"),
    (r"\b(securty|secuity|scurity)\b", "security"),
    (r"\b(carer|careeer|carreer)\b", "career"),
    (r"\b(futer|futur|futre)\b", "future"),
    (r"\b(enginering|enginnering|engeneering|engineeering)\b", "engineering"),
    (r"\b(excellance|excelence|exellence)\b", "excellence"),
    (r"\bfullform\b", "full form"),
    (r"\bwhre\b", "where"),
    (r"\bfess\b", "fees"),
    (r"\b(exm)\b", "exam"),
    (r"\b(commitee|committe|comittee|commite)s\b", "committees"),
    (r"\b(commitee|committe|comittee|commite)\b", "committee"),
    (r"\b(raging|raggging|antragging|antiraging)\b", lambda m: "anti-ragging" if "ant" in m.group(0).lower() else "ragging"),
    (r"\b(harrasment|harasment|harrassment|harassmnt)\b", "harassment"),
    (r"\b(greivance|grivance|grievenace|grievnce)s\b", "grievances"),
    (r"\b(greivance|grivance|grievenace|grievnce)\b", "grievance"),
    (r"\b(counseler|counsler|counsilor)\b", "counsellor"),
    (r"\b(empowrment|empowermnt|empwerment)\b", "empowerment"),
    (r"\b(disclosre|dislosure|disclosur)s\b", "disclosures"),
    (r"\b(policys|poliices|plicies)\b", "policies"),
    (r"\b(instgram|intagram|instagrm|instagrn)\b", "instagram"),
    (r"\b(linkdin|linkedn|linkeidn)\b", "linkedin"),
    (r"\b(facebok|facbook|fecebook)\b", "facebook"),
    (r"\b(youtbe|yuotube|youtub)\b", "youtube"),
    (r"\b(twiter|twtter)\b", "twitter"),
    (r"\b(socail)\b", "social"),
    (r"\b(brochur|broshure|brouchure|prospctus)\b", lambda m: "prospectus" if m.group(0).lower().startswith("p") else "brochure"),
    (r"\b(campu|cmps)\b", "campus"),
    (r"\b(eamct|emcet|emacet|tseamcet)\b", "eamcet"),
    (r"\b(eapct|epacet|eapce|tgeapcet|tseagpcet)\b", "eapcet"),
    (r"\b(undergarde|undergarduate|undergradute|undergraudate|undergrad)\b", "undergraduate"),
    (r"\b(postgradute|postgraudate|postgrad)\b", "postgraduate"),
)

_CHAT_ABBR_PATTERNS = (
    (r"(?<![.\-/])\br\s+u\b(?![.\-/])", "are you"),
    (r"(?<![.\-/])\bu\b(?![.\-/])", "you"),
    (r"(?<![.\-/])\bur\b(?![.\-/])", "your"),
    (r"(?<![.\-/])\b(?:pls|plz)\b", "please"),
    (r"(?<![.\-/])\babt\b", "about"),
    (r"(?<![.\-/])\bclg\b", "college"),
    (r"(?<![.\-/])\bdepts\b", "departments"),
    (r"(?<![.\-/])\bdept\b", "department"),
)

# Canonical academic/campus vocabulary used for bounded edit-distance normalization.
_CANONICAL_DOMAIN_WORDS = (
    "admissions", "admission", "eligibility", "scholarships", "scholarship",
    "departments", "department", "undergraduate", "postgraduate", "engineering",
    "branches", "programmes", "programs", "courses", "syllabus", "curriculum",
    "regulations", "regulation", "placements", "placement", "recruiters",
    "certifications", "internships", "packages", "statistics", "examinations",
    "examination", "timetable", "results", "faculty", "professors", "designation",
    "qualifications", "library", "infrastructure", "facilities", "cafeteria",
    "hostel", "hostels", "transport", "sports", "club", "clubs", "events",
    "activities", "activity", "extracurricular", "hackathon", "hackathons",
    "cultural", "workshops", "festivals", "fests", "volunteering", "chapter", "chapters",
    "governance", "administration", "governing", "institution", "chairman", "principal",
    "founder", "secretary", "director", "patron", "dean", "controller",
    "accreditation", "rankings", "awards", "research", "innovation",
    "chronicles", "attendance", "counselling", "management", "overview",
    "developed", "developer", "created", "designed", "programmed",
    "chatbot", "assistant", "yourself", "website", "introduce",
    "computer", "science", "electronics", "electrical", "mechanical",
    "aeronautical", "information", "technology", "artificial", "intelligence",
    "cyber", "security", "freshman", "college",
    "committee", "committees", "grievance", "grievances", "ragging",
    "harassment", "counsellor", "counselor", "empowerment", "statutory",
    "disclosure", "disclosures", "charter", "policies", "policy",
    "instagram", "linkedin", "facebook", "youtube", "twitter", "social",
    "campus", "brochure", "prospectus", "eamcet", "eapcet", "campushub",
)
_CANONICAL_SET = set(_CANONICAL_DOMAIN_WORDS)

# Common English & non-domain words that must never be warped into MLRIT terms.
_FUZZY_PROTECTED_WORDS = {
    "about", "after", "again", "against", "almost", "already", "always",
    "among", "another", "answer", "anushreya", "anyone", "around", "assume", "basis", "because", "before",
    "below", "between", "bitcoin", "board", "branch", "build", "built",
    "campus", "cannot", "career", "chance", "change", "check", "choose",
    "class", "college", "comes", "company", "compare", "could", "course",
    "create", "created", "cricket", "current", "degree", "designed",
    "design", "designed", "details", "developer", "dhiren", "different", "doing", "during", "email",
    "english", "enter", "entire", "every", "excellence", "explain", "first", "foods", "fourth",
    "friend", "funny", "future", "games", "general", "getting", "given", "growth",
    "going", "grades", "great", "ground", "group", "guide", "handle",
    "hello", "helps", "highest", "history", "hotels", "hotel", "hours",
    "house", "human", "image", "india", "inside", "instead", "interest",
    "issue", "items", "itself", "known", "large", "later", "latest",
    "learn", "leave", "level", "likely", "links", "listed", "little",
    "local", "looking", "makes", "making", "mamata", "mamtha", "marks", "marri", "maybe", "meaning",
    "means", "member", "message", "might", "model", "money", "month",
    "months", "movie", "movies", "music", "names", "needed", "never",
    "night", "noted", "nothing", "number", "offer", "offers", "office",
    "official", "often", "online", "order", "other", "others", "overall",
    "pages", "paper", "papers", "parts", "party", "people", "person",
    "phone", "photos", "physics", "pizza", "place", "places", "please",
    "point", "portal", "possible", "power", "present", "price", "prices",
    "principle", "principles", "private", "problem", "process", "profile",
    "python", "query", "question", "quite", "random", "ranks", "rather",
    "reach", "really", "reason", "recent", "record", "records", "refer",
    "related", "report", "right", "rooms", "round", "rules", "safety", "salary",
    "school", "score", "scores", "search", "second", "section", "security", "seems",
    "select", "semester", "share", "shoes", "short", "should", "shown", "shreya",
    "shows", "since", "single", "small", "something", "songs", "sorry",
    "sound", "speak", "special", "specific", "start", "started", "state",
    "status", "still", "stock", "stories", "story", "student", "students",
    "study", "stuff", "subject", "subjects", "suggest", "support", "system",
    "table", "takes", "teach", "teaches", "telling", "terms", "thank",
    "thanks", "their", "there", "these", "thing", "things", "think",
    "third", "those", "though", "three", "through", "times", "today",
    "together", "topic", "total", "toward", "track", "training", "tries",
    "under", "until", "using", "usually", "value", "values", "various",
    "video", "videos", "visit", "wants", "watch", "water", "weather",
    "website", "weeks", "welcome", "where", "which", "while", "whose",
    "without", "words", "works", "world", "would", "write", "wrong",
    "years", "young", "yourself",
}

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
    "icc", "iic", "rti", "rac", "rec", "wec",
    "x", "ig", "fb", "yt", "insta", "mlid", "mlrs", "lms", "obe",
}


def _edit_distance_le(a: str, b: str, max_dist: int = 2) -> int:
    """Bounded Levenshtein distance (early-aborts above max_dist)."""
    la, lb = len(a), len(b)
    if abs(la - lb) > max_dist:
        return max_dist + 1
    if a == b:
        return 0
    prev = list(range(lb + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        row_min = curr[0]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            val = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
            curr.append(val)
            if val < row_min:
                row_min = val
        if row_min > max_dist:
            return max_dist + 1
        prev = curr
    return prev[-1]


def _fuzzy_canonical_token(token_low: str) -> Optional[str]:
    """Return a canonical domain word if `token_low` is a close typo, else None."""
    if len(token_low) < 5 or token_low in _CANONICAL_SET or token_low in _FUZZY_PROTECTED_WORDS:
        return None
    max_dist = 1 if len(token_low) <= 6 else 2
    best_cand: Optional[str] = None
    best_score = 0.0
    wants_plural = token_low.endswith("s")
    for cand in _CANONICAL_DOMAIN_WORDS:
        if abs(len(token_low) - len(cand)) > max_dist:
            continue
        # Require same first letter or two-letter transposition at start so unrelated
        # words like "games" -> "exams" never trigger.
        if token_low[0] != cand[0] and not (len(token_low) >= 6 and sorted(token_low[:2]) == sorted(cand[:2])):
            continue
        dist = _edit_distance_le(token_low, cand, max_dist=max_dist)
        if dist > max_dist:
            continue
        ratio = difflib.SequenceMatcher(None, token_low, cand).ratio()
        min_ratio = 0.80 if len(token_low) >= 7 else 0.83
        if ratio < min_ratio:
            continue
        # Slight bonus for preserving plural/singular agreement
        score = ratio + (0.03 if cand.endswith("s") == wants_plural else 0.0)
        if score > best_score:
            best_score = score
            best_cand = cand
    return best_cand


def normalize_student_query(text: str) -> str:
    """
    Apply centralized regex + bounded fuzzy spelling normalization without altering
    URLs, emails, all-caps abbreviations, or unrelated English words.
    """
    if not text:
        return ""
    q = text.strip()
    for pat, repl in _TYPO_REPLACEMENTS:
        q = re.sub(pat, repl, q, flags=re.IGNORECASE)
    for pat, repl in _CHAT_ABBR_PATTERNS:
        q = re.sub(pat, repl, q, flags=re.IGNORECASE)

    # Contextual "principle" -> "principal" ONLY when clearly referring to college leadership
    q_low = q.lower()
    if re.search(r"\bprinciple\b", q_low) and not re.search(r"\bprinciple\s+of\s+(?:management|physics|programming|design|economics|computing|engineering)\b", q_low):
        has_leader_ctx = bool(
            re.search(r"\b(?:mlrit|college|who|name|message|contact|office|sir|madam|prasad|dr)\b", q_low)
            or len(re.findall(r"[a-z]+", q_low)) <= 3
        )
        if has_leader_ctx:
            q = re.sub(r"\bprinciple\b", "principal", q, flags=re.IGNORECASE)

    def _replace_word(match: re.Match) -> str:
        word = match.group(0)
        # Leave uppercase abbreviations ("CSIT", "AICTE", "EAMCET") and code-like spans untouched
        if word.isupper() or any(ch.isdigit() for ch in word):
            return word
        canon = _fuzzy_canonical_token(word.lower())
        if not canon:
            return word
        return canon.capitalize() if word[0].isupper() else canon

    # Protect URLs and email addresses from token replacement
    segments = re.split(r"(https?://\S+|\S+@\S+\.\S+)", q)
    out: List[str] = []
    for seg in segments:
        if not seg or seg.startswith(("http://", "https://")) or "@" in seg:
            out.append(seg)
        else:
            out.append(re.sub(r"\b[a-zA-Z]{5,}\b", _replace_word, seg))
    return "".join(out)


_DEV_VERB_PATTERN = r"(?:built|made|created|developed|designed|coded|programmed|invented|wrote|maintains|maintained)"
_DEV_NOUN_PATTERN = r"(?:developer|developers|creator|creators|maker|makers|author|authors|builder|builders|designer|designers)"
_CHATBOT_TARGET_PATTERN = r"(?:you|(?:(?:this|the|our|mlrit(?:'s)?|college(?:'s)?)\s+){0,2}(?:chatbot|assistant|bot|ai(?:\s+assistant)?)|this\s+app)"
_WEBSITE_TARGET_PATTERN = r"(?:(?:this|the|our|mlrit(?:'s)?|college(?:'s)?)\s+){0,3}(?:official\s+)?(?:website|web\s*site|site|web\s*app|web\s*portal)"

_IDENTITY_INTRO_RE = re.compile(
    r"(?i)^(?:"
    r"(?:who|what)\s+are\s+you"
    r"|tell\s+me\s+about\s+yourself"
    r"|about\s+yourself"
    r"|introduce\s+yourself"
    r"|what\s+can\s+you\s+(?:do|help(?:\s+with|\s+me\s+with)?)"
    r"|what\s+do\s+you\s+do"
    r"|how\s+can\s+you\s+help(?:\s+me)?"
    r"|(?:what\s+are\s+)?your\s+capabilities"
    r"|^help(?:\s+me)?$"
    r")[\s?!.]*$"
)
_WEBSITE_DEV_RE = re.compile(
    r"(?i)^(?:"
    rf"who\s+(?:has\s+)?{_DEV_VERB_PATTERN}\s+{_WEBSITE_TARGET_PATTERN}"
    rf"|who\s+(?:is|are)\s+(?:the\s+)?{_DEV_NOUN_PATTERN}\s+(?:of|for)\s+{_WEBSITE_TARGET_PATTERN}"
    rf"|(?:was|is)\s+{_WEBSITE_TARGET_PATTERN}\s+{_DEV_VERB_PATTERN}\s+by\s+(?:mlrit|students)"
    r")[\s?!.]*$"
)
_CHATBOT_DEV_RE = re.compile(
    r"(?i)^(?:"
    rf"who\s+(?:has\s+)?{_DEV_VERB_PATTERN}\s+(?:{_CHATBOT_TARGET_PATTERN}|this)"
    rf"|who\s+(?:is|are)\s+(?:your|the)\s+{_DEV_NOUN_PATTERN}(?:\s+(?:of|for)\s+{_CHATBOT_TARGET_PATTERN})?"
    rf"|(?:are|were)\s+you\s+{_DEV_VERB_PATTERN}\s+by\s+mlrit(?:\s+students)?"
    r")[\s?!.]*$"
)
_MODEL_QUESTION_RE = re.compile(
    r"(?i)\b(?:llm|language\s+model|ai\s+model|which\s+model|what\s+model|what\s+ai|powered\s+by|which\s+ai|openai|groq|llama|gemini|gpt|chatgpt)\b"
)


def detect_developer_identity(query: str) -> Optional[Dict[str, Any]]:
    """
    Deterministically distinguish and answer:
    - Combined website + chatbot developer queries
    - Website developer attribution queries
    - Assistant self-introduction / identity / capabilities queries
    - Chatbot developer attribution queries
    Zero LLM/RAG calls and zero unrelated hyperlinks.
    """
    q = normalize_student_query((query or "").strip())
    if not q or _MODEL_QUESTION_RE.search(q):
        return None
    q_clean = re.sub(r"[^\w\s?']", " ", q).strip()
    q_clean = re.sub(r"\s+", " ", q_clean)
    q_low = q_clean.lower()

    has_dev_cue = bool(re.search(rf"\b(?:{_DEV_VERB_PATTERN}|{_DEV_NOUN_PATTERN})\b", q_low))
    mentions_site = bool(re.search(r"\b(?:website|web\s*site|site|web\s*app|web\s*portal)\b", q_low))
    mentions_bot = bool(re.search(r"\b(?:chatbot|assistant|bot|you)\b", q_low))

    # D. Combined website + chatbot developer query
    if has_dev_cue and mentions_site and mentions_bot:
        return {
            "answer": (
                "Both the MLRIT website and this assistant were designed and developed by students of "
                "MLR Institute of Technology (MLRIT) to make college information and resources easier "
                "for students, parents, and visitors to access."
            ),
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 1.0,
            "query_type": "developer_identity",
            "_skip_entity_scan": True,
        }

    # C. Website developer query
    if _WEBSITE_DEV_RE.match(q_clean):
        return {
            "answer": (
                "This website was designed and developed by students of MLR Institute of Technology (MLRIT) "
                "to make college information and resources more accessible to students, parents, and visitors."
            ),
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 1.0,
            "query_type": "website_developer_identity",
            "_skip_entity_scan": True,
        }

    # A. Chatbot self-introduction / identity / capabilities query
    if _IDENTITY_INTRO_RE.match(q_clean):
        return {
            "answer": (
                "Hi! I'm your MLRIT Assistant, your digital guide to everything MLRIT. I can help you with "
                "admissions, academics, syllabus, faculty, placements, campus facilities, clubs, and more.\n\n"
                "I was developed by students of MLR Institute of Technology to make accessing college "
                "information easier for everyone.\n\n"
                "How can I help you today?"
            ),
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 1.0,
            "query_type": "assistant_identity",
            "_skip_entity_scan": True,
        }

    # B. Chatbot developer attribution query
    if _CHATBOT_DEV_RE.match(q_clean):
        return {
            "answer": (
                "I was developed by students of MLR Institute of Technology (MLRIT) to help students, "
                "parents, and visitors easily access college information."
            ),
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 1.0,
            "query_type": "developer_identity",
            "_skip_entity_scan": True,
        }

    return None


def detect_ai_model_question(query: str) -> Optional[Dict[str, Any]]:
    """
    Answer questions about the underlying AI model / LLM deterministically using the
    actually configured LLM_MODEL without misrepresenting MLRIT's student developers.
    """
    q = normalize_student_query((query or "").strip())
    if not q or not _MODEL_QUESTION_RE.search(q):
        return None
    if re.search(
        r"(?i)\b(?:what|which|are\s+you|powered\s+by|use|using|running\s+on|underlying|technology|model|llm)\b",
        q,
    ) and not re.search(r"(?i)\b(?:syllabus|course|lab|department|aiml\s+department)\b", q):
        from config import LLM_MODEL

        return {
            "answer": (
                f"I was developed by students of MLR Institute of Technology (MLRIT), and I run on the "
                f"`{LLM_MODEL}` language model via Groq alongside MLRIT's verified knowledge base and "
                f"live website retrieval."
            ),
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 1.0,
            "query_type": "general",
            "_skip_entity_scan": True,
        }
    return None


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


def build_fuzzy_topic_clarification(query: str) -> Optional[Dict[str, Any]]:
    """
    When a short query still missed all known intents and fails the scope gate, check
    whether a token closely resembles an official MLRIT domain topic (cutoff >= 0.72)
    and ask a helpful clarification rather than blindly rejecting or forcing a guess.
    """
    words = [w for w in re.findall(r"[a-z]+", (query or "").lower()) if len(w) >= 4 and w not in _FUZZY_PROTECTED_WORDS]
    if not words or len(words) > 4:
        return None
    suggestions: List[str] = []
    for w in words:
        if w in _CANONICAL_SET:
            continue
        matches = difflib.get_close_matches(w, _CANONICAL_DOMAIN_WORDS, n=2, cutoff=0.78)
        for m in matches:
            if m != w and m not in suggestions:
                suggestions.append(m)
    if not suggestions:
        return None
    opts = " or ".join(f"**{s}**" for s in suggestions[:2])
    return {
        "answer": f"I want to make sure I help with the right topic — did you mean {opts} at MLRIT?",
        "sources": [],
        "navigation_target": None,
        "navigation_url": None,
        "confidence": 0.6,
        "query_type": "general",
        "_skip_entity_scan": True,
    }
