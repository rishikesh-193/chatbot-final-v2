import re
import logging
from typing import Optional, Tuple

from config import WEBSITE_ROUTES

logger = logging.getLogger(__name__)

# Keywords that indicate the user wants to navigate somewhere
NAVIGATION_KEYWORDS = [
    "go to",
    "take me",
    "navigate",
    "open",
    "show me",
    "where is",
    "find",
    "visit",
    "link to",
    "redirect",
    "bring me",
    "take me to",
    "go to the",
    "open the",
    "show the",
    "page",
]

# Keywords mapping to department names
DEPARTMENT_KEYWORDS = {
    "cse": "CSE",
    "computer science": "CSE",
    "computer engineering": "CSE",
    "ece": "ECE",
    "electronics": "ECE",
    "electronics and communication": "ECE",
    "eee": "EEE",
    "electrical": "EEE",
    "electrical engineering": "EEE",
    "it": "IT",
    "information technology": "IT",
    "csit": "CSIT",
    "mechanical": "Mechanical",
    "mech": "Mechanical",
    "aeronautical": "Aeronautical",
    "aero": "Aeronautical",
    "aerospace": "Aeronautical",
    "aiml": "AIML",
    "artificial intelligence": "AIML",
    "machine learning": "AIML",
    "deep learning": "AIML",
    "ai ml": "AIML",
    "ai": "AIML",
    "cse-cs": "CSE-CS",
    "cyber security": "CSE-CS",
    "cybersecurity": "CSE-CS",
    "cse-ds": "CSE-DS",
    "data science": "CSE-DS",
    "csd": "CSE-DS",
    "ai & ml": "AIML",
    "csm": "AIML",
    "mba": "MBA",
    "management": "MBA",
    "business administration": "MBA",
    "freshman": "Freshman",
    "first year": "Freshman",
}

# Standalone greetings — the ENTIRE message (after stripping punctuation) must match one
# of these, so a real question like "Hi, tell me about admissions" is not treated as a bare greeting.
GREETING_PATTERNS = {
    "hi", "hii", "hiii", "hello", "helo", "hey", "heya", "yo",
    "good morning", "good afternoon", "good evening", "good day",
    "greetings", "namaste",
}

# Canonical website-section synonyms, checked before generic substring matching so that
# phrases like "eligibility" or "how do I apply" reliably resolve to the right overview page
# instead of falling back to weaker, less-reliable department/source-derived guesses.
CANONICAL_ROUTE_SYNONYMS = {
    "fees": ["fee structure", "tuition fee", "tuition fees", "college fee", "college fees", "annual fee", "annual fees", "fee details", "fees", "fee"],
    "scholarships": ["scholarship", "scholarships", "fee waiver", "fee reimbursement", "ts epass", "epass"],
    "eligibility": ["eligibility", "eligibility criteria", "admission eligibility", "qualifying marks"],
    "b-category": ["b-category", "b category", "category b", "management quota", "nri quota"],
    "counselling": ["counselling", "counseling", "eamcet counselling", "seat allotment", "web options"],
    "how-to-apply": ["how to apply", "how do i apply", "application process", "admission process"],
    "admissions": ["admission", "admissions", "apply"],
    "placement-statistics": ["placement statistics", "placement stats", "placement record", "highest package", "salary package"],
    "recruiters": ["recruiter", "recruiters", "recruiting companies", "companies list", "company", "companies"],
    "certifications": ["global certification", "global certifications", "certifications", "sap certification", "servicenow certification"],
    "mous": ["mou", "mous", "memorandum of understanding", "industry partnerships", "centres of excellence", "centre of excellence"],
    "placements": ["placement", "placements"],
    "syllabus": ["syllabus", "syllabi"],
    "timetable": ["timetable", "time table", "exam schedule", "examination schedule"],
    "regulations": ["regulations", "regulation", "academic regulations"],
    "results": ["exam result", "exam results", "semester results", "results", "result"],
    "academics": ["academics", "academic", "curriculum"],
    "examinations": ["examination", "examinations", "exam", "exams"],
    "facilities": ["facilities", "campus facilities", "amenities", "infrastructure"],
    "clubs": ["clubs", "club", "student clubs"],
    "rankings": ["rankings", "ranking", "awards"],
    "departments": ["departments"],
    "hostel": ["hostel", "hostels"],
    "library": ["library"],
    "transport": ["transport"],
    "research": ["research"],
    "contact": ["contact"],
    "naac": ["naac"],
    "iqac": ["iqac"],
    "nirf": ["nirf"],
    "chronicles": ["chronicles"],
    "events": ["events", "event"],
    "anti-ragging": ["anti-ragging", "anti ragging", "antiragging", "ragging"],
    "grievance": ["grievance", "grievances", "grievance portal", "redressal", "complaint portal"],
    "icc": ["icc", "internal complaints committee", "sexual harassment", "harassment", "posh"],
    "women-cell": ["women empowerment cell", "women empowerment", "women cell", "wec"],
    "sc-st": ["sc-st committee", "sc st committee", "sc/st committee", "sc-st cell", "sc st cell", "sc/st"],
    "student-counsellor": ["student counsellor", "student counselor", "counsellor", "counselor", "counselling committee"],
    "iic": ["institution industry cell", "iic"],
    "rti": ["rti committee", "rti", "right to information", "pio", "first appellate authority"],
    "committees": ["committees", "committee", "statutory committees", "welfare cells"],
    "policies": ["admission policies", "reservation policy", "code of conduct", "policies"],
    "citizen-charter": ["citizen charter", "grade card", "marks memo", "transcripts"],
    "instagram": ["instagram", "insta"],
    "linkedin": ["linkedin"],
    "facebook": ["facebook"],
    "youtube": ["youtube"],
    "twitter": ["twitter", "x.com"],
    "brochure": ["brochure", "prospectus"],
    "campushub": ["campushub", "campus hub"],
    "lms": ["lms", "learning management system"],
    "exam-portal": ["exam portal", "examination portal"],
}


def match_canonical_route(query_lower: str) -> Optional[str]:
    """Return the canonical WEBSITE_ROUTES key for a query, or None if no canonical topic matches."""
    for route_key, phrases in CANONICAL_ROUTE_SYNONYMS.items():
        for phrase in phrases:
            if re.search(r'\b' + re.escape(phrase) + r'\b', query_lower):
                return route_key
    return None


# ─── Navigation-First Router ────────────────────────────────────────────────
# Bare page-name queries (e.g. "placements", "csd", "training and placement")
# should navigate immediately, without ever touching hybrid retrieval. Each
# entry maps a WEBSITE_ROUTES key to the exact whole-query phrases that mean
# "take me to this page". This is intentionally an EXACT, whole-string match
# (see detect_pure_navigation) rather than a substring/keyword match — that is
# what distinguishes "placements" (navigate) from "Tell me about placements."
# or "Placement statistics" (information requests, must go through RAG).
PURE_NAVIGATION_SYNONYMS = {
    "placements": [
        "placement page", "placements page", "placement cell", "placement office",
        "training and placement", "training & placement", "career cell",
        "career services",
    ],
    "admissions": ["admission", "admissions"],
    "departments": ["departments", "department"],
    # NOTE: bare department names/abbreviations (cse, ece, eee, mech, mba, csd,
    # csm, aero, ...) are intentionally NOT in this map. Unlike "placements" or
    # "library", a department name is ambiguous — most users typing "cse" want
    # information about the department, not to be dropped straight onto its
    # page. Department routing is instead handled by classify_query() /
    # extract_department() below: a bare department name gets an informational
    # overview (see CollegeAssistant._handle_department_overview), while an
    # explicit navigation verb ("go to cse", "open cse", "cse page") still
    # navigates immediately via the existing NAVIGATION_KEYWORDS path.
    "library": ["library"],
    "hostel": ["hostel"],
    "academics": ["academics", "academic"],
    "research": ["research"],
    "iqac": ["iqac"],
    "nirf": ["nirf"],
    "chronicles": ["news"],
    "events": ["events", "event"],
    "contact": ["contact"],
    "about": ["about"],
}


def detect_pure_navigation(query: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Navigation-first check — runs before intent classification, department
    detection, and retrieval. Returns (route_key, url) only when the ENTIRE
    normalized query is one of the known page-name synonyms (e.g. "placements",
    "training and placement", "csd"). Any additional wording ("tell me about
    placements", "placement statistics", "compare cse and ece placements")
    fails the exact-match check and falls through to the existing intent
    router / RAG pipeline, so information requests are never short-circuited.
    """
    normalized = re.sub(r"[^\w\s&]", "", query.lower()).strip()
    normalized = re.sub(r"\s+", " ", normalized)
    if not normalized:
        return None, None

    for route_key, phrases in PURE_NAVIGATION_SYNONYMS.items():
        if normalized in phrases and route_key in WEBSITE_ROUTES:
            return route_key, WEBSITE_ROUTES[route_key]

    return None, None


# Keywords for general college information queries
GENERAL_INFO_KEYWORDS = [
    "admission",
    "admissions",
    "branch",
    "branches",
    "programme",
    "programmes",
    "programs",
    "courses",
    "undergraduate",
    "postgraduate",
    "eligibility",
    "management quota",
    "scholarships",
    "governance",
    "infrastructure",
    "chairman",
    "vice chairman",
    "principal",
    "director",
    "founder",
    "secretary",
    "fee",
    "fees",
    "scholarship",
    "placement",
    "package",
    "salary",
    "recruiter",
    "recruitment",
    "recruiting",
    "company",
    "hostel",
    "library",
    "sports",
    "transport",
    "bus",
    "campus",
    "facility",
    "facilities",
    "rank",
    "ranking",
    "naac",
    "nirf",
    "accreditation",
    "affiliation",
    "jntuh",
    "aicte",
    "research",
    "lab",
    "laboratory",
    "contact",
    "phone",
    "email",
    "address",
    "location",
    "established",
    "founded",
    "history",
    "institution",
    "institute",
    "program",
    "course",
    "curriculum",
    "syllabus",
    "faculty",
    "professor",
    "staff",
    "alumni",
    "event",
    "fest",
    "fests",
    "activities",
    "activity",
    "extracurricular",
    "hackathon",
    "hackathons",
    "cultural",
    "games",
    "nss",
    "technical",
    "internship",
    "project",
    "club",
    "activity",
    "publication",
    "publications",
    "credit",
    "timetable",
    "document",
    "documents",
    "hod",
    "crt",
    "qualification",
    "qualifications",
    "preparation",
    "programming language",
    "programming languages",
    # Academic & curriculum keywords:
    "subject",
    "subjects",
    "third year",
    "second year",
    "first year",
    "fourth year",
    "final year",
    "1st year",
    "2nd year",
    "3rd year",
    "4th year",
    "3-1",
    "3-2",
    "2-1",
    "2-2",
    "4-1",
    "4-2",
    "1-1",
    "1-2",
    "semester",
    "semesters",
    "sem",
    "sems",
    "curriculum",
    "syllabus",
    "syllabi",
    "elective",
    "electives",
    "regulation",
    "regulations",
    "academic",
    "academics",
    # Institutional leadership & governance:
    "chairman",
    "vice chairman",
    "secretary",
    "treasurer",
    "director",
    "dean",
    "founder",
    "founder chairman",
    "patron",
    "laxman reddy",
    "marri laxman reddy",
    "lakshman reddy",
    "marri lakshman reddy",
    "marri lakshman",
    "lakshman",
    "marri laxman",
    "laxman",
    "legacy",
    "about legacy",
    "mlrit legacy",
    "history of mlrit",
    "milestones",
    "rajashekar reddy",
    "marri rajashekhar reddy",
    "shravan kumar",
    "svs prasad",
    "radhika devi",
    "governing body",
    "governing council",
    "internal governance",
    "governance",
    "statutory bodies",
    "management",
    "governor",
    "dhiren",
    "dhiren reddy",
    "anushreya",
    "anushreya reddy",
    "mamtha",
    "mamtha reddy",
    "mamata",
    "mamata reddy",
    "kmr educational society",
    "safe",
    "safety",
    "security",
    "secure",
    "cctv",
    "warden",
    "helpline",
    "career",
    "growth",
    "career growth",
    "skills",
    "certification",
    "certifications",
    "entrepreneurship",
    "startup",
    "engineering",
    "stem",
    "future",
    "full form",
    "stands for",
    "abbreviation",
    "acronym",
    "mlr",
    # Campus, Facilities & Disclosures:
    "vision",
    "mission",
    "core values",
    "mandatory disclosure",
    "mandatory disclosures",
    "aicte",
    "anti ragging",
    "anti-ragging",
    "ragging",
    "ragged",
    "grievance",
    "grievances",
    "redressal",
    "icc",
    "harassment",
    "posh",
    "women empowerment",
    "women cell",
    "sc-st",
    "sc st",
    "student counsellor",
    "student counselor",
    "counsellor",
    "iic",
    "institution industry cell",
    "rti",
    "right to information",
    "committee",
    "committees",
    "cell",
    "cells",
    "rac",
    "rec",
    "policies",
    "reservation policy",
    "code of conduct",
    "instagram",
    "insta",
    "linkedin",
    "facebook",
    "twitter",
    "youtube",
    "social media",
    "campus",
    "mlid",
    "mlrs",
    "eamcet code",
    "eapcet code",
    "college code",
    "brochure",
    "prospectus",
    "campushub",
    "lms",
    "exam portal",
    "obe portal",
    "library",
    "marri balreddy",
    "sti hub",
    "hospital",
    "amenities",
    "facilities",
    "green campus",
    "chronicles",
    "annual day",
    "trishna",
    "traditional day",
    "zignasa",
    "zenith",
    "equinox",
    "nss",
    "citizen charter",
    "transcripts",
    "grade card",
    "marks memo",
    "timetable",
    "timetables",
    "hod",
    "hods",
    "heads of departments",
    "department heads",
    "ug",
    "pg",
    "undergraduate",
    "postgraduate",
]

# Self-references that always mean the query is about MLRIT, regardless of topic.
MLRIT_SELF_REFERENCES = ["mlrit", "mlr institute", "the college", "this college", "the institute"]

# Clearly off-topic request shapes that must be declined even when they happen to
# contain a generic scope keyword (e.g. "write a python program" contains "program",
# which is otherwise a legitimate keyword for "what programs does MLRIT offer").
# Checked before the general keyword allow-list, but after MLRIT_SELF_REFERENCES —
# an explicit MLRIT mention always still wins.
OFF_TOPIC_PATTERNS = [
    r"write (me |us )?(a |an )?(python|java|c\+\+|c#|javascript|html|css|sql)\b",
    r"write (me |us )?(a |an )?(program|code|script|function|algorithm)\b",
    r"\bipl\b", r"cricket (score|match)", r"\bweather\b(?! app)", r"\bmovie(s)?\b",
    r"\brecipe(s)?\b", r"\bpolitics\b", r"\belection(s)?\b", r"stock (price|market)",
    r"\bjoke(s)?\b", r"song lyrics", r"who (is|was) the (president|prime minister)",
]

# Words a *generic* follow-up ("What documents are required?", "How much does it
# cost?") is built from — used only to decide whether a short, otherwise-unmatched
# message may inherit the previous turn's topic. A message naming any other content
# word (e.g. "bitcoin") is treated as a fresh, self-contained question instead, so a
# genuinely off-topic question is never let through just for landing mid-conversation.
_FOLLOWUP_STOPWORDS = {
    "is", "are", "the", "a", "an", "of", "for", "to", "do", "does", "did",
    "what", "which", "who", "how", "when", "where", "why", "i", "you", "we",
    "they", "it", "this", "that", "these", "those", "and", "or", "in", "on",
    "at", "be", "can", "could", "would", "should", "will", "my", "me",
    "their", "theirs", "his", "her", "hers", "its", "them", "him", "about",
    "there", "have", "has", "had", "with", "from", "by", "some", "any",
    "much", "many", "tell", "give", "know",
}
_GENERIC_FOLLOWUP_WORDS = {
    "document", "documents", "detail", "details", "process", "steps", "step",
    "criteria", "requirement", "requirements", "required", "more", "else",
    "fee", "fees", "cost", "deadline", "need", "needed", "available",
    "list", "info", "information", "date", "dates", "time", "duration",
    # Faculty & People follow-ups:
    "qualification", "qualifications", "degree", "degrees", "education",
    "experience", "background", "research", "profile", "contact", "email",
    "phone", "number", "designation", "role", "cabin", "office", "room",
    "hod", "head", "professor", "professors", "faculty", "staff",
    # Placements, Companies & Packages:
    "company", "companies", "offer", "offers", "offered", "offering",
    "package", "packages", "salary", "lpa", "ctc", "highest", "average",
    "lowest", "median", "top", "recruiter", "recruiters", "recruited",
    "visiting", "visit", "selection", "interview", "rounds", "round",
    "hire", "hiring", "placed", "placement", "internship", "internships", "stipend",
    # Training, CRT & Skills:
    "language", "languages", "programming", "coding", "technical", "skills",
    "skill", "topics", "topic", "prepare", "preparation", "syllabus",
    "subject", "subjects", "course", "courses", "learn", "study", "guidance",
    "training", "crt",
    # Elliptical clarifications, skepticism & branch/person follow-ups:
    "basis", "assume", "assuming", "proof", "evidence", "source", "sources",
    "calculate", "calculated", "calculation", "formula", "methodology",
    "true", "really", "actually", "truth", "accurate", "verified", "verify",
    "branch", "branches", "department", "departments", "other", "rest", "remaining",
    "stem", "explain", "mean", "meaning", "stand", "stands", "ratio",
    "rate", "percentage", "percent", "girls", "boys", "girl", "boy", "women",
    "eligible", "eligibility", "graduating", "unique", "total", "students",
}

_INTERROGATIVE_FOLLOWUP_RE = re.compile(
    r"^(?:"
    r"(?:on\s+what|what(?:'s| is)\s+the)\s+basis"
    r"|(?:how|why|really|seriously)\??"
    r"|(?:how|why)\s+(?:so|come|can\s+we\s+assume|is\s+that|does\s+that|would\s+that)\b.*"
    r"|is\s+(?:that|this|it)\s+(?:really\s+)?(?:true|accurate|real|safe|verified)\b.*"
    r"|who\s+is\s+(?:he|she|they|him|her)\b.*"
    r"|what\s+(?:about|is)\s+(?:he|she|that|this|other\s+(?:branches|departments)|the\s+other\s+one)\b.*"
    r"|which\s+(?:stem|one|branch|department|program|campus)\b.*"
    r"|(?:can\s+you\s+)?explain(?:\s+that|\s+this|\s+more|\s+further)?\??"
    r"|(?:tell\s+me\s+)?more(?:\s+about\s+(?:that|this|him|her|it))?\??"
    r")[\s?!.]*$",
    re.IGNORECASE,
)


def _is_generic_followup(query: str, conversation_history: Optional[list] = None) -> bool:
    """True if the query is a generic or elliptical continuation rather than a new unrelated topic."""
    q_low = (query or "").lower().strip()
    if not q_low:
        return False
    if conversation_history and _INTERROGATIVE_FOLLOWUP_RE.match(q_low):
        return True
    words = re.findall(r"[a-z]+", q_low)
    content_words = [w for w in words if w not in _FOLLOWUP_STOPWORDS]
    return bool(content_words) and all(w in _GENERIC_FOLLOWUP_WORDS for w in content_words)


# Ultra-short conversational affirmations (e.g. "yes" in reply to the assistant's
# own follow-up question, "Want to know more about placements?"). These carry no
# topic of their own, so on their own they fail every scope-gate check above and
# get incorrectly declined. See `enrich_short_affirmation`.
AFFIRMATION_KEYWORDS = {
    "yes", "yeah", "yep", "yup", "sure", "ok", "okay", "okie", "fine",
    "alright", "correct", "please", "continue", "proceed", "go", "ahead",
}
AFFIRMATION_PHRASES = {
    "go ahead", "yes please", "sure thing", "sounds good", "please do",
    "yes tell me", "tell me more", "tell me",
}


def is_short_affirmation(query: str) -> bool:
    """
    True for ultra-short, topic-less affirmations ("yes", "sure", "go ahead")
    that are only meaningful in reply to the assistant's preceding question.
    Requires BOTH a short message (<= 3 words) AND at least one recognized
    affirmation word/phrase, so an unrelated short off-topic message (e.g.
    "tell me joke") is never mistaken for an affirmation.
    """
    normalized = re.sub(r"[^\w\s]", "", query.lower()).strip()
    normalized = re.sub(r"\s+", " ", normalized)
    if not normalized:
        return False
    if normalized in AFFIRMATION_PHRASES:
        return True
    words = normalized.split()
    if len(words) > 3:
        return False
    return any(w in AFFIRMATION_KEYWORDS for w in words)


def extract_topic_anchor(text: str) -> Optional[str]:
    """
    Pulls a human-readable MLRIT topic (e.g. "placements", "hostel", "AIML")
    out of a piece of text — used to recover the active topic from the
    assistant's own previous message. Tries the canonical route synonyms
    first (most specific), then the general keyword list, then department
    names.
    """
    text_lower = text.lower()

    canonical = match_canonical_route(text_lower)
    if canonical:
        return canonical

    for keyword in GENERAL_INFO_KEYWORDS:
        if re.search(r'\b' + re.escape(keyword) + r'\b', text_lower):
            return keyword

    for keyword, dept_name in DEPARTMENT_KEYWORDS.items():
        if re.search(r'\b' + re.escape(keyword) + r'\b', text_lower):
            return dept_name

    return None


class QueryRouter:
    """Routes user queries to the appropriate handler: navigation, department RAG, or general."""

    def enrich_short_affirmation(self, query: str, conversation_history: Optional[list] = None) -> str:
        """
        Contextual Intent Enrichment — runs BEFORE the Scope Gate / classifier.

        A bare "yes" typed in reply to the assistant's own follow-up question
        ("Want to know more about the placement process?") carries no keyword
        of its own, so every scope check above evaluates it in isolation and
        declines it. This looks at the immediate last assistant turn, pulls
        out its topic anchor (e.g. "placements"), and appends it to the query
        as inline context so the Scope Gate and downstream classifier see a
        query that plausibly relates to MLRIT and route it correctly.

        No-ops (returns the query unchanged) unless the query is a short
        affirmation AND the last turn in history is from the assistant AND
        that turn names a recognizable topic.
        """
        if not conversation_history or not is_short_affirmation(query):
            return query

        last_turn = conversation_history[-1]
        if last_turn.get("role") != "assistant":
            return query

        anchor = extract_topic_anchor(last_turn.get("content", ""))
        if not anchor:
            return query

        enriched = f"{query} (context: MLRIT {anchor})"
        logger.info(f"Enriched short affirmation '{query}' -> '{enriched}'")
        return enriched

    def is_in_scope(self, query: str, conversation_history: Optional[list] = None) -> bool:
        """
        Lightweight allow-list gate — True if the query plausibly relates to MLRIT
        (a department, admissions/placements/etc. topic, a facility, or an explicit
        self-reference). Reuses the existing keyword/synonym lists already defined
        above rather than introducing new classification logic. Queries that match
        nothing here are declined before ever reaching the RAG pipeline, instead of
        letting the LLM free-answer general trivia from its own training knowledge.

        A *generic* follow-up that doesn't independently match anything (e.g. "What
        documents are required?" right after "Admissions") is still let through when
        the immediately preceding user turn was itself in-scope — the actual topic is
        then resolved from that same history downstream. This only applies when every
        content word in the message is a generic continuation word (see
        `_is_generic_followup`), so a fully-formed, self-contained off-topic question
        naming its own topic (e.g. "What is Bitcoin?") is still declined regardless of
        where it lands in the conversation.
        """
        query_lower = query.lower()

        if any(ref in query_lower for ref in MLRIT_SELF_REFERENCES):
            return True
        try:
            from administration_directory import is_founder_typo_query
            if is_founder_typo_query(query):
                return True
        except ImportError:
            pass
        if any(re.search(p, query_lower) for p in OFF_TOPIC_PATTERNS):
            return False
        if match_canonical_route(query_lower):
            return True
        if any(re.search(r'\b' + re.escape(k) + r'\b', query_lower) for k in GENERAL_INFO_KEYWORDS):
            return True
        if any(re.search(r'\b' + re.escape(k) + r'\b', query_lower) for k in DEPARTMENT_KEYWORDS):
            return True
        if re.search(
            r"\b(scope|apex|ewb|iucee|came|cie|literati|codestats|aws\s*sbg|robotics|nss|csi)\b",
            query_lower,
        ):
            return True

        # Typo-normalized check for common misspellings
        from conversational_intelligence import normalize_student_query
        normalized_query = normalize_student_query(query_lower)
        normalized_query = re.sub(r"\byr\b", "year", normalized_query)
        normalized_query = re.sub(r"\bsubjekts?\b", "subjects", normalized_query)
        normalized_query = re.sub(r"\blxmn\b", "laxman", normalized_query)
        normalized_query = re.sub(r"\bredy\b", "reddy", normalized_query)
        if (
            match_canonical_route(normalized_query)
            or any(re.search(r'\b' + re.escape(k) + r'\b', normalized_query) for k in GENERAL_INFO_KEYWORDS)
            or any(re.search(r'\b' + re.escape(k) + r'\b', normalized_query) for k in DEPARTMENT_KEYWORDS)
        ):
            return True

        if conversation_history and _is_generic_followup(query, conversation_history):
            for turn in reversed(conversation_history):
                if turn.get("role") != "user":
                    continue
                return self.is_in_scope(turn.get("content", ""))

        # Allow percentage / metric verification challenges ("How can we assume 81% on what basis?")
        if re.search(r"\b\d{2,3}\s*%", query_lower) and any(
            w in query_lower for w in ("placement", "rate", "basis", "assume", "true", "placed", "excellence", "years")
        ):
            return True

        return False

    def is_greeting(self, query: str) -> bool:
        """True only if the whole message is a bare greeting (e.g. 'Hi', 'Good morning')."""
        cleaned = re.sub(r"[^a-z\s]", "", query.lower()).strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        return cleaned in GREETING_PATTERNS

    def classify_query(self, query: str) -> str:
        """
        Classify the query into one of three types:
        - 'navigation': user wants to go to a page
        - 'department': user is asking about a specific department
        - 'general': general college information query
        """
        query_lower = query.lower().strip()

        # Check for navigation intent first
        for keyword in NAVIGATION_KEYWORDS:
            if keyword in query_lower:
                logger.info(f"Query classified as 'navigation': matched keyword '{keyword}'")
                return "navigation"

        # A query naming "departments" (plural) is asking about departments in general
        # ("which departments have AI courses?"), even if it also contains a short,
        # ambiguous DEPARTMENT_KEYWORDS entry (e.g. "ai" inside "AI courses", "it" inside
        # "IT courses") — that keyword must not hijack it into a single-department query.
        if match_canonical_route(query_lower) == "departments":
            return "general"

        # Check for department-specific queries — use word-boundary match to avoid false positives
        # e.g. "it" substring in "what is it" should not trigger IT department
        for keyword in DEPARTMENT_KEYWORDS:
            if keyword == "ai" and re.search(r"\b(?:ai|llm|language)\s+(?:model|system|engine|chatbot|assistant|tool)\b", query_lower):
                continue
            if re.search(r'\b' + re.escape(keyword) + r'\b', query_lower):
                logger.info(f"Query classified as 'department': matched keyword '{keyword}'")
                return "department"

        # Default to general
        logger.info("Query classified as 'general'")
        return "general"

    def extract_navigation_target(self, query: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Extract the navigation target from a navigation query.
        Returns (page_name, url) tuple. Both may be None if not found.
        """
        query_lower = query.lower().strip()

        # Canonical topic synonyms take priority — reliable word-boundary matches for
        # phrases (e.g. "eligibility", "recruiters") that plain substring checks below miss.
        canonical_key = match_canonical_route(query_lower)
        if canonical_key and canonical_key in WEBSITE_ROUTES:
            url = WEBSITE_ROUTES[canonical_key]
            logger.info(f"Navigation target via canonical synonym: {canonical_key} -> {url}")
            return canonical_key, url

        # Try to match route keys in the query
        best_match_key = None
        best_match_len = 0

        for route_key in WEBSITE_ROUTES:
            if route_key in ("home", "pg", "ug", "it", "x"):
                continue
            if re.search(r'\b' + re.escape(route_key) + r'\b', query_lower) and len(route_key) > best_match_len:
                best_match_key = route_key
                best_match_len = len(route_key)

        if best_match_key:
            url = WEBSITE_ROUTES[best_match_key]
            logger.info(f"Navigation target found: {best_match_key} -> {url}")
            return best_match_key, url

        # Try department keywords as navigation targets
        for keyword, dept_name in DEPARTMENT_KEYWORDS.items():
            if re.search(r'\b' + re.escape(keyword) + r'\b', query_lower):
                dept_key = dept_name.lower().replace(" ", "-")
                if dept_key in WEBSITE_ROUTES:
                    url = WEBSITE_ROUTES[dept_key]
                    logger.info(f"Navigation target via department: {dept_key} -> {url}")
                    return dept_key, url

        # Try common synonyms
        synonym_map = {
            "home page": "home",
            "homepage": "home",
            "main page": "home",
            "admission page": "admissions",
            "admissions page": "admissions",
            "apply": "admissions",
            "eligibility page": "eligibility",
            "b-category page": "b-category",
            "management quota": "b-category",
            "counselling": "counselling",
            "how to apply": "how-to-apply",
            "placement page": "placements",
            "placements page": "placements",
            "placement statistics": "placement-statistics",
            "placement record": "placement-statistics",
            "recruiters page": "recruiters",
            "global certifications": "certifications",
            "mous page": "mous",
            "contact page": "contact",
            "contact us": "contact",
            "fee structure": "fees",
            "fee details": "fees",
            "fees page": "fees",
            "scholarship page": "scholarships",
            "scholarships page": "scholarships",
            "naac page": "naac",
            "nirf page": "nirf",
            "research page": "research",
            "sports page": "sports",
            "hostel page": "hostel",
            "library page": "library",
            "transport page": "transport",
            "events page": "events",
            "alumni page": "alumni",
            "careers page": "careers",
            "rankings page": "rankings",
            "facilities page": "facilities",
            "regulations page": "regulations",
            "timetable page": "timetable",
            "syllabus page": "syllabus",
            "clubs page": "clubs",
            "governance page": "about",
        }

        for synonym, route_key in synonym_map.items():
            if synonym in query_lower and route_key in WEBSITE_ROUTES:
                url = WEBSITE_ROUTES[route_key]
                logger.info(f"Navigation target via synonym '{synonym}': {route_key} -> {url}")
                return route_key, url

        logger.info("No navigation target found in query.")
        return None, None

    def extract_department(self, query: str) -> Optional[str]:
        """
        Extract the department name from a department-type query.
        Returns the department name string or None.
        """
        query_lower = query.lower().strip()

        best_match_dept = None
        best_match_len = 0

        for keyword, dept_name in DEPARTMENT_KEYWORDS.items():
            if keyword == "ai" and re.search(r"\b(?:ai|llm|language)\s+(?:model|system|engine|chatbot|assistant|tool)\b", query_lower):
                continue
            if keyword == "it":
                is_bare_it = re.sub(r"[^\w]", "", query_lower) == "it"
                has_upper_it = bool(re.search(r"(?<![A-Za-z])(?:IT|I\.T\.)(?![A-Za-z])", query))
                has_it_context = bool(re.search(
                    r"\b(?:it\s+(?:dept|department|branch|hod|faculty|professors?|placements?|syllabus|fees?|fee|labs?|laboratories|students?|seats?|intake|cutoffs?|overview|curriculum|subjects?)|(?:dept|department|branch|hod|faculty|placements?|syllabus|fees?|labs?|overview)\s+(?:of|for|in)\s+it)\b",
                    query_lower,
                ))
                if not (is_bare_it or has_upper_it or has_it_context):
                    continue
            if re.search(r'\b' + re.escape(keyword) + r'\b', query_lower) and len(keyword) > best_match_len:
                best_match_dept = dept_name
                best_match_len = len(keyword)

        if best_match_dept:
            logger.info(f"Department extracted: {best_match_dept}")
        else:
            logger.info("No specific department found in query.")

        return best_match_dept

    def is_bare_department_query(self, query: str) -> bool:
        """
        True when the ENTIRE normalized query is just a department name/
        abbreviation on its own (e.g. "cse", "Mech", "aero!") with no other
        wording. This is the confidence rule that resolves department-name
        ambiguity: a bare department name is informational-by-default (see
        CollegeAssistant._handle_department_overview), while anything with
        extra words ("CSE placements", "CSE HOD", "go to cse") is NOT bare
        and is handled by the existing, more specific routes.
        """
        normalized = re.sub(r"[^\w\s&-]", "", query.lower()).strip()
        normalized = re.sub(r"\s+", " ", normalized)
        return normalized in DEPARTMENT_KEYWORDS

    def is_department_overview_query(self, query: str) -> bool:
        """
        True when the query asks for a general overview/introduction of a department
        (e.g. "cse", "tell about cse", "tell me about ece department", "about aiml")
        without narrowing to a specific sub-topic like placements, HOD, syllabus, labs,
        cutoff ranks, fees, faculty, or events.
        """
        if self.is_bare_department_query(query):
            return True
        q = re.sub(r"[^\w\s&-]", " ", query.lower())
        q = re.sub(r"\s+", " ", q).strip()
        if not q:
            return False

        # Sub-topics that must keep routing to their specialized handlers / RAG
        subtopic_blockers = (
            "placement", "placements", "package", "recruiter", "recruiters", "company", "companies",
            "hod", "hods", "head of department", "head of the department",
            "heads of department", "heads of departments", "heads of the departments",
            "department heads", "faculty", "professor", "professors", "staff", "teacher", "dr", "profile", "designation",
            "lab", "labs", "laboratory", "laboratories",
            "syllabus", "syallabus", "sylabus", "syllabi", "subject", "subjects", "curriculum",
            "fee", "fees", "cutoff", "cutoffs", "rank", "eamcet", "eapcet", "admission", "eligibility",
            "event", "events", "club", "clubs", "research", "project", "projects",
            "achievement", "achievements", "mou", "mous", "internship", "internships",
            "should i", "good", "worth it", "compare", "vs", "versus",
        )
        if any(re.search(r"\b" + re.escape(w) + r"\b", q) for w in subtopic_blockers):
            return False

        # Pass original query casing so uppercase department tokens like "IT" are preserved.
        dept = self.extract_department(query)
        if not dept:
            return False

        overview_patterns = [
            r"^(?:tell\s+(?:me\s+)?about|about|overview\s+of|details\s+(?:about|of)|info(?:rmation)?\s+(?:on|about)|what\s+is|explain|describe|know\s+(?:more\s+)?about)\s+(?:the\s+)?[\w\s&-]+(?:\s+(?:department|dept|branch|program|programme|engineering))?$",
            r"^(?:the\s+)?[\w\s&-]+\s+(?:department|dept|branch|program|programme)\s*(?:overview|details|info|information)?$",
        ]
        return any(re.match(pat, q) for pat in overview_patterns)
