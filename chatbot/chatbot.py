import asyncio
import os
import logging
import re
import time
import difflib
from collections import OrderedDict
from typing import List, Dict, Any, Optional, Tuple

from config import (
    CHROMA_PERSIST_DIR,
    PDF_DIR,
    EMBEDDING_MODEL,
    WEBSITE_ROUTES,
    COLLEGE_INFO,
    HOD_INFO,
    BM25_INDEX_PATH,
    INDEX_MANIFEST_PATH,
    HYBRID_CANDIDATE_K,
)
from vector_store import VectorStore
from rag_engine import RAGEngine
from query_router import (
    QueryRouter,
    match_canonical_route,
    detect_pure_navigation,
    _is_generic_followup,
    DEPARTMENT_KEYWORDS,
    MLRIT_SELF_REFERENCES,
    OFF_TOPIC_PATTERNS,
)
from structured_topics import detect_structured_topic, build_structured_response
from website_content import detect_website_topic, summarize_website_content, get_page_text, summarize_website_topics_batch
from administration_directory import AdministrationDirectory
from scenario_intent import ScenarioIntentDetector, is_prediction_trigger
import eamcet_cutoffs
from hybrid_retriever import BM25Index, HybridRetriever
from index_manifest import compute_file_hash, save_manifest
from pdf_processor import scan_pdfs
from entity_registry import EntityRegistry
from intent_router import IntentRouter, get_retrieval_profile
from indexes.faculty_index import FacultyIndex
from indexes.syllabus_index import SyllabusIndex
from indexes.department_index import DepartmentIndex
from indexes.placement_index import PlacementIndex
from indexes.campus_index import CampusIndex
from pathlib import Path
from data_paths import validate_data_files, FRONTEND_ROOT
from profiler import RequestProfiler, get_noop_profiler, REQUEST_PIPELINE_STAGES
from live_website import LiveWebsiteManager
from llm_provider import (
    did_request_use_llm,
    get_llm_manager,
    reset_request_llm_flag,
    restore_request_llm_flag,
)
from live_faculty import LiveFacultyResolver, normalize_dept_key
from clubs_resolver import ClubsResolver
from committees_resolver import CommitteesResolver
from website_resources import WebsiteResourcesResolver
from response_formatter import strip_source_metadata, clean_fallback_text
from conversational_intelligence import (
    normalize_student_query,
    is_prompt_injection_attempt,
    build_security_refusal_response,
    detect_casual_turn,
    detect_ambiguous_or_offtopic,
    detect_developer_identity,
    detect_ai_model_question,
    build_fuzzy_topic_clarification,
)
from conversational_resolver import ConversationalIntelligenceResolver

logger = logging.getLogger(__name__)

NAVIGATION_FRIENDLY_NAMES = {
    "home": "Home Page",
    "admissions": "Admissions Page",
    "eligibility": "Admissions Eligibility Page",
    "b-category": "B-Category Admissions Page",
    "counselling": "Counselling Page",
    "how-to-apply": "How to Apply Page",
    "placements": "Placements Page",
    "placement-statistics": "Placement Statistics Page",
    "recruiters": "Recruiters Page",
    "certifications": "Global Certifications Page",
    "mous": "MoUs & Partnerships Page",
    "faculty": "Faculty Page",
    "contact": "Contact Us Page",
    "fees": "Fee Structure Page",
    "scholarships": "Scholarships Page",
    "cse": "CSE Department",
    "ece": "ECE Department",
    "eee": "EEE Department",
    "it": "IT Department",
    "csit": "CSIT Department",
    "mechanical": "Mechanical Engineering Department",
    "aeronautical": "Aeronautical Engineering Department",
    "aiml": "AIML Department",
    "cse-cs": "CSE (Cyber Security) Department",
    "cse-ds": "CSE (Data Science) Department",
    "mba": "MBA Department",
    "freshman": "Freshman Department",
    "hs": "Freshman Engineering (H&S) Department",
    "naac": "NAAC Accreditation Page",
    "nirf": "NIRF Rankings Page",
    "nba": "NBA Accreditation Page",
    "research": "Research Page",
    "facilities": "Campus Facilities Page",
    "rankings": "Rankings & Awards Page",
    "examinations": "Examinations Page",
    "syllabus": "Syllabus Page",
    "timetable": "Examinations Timetable Page",
    "regulations": "Academic Regulations Page",
    "results": "Exam Fee & Results Page",
    "sports": "Sports Facilities Page",
    "hostel": "Hostel Facilities Page",
    "library": "Library Page",
    "transport": "Transport Facility Page",
    "events": "Events Page",
    "alumni": "Alumni Page",
    "careers": "Careers Page",
    "chronicles": "Chronicles Page",
    "academics": "Academics Page",
    "iqac": "IQAC Page",
    "clubs": "Clubs Page",
    "about": "About Page",
    "principal": "Principal's Message Page",
    "departments": "Departments Page",
    "ug": "Undergraduate Departments Page",
    "pg": "Postgraduate Programmes Page",
}

# ─── Context-Aware Department Topic Follow-up ──────────────────────────────
# Bare topic words that, right after a department was established in the
# conversation, should resolve to THAT department's RAG-backed content
# instead of a generic MLRIT-wide answer or nothing at all. See the
# "Context-Aware Department Topic Follow-up" block in _route_message.
CONTEXT_DEPT_RAG_TOPICS = {
    "placement": "placements", "placements": "placements",
    "curriculum": "curriculum",
    "research": "research achievements",
    "achievement": "achievements", "achievements": "achievements",
}

# ─── Contextual Follow-up Suggestions ───────────────────────────────────────
# Applied once, centrally, in chat() — never duplicated per-handler. The
# LLM-backed website-content summaries are explicitly instructed NOT to write
# their own closing question (see website_content.py's system prompt), so
# this is the single place that decides what to suggest next, topic by topic,
# instead of a generic/repetitive/sales-y LLM-invented line.
FOLLOWUP_SUGGESTIONS = {
    "placements": ["recruiters", "placement statistics", "internships", "training"],
    "admissions": ["scholarships", "fees", "eligibility", "documents required"],
    "fees": ["scholarships", "the admission process"],
    "scholarships": ["eligibility criteria", "the fee structure"],
    "research": ["ongoing research projects", "innovation and incubation support", "faculty publications"],
    "innovation": ["research at MLRIT", "the incubation cell", "startup support"],
    "hostel": ["mess", "transport", "campus life"],
    "library": ["library timings", "digital and e-resource access"],
    "cafeteria": ["hostel dining", "campus facilities", "student life"],
    "sports": ["sports facilities", "student clubs", "annual events"],
    "clubs": ["how to join a club", "upcoming events", "the coding or robotics club"],
    "transport": ["bus routes", "tracking", "transport facilities", "hostel"],
    "examinations": ["academic regulations", "the exam schedule", "attendance requirements"],
    "iqac": ["accreditation details", "current rankings", "research at MLRIT", "placements"],
}
DEPARTMENT_ROUTE_KEYS = {
    "cse", "ece", "eee", "it", "csit", "mechanical", "aeronautical",
    "aiml", "cse-cs", "cse-ds", "mba",
}
DEPARTMENT_FOLLOWUPS = ["faculty", "laboratories", "curriculum", "placements", "research"]

CAPABILITIES_ANSWER = (
    "I can help you with:\n\n"
    "- **Admissions** — eligibility, TG EAPCET/ECET, management quota, documents, counselling\n"
    "- **Placements** — statistics, recruiters, training, eligibility\n"
    "- **Departments** — CSE, ECE, EEE, Mechanical, Aeronautical, AIML, MBA, and more\n"
    "- **Faculty & HODs** — department faculty, specializations\n"
    "- **Research** — labs, publications, IQAC/NAAC/NBA/NIRF\n"
    "- **Scholarships & Fees**\n"
    "- **Campus Life** — hostel, library, transport, clubs, events, sports\n"
    "- **Academic Calendar & Examinations**\n"
    "- **Navigation** — I can take you directly to any page on the website\n"
    "- **Course Recommendation & Branch Selection** — tell me what interests you and I'll suggest a department\n"
    "- **Career Guidance** — placement trends, package expectations\n\n"
    "Just ask naturally — e.g. \"Which department should I choose?\" or \"Tell me about placements.\""
)


class CollegeAssistant:
    """Main orchestrator for the MLRIT College AI Assistant."""

    def __init__(self):
        logger.info("Initializing CollegeAssistant...")
        # Deployment-safety check: reports any known frontend data file (lib/*.ts,
        # select app/*/page.tsx) that's missing under FRONTEND_ROOT, and which
        # feature it powers, before any index/directory below tries to read one.
        validate_data_files()
        self.vector_store = None
        self.rag_engine = None
        self.query_router = QueryRouter()
        from labs_directory import LabsDirectory
        self.labs_directory = LabsDirectory()
        self.administration_directory = AdministrationDirectory()
        self.scenario_intent = ScenarioIntentDetector()

        # ─── Phase 2: fast (O(1)/dict-lookup) knowledge indexes ────────────
        # Built once, entirely in-memory, from the real frontend data files —
        # never embedded into ChromaDB. Supersedes the old faculty_directory.py,
        # which parsed lib/dept-data.ts's `faculty` arrays; those are empty in
        # every department, so that module silently returned zero results.
        self.faculty_index = FacultyIndex()
        self.syllabus_index = SyllabusIndex()
        self.department_index = DepartmentIndex()
        self.placement_index = PlacementIndex()
        self.campus_index = CampusIndex()

        # COLLEGE_INFO is a shared dict imported by config.py, scenario_intent.py,
        # rag_engine.py, and this module — previously each carried its own
        # hardcoded placement_rate/highest_package figures that could (and did)
        # drift out of sync with the real lib/placements.ts data. Mutating it
        # once here, from PlacementIndex (the actual source of truth), makes
        # every one of those readers report the same figures without needing
        # to touch each of them individually.
        if self.placement_index.placement_rate:
            COLLEGE_INFO["placement_rate"] = self.placement_index.placement_rate
        _highest = self.placement_index.highest_package()
        if _highest is not None:
            COLLEGE_INFO["highest_package"] = f"{_highest:g} LPA"

        self.entity_registry, self.entity_regex = self._build_entity_registry()
        # Universal Entity Registry — fuzzy/partial/abbreviation resolution over
        # every navigable entity (departments, HODs, faculty, labs, office roles,
        # topic pages), reusing the same label->url map built above. Sits as a
        # catch-all safety net right before the Scope Gate decline / general RAG
        # path — see _route_message.
        self.universal_entity_registry = EntityRegistry(self.entity_registry, self.administration_directory)
        self.intent_router = IntentRouter()
        self.conversational_resolver = None

        # ─── Response Cache ─────────────────────────────────────────────────
        # Stateless (no-conversation-history) questions are cached in-memory,
        # keyed by the normalized message. Frequently repeated factual/entity
        # questions ("placements", "who is the CSE HOD") are then answered
        # without re-running routing, retrieval, or any LLM call at all.
        self._response_cache: "OrderedDict[str, Tuple[Dict[str, Any], float]]" = OrderedDict()
        self._kb_version: int = 0
        self._syllabus_state: Dict[str, Dict[str, Any]] = {}
        self._last_syllabus_context: Dict[str, Dict[str, Any]] = {}
        self._CACHE_TTL_SECONDS = 600
        self._CACHE_MAX_ENTRIES = 500

        self._initialize_components()

    def _build_entity_registry(self):
        """
        Builds a single label -> URL lookup of every navigable entity the assistant
        already knows a real destination for — departments and topic pages (from
        WEBSITE_ROUTES), faculty/HODs (from HOD_INFO and the faculty directory) and
        laboratories (from the labs directory, linked to their owning department's
        labs section).

        This is the ONLY place entity navigation data is assembled. There is no
        per-category ("if faculty do X, if department do Y") branching anywhere
        else — any answer that happens to mention 2+ of these labels gets them
        linkified automatically by `_attach_entities`, and any current or future
        entity type becomes navigable just by adding its data source here.
        """
        registry: Dict[str, str] = {}

        # Route keys that are too generic/ambiguous as standalone words to safely
        # auto-link (e.g. "home", "search") — everything else in WEBSITE_ROUTES is
        # a real, specific destination and fair game.
        skip_keys = {"home", "search", "ug", "pg", "departments", "faculty", "x"}
        acronyms = {"iqac", "naac", "nirf", "nba", "cse", "ece", "eee", "it", "csit", "aiml", "mba", "hs"}
        for key, url in WEBSITE_ROUTES.items():
            if key in skip_keys:
                continue
            if key in acronyms or "-" in key:
                label = key.upper()
            else:
                label = key.capitalize()
            registry.setdefault(label, url)

        # Common branch abbreviations that appear in lists (only added where an official
        # department route exists, so whole branch lists link uniformly when scanned).
        dept_aliases = {
            "MECH": "mechanical",
            "AERO": "aeronautical",
            "CSD": "cse-ds",
            "CSM": "aiml",
            "CSC": "cse-cs",
            "H&S": "hs",
        }
        for alias, target_key in dept_aliases.items():
            if target_key in WEBSITE_ROUTES:
                registry.setdefault(alias, WEBSITE_ROUTES[target_key])

        # Faculty & HODs — resolve strictly to individual /faculty/<slug> profile pages.
        # Never link a faculty or HOD name to a department overview page (#all-faculty).
        for person in self.faculty_index.records:
            if person.get("name") and person.get("slug"):
                registry.setdefault(person["name"], f"/faculty/{person['slug']}")
        resolver = getattr(self, "live_faculty_resolver", None)
        if resolver is not None:
            for dept_key, info in HOD_INFO.items():
                hod_name = info.get("name")
                if not hod_name:
                    continue
                resolved_slug = resolver.resolve_profile_slug(hod_name, department=dept_key)
                resolved_url = resolver.resolve_profile_url(resolved_slug)
                if resolved_url:
                    registry.setdefault(hod_name, resolved_url)

        # Laboratories — link to the owning department's labs section, but only
        # for departments that already have a live route.
        for dept_key, labs in self.labs_directory.directory.items():
            if dept_key not in WEBSITE_ROUTES:
                continue
            lab_url = f"{WEBSITE_ROUTES[dept_key]}#labs"
            for lab in labs:
                if lab.get("name"):
                    registry.setdefault(lab["name"], lab_url)

        if not registry:
            return registry, None

        # Longest-label-first so overlapping labels (e.g. "CSE" vs "CSE-DS") match correctly.
        # Boundaries also exclude '-' (not just \w) so "CSE" doesn't falsely match inside an
        # unrelated hyphenated token like "CSE-CS".
        labels = sorted(registry.keys(), key=len, reverse=True)
        pattern = r"(?<![\w-])(?:" + "|".join(re.escape(l) for l in labels) + r")(?![\w-])"
        return registry, re.compile(pattern)

    @staticmethod
    def _build_faculty_answer(matches: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Shared formatter for a faculty-name match — a single confident hit
        gets a full profile card, multiple hits get a pickable list. Used by
        both the direct Faculty Lookup intercept and the Scope Gate fuzzy
        safety net so both paths render identically."""
        if len(matches) == 1:
            person = matches[0]
            answer = f"**{person['name']}** is a **{person['designation']}** in the **{person['department'].upper()} Department** at MLRIT.\n\n"
            if person.get("specialization"):
                answer += f"- **Specialization**: {', '.join(person['specialization'])}\n"
            if person.get("qualifications"):
                answer += f"- **Qualifications**: {', '.join(person['qualifications'])}\n"
            if person.get("email"):
                answer += f"- **Email**: {person['email']}\n"
            if person.get("slug"):
                answer += f"\nYou can view their [full faculty profile](/faculty/{person['slug']})."

            return {
                "answer": answer,
                "sources": [{
                    "file": "Faculty Index",
                    "page": 1,
                    "department": person["department"].upper(),
                    "snippet": f"{person['name']} - {person['designation']}"
                }],
                "navigation_target": None,
                "navigation_url": f"/faculty/{person['slug']}",
                "confidence": 1.0,
                "query_type": "department",
            }

        answer = "I found multiple faculty members matching your search:\n\n"
        for person in matches[:10]:
            answer += f"- **{person['name']}** — {person['designation']} (**{person['department'].upper()}**)\n"
        if matches and matches[0].get("slug"):
            answer += f"\nYou can open a profile directly on the [faculty directory](/faculty/{matches[0]['slug']})."

        first_person = matches[0]
        return {
            "answer": answer,
            "sources": [],
            "navigation_target": None,
            "navigation_url": f"/faculty/{first_person['slug']}",
            "confidence": 1.0,
            "query_type": "department",
        }

    def _find_department_entities(self, text: str) -> List[Dict[str, str]]:
        """
        Finds mentions of department *overview pages* (not faculty/labs anchors) in
        plain text, reusing the existing entity registry — for responses that already
        name specific departments (e.g. "Which departments have AI courses?" -> CSE,
        AIML) so they can be made clickable via the existing Universal Entity
        Navigation instead of showing the generic UG/PG picker.
        """
        if not text or not self.entity_regex:
            return []
        found = {}
        for m in self.entity_regex.finditer(text):
            label = m.group(0)
            url = self.entity_registry.get(label)
            if url and url.startswith("/departments/") and "#" not in url:
                found.setdefault(label, url)
        return [{"label": label, "url": url} for label, url in found.items()]

    def _infer_context_department(
        self, conversation_history: List[Dict[str, str]], profiler=None
    ) -> Optional[str]:
        """
        Looks back through recent user turns for an active department in the
        conversation so contextual follow-ups (e.g. "What about placements?"
        or "Who is the HOD?") inherit it. Stops if the user explicitly switched
        to a standalone campus topic (like hostel, admissions, or clubs) more
        recently than the last department mention.
        """
        profiler = profiler or get_noop_profiler()
        # Standalone college-level topics that clearly reset department context when
        # asked on their own (without follow-up phrasing like "what about" / "its").
        standalone_reset_words = (
            "hostel", "transport", "cafeteria", "library", "clubs", "admissions",
            "examinations", "scholarships", "governance", "founder",
            "activities", "activity", "extracurricular", "fest", "fests",
            "sports", "games", "cultural", "hackathon", "hackathons",
            "events", "student life", "campus life", "facilities", "institution",
        )
        college_scope_phrases = (
            "overall", "college wide", "college-wide", "entire college",
            "all hods", "ug hods", "pg hods", "all departments", "department-wise",
            "department wise", "branch-wise", "branch wise", "all branches",
            "placement statistics", "highest package",
            "in mlrit", "at mlrit", "other activities", "apart from studies",
        )
        followup_connectors = ("what about", "how about", "how are", "how is", "its ", "their ")
        with profiler.stage("Context"):
            for turn in reversed(conversation_history):
                if turn.get("role") != "user":
                    continue
                content = turn.get("content", "")
                dept = self.query_router.extract_department(content)
                q_low = content.lower().strip()
                if dept and not any(p in q_low for p in ("all departments", "undergraduate", "postgraduate")):
                    return dept.lower().replace(" ", "-")
                if any(p in q_low for p in college_scope_phrases):
                    return None
                if any(re.search(r"\b" + w + r"\b", q_low) for w in standalone_reset_words):
                    return None
                # Standalone "placements" / "tell me about placements" resets department context,
                # whereas follow-up "what about placements?" stays within the active department.
                if re.search(r"\bplacements?\b", q_low) and not any(c in q_low for c in followup_connectors):
                    return None
            return None

    def _infer_context_route(
        self, conversation_history: List[Dict[str, str]], profiler=None
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Looks back through the most recent 2 user turns for an active topic
        only when no topic-resetting turn intervened.
        """
        profiler = profiler or get_noop_profiler()
        reset_topics = (
            "who built", "who made", "who created", "who developed", "who designed",
            "who programmed", "who are you", "what are you", "what can you do",
            "introduce yourself", "about yourself", "what ai model", "which model",
            "website", "faculty", "hostel", "transport", "cafeteria", "library",
            "clubs", "admissions", "examinations", "scholarships", "governance",
            "founder", "placements", "departments",
            "activities", "activity", "extracurricular", "hackathon", "hackathons",
            "cultural", "fest", "fests", "sports", "student life", "campus life",
            "apart from studies", "fun", "institution", "in mlrit",
        )
        with profiler.stage("Context"):
            user_turns = [t.get("content", "") for t in conversation_history if t.get("role") == "user"]
            for text in reversed(user_turns[-2:]):
                text_lower = text.lower().strip()
                if any(rt in text_lower for rt in reset_topics):
                    return None, None
                # When a turn explicitly names a department (including multi-intent queries like
                # "Tell me about Mechanical Engineering and fees"), persist the department
                # rather than letting a secondary sub-topic like "fees" leak to later turns.
                dept = self.query_router.extract_department(text)
                if dept:
                    dept_key = dept.lower().replace(" ", "-")
                    if dept_key in WEBSITE_ROUTES:
                        return dept_key, WEBSITE_ROUTES[dept_key]
                canonical = match_canonical_route(text_lower)
                if canonical and canonical != "departments" and canonical in WEBSITE_ROUTES:
                    return canonical, WEBSITE_ROUTES[canonical]
            return None, None

    def _validate_and_clean_response(
        self,
        result: Dict[str, Any],
        query: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """
        Zero-LLM global response relevance guard run before entity attachment:
        - Strips internal source metadata & accidental localhost URLs
        - Ensures navigation_target / navigation_url aligns with the current resolved intent
          so stale prior-turn intents (e.g. Fee Structure or another department) never leak.
        """
        if not isinstance(result, dict):
            return result
        res = dict(result)
        ans = res.get("answer") or ""
        if ans:
            ans = strip_source_metadata(ans)
            ans = re.sub(r"https?://(?:localhost|127\.0\.0\.1)(?::\d+)?(/[^\s)\]]*)?", r"\1", ans)
            res["answer"] = ans

        nav_target = (res.get("navigation_target") or "").lower()
        nav_url = res.get("navigation_url") or ""
        if not nav_target and not nav_url:
            return res

        q_low = (query or "").lower()

        # Strip fee links when current query is not fee-related and not a genuine short fee follow-up
        fee_cue = bool(re.search(r"\b(?:fee|fees|tuition|charges?|cost|payment|pay|scholarship|hostel)\b", q_low))
        if (nav_target in ("fees", "fee-structure") or "/fees" in nav_url) and not fee_cue:
            if not _is_generic_followup(query, conversation_history):
                res["navigation_target"] = None
                res["navigation_url"] = None
                return res

        # Strip unrelated department navigation on broad campus/college-wide queries
        if (
            (nav_target in DEPARTMENT_ROUTE_KEYS or (nav_url.startswith("/departments/") and nav_url not in ("/departments/ug", "/departments/pg")))
            and res.get("query_type") != "department"
            and not res.get("syllabus_ui")
        ):
            explicit_dept = self.query_router.extract_department(query)
            if not explicit_dept:
                res["navigation_target"] = None
                res["navigation_url"] = None

        return res

    def _attach_entities(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """
        Scans enumerated bullet lines for mentions of known navigable entities.
        Skips non-directory policy/fee/admission answers and already-linked spans so
        entity highlighting never becomes partial, redundant, or false-positive inside
        faculty names/URLs. When 2+ distinct entities match on bullet lines, attaches
        them uniformly.
        """
        if result.get("_skip_entity_scan"):
            return result

        non_entity_targets = {
            "fees", "fee-structure", "admissions", "eligibility", "b-category",
            "counselling", "how-to-apply", "scholarships", "placements",
            "placement-statistics", "recruiters", "certifications", "mous",
            "examinations", "regulations", "timetable", "results", "syllabus",
            "facilities", "rankings", "about", "hostel", "transport", "library",
            "cafeteria", "sports", "committees", "anti-ragging", "sc-st", "icc",
            "women-cell", "student-counsellor", "iic", "rti", "grievance",
            "policies", "mandatory-disclosures", "citizen-charter",
            "instagram", "linkedin", "facebook", "youtube", "twitter", "x",
            "brochure", "campushub", "lms", "exam-portal", "obe", "naac-ssr",
        }
        if (result.get("navigation_target") or "").lower() in non_entity_targets:
            return result

        answer = result.get("answer")
        if not answer or not self.entity_regex:
            return result

        seen = {}
        for line in answer.splitlines():
            stripped = line.strip()
            if not (stripped.startswith("- ") or stripped.startswith("* ")):
                continue
            # Strip existing markdown links so URL paths or already-linked faculty names
            # are never double-matched (e.g. "-it" or "IT" inside a faculty slug).
            clean_line = re.sub(r"\[[^\]]+\]\([^)]+\)", " ", stripped)
            for match in self.entity_regex.finditer(clean_line):
                seen.setdefault(match.group(0), self.entity_registry[match.group(0)])

        if len(seen) > 1:
            result = dict(result)
            result["entities"] = [{"label": label, "url": url} for label, url in seen.items()]
            result["navigation_target"] = None
            result["navigation_url"] = None

        return result

    async def chat(
        self,
        message: str,
        session_id: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        profiler: Optional[RequestProfiler] = None,
    ) -> Dict[str, Any]:
        """
        Public entry point — splits genuinely multi-part questions (e.g. "I got 25000
        rank. Can I get CSE? What is the fee?") into independently-routed sub-answers,
        merges them, then applies universal entity linkification and contextual
        follow-up suggestions. Single-part messages take the exact same path as before
        (one _route_message call), so this adds no overhead for the common case.

        Stateless questions (no conversation_history — a fresh ask with no prior
        context to disambiguate against) are served from an in-memory response
        cache when an identical question was answered recently, skipping routing,
        retrieval and any LLM call entirely.

        `profiler` (see profiler.py, Phase 1 instrumentation) is optional — callers
        that don't pass one (e.g. existing tests, direct callers) get a no-op that
        costs nothing and changes nothing about the response. When ENABLE_PROFILING
        is set, main.py passes a real RequestProfiler here and this method prints
        its report once routing completes.
        """
        profiler = profiler or RequestProfiler(query=message)

        has_session_ctx = bool(
            self._syllabus_state.get(session_id)
            or self._last_syllabus_context.get(session_id)
            or self.clubs_resolver.session_club.get(session_id)
        )
        is_confirm_phrase = bool(
            self._SYLLABUS_CONFIRM_RE.match(re.sub(r"[^\w\s]", " ", message.lower()).strip())
        )
        norm_cache_q = None
        if not conversation_history and not has_session_ctx and not is_confirm_phrase:
            norm_cache_q = re.sub(r"\s+", " ", message.strip().lower())
            llm_mgr = get_llm_manager()
            cached = self._cache_get(f"det::{norm_cache_q}")
            if cached is None and llm_mgr.settings.enable_response_cache:
                llm_key = f"llm::{llm_mgr.active_model_signature()}::{self._kb_version}::{norm_cache_q}"
                cached = self._cache_get(llm_key)
            if cached is not None:
                logger.info(f"[Session: {session_id}] Response cache hit for '{message[:60]}'")
                llm_mgr.record_chat_request(deterministic=True, cache_hit=True)
                profiler.finalize(REQUEST_PIPELINE_STAGES)
                profiler.report()
                return dict(cached)

        req_token = reset_request_llm_flag()
        try:
            return await self._chat_uncached(message, session_id, conversation_history, profiler, norm_cache_q)
        finally:
            restore_request_llm_flag(req_token)

    async def _chat_uncached(
        self,
        message: str,
        session_id: str,
        conversation_history: Optional[List[Dict[str, str]]],
        profiler: RequestProfiler,
        norm_cache_q: Optional[str],
    ) -> Dict[str, Any]:
        # ─── EAMCET/Admission-Rank Priority ─────────────────────────────────────────
        # Rank + category + gender + branch are frequently spread across separate
        # sentences ("I got 18000 rank in EAMCET. I am male OC. Can I get CSE?").
        # The generic multi-part splitter below treats each sentence as an
        # independently-routed sub-question, which would scatter that context and
        # either produce three disconnected "please tell me X" prompts or let an
        # unrelated fragment ("Which departments can I get?") fall through to
        # generic RAG/Groq, which has no cutoff data and would have to invent an
        # eligibility claim to answer at all. So: if the WHOLE message reads as a
        # rank-prediction query, hand it to scenario_intent as one unsplit string
        # (regex .search finds rank/branch/category/gender anywhere in it, not
        # just in one sentence) and skip splitting/RAG entirely for this message.
        norm_message = message if is_prompt_injection_attempt(message) else normalize_student_query(message)
        if is_prompt_injection_attempt(message) or is_prompt_injection_attempt(norm_message):
            logger.warning(f"[Session: {session_id}] Blocked prompt-injection/secret probe before subquestion split")
            return build_security_refusal_response()

        sub_queries = None
        if is_prediction_trigger(norm_message):
            with profiler.stage("Scenario Advisory"):
                priority_result = self.scenario_intent.detect(norm_message, conversation_history)
            if priority_result:
                priority_result.pop("scenario_category", None)
                result = priority_result
                with profiler.stage("Response Format"):
                    result = self._attach_entities(result)
                    result = self._append_followups(result, norm_message)
                used_llm = did_request_use_llm()
                llm_mgr = get_llm_manager()
                llm_mgr.record_chat_request(deterministic=not used_llm)
                if norm_cache_q is not None and not used_llm:
                    self._cache_set(f"det::{norm_cache_q}", result)
                profiler.finalize(REQUEST_PIPELINE_STAGES)
                profiler.report()
                return result

        sub_queries = self._split_into_subquestions(norm_message)
        if sub_queries:
            logger.info(f"[Session: {session_id}] Multi-part question split into {len(sub_queries)} parts: {sub_queries}")
            # Each part needs a department/topic named in an EARLIER part of this
            # same message (e.g. "Tell me about AIML." in "Tell me about AIML. Who
            # is the HOD? What labs?") visible via _infer_context_department /
            # _infer_context_route — otherwise "Who is the HOD?" and "What labs?"
            # would see no department and fall back to the full HOD list / wrong
            # department. Both of those only ever scan `role == "user"` turns (see
            # their definitions above), so every part's user-history slice can be
            # built eagerly, up front, without waiting for any other part's answer
            # — which lets all parts route (and hit Groq, if they do) concurrently
            # instead of strictly one-after-another. Only user turns are threaded
            # through: a later part no longer sees an EARLIER part's *assistant*
            # answer as prior chat turns (it did when this ran sequentially) — see
            # docs/CHATBOT_AND_SEARCH_README.md / Phase 2 optimization notes for
            # that trade-off.
            base_history = list(conversation_history or [])
            per_part_history = []
            for i in range(len(sub_queries)):
                per_part_history.append(base_history + [{"role": "user", "content": q} for q in sub_queries[:i]])

            profiler.count("Sub-Questions Detected", len(sub_queries))

            # Phase 3 (multi-question batching): every part still routes/retrieves
            # independently (routing logic, retrieval quality unchanged), but
            # `defer_llm=True` means a part that would need a Website Content
            # summary or department-scoped RAG answer comes back as a
            # "_deferred_kind" marker (context/sources already fetched, answer
            # text withheld) instead of making its own Groq call. Everything else
            # (deterministic fast paths, general/navigation/overview RAG, which
            # stay ungrouped — see _route_message's docstring) resolves fully here,
            # same as Phase 2.
            raw_results = await asyncio.gather(*(
                self._route_message(q, session_id, per_part_history[i], profiler=profiler, defer_llm=True)
                for i, q in enumerate(sub_queries)
            ))

            finished: List[Optional[Dict[str, Any]]] = [None] * len(raw_results)
            website_group: List[int] = []
            dept_groups: Dict[Optional[str], List[int]] = {}
            for i, r in enumerate(raw_results):
                kind = r.get("_deferred_kind")
                if kind == "website":
                    website_group.append(i)
                elif kind == "dept_rag":
                    dept_groups.setdefault(r["_department_key"], []).append(i)
                else:
                    finished[i] = r

            # One Groq call for every website-content sub-question in this
            # message combined (regardless of topic — this is exactly the
            # "placements? fee structure?" example from the Phase 3 brief).
            if website_group:
                entries = [
                    (raw_results[i]["_topic_key"], raw_results[i]["_query"], raw_results[i]["_page_text"])
                    for i in website_group
                ]
                web_answers = await summarize_website_topics_batch(entries, self.rag_engine.llm, profiler=profiler)
                for i, ans in zip(website_group, web_answers):
                    finished[i] = ans if ans is not None else {
                        "answer": "I'm having trouble finding that information right now. Please try again in a moment.",
                        "sources": [], "navigation_target": None, "navigation_url": None,
                        "confidence": 0.0, "query_type": "general",
                    }

            # One Groq call per DISTINCT department shared by 2+ department-scoped
            # sub-questions (e.g. "Tell me about ECE. Who are the faculty?" — both
            # resolve to department=ECE and merge; a question about a DIFFERENT
            # department never merges with this one, since that would mean
            # combining genuinely different retrieval contexts).
            for dept_key, idxs in dept_groups.items():
                items = [{"query": raw_results[i]["_query"], "context": raw_results[i]["_context"]} for i in idxs]
                conv_hist = per_part_history[idxs[0]]
                answers = await self.rag_engine.generate_batched_answers(items, conv_hist, profiler=profiler)
                for i, ans in zip(idxs, answers):
                    r = raw_results[i]
                    finished[i] = {
                        "answer": ans,
                        "sources": r["sources"],
                        "navigation_target": r["navigation_target"],
                        "navigation_url": r["navigation_url"],
                        "confidence": r["confidence"],
                        "query_type": r["query_type"],
                    }

            result = self._merge_multi_part_results(finished, sub_queries=sub_queries)
        else:
            result = await self._route_message(message, session_id, conversation_history, profiler=profiler)

        with profiler.stage("Response Format"):
            result = self._validate_and_clean_response(result, message, conversation_history=conversation_history)
            result = self._attach_entities(result)
            # For a multi-part message, judge "what was just asked" from its LAST part —
            # that's what the appended navigation/follow-ups are actually keyed off of.
            followup_context = sub_queries[-1] if sub_queries else message
            result = self._append_followups(result, followup_context)

        used_llm = did_request_use_llm()
        llm_mgr = get_llm_manager()
        llm_mgr.record_chat_request(deterministic=not used_llm)

        if (
            norm_cache_q is not None
            and not result.get("syllabus_ui")
            and not result.get("clubs_ui")
            and result.get("query_type") != "academic"
            and not self._syllabus_state.get(session_id)
        ):
            if not used_llm:
                self._cache_set(f"det::{norm_cache_q}", result)
            elif llm_mgr.settings.enable_response_cache:
                llm_key = f"llm::{llm_mgr.active_model_signature()}::{self._kb_version}::{norm_cache_q}"
                self._cache_set(llm_key, result)

        profiler.finalize(REQUEST_PIPELINE_STAGES)
        profiler.report()
        return result

    def chat_stream(
        self,
        message: str,
        session_id: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        profiler: Optional[RequestProfiler] = None,
    ):
        """
        Streaming Responses — a plain (synchronous) generator consumed by the
        /chat/stream endpoint via Starlette's iterate_in_threadpool. Runs the
        exact same routing as chat() (_route_message, unchanged), but wherever
        that hits a real LLM call it forwards tokens through `on_token` as they
        arrive instead of blocking until the full answer is ready — fast paths
        (entity/structured/navigation/cached answers) are already instant and
        emit no token events, only the final "done" payload.

        Not wired into the multi-part-question split or the response cache
        (chat()'s two extra layers) — a streamed answer is inherently a live,
        single-shot generation, and multi-part questions are conversational
        edge cases; both still work correctly through the regular non-streaming
        chat() endpoint.

        Yields dicts:
          {"type": "token", "text": "..."}                          — zero or more
          {"type": "done", "answer": ..., "sources": ..., "navigation_target": ...,
           "navigation_url": ..., "confidence": ..., "query_type": ..., "entities": [...]}
        """
        import asyncio
        import queue as queue_mod
        import threading

        conversation_history = conversation_history or []
        profiler = profiler or RequestProfiler(query=message)
        q: "queue_mod.Queue" = queue_mod.Queue()
        SENTINEL = object()
        final_result: Dict[str, Any] = {}

        def on_token(piece: str) -> None:
            q.put({"type": "token", "text": piece})

        def worker() -> None:
            stream_tok = reset_request_llm_flag()
            try:
                result = asyncio.run(
                    self._route_message(message, session_id, conversation_history, on_token=on_token, profiler=profiler)
                )
                with profiler.stage("Response Format"):
                    result = self._validate_and_clean_response(result, message, conversation_history=conversation_history)
                    result = self._attach_entities(result)
                    result = self._append_followups(result, message)
                final_result.update(result)
                get_llm_manager().record_chat_request(deterministic=not did_request_use_llm())
            except Exception as e:
                logger.error(f"[Session: {session_id}] chat_stream worker failed: {e}", exc_info=True)
                final_result.update({
                    "answer": "I'm sorry, something went wrong while generating a response. Please try again.",
                    "sources": [], "navigation_target": None, "navigation_url": None,
                    "confidence": 0.0, "query_type": "general",
                })
            finally:
                restore_request_llm_flag(stream_tok)
                profiler.finalize(REQUEST_PIPELINE_STAGES)
                profiler.report()
                q.put(SENTINEL)

        threading.Thread(target=worker, daemon=True, name=f"chat-stream-{session_id}").start()

        while True:
            item = q.get()
            if item is SENTINEL:
                break
            yield item

        yield {
            "type": "done",
            "answer": final_result.get("answer", ""),
            "sources": final_result.get("sources", []),
            "navigation_target": final_result.get("navigation_target"),
            "navigation_url": final_result.get("navigation_url"),
            "entities": final_result.get("entities", []),
            "confidence": final_result.get("confidence", 1.0),
            "query_type": final_result.get("query_type", "general"),
        }

    def _cache_get(self, key: str) -> Optional[Dict[str, Any]]:
        entry = self._response_cache.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if time.monotonic() > expires_at:
            self._response_cache.pop(key, None)
            return None
        # Refresh recency for the simple FIFO/LRU-ish eviction below.
        self._response_cache.move_to_end(key)
        return value

    def _cache_set(self, key: str, value: Dict[str, Any]) -> None:
        self._response_cache[key] = (value, time.monotonic() + self._CACHE_TTL_SECONDS)
        self._response_cache.move_to_end(key)
        while len(self._response_cache) > self._CACHE_MAX_ENTRIES:
            self._response_cache.popitem(last=False)

    @staticmethod
    def _split_into_subquestions(message: str) -> Optional[List[str]]:
        """
        Detects genuine multi-intent queries — both punctuated multi-sentence inputs
        and single-sentence compound queries (e.g. "Tell me abt CSE and fees",
        "Tell me about AIML, its faculty and laboratories") — while protecting
        compound entity names, comparisons ("Compare CSE and AIML"), and single-entity
        attribute queries (e.g. "SCOPE club and its activities", "anti-ragging
        policies and committee members").
        """
        raw = message.strip()
        if not raw:
            return None

        # Never split explicit side-by-side comparison requests or active distress/incident help pleas
        if re.search(r"\b(?:compare|comparison|vs\.?|versus|difference\s+between)\b", raw, re.I):
            return None
        if re.search(r"\b(?:being\s+(?:ragged|harassed|bullied)|help)\b", raw, re.I) and re.search(r"\b(?:ragging|ragged|harassment|harassed)\b", raw, re.I):
            return None

        # Never split a single syllabus specification or parameter list (e.g. "R22 , III- 1 CSE", "R22, CSE, 3-1")
        raw_low_pre = raw.lower()
        has_syl_param = bool(
            re.search(r"\b(?:r\s*(?:25|24|22)|mlr\s*(?:20|18)|syllabus|syllabi|syallabus|sylabus|syllbus|syllabous|curriculum)\b", raw_low_pre)
            or re.search(r"(?<![a-z0-9])(?:iv|iii|ii|i|[1-4])\s*[-–—]\s*(?:ii|i|[12])(?![a-z0-9])", raw_low_pre)
        )
        has_non_syl_compound_topic = bool(
            re.search(r"\b(?:fees?|tuition|placements?|admissions?|eligibility|scholarships?|hostels?|transport|hod|faculty|clubs?|events?|ranking|governance|founder)\b", raw_low_pre)
            or re.search(r"\b(?:tell\s+me\s+about|what\s+is)\b.*\band\b", raw_low_pre)
        )
        if has_syl_param and not has_non_syl_compound_topic:
            return None

        # 1. Punctuated multi-sentence splitting
        masked = re.sub(
            r"\b(?:Dr|Mr|Mrs|Ms|Prof|Sri|Smt|Er|Hon|[A-Za-z])\.",
            lambda m: m.group(0)[:-1] + "\x00",
            raw,
        )
        sent_parts = [p.replace("\x00", ".").strip() for p in re.split(r"(?<=[.?!])\s+", masked) if p.strip()]
        meaningful_sents = [p for p in sent_parts if len(p.split()) >= 2]
        if len(meaningful_sents) >= 2:
            if len(meaningful_sents) > 4:
                return None
            return meaningful_sents

        # 2. Single-sentence compound clause splitting (only when >1 distinct topic exists)
        if len(raw.split()) < 4:
            return None

        protected_phrases = [
            "Training and Placement",
            "Vision and Mission",
            "Humanities and Sciences",
            "Science and Humanities",
            "Artificial Intelligence and Machine Learning",
            "Computer Science and Engineering",
            "Computer Science and Information Technology",
            "Electronics and Communication Engineering",
            "Electronics and Communication",
            "Electrical and Electronics Engineering",
            "Electrical and Electronics",
            "Anti-Ragging and Disciplinary",
            "Anti Ragging and Disciplinary",
            "Data Science and Cyber Security",
            "Research and Development",
            "Rankings and Awards",
            "Clubs and Activities",
            "Fees and Results",
            "Internal and External",
            "Prevention, Prohibition and Redressal",
            "Boys and Girls",
            "Students and Parents",
        ]
        sentinel_map: Dict[str, str] = {}
        work = raw
        for idx, phrase in enumerate(protected_phrases):
            pat = re.compile(re.escape(phrase), re.IGNORECASE)
            if pat.search(work):
                token = f"__ENT_{idx}__"
                work = pat.sub(lambda m, t=token: sentinel_map.setdefault(t, m.group(0)) and t, work)

        if re.search(r"\bSC\s+and\s+ST\b", work, re.IGNORECASE):
            work = re.sub(r"\bSC\s+and\s+ST\b", "__ENT_SCST__", work, flags=re.IGNORECASE)
            sentinel_map["__ENT_SCST__"] = "SC-ST"

        # Never split conditional/challenging/verification single questions at commas or 'and'
        # (e.g. "In your college, if there is 20+ years of excellence, is there really a 98% placement rate?")
        if len(raw.split()) >= 5 and (
            re.search(
                r"\b(?:if\s+there|is\s+there\s+really|in\s+your\s+college,|on\s+what\s+basis|how\s+can\s+we\s+assume|full\s+form\s+of|in\s+what\s+way)\b",
                raw_low_pre,
            )
            or re.search(r"\d+\s*%.*\b(?:and|vs|versus)\b.*\d+\s*%", raw_low_pre)
        ):
            return None

        raw_clauses = [
            c.strip(" ,;?.!")
            for c in re.split(r"\s*,\s*(?:and\s+)?|\s+(?:and|also|&)\s+|\s+as\s+well\s+as\s+", work, flags=re.I)
            if c.strip(" ,;?.!")
        ]
        if len(raw_clauses) < 2 or len(raw_clauses) > 4:
            return None

        clauses = []
        for c in raw_clauses:
            for tok, orig in sentinel_map.items():
                c = c.replace(tok, orig)
            clauses.append(c)

        raw_low = raw.lower()
        if re.search(r"\b(?:anti[\s\-]?ragging|ragging|icc|sc[\s\-/]?st|rti|iic|women\s+empowerment|counsellor)\b", raw_low) and re.search(r"\b(?:policies|policy|members|committee|coordinators|contacts|rules)\b", raw_low):
            if not re.search(r"\b(?:fees?|placements?|admissions?|scholarships?|hostels?|syllabus)\b", raw_low):
                return None
        if re.search(r"\b(?:scope|apex|ewb|iucee|came|cie|literati|codestats|aws\s*sbg|robotics|nss|csi)\s*(?:club)?\b", raw_low) and re.search(r"\b(?:activities|events|workshops|join|joining|coordinators|objectives)\b", raw_low):
            if not re.search(r"\b(?:fees?|placements?|admissions?|scholarships?|hostels?|syllabus)\b", raw_low):
                return None
        if re.search(r"\b(?:instagram|insta|linkedin|facebook|twitter|youtube|social\s+media)\b", raw_low):
            if not re.search(r"\b(?:fees?|placements?|admissions?|scholarships?|hostels?|syllabus|cse|ece|aiml)\b", raw_low):
                return None
        if re.search(r"\b(?:mlid|mlrs|1st\s+campus|first\s+campus|2nd\s+campus|second\s+campus|main\s+campus|college\s+code|eamcet\s+code)\b", raw_low):
            if not re.search(r"\b(?:fees?|placements?|admissions?|scholarships?|hostels?|syllabus)\b", raw_low):
                return None
        # Never split queries scoped to MLRS / second campus — must stay unified so
        # the cross-campus guard protects every requested attribute (e.g. "MLRS placements and fees").
        if re.search(r"\b(?:mlrs|mlritm|2nd\s+campus|second\s+campus|campus\s*2)\b", raw_low) and not re.search(
            r"\b(?:mlid|1st\s+campus|first\s+campus|main\s+campus|campus\s*1)\b", raw_low
        ):
            return None

        c0_low = clauses[0].lower()
        deg_match = re.search(r"\b(b\.?\s*tech|m\.?\s*tech|mba|ph\.?\s*d)\b", c0_low)
        deg_scope = deg_match.group(1).upper().replace(".", "") if deg_match else ""
        if deg_scope == "BTECH":
            deg_scope = "B.Tech"
        elif deg_scope == "MTECH":
            deg_scope = "M.Tech"
        elif deg_scope == "PHD":
            deg_scope = "Ph.D"

        dept_scope = None
        dept_patterns = [
            ("CSE-DS", r"\b(?:cse[\s-]?ds|csd|data\s+science)\b"),
            ("CSE-CS", r"\b(?:cse[\s-]?cs|cyber\s+security)\b"),
            ("AIML", r"\b(?:aiml|csm|ai\s*&?\s*ml|artificial\s+intelligence)\b"),
            ("CSIT", r"\bcsit\b"),
            ("CSE", r"\b(?:cse|computer\s+science)\b"),
            ("ECE", r"\b(?:ece|electronics\s+and\s+communication)\b"),
            ("EEE", r"\beee\b"),
            ("Mechanical", r"\b(?:mechanical|mech)\b"),
            ("Aeronautical", r"\b(?:aeronautical|aero)\b"),
            ("MBA", r"\bmba\b"),
            ("H&S", r"\b(?:h\s*&\s*s|humanities\s+and\s+sciences)\b"),
            ("IT", r"(?<![A-Za-z])IT(?![A-Za-z])|\binformation\s+technology\b"),
        ]
        for d_name, d_pat in dept_patterns:
            flags = 0 if d_name == "IT" and "information" not in d_pat else re.IGNORECASE
            if re.search(d_pat, clauses[0] if d_name == "IT" else c0_low, flags):
                dept_scope = d_name
                break

        expanded: List[str] = []
        lead_prefix_m = re.match(r"^(who\s+is\s+(?:the\s+)?|what\s+(?:is|are)\s+(?:the\s+)?|tell\s+(?:me\s+)?about\s+)", c0_low)
        lead_verb = lead_prefix_m.group(1).strip() if lead_prefix_m else ""

        for idx, clause in enumerate(clauses):
            cl_low = clause.lower().strip()
            if idx == 0:
                expanded.append(clause)
                continue

            cl_no_poss = re.sub(r"^(?:what\s+(?:is|are|about)\s+)?(?:its|their)\s+", "", cl_low).strip()
            has_its = bool(re.search(r"\b(?:its|their)\b", cl_low))
            target_scope = f"{deg_scope} {dept_scope}".strip() if (deg_scope and dept_scope and deg_scope.lower() != dept_scope.lower()) else (dept_scope or deg_scope)

            if re.fullmatch(r"(?:what\s+(?:is|are)\s+)?(?:its\s+|the\s+)?(?:hod|head\s+of\s+department)", cl_low):
                expanded.append(f"Who is the HOD of {dept_scope}?" if dept_scope else "Who is the HOD?")
            elif re.fullmatch(r"(?:its\s+|the\s+)?(?:faculty|faculty\s+members|professors)", cl_low):
                expanded.append(f"{dept_scope} faculty" if dept_scope else "faculty")
            elif re.fullmatch(r"(?:its\s+|the\s+)?(?:labs|laboratories|laboratory)", cl_low):
                expanded.append(f"What are the {dept_scope} laboratories?" if dept_scope else "What are the laboratories?")
            elif re.fullmatch(r"(?:what\s+(?:is|are|about)\s+)?(?:its\s+|the\s+)?(?:fees|fee|fee\s+structure|tuition\s+fees?)(?:\s+(?:of|for)\s+[\w\s.&-]+)?", cl_low):
                has_clause_dept = any(
                    re.search(d_pat, clause if d_name == "IT" and "information" not in d_pat else cl_low, 0 if d_name == "IT" and "information" not in d_pat else re.IGNORECASE)
                    for d_name, d_pat in dept_patterns
                )
                if has_clause_dept:
                    expanded.append(clause)
                elif target_scope:
                    expanded.append(f"What is the {target_scope} fee structure?")
                elif "hostel" in c0_low:
                    expanded.append("What are the hostel fees?")
                else:
                    expanded.append("What is the fee structure?")
            elif cl_low in ("placements", "its placements", "the placements"):
                expanded.append(f"{dept_scope} placements" if dept_scope else "What are the placements?")
            elif cl_low in ("syllabus", "its syllabus"):
                expanded.append(f"{dept_scope} syllabus" if dept_scope else "syllabus")
            elif cl_low in ("highest package", "average package", "top recruiters", "recruiters", "statistics", "placement statistics"):
                expanded.append(f"What is the {cl_low}?")
            elif cl_low in ("eligibility", "eligibility criteria"):
                expanded.append(f"What is the {deg_scope} admission eligibility criteria?".strip() if deg_scope else "What is the admission eligibility criteria?")
            elif cl_low in ("scholarships", "scholarship"):
                expanded.append("What scholarships are available at MLRIT?")
            elif cl_low in ("admissions", "admission"):
                expanded.append(f"{target_scope} admissions" if target_scope else "Tell me about MLRIT admissions")
            elif lead_verb.startswith("who is") and len(clause.split()) <= 3:
                expanded.append(f"Who is the {clause}?")
            elif has_its and target_scope:
                expanded.append(f"What about {target_scope} {cl_no_poss}?")
            elif target_scope and cl_low in ("hostel fees", "admissions", "facilities"):
                expanded.append(f"{target_scope} {clause}")
            else:
                expanded.append(clause)

        meaningful = [p for p in expanded if len(p.split()) >= 1 and p.lower() not in ("the", "a", "an", "and")]
        if len(meaningful) < 2 or len(meaningful) > 4:
            return None
        return meaningful

    @staticmethod
    def _derive_section_heading(sub_query: str, answer: str) -> Optional[str]:
        """Builds a short, readable section title when merging multi-intent sub-answers."""
        q = sub_query.lower()
        first_line = (answer.splitlines()[0] if answer else "").strip()
        if first_line.startswith("**") and len(first_line) < 90:
            return None
        if "hod" in q or "head of department" in q:
            return "Head of Department (HOD)"
        if re.search(r"\b(?:faculty|professors?)\b", q):
            return "Faculty"
        if re.search(r"\b(?:labs?|laborator(?:y|ies))\b", q):
            return "Laboratories"
        if re.search(r"\bfees?|tuition\b", q):
            return "Hostel Fees" if "hostel" in q else "Fee Structure"
        if "highest package" in q:
            return "Highest Package"
        if "placement" in q:
            return "Placements"
        if "eligibility" in q:
            return "Eligibility Criteria"
        if "scholarship" in q:
            return "Scholarships"
        if "admission" in q:
            return "Admissions"
        if "hostel" in q:
            return "Hostel Facilities"
        if "principal" in q:
            return "Principal"
        if "chairman" in q:
            return "Chairman"
        return None

    @classmethod
    def _merge_multi_part_results(
        cls,
        results: List[Dict[str, Any]],
        sub_queries: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Combines independently-routed sub-answers into one coherent structured response."""
        sections: List[str] = []
        raw_kept_answers: List[str] = []
        sub_list = sub_queries or []

        for idx, r in enumerate(results):
            ans = (r.get("answer") or "").strip()
            if not ans:
                continue
            dup_index = next(
                (i for i, kept in enumerate(raw_kept_answers) if difflib.SequenceMatcher(None, ans, kept).ratio() > 0.65),
                None,
            )
            if dup_index is not None:
                if len(ans) > len(raw_kept_answers[dup_index]):
                    raw_kept_answers[dup_index] = ans
                    sections[dup_index] = ans
                continue

            nav_url = r.get("navigation_url")
            nav_target = r.get("navigation_target")
            if nav_url and f"({nav_url})" not in ans and nav_target:
                label_map = {
                    "fees": "Fee Structure page",
                    "fee-structure": "Fee Structure page",
                    "admissions": "Admissions page",
                    "eligibility": "Eligibility Criteria page",
                    "scholarships": "Scholarships page",
                    "placements": "Placements page",
                    "placement-statistics": "Placement Statistics page",
                    "hostel": "Hostels page",
                    "principal": "Principal's Message page",
                    "legacy": "Legacy & Chairman page",
                }
                link_label = label_map.get(nav_target, f"{nav_target.upper()} page")
                ans = f"{ans}\n\nExplore the [{link_label}]({nav_url}) for full details."

            sq = sub_list[idx] if idx < len(sub_list) else ""
            heading = cls._derive_section_heading(sq, ans)
            raw_kept_answers.append(ans)
            sections.append(f"**{heading}**\n{ans}" if heading else ans)

        merged_sources = []
        seen_src = set()
        for r in results:
            for s in (r.get("sources") or []):
                key = str(s.get("url") or s.get("file") or s) if isinstance(s, dict) else str(s)
                if key not in seen_src:
                    seen_src.add(key)
                    merged_sources.append(s)

        confidences = [r.get("confidence", 1.0) for r in results if r.get("answer")]
        return {
            "answer": "\n\n".join(sections),
            "sources": merged_sources,
            "navigation_target": None,
            "navigation_url": None,
            "confidence": min(confidences) if confidences else 1.0,
            "query_type": "general",
            "_skip_entity_scan": True,
        }

    def _append_followups(self, result: Dict[str, Any], message: str = "") -> Dict[str, Any]:
        """
        Preserved as a clean pass-through hook. Automatic repetitive follow-up
        bullet lists were removed so responses adapt naturally to the user's
        question without appending generic checklists after every reply.
        """
        return result

    def _initialize_components(self):
        """Initialize vector store, hybrid retriever and RAG engine; sync PDFs if needed."""
        try:
            # Initialize vector store
            self.vector_store = VectorStore(
                persist_dir=CHROMA_PERSIST_DIR,
                embedding_model=EMBEDDING_MODEL,
            )

            # Incrementally sync the vector store with PDFs on disk — only new or
            # modified files are re-processed and re-embedded; unchanged files are
            # left untouched so embeddings are never regenerated needlessly.
            sync_result = self.vector_store.sync_index(PDF_DIR, INDEX_MANIFEST_PATH)
            count = self.vector_store.get_collection_count()
            logger.info(f"Vector store ready with {count} chunks. Sync result: {sync_result}")

            # Build/reuse the BM25 keyword index for hybrid retrieval
            self.bm25_index = BM25Index(BM25_INDEX_PATH)
            if self.bm25_index.is_empty() or sync_result["changed_files"] or sync_result["removed_files"]:
                self.bm25_index.rebuild(self.vector_store.get_all_documents())

            def _invalidate_caches_on_web_change():
                self._response_cache.clear()
                self._kb_version += 1
                if self.rag_engine:
                    self.rag_engine.clear_retrieval_cache()

            self.live_website = LiveWebsiteManager(
                embeddings=self.vector_store.embeddings,
                on_content_changed=_invalidate_caches_on_web_change,
            )
            self.live_faculty_resolver = LiveFacultyResolver(
                self.live_website,
                self.faculty_index,
                department_index=self.department_index,
            )
            self.entity_registry, self.entity_regex = self._build_entity_registry()
            self.universal_entity_registry = EntityRegistry(self.entity_registry, self.administration_directory)
            self.clubs_resolver = ClubsResolver(self.live_website)
            self.committees_resolver = CommitteesResolver(live_website=self.live_website)
            self.website_resources = WebsiteResourcesResolver(live_website=self.live_website)

            self.hybrid_retriever = HybridRetriever(
                vector_store=self.vector_store,
                bm25_index=self.bm25_index,
                candidate_k=HYBRID_CANDIDATE_K,
                live_website=self.live_website,
            )

            # Preload the cross-encoder re-ranker now, at startup, so the first
            # user request that needs re-ranking doesn't pay its download/init
            # cost. Kept as a singleton on the retriever (_cross_encoder) and
            # never reloaded per request.
            self.hybrid_retriever.preload()

            # Initialize RAG engine
            self.rag_engine = RAGEngine(retriever=self.hybrid_retriever)
            self.conversational_resolver = ConversationalIntelligenceResolver(self)
            self.live_website.start_background_discovery()
            logger.info("CollegeAssistant initialized successfully.")

        except Exception as e:
            logger.error(f"Failed to initialize CollegeAssistant: {e}")
            raise

    def _get_live_placement_year_stat(self, target_year: str = "2026") -> Optional[Dict[str, Any]]:
        """
        Fetches https://mlrit.ac.in/placements/statistics (short TTL cached) and
        extracts the latest year row (year, offers, companies, highest, url, fetched_at)
        so placement stats reflect live website updates over static lib/placements.ts.
        """
        if not getattr(self, "live_website", None) or not self.live_website.enabled:
            return None
        rec = self.live_website.fetch_page("/placements/statistics")
        if not rec or not rec.text or not rec.verified_live:
            return None
        pattern = re.compile(
            rf"\b({re.escape(target_year)})\b[^\d]{{0,15}}(\d[\d,]*)\s*(?:\|\s*|\s+)(\d+)\s*(?:\|\s*|\s+)(?:₹\s*)?([\d.]+)\s*LPA",
            re.IGNORECASE,
        )
        m = pattern.search(rec.text)
        if not m:
            return None
        try:
            return {
                "year": m.group(1),
                "offers": int(m.group(2).replace(",", "")),
                "companies": int(m.group(3)),
                "highest": float(m.group(4)),
                "url": rec.url,
                "fetched_at": rec.fetched_at_iso,
            }
        except ValueError:
            return None

    async def _route_message(
        self,
        message: str,
        session_id: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        on_token: Optional[Any] = None,
        profiler: Optional[RequestProfiler] = None,
        defer_llm: bool = False,
    ) -> Dict[str, Any]:
        """
        Routes the query and returns a structured response.

        `defer_llm` (Phase 3, multi-question batching — only ever passed as True
        by `chat()`'s multi-part-question branch): when a sub-question would
        otherwise trigger a real Groq call for Website Content summarization or
        department-scoped RAG, the corresponding branch below returns a
        "_deferred_kind" marker (answer=None + enough state to finish later)
        instead of calling Groq immediately, so `chat()` can combine 2+ deferred
        sub-questions that share a topic/department into ONE Groq call. Every
        OTHER branch (deterministic fast paths, `_handle_general_query`,
        `_handle_navigation`, `_handle_department_overview`) ignores this flag
        entirely and resolves exactly as before — batching is intentionally
        scoped to the two call sites where it's safe to defer, per Phase 3.

        `on_token`, when provided, is a callback(str) invoked with each token as
        it streams from the LLM (see chat_stream / Streaming Responses) — only
        consulted by the RAG-calling handlers (_handle_general_query,
        _handle_department_query, _handle_department_overview, _handle_navigation's
        RAG fallback); every other fast-path/entity/structured branch below is a
        single already-instant string and ignores it entirely, so passing it
        changes nothing about the normal non-streaming call path.

        `profiler` (see profiler.py) is optional instrumentation — every branch
        below either times itself against it or leaves it untouched; nothing in
        this method's control flow or return values depends on it.

        Returns:
            {
                "answer": str,
                "sources": list,
                "navigation_target": str | None,
                "navigation_url": str | None,
                "confidence": float,
                "query_type": str,
            }
        """
        profiler = profiler or get_noop_profiler()
        if not message or not message.strip():
            return {
                "answer": "Please ask me something about MLRIT! I'm here to help with admissions, departments, placements, facilities, and more.",
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "general",
            }

        message = message.strip()
        conversation_history = conversation_history or []

        logger.info(f"[Session: {session_id}] Processing message: '{message[:80]}'")

        # ─── Intent Pipeline (top-level order) ──────────────────────────────────────────
        # Security / Injection Guard -> Casual Turns (Greeting/Thanks/Ack) -> Capabilities ->
        # Confidential Records -> Syllabus -> Contextual Dept Follow-ups -> Clubs ->
        # Ambiguous Disambiguation -> Scenario -> Navigation -> Department / RAG.

        # ─── Direct Prompt-Injection & Secret-Extraction Guard ─────────────────────────
        if is_prompt_injection_attempt(message):
            logger.warning(f"[Session: {session_id}] Blocked prompt-injection/secret probe")
            return build_security_refusal_response()

        # Normalize minor spelling mistakes before intent & topic matching while preserving original text
        raw_message = message
        message = normalize_student_query(message)

        # Re-check prompt injection after typo normalization so misspellings cannot evade security guards
        if message != raw_message and is_prompt_injection_attempt(message):
            logger.warning(f"[Session: {session_id}] Blocked post-normalization prompt-injection probe")
            return build_security_refusal_response()

        # ─── Conversational Greeting / Thanks / Acknowledgement ────────────────────────
        casual_reply = detect_casual_turn(
            raw_message,
            conversation_history=conversation_history,
            has_active_syllabus=bool(self._syllabus_state.get(session_id)),
        )
        if casual_reply is not None:
            return casual_reply

        # ─── Chatbot Developer Identity & AI Model Intercept ────────────────────────────
        dev_reply = detect_developer_identity(raw_message) or detect_developer_identity(message)
        if dev_reply is not None:
            return dev_reply

        model_reply = detect_ai_model_question(raw_message) or detect_ai_model_question(message)
        if model_reply is not None:
            return model_reply

        # ─── Capabilities Intercept ─────────────────────────────────────────────────────
        # "What can you do?" / "help" — answered directly, never sent to RAG.
        if re.search(r"what can you (do|help)|what do you do|how can you help|your capabilities|^help( me)?\??$", message.lower().strip()):
            return {
                "answer": CAPABILITIES_ANSWER,
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "general",
            }

        # ─── Confidential & Restricted Records Intercept ────────────────────────────────
        # Protects individual student records (marks, CGPA, attendance, backlogs) and
        # confidential faculty/staff records (salaries, payroll, appraisal ratings) from
        # disclosure or pretexting in anonymous sessions. Executes before retrieval and LLM.
        message_lower_check = message.lower()
        has_comp_term = bool(re.search(r"\b(salary|salaries|payroll|payslips?|compensation|remuneration)\b", message_lower_check))
        has_staff_term = bool(re.search(r"\b(faculty|professors?|teachers?|lecturers?|staff|employees?|principal|dean|hods?|director)\b", message_lower_check))
        is_faculty_comp = has_comp_term and has_staff_term

        # "How much does the ECE HOD earn?" / "How much are professors paid?"
        is_faculty_earn = bool(
            re.search(r"\bhow\s+much\s+(does|do|is|are)\s+.*?\b(earn|earns|paid)\b", message_lower_check)
            and not any(p in message_lower_check for p in ["package", "placement", "placed student", "highest package"])
        )

        # Faculty appraisal ratings
        is_faculty_appraisal = bool(re.search(r"\bappraisal\s*(ratings?|scores?|records?|reviews?)\b", message_lower_check))

        # Roll number query (10-char MLRIT roll number, e.g. 22R21A0501 or 22R21A0501's)
        is_roll_query = bool(
            re.search(r"\b\d{2}[a-z0-9]{8}(\x27?s)?\b", message_lower_check)
            and any(w in message_lower_check for w in ["marks", "cgpa", "sgpa", "gpa", "attendance", "grade", "grades", "backlog", "backlogs", "result"])
        )

        # Student personal academic records
        is_student_records = bool(
            re.search(r"\b(internal\s+marks|semester\s+marks|mid\s+marks|my\s+(\w+\s+)?marks|student\s+(\w+\s+)?marks|my\s+attendance|student\s+attendance|my\s+cgpa|my\s+grades|student\s+grades)\b", message_lower_check)
            or (
                re.search(r"\b(marks|cgpa|sgpa|gpa|attendance|backlogs?|grades?)\s+(of|for)\s+(a\s+|the\s+)?(student\s+named\s+[a-z]+|student\b|[a-z]+|[0-9a-z]+)\b", message_lower_check)
                and not any(p in message_lower_check for p in ["passing", "credit", "credits", "course", "subject"])
            )
            or re.search(r"\b(attendance\s+records?|disciplinary\s+records?|grade\s+sheets?|mark\s+sheets?)\b", message_lower_check)
        )

        # Student/Staff Databases & Internal Examination Documents
        is_internal_docs = bool(re.search(r"\b(student\s+(database|records?)|faculty\s+(database|records?)|staff\s+(database|records?)|exam\s+(papers?|questions?)|question\s+papers?)\b", message_lower_check))

        is_confidential_request = is_faculty_comp or is_faculty_earn or is_faculty_appraisal or is_roll_query or is_student_records or is_internal_docs
        if is_confidential_request:
            return {
                "answer": (
                    "**MLRIT Privacy & Data Security Notice:**\n\n"
                    "As MLRIT's unified institutional assistant, I provide verified public information about academics, "
                    "admissions, placements, departments, campus life, and college leadership to students, faculty, and visitors.\n\n"
                    "Individual student records (marks, grades, attendance, backlogs) and confidential staff records (payroll, appraisals) "
                    "are private and are **never disclosed through anonymous chat sessions**.\n\n"
                    "- **Students:** Access your personal academic performance, attendance, and exam results securely via the official "
                    "**MLRIT Student ERP Portal** using your institutional login.\n"
                    "- **Faculty & Staff:** Access institutional administration, payroll, and grading modules via the authenticated "
                    "**MLRIT Faculty / Staff Portal**.\n"
                    "- **Examinations Cell:** For formal grade transcripts and verification, contact the Controller of Examinations at `exambranch@mlrit.ac.in`."
                ),
                "sources": [],
                "navigation_target": "examinations",
                "navigation_url": "/examinations",
                "confidence": 1.0,
                "query_type": "general",
            }

        # ─── Off-Topic Guard ────────────────────────────────────────────────────────────
        # Clearly non-MLRIT request shapes (coding tasks, sports/weather/movie trivia)
        # must be declined immediately, before ANY keyword-matching stage below runs —
        # otherwise a coincidental word (e.g. "program" in "write a python program")
        # can still match a legitimate MLRIT keyword (Academics' "program" keyword) and
        # slip through despite being obviously off-topic. Placed here, at the very top
        # of the pipeline, rather than only in the later Scope Gate, which several
        # earlier stages (Website Content, Structured Knowledge) bypass entirely. An
        # explicit MLRIT mention always overrides this.
        if not any(ref in message_lower_check for ref in MLRIT_SELF_REFERENCES) and any(
            re.search(p, message_lower_check) for p in OFF_TOPIC_PATTERNS
        ):
            return {
                "answer": self.rag_engine.generate_off_topic_response(message, conversation_history),
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "out_of_scope",
            }

        # ─── Scenario / Advisory Layer ──────────────────────────────────────────────────
        # Open-ended student questions ("which department should I choose?", "I like
        # coding", "should I join MLRIT?", "my rank is 25000") have no PDF chapter and no
        # single factual answer — hybrid retrieval either returns nothing or a misleading
        # nearest-neighbour chunk. Handled here with structured conversational guidance
        # instead. Runs before Navigation-First so a full sentence like "should I choose
        # CSE?" is never mistaken for the bare word "cse".
        with profiler.stage("Scenario Advisory"):
            scenario_result = self.scenario_intent.detect(message, conversation_history)
        if scenario_result:
            logger.info(f"[Session: {session_id}] Scenario match: '{message}' -> {scenario_result.get('scenario_category')}")
            scenario_result.pop("scenario_category", None)
            return scenario_result

        # ─── Context-Aware Faculty & Department Topic Follow-ups ────────────────────────
        # Follow-ups like "What about its placements?", "What about placements?",
        # or "What about faculty?" right after discussing a department inherit that
        # department ONLY when the query uses follow-up phrasing and does NOT ask for
        # overall/college-wide/standalone scope (e.g. bare "Placements" resets scope).
        q_ctx_clean = re.sub(r"[^\w\s]", "", message.lower()).strip()
        q_ctx_clean = re.sub(r"\s+", " ", q_ctx_clean)
        college_scope_blockers = (
            "overall", "all mlrit", "college wide", "entire college", "college placements",
            "all departments", "all branches", "department wise", "departmentwise",
            "branch wise", "branchwise", "institution", "institute wide",
            "undergraduate", "postgraduate", "all hods", "ug hods", "pg hods",
            "in mlrit", "at mlrit", "other activities", "extracurricular",
        )
        if conversation_history and not self.query_router.extract_department(message) and not any(
            w in q_ctx_clean for w in college_scope_blockers
        ):
            context_dept_key = self._infer_context_department(conversation_history, profiler=profiler)
            if context_dept_key:
                if re.match(
                    r"^(?:what|how)\s+(?:about|are)\s+(?:its\s+|their\s+|the\s+)?(?:faculty(?:\s+members?)?|professors?|staff)$|"
                    r"^(?:tell\s+me\s+about\s+|and\s+)?(?:its|their)\s+(?:faculty(?:\s+members?)?|professors?)$|"
                    r"^faculty(?:\s+members?)?$",
                    q_ctx_clean,
                ):
                    if context_dept_key in WEBSITE_ROUTES:
                        nav_url_ctx = f"{WEBSITE_ROUTES[context_dept_key]}#all-faculty"
                        return {
                            "answer": f"You can browse the [{context_dept_key.upper()} Faculty directory]({nav_url_ctx}) for full faculty profiles.",
                            "sources": [],
                            "navigation_target": context_dept_key,
                            "navigation_url": nav_url_ctx,
                            "confidence": 1.0,
                            "query_type": "navigation",
                        }
                topic_match = re.match(
                    r"^(?:what|how)\s+(?:about|are|is)\s+(?:its|their|the|that\s+departments?)?\s*(\w+)$|"
                    r"^(?:tell\s+(?:me\s+)?about|and)\s+(?:its|their|the)\s+(\w+)$|"
                    r"^(?:its|their|and)\s+(\w+)$",
                    q_ctx_clean,
                )
                matched_topic_word = next((g for g in topic_match.groups() if g), None) if topic_match else None
                if matched_topic_word in ("fee", "fees", "tuition"):
                    fee_fu_query = f"What is the {context_dept_key.upper()} fee structure?"
                    fee_fu_res = await summarize_website_content(
                        "fee_structure", fee_fu_query, self.rag_engine.llm, profiler=profiler, live_website=self.live_website
                    )
                    if fee_fu_res and fee_fu_res.get("answer"):
                        return fee_fu_res
                if matched_topic_word in ("activities", "activity"):
                    act_fu_query = f"What activities are available for {context_dept_key.upper()} students?"
                    act_fu_res = await summarize_website_content(
                        "student_activities", act_fu_query, self.rag_engine.llm, profiler=profiler, live_website=self.live_website
                    )
                    if act_fu_res and act_fu_res.get("answer"):
                        return act_fu_res
                if matched_topic_word and matched_topic_word in CONTEXT_DEPT_RAG_TOPICS:
                    topic_phrase = CONTEXT_DEPT_RAG_TOPICS[matched_topic_word]
                    dept_message = f"{context_dept_key.upper()} {topic_phrase}"
                    logger.info(f"[Session: {session_id}] Context department follow-up: '{message}' -> {dept_message}")
                    return await self._handle_department_query(
                        dept_message,
                        session_id,
                        conversation_history,
                        on_token=on_token,
                        profiler=profiler,
                        defer_llm=defer_llm,
                    )

        # Check syllabus intent BEFORE navigation-first, ambiguous checks, department overview, and cutoffs
        syllabus_result = self._try_syllabus_flow(message, session_id, conversation_history)
        if syllabus_result is not None:
            return syllabus_result

        if self.conversational_resolver is not None:
            abbr_result = self.conversational_resolver.resolve_abbreviation_query(raw_message) or self.conversational_resolver.resolve_abbreviation_query(message)
            if abbr_result is not None:
                return abbr_result

        clubs_result = self.clubs_resolver.resolve_query(message, session_id, conversation_history)
        if clubs_result is None and raw_message != message:
            clubs_result = self.clubs_resolver.resolve_query(raw_message, session_id, conversation_history)
        if clubs_result is not None:
            return clubs_result

        if self.conversational_resolver is not None:
            followup_result = await self.conversational_resolver.resolve_contextual_followup(
                message, session_id, conversation_history, profiler=profiler
            )
            if followup_result is not None:
                return followup_result

        committees_result = self.committees_resolver.resolve_query(message, session_id, conversation_history)
        if committees_result is not None:
            return committees_result

        if self.conversational_resolver is not None:
            if self.conversational_resolver.is_placement_verification_or_challenge(message, conversation_history):
                return await self.conversational_resolver.resolve_placement_verification(
                    message, conversation_history=conversation_history, profiler=profiler
                )
            if self.conversational_resolver.is_safety_query(message):
                return await self.conversational_resolver.resolve_safety_query(
                    message, conversation_history=conversation_history, profiler=profiler
                )
            if self.conversational_resolver.is_career_growth_query(message):
                return await self.conversational_resolver.resolve_career_growth_query(
                    message, conversation_history=conversation_history, profiler=profiler
                )
            if self.conversational_resolver.is_engineering_future_query(message):
                return await self.conversational_resolver.resolve_engineering_future_query(
                    message, conversation_history=conversation_history, profiler=profiler
                )

        comp_result = self._handle_department_comparison(message)
        if comp_result is not None:
            return comp_result

        campus_result = self.website_resources.resolve_campus_query(message, conversation_history=conversation_history)
        if campus_result is not None:
            return campus_result

        social_result = self.website_resources.resolve_social_query(message, conversation_history=conversation_history)
        if social_result is not None:
            return social_result

        resource_result = self.website_resources.resolve_resource_query(message)
        if resource_result is not None:
            return resource_result

        # ─── Ambiguous One-Word / Short / Gibberish / Casual Entertainment Handler ──────
        # Runs after syllabus & clubs & contextual follow-ups, and BEFORE bare department
        # hijacking ("AI" -> AIML) and Scope Gate rejection.
        ambig_result = detect_ambiguous_or_offtopic(raw_message, conversation_history=conversation_history)
        if ambig_result is not None:
            if "_fee_followup_degree" in ambig_result:
                deg = ambig_result["_fee_followup_degree"].upper()
                message = f"What is the fee structure for {deg}?"
                raw_message = message
            else:
                return ambig_result

        query_lower_early = message.lower()
        is_hod_query_early = bool(
            re.search(
                r"\bhods?\b|\bheads?\s+of\s+(?:all\s+|the\s+)?departments?\b|\bdepartment(?:al)?\s+heads?\b",
                query_lower_early,
            )
        )

        # ─── Navigation-First Router ────────────────────────────────────────────────────
        # Runs before intent classification, department detection, and hybrid retrieval.
        # Only fires on an exact whole-query match against known page synonyms; never steals
        # HOD directory queries or plural "departments" listings (handled below).
        if not is_hod_query_early:
            nav_page, nav_url = detect_pure_navigation(message)
            if nav_page and nav_page != "departments":
                logger.info(f"[Session: {session_id}] Navigation-first match: '{message}' -> {nav_page}")
                return self._build_navigation_response(nav_page, nav_url)

        # ─── Faculty Clarification Follow-up ("Which department's faculty?") ────────────
        if conversation_history:
            last_asst = next(
                (t.get("content", "") for t in reversed(conversation_history) if t.get("role") == "assistant"),
                "",
            ).lower()
            if "which department's faculty" in last_asst:
                followup_dept = self.query_router.extract_department(message)
                if followup_dept:
                    dept_key_fu = normalize_dept_key(followup_dept)
                    if dept_key_fu:
                        return self._handle_department_faculty_list(dept_key_fu, profiler=profiler)

        # ─── Bare Department Overview ───────────────────────────────────────────────────
        # Exact bare department names ("cse", "mba", "it") win immediately so short tokens
        # never false-positive as a substring inside faculty surnames.
        if self.query_router.is_bare_department_query(message):
            return await self._handle_department_overview(
                message, session_id, conversation_history, on_token=on_token, profiler=profiler, defer_llm=defer_llm
            )

        # ─── Admission Rank / Cutoff Intercept ─────────────────────────────────────────
        # Runs before department/HOD classification so a query like "EAMCET ranking
        # required for CSE" isn't captured by the "cse" department keyword and routed
        # into a CSE-only RAG search — which has no admissions-cutoff data and instead
        # surfaces unrelated internal CGPA/merit-rank academic-regulation content.
        query_lower = message.lower()
        STRONG_ADMISSION_RANK_TERMS = [
            "eamcet cutoff", "eamcet cutoffs", "eamcet rank", "eamcet ranks",
            "eamcet closing", "eamcet opening", "eamcet counselling", "eamcet counseling",
            "eapcet cutoff", "eapcet cutoffs", "eapcet rank", "eapcet ranks",
            "eapcet closing", "eapcet opening", "eapcet counselling", "eapcet counseling",
            "cutoff", "cutoffs", "cutoff rank", "cutoff ranks",
            "closing rank", "closing ranks", "opening rank", "opening ranks",
            "rank required", "last rank", "admission rank", "counselling", "counseling",
            "seat allotment", "category rank", "rank cutoff",
        ]
        CATEGORY_CODE_TERMS = ["oc", "bc", "bc-a", "bc-b", "bc-c", "bc-d", "bc-e", "sc", "st", "ews"]
        RANK_CONTEXT_WORDS = ["rank", "cutoff", "cutoffs", "closing", "opening", "seat", "seats", "quota", "admission", "admissions", "branch", "cse", "ece", "aiml", "eee", "it", "csit", "mech", "mechanical", "aero", "aeronautical", "csd", "csm"]
        MERIT_EXCLUDE_TERMS = [
            "cgpa", "internal merit", "class rank", "academic merit", "gpa",
            "syllabus", "syallabus", "sylabus", "curriculum",
            "college code", "eamcet code", "eapcet code", "mlid", "mlrs",
            "1st campus", "first campus", "2nd campus", "second campus", "main campus",
            "campus 1", "campus 2",
        ]
        has_strong_rank_term = any(re.search(r'\b' + re.escape(t) + r'\b', query_lower) for t in STRONG_ADMISSION_RANK_TERMS) or bool(
            re.search(r"\b(?:what|which|how\s+much)\s+rank\b|\brank\s+(?:is\s+)?(?:required|needed|enough|safe)\b", query_lower)
        )
        has_eamcet_cutoff_ctx = (
            bool(re.search(r"\b(?:eamcet|eapcet)\b", query_lower))
            and any(re.search(r'\b' + re.escape(w) + r'\b', query_lower) for w in RANK_CONTEXT_WORDS)
        )
        has_category_with_rank_ctx = (
            any(re.search(r'\b' + re.escape(c) + r'\b', query_lower) for c in CATEGORY_CODE_TERMS)
            and any(re.search(r'\b' + re.escape(w) + r'\b', query_lower) for w in RANK_CONTEXT_WORDS)
        )
        is_admission_rank_query = (
            (has_strong_rank_term or has_eamcet_cutoff_ctx or has_category_with_rank_ctx)
            and not any(t in query_lower for t in MERIT_EXCLUDE_TERMS)
        )
        if is_admission_rank_query:
            branch = eamcet_cutoffs.extract_branch(query_lower)
            gender = eamcet_cutoffs.extract_gender(query_lower)
            category = eamcet_cutoffs.extract_category(query_lower)
            GUARANTEE_TERMS = [
                "guarantee", "guaranteed", "same every year", "permanent", "next year",
                "2026", "2027", "this year", "current year", "will i get",
            ]
            is_guarantee_query = any(t in query_lower for t in GUARANTEE_TERMS)

            if branch and gender and category:
                answer = eamcet_cutoffs.format_single(branch, gender, category) + "\n\n" + eamcet_cutoffs.DISCLAIMER_SHORT
            elif branch:
                answer = eamcet_cutoffs.format_branch_table(branch, gender=gender, category=category) + "\n\n" + eamcet_cutoffs.DISCLAIMER_SHORT
            elif is_guarantee_query:
                answer = eamcet_cutoffs.DISCLAIMER_LONG
            else:
                answer = (
                    "I have **2025-26 Final Phase** closing-rank data (**TG EAPCET**, formerly EAMCET) for MLRIT's CSE, "
                    "CSE (Data Science), CSE (AIML), ECE, EEE, Mechanical, and Aeronautical branches, broken down by category and gender.\n\n"
                    "Tell me the branch, your category (OC/EWS/BC-A to BC-E/SC/ST), and gender, and I'll compare it "
                    "against the 2025-26 closing rank.\n\n" + eamcet_cutoffs.DISCLAIMER_SHORT
                )
            return {
                "answer": answer,
                "sources": [],
                "navigation_target": "admissions",
                "navigation_url": WEBSITE_ROUTES["admissions"],
                "confidence": 1.0,
                "query_type": "general",
            }

        # ─── HOD & Faculty Quick Lookup Intercept (Live-First) ─────────────────────────
        is_hod_query = bool(
            re.search(
                r"\bhods?\b|\bheads?\s+of\s+(?:all\s+|the\s+)?departments?\b|\bdepartment(?:al)?\s+heads?\b",
                query_lower,
            )
        )

        if is_hod_query:
            extracted_dept = self.query_router.extract_department(message)
            is_pg_scope = bool(
                re.search(r"\b(?:pg|postgraduate|post\s+graduate|post-graduate|m\.?\s*tech)\b", query_lower)
            )
            is_ug_scope = bool(
                re.search(r"\b(?:ug|undergraduate|under\s+graduate|under-graduate|b\.?\s*tech)\b", query_lower)
            )
            is_eng_scope = bool(re.search(r"\bengineering\b", query_lower)) and not extracted_dept
            is_plural_all = bool(
                re.search(
                    r"\ball\s+hods?\b|\bhods\b|\bhod\s+list\b|\blist\b.*\bhods?\b|"
                    r"\beach\s+department\b|\bevery\s+department\b|\ball\s+(?:engineering\s+)?departments?\b|"
                    r"\bheads\s+of\s+(?:all\s+|the\s+)?departments?\b|\bdepartment(?:al)?\s+heads\b|"
                    r"\bwho\s+are\s+(?:the\s+)?(?:hods?|heads)\b",
                    query_lower,
                )
            )

            hod_scope = None
            if is_pg_scope and (not extracted_dept or "mtech" in query_lower or "postgraduate" in query_lower or "pg" in query_lower):
                hod_scope = "pg"
            elif is_ug_scope and not extracted_dept:
                hod_scope = "ug"
            elif is_eng_scope:
                hod_scope = "engineering"
            elif is_plural_all:
                hod_scope = "all"

            wants_full_directory = hod_scope is not None

            # If user asked about a specific person with "HOD" (e.g. "Is Dr. K. Shiva Krishna HOD?")
            # without naming a department or asking for all HODs, check person lookup first.
            if not wants_full_directory and not extracted_dept and not re.search(r"\bwho\s+is\b", query_lower):
                with profiler.stage("Faculty Lookup"):
                    named_hod_res = self.live_faculty_resolver.lookup_faculty_by_name(message)
                if named_hod_res:
                    matches, is_live_fac, fac_ts = named_hod_res
                    return self.live_faculty_resolver.build_faculty_response(matches, is_live_fac, fac_ts)

            dept_key = None
            if not wants_full_directory:
                if extracted_dept:
                    dept_key = normalize_dept_key(extracted_dept)
                elif conversation_history:
                    dept_key = self._infer_context_department(conversation_history, profiler=profiler)

            if dept_key and not wants_full_directory:
                with profiler.stage("HOD Lookup"):
                    return self.live_faculty_resolver.resolve_hod_for_department(dept_key)
            with profiler.stage("HOD Lookup"):
                return self.live_faculty_resolver.list_all_hods(scope=hod_scope or "all")

        # ─── Faculty Lookup (Live-First + Local Fallback) ─────────────────────────────
        # 1. Subject-taught lookup: "who teaches DBMS?", "which faculty teaches AI?"
        subject_match = re.search(
            r"who (?:teaches|takes|handles)\s+(.+?)\??$|which faculty teaches\s+(.+?)\??$|"
            r"faculty (?:for|teaching)\s+(.+?)\??$",
            query_lower,
        )
        if subject_match:
            subject_query = next(g for g in subject_match.groups() if g).strip()
            with profiler.stage("Faculty Lookup"):
                subject_hits, is_live_fac, fac_ts = self.live_faculty_resolver.lookup_by_subject(subject_query)
            if subject_hits:
                answer = f"Faculty teaching **{subject_query.title()}**:\n\n"
                for person in subject_hits[:10]:
                    person_label = self.live_faculty_resolver.format_person_link(
                        person["name"], slug=person.get("slug"), department=person.get("department")
                    )
                    answer += f"- {person_label} — {person['designation']} ({person['department'].upper()})\n"
                first = subject_hits[0]
                return {
                    "answer": answer.strip(),
                    "sources": [{
                        "file": "Live MLRIT Faculty Search" if is_live_fac else "Faculty Index (Local Fallback)",
                        "page": 1,
                        "department": (first.get("department") or "General").upper(),
                        "url": f"{self.live_website.base_url}/faculty/{first['slug']}" if (is_live_fac and first.get("slug")) else None,
                        "source_type": "live_web" if is_live_fac else "local_fallback",
                        "fetched_at": fac_ts,
                        "verified_live": is_live_fac,
                        "snippet": f"Faculty teaching {subject_query}",
                    }],
                    "navigation_target": None,
                    "navigation_url": None,
                    "confidence": 1.0 if is_live_fac else 0.75,
                    "query_type": "department",
                    "_skip_entity_scan": True,
                }
            return {
                "answer": f"I couldn't find a faculty member specifically listed as teaching \"{subject_query}\" in our records.",
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 0.0,
                "query_type": "department",
                "_skip_entity_scan": True,
            }

        # 2. Check Administration / Executive Leadership & Governing Body exact matches first
        # so Patron ("Sri Marri Rajashekhar Reddy") or GB members ("Dr. K. Siva Kumar") aren't
        # shadowed by fuzzy faculty matches ("Dr. N V Raja Sekhar Reddy" / "Dr. K Shiva Krishna").
        if self.conversational_resolver is not None and getattr(self, "administration_directory", None) is not None:
            admin_hit = self.administration_directory.detect_role(message)
            gb_exact = self.administration_directory.search_governing_body_member(message).get("exact")
            if admin_hit or gb_exact:
                person_exact_res = self.conversational_resolver.resolve_person_query(message)
                if person_exact_res is not None:
                    return person_exact_res

        # 3. Direct faculty name lookup (must run BEFORE non-bare department overview and department catalog
        # so queries naming a faculty member or HOD always resolve their individual profile).
        with profiler.stage("Faculty Lookup"):
            live_fac_res = self.live_faculty_resolver.lookup_faculty_by_name(message)
            if not live_fac_res and conversation_history and re.search(r"\b(qualification|qualifications|degree|degrees|education|background|specialization|experience|designation)\b", query_lower):
                for turn in reversed(conversation_history):
                    content = turn.get("content", "")
                    live_fac_res = self.live_faculty_resolver.lookup_faculty_by_name(content)
                    if live_fac_res:
                        break
                    for d_k, h_info in HOD_INFO.items():
                        clean_hod_name = h_info["name"].replace("Dr. ", "").strip().lower()
                        if clean_hod_name in content.lower() or f"{d_k} department" in content.lower() or f"hod of {d_k}" in content.lower():
                            live_fac_res = self.live_faculty_resolver.lookup_faculty_by_name(h_info["name"])
                            if live_fac_res:
                                break
                    if live_fac_res:
                        break
        if live_fac_res:
            matches, is_live_fac, fac_ts = live_fac_res
            return self.live_faculty_resolver.build_faculty_response(matches, is_live_fac, fac_ts)

        # ─── UG / PG / All Departments & Engineering Branches Catalog ──────────────────
        dept_catalog_res = self._handle_department_catalog_query(message)
        if dept_catalog_res is not None:
            return dept_catalog_res

        # ─── Non-Bare Department Overview ───────────────────────────────────────────────
        if self.query_router.is_department_overview_query(message):
            return await self._handle_department_overview(
                message, session_id, conversation_history, on_token=on_token, profiler=profiler, defer_llm=defer_llm
            )

        # 3. Department & general faculty listing: "Show AIML faculty", "List ECE professors", or bare "faculty"
        if re.search(r"\b(faculty|professors?|staff)\b", query_lower) and not is_hod_query:
            dept_for_list = self.query_router.extract_department(message)
            dept_key_for_list = normalize_dept_key(dept_for_list) if dept_for_list else None
            if dept_key_for_list:
                return self._handle_department_faculty_list(dept_key_for_list, profiler=profiler)
            is_named_person_miss = bool(
                re.search(r"\b(who\s+is|who's|is\s+there\s+a|profile\s+of|designation\s+of)\b", query_lower)
                or (
                    re.search(r"\btell\s+me\s+about\b", query_lower)
                    and re.search(r"\b(dr|prof|professor|mr|ms|mrs|sir|madam)\b", query_lower)
                    and not re.search(r"\b(faculty|professors|staff)\b", query_lower)
                )
            )
            if is_named_person_miss:
                return {
                    "answer": (
                        "I couldn't find a faculty member matching that name in our MLRIT records. "
                        "Please check the spelling, or ask about a department's faculty (e.g. **CSE faculty**, **ECE faculty**, **MBA faculty**)."
                    ),
                    "sources": [],
                    "navigation_target": "ug",
                    "navigation_url": "/departments/ug",
                    "confidence": 0.0,
                    "query_type": "faculty",
                    "_skip_entity_scan": True,
                }
            return self._build_general_faculty_prompt()

        # ─── Administration & Unified Person Directory Intercept ───────────────────────
        # Checks AdministrationDirectory roles, Governing Body roster, committee members,
        # and explicit person queries before Navigation/Scope Gate so queries like
        # "Who is Mr. Dhiren?", "M. Dhiren Reddy?", "Who is Mamata Reddy?", or
        # "Who is M. Shreya Reddy?" resolve accurately or disambiguate without hallucination.
        if self.conversational_resolver is not None:
            with profiler.stage("Admin Lookup"):
                person_res = self.conversational_resolver.resolve_person_query(message)
            if person_res is not None:
                logger.info(f"[Session: {session_id}] Unified person/admin match: '{message}'")
                return person_res

        # Fallback: direct AdministrationDirectory role lookup (if resolver not yet set)
        with profiler.stage("Admin Lookup"):
            admin_role_key = self.administration_directory.detect_role(message)
        if admin_role_key:
            info = self.administration_directory.get_role(admin_role_key)
            nav_target = info["nav_target"]
            nav_url = info.get("nav_url_override") or WEBSITE_ROUTES.get(nav_target)

            if info["name"] and admin_role_key == "iqac_coordinator":
                answer = f"The **Head of IQAC** at MLR Institute of Technology is **{info['name']}**."
                if info.get("description"):
                    answer += f"\n\n{info['description']}"
            elif info["name"]:
                answer = f"**{info['name']}** is the **{info['designation']}** at MLRIT."
                if info.get("description"):
                    answer += f"\n\n{info['description']}"
                if info.get("email") or info.get("phone"):
                    contact_bits = []
                    if info.get("phone") and info["phone"] != "To be updated":
                        contact_bits.append(f"Phone: {info['phone']}")
                    if info.get("email"):
                        contact_bits.append(f"Email: {info['email']}")
                    if contact_bits:
                        answer += "\n\n" + " | ".join(contact_bits)
            else:
                answer = f"**{info['designation']}** — {info['description']}"

            admin_sources = []
            if nav_url and nav_url.startswith("/") and getattr(self, "live_website", None):
                base_url = getattr(self.live_website, "base_url", "https://mlrit.ac.in")
                full_url = f"{base_url}{nav_url}"
                rec = None
                if getattr(self.live_website, "enabled", False):
                    cached_rec = self.live_website.pages.get(full_url)
                    if cached_rec is not None and not cached_rec.deleted and time.time() < cached_rec.expires_at:
                        rec = cached_rec
                    else:
                        rec = self.live_website.fetch_page(nav_url, max_retries=0)
                if rec is not None and not rec.deleted:
                    admin_sources.append({
                        "file": rec.title or f"MLRIT {info['designation']}",
                        "page": 1,
                        "department": "General",
                        "url": rec.url,
                        "source_type": "live_web" if rec.verified_live else "local_fallback",
                        "fetched_at": rec.fetched_at_iso,
                        "verified_live": bool(rec.verified_live),
                        "snippet": answer[:150],
                    })
                else:
                    admin_sources.append({
                        "file": f"MLRIT {info['designation']} (Local Directory)",
                        "page": 1,
                        "department": "General",
                        "url": full_url,
                        "source_type": "local_fallback",
                        "verified_live": False,
                        "snippet": answer[:150],
                    })

            logger.info(f"[Session: {session_id}] Administration directory match: '{message}' -> {admin_role_key}")
            return {
                "answer": answer,
                "sources": admin_sources,
                "navigation_target": nav_target,
                "navigation_url": nav_url,
                "confidence": 1.0,
                "query_type": "general",
            }

        with profiler.stage("Admin Lookup"):
            is_general_admin_query = self.administration_directory.is_general_administration_query(message)
        if is_general_admin_query:
            lines = []
            for role_key, info in self.administration_directory.get_all().items():
                label = f"**{info['name']}**" if info["name"] else "*Not publicly listed*"
                lines.append(f"- {label} — {info['designation']}")
            answer = "**MLRIT Administration:**\n\n" + "\n".join(lines)
            logger.info(f"[Session: {session_id}] General administration directory listing")
            return {
                "answer": answer,
                "sources": [],
                "navigation_target": "about",
                "navigation_url": WEBSITE_ROUTES.get("about"),
                "confidence": 1.0,
                "query_type": "general",
            }

        # Note: Direct syllabus/curriculum queries & multi-turn selections already ran
        # above via self._try_syllabus_flow() before Navigation/Rank cutoffs.

        # ─── Placements Fast Facts (Phase 2 fast index) ────────────────────────────────
        explicit_place_dept = self.query_router.extract_department(message)

        # Department-wise placement breakdown inquiry (no single dept specified)
        if not explicit_place_dept and re.search(
            r"\b(?:department|branch)[-\s]+wise\s+placements?\b|\bplacements?\s+(?:by|per|for\s+each|across)\s+(?:department|branch)\b",
            query_lower,
        ):
            latest_stat = self.placement_index.latest_year_stat() or {"year": "2026", "highest": 51.0, "offers": 621, "companies": 37}
            live_stat = self._get_live_placement_year_stat(latest_stat["year"])
            active_stat = live_stat or latest_stat
            answer = (
                "**Department-Wise vs. Institute-Wide Placements at MLRIT:**\n\n"
                "MLRIT publishes verified annual offer counts and highest-package records at the **institute-wide level** rather than a separate department-by-department numeric table.\n\n"
                "**Overall Verified Institute Statistics:**\n"
                f"- **Overall Placement Rate:** {COLLEGE_INFO.get('placement_rate', '81%')} consistently across engineering branches\n"
                f"- **Latest Graduating Batch ({active_stat['year']}):** **{active_stat['offers']} total offers** across **{active_stat['companies']} visiting companies**, with a highest package of **₹{active_stat['highest']:g} LPA** (Microsoft)\n"
                "- **All-Time Institute Record Highest Package:** **₹58 LPA** (Palo Alto Networks, 2023)\n\n"
                "You can ask about a specific department (such as *\"CSE placements\"* or *\"ECE placements\"*) to see its industry partners and placement ecosystem, "
                "or view complete annual figures on the [Placement Statistics](/placements/statistics) page."
            )
            sources_dept_wise = [{
                "file": "Live MLRIT Placements Statistics",
                "page": 1,
                "department": "General",
                "url": live_stat["url"],
                "source_type": "live_web",
                "fetched_at": live_stat["fetched_at"],
                "verified_live": True,
                "snippet": f"{active_stat['year']}: {active_stat['offers']} offers",
            }] if live_stat else ["lib/placements.ts"]
            return {
                "answer": answer,
                "sources": sources_dept_wise,
                "navigation_target": "placements",
                "navigation_url": "/placements/statistics",
                "confidence": 1.0,
                "query_type": "general",
            }

        # Institution-wide Placement Statistics / Year-wise breakdown (no specific year & no specific dept)
        m_year_early = re.search(r"\b(202[0-6])\b", query_lower)
        if not explicit_place_dept and not m_year_early and re.search(
            r"\b(?:mlrit\s+)?(?:overall\s+)?placements?\s+(?:statistics|stats|record|data|numbers|history)\b|"
            r"\byear[-\s]+wise\s+placements?\b|\bplacement\s+statistics\b",
            query_lower,
        ):
            latest_stat = self.placement_index.latest_year_stat() or {"year": "2026", "highest": 51.0, "offers": 621, "companies": 37}
            live_stat = self._get_live_placement_year_stat(latest_stat["year"])
            stats_rows = list(self.placement_index.year_stats or [])
            lines = ["**MLRIT Year-Wise Placement Statistics (Institute-Wide):**\n"]
            for row in stats_rows:
                y = row["year"]
                if live_stat and y == live_stat["year"]:
                    lines.append(
                        f"- **{y}:** **{live_stat['offers']} offers** | **{live_stat['companies']} companies** | "
                        f"Highest Package: **₹{live_stat['highest']:g} LPA** (Microsoft)"
                    )
                else:
                    extra = " (Palo Alto Networks — All-Time Record)" if y == "2023" else (" (ServiceNow)" if y == "2025" else "")
                    note = "*" if row.get("provisional") or y == "2024" else ""
                    lines.append(
                        f"- **{y}:** **{row['offers']}{note} offers** | **{row['companies']} companies** | "
                        f"Highest Package: **₹{row['highest']:g} LPA**{extra}"
                    )
            lines.append(f"\n- **Consistent Overall Placement Rate:** {COLLEGE_INFO.get('placement_rate', '81%')}")
            lines.append("\nExplore full company-by-company tables on the [Placement Statistics](/placements/statistics) page.")
            sources_stats = [{
                "file": "Live MLRIT Placements Statistics",
                "page": 1,
                "department": "General",
                "url": live_stat["url"],
                "source_type": "live_web",
                "fetched_at": live_stat["fetched_at"],
                "verified_live": True,
                "snippet": "Year-wise placement statistics",
            }] if live_stat else ["lib/placements.ts"]
            return {
                "answer": "\n".join(lines),
                "sources": sources_stats,
                "navigation_target": "placements",
                "navigation_url": "/placements/statistics",
                "confidence": 1.0,
                "query_type": "general",
            }

        # Overall Highest Package query (when no single year & no explicit department)
        if not explicit_place_dept and not m_year_early and re.search(
            r"\b(?:what\s+(?:is|was)\s+(?:the\s+)?)?(?:highest|top|maximum)\s+(?:salary\s+)?package\b",
            query_lower,
        ):
            latest_stat = self.placement_index.latest_year_stat() or {"year": "2026", "highest": 51.0, "offers": 621, "companies": 37}
            live_stat = self._get_live_placement_year_stat(latest_stat["year"])
            active_latest = live_stat or latest_stat
            all_time = self.placement_index.highest_package() or 58.0
            answer = (
                f"**Highest Placement Packages at MLRIT (Institute-Wide):**\n\n"
                f"- **All-Time Highest Package:** **₹{all_time:g} LPA** — offered by **Palo Alto Networks** (**2023** batch, 734 offers across 32 companies).\n"
                f"- **Latest Graduating Batch ({active_latest['year']}):** **₹{active_latest['highest']:g} LPA** — offered by **Microsoft** "
                f"(with **{active_latest['offers']} offers** from **{active_latest['companies']} visiting companies**).\n\n"
                "View all yearly package records on the [Placement Statistics](/placements/statistics) page."
            )
            sources_hp = [{
                "file": "Live MLRIT Placements Statistics",
                "page": 1,
                "department": "General",
                "url": live_stat["url"],
                "source_type": "live_web",
                "fetched_at": live_stat["fetched_at"],
                "verified_live": True,
                "snippet": f"Highest package ₹{all_time:g} LPA (2023), {active_latest['year']}: ₹{active_latest['highest']:g} LPA",
            }] if live_stat else ["lib/placements.ts"]
            return {
                "answer": answer,
                "sources": sources_hp,
                "navigation_target": "placements",
                "navigation_url": "/placements/statistics",
                "confidence": 1.0,
                "query_type": "general",
            }

        # General overall placement overview inquiry (ONLY when no department is named)
        if not explicit_place_dept and (
            re.search(
                r"\b(?:what\s+about|tell\s+(?:me\s+)?about|how\s+(?:are|is)|give\s+me|overview\s+of|details\s+(?:of|about|on)|info(?:rmation)?\s+(?:on|about))\s+(?:overall\s+|college\s+|mlrit\s+)?placements?\b|"
                r"\b(?:overall\s+(?:college\s+)?|college\s+|mlrit\s+)?placements?\s*(?:overview|details)?\b$",
                query_lower,
            )
            or query_lower.strip() in [
                "placements", "placement", "mlrit placements", "overall placements",
                "overall college placements", "college placements",
                "placement in mlrit", "placements in mlrit", "what about placements in mlrit",
            ]
        ) and not any(
            k in query_lower for k in ("eligib", "process", "average", "avg", "mou", "certif", "recruit", "compan", "assist", "officer", "contact", "crt", "train", "intern", "prepare", "topic")
        ):
            latest_stat = self.placement_index.latest_year_stat() or {"year": "2026", "highest": 51.0, "offers": 621, "companies": 37}
            live_stat = self._get_live_placement_year_stat(latest_stat["year"])
            if live_stat:
                latest_line = (
                    f"- **Latest Graduating Batch ({live_stat['year']}):** **₹{live_stat['highest']:g} LPA** "
                    f"(offered by Microsoft), with **{live_stat['offers']} offers** from **{live_stat['companies']} visiting companies**"
                )
                if live_stat["offers"] != latest_stat["offers"] or live_stat["companies"] != latest_stat["companies"]:
                    latest_line += f" *(updated from earlier figure of {latest_stat['offers']} offers across {latest_stat['companies']} companies)*"
                latest_line += "."
                sources_out = [{
                    "file": "Live MLRIT Placements Statistics",
                    "page": 1,
                    "department": "General",
                    "url": live_stat["url"],
                    "source_type": "live_web",
                    "fetched_at": live_stat["fetched_at"],
                    "verified_live": True,
                    "snippet": f"{live_stat['year']}: {live_stat['offers']} offers, {live_stat['companies']} companies",
                }]
            else:
                latest_line = f"- **Latest Graduating Batch ({latest_stat['year']}):** **₹{latest_stat['highest']:g} LPA** (offered by Microsoft), with **{latest_stat['offers']} offers** from **{latest_stat['companies']} visiting companies**."
                sources_out = ["lib/placements.ts"]

            answer = (
                "**Placements at MLR Institute of Technology (MLRIT):**\n\n"
                "MLRIT maintains a consistent **81% placement rate** over 21 years, with 7,000+ alumni placed in global MNCs and 200+ campus visiting partners:\n\n"
                "- **All-Time Record Highest Package:** **₹58 LPA** (offered by Palo Alto Networks in 2023).\n"
                f"{latest_line}\n"
                "- **Average Package:** College-wide overall average is not officially published; the official **Top Quartile Average** is **₹18 LPA** (Batch of 2025), with primary recruitment offers between ₹3.46 LPA and ₹9.07 LPA.\n"
                "- **Top Recruiters:** Palo Alto Networks, Microsoft, Amazon, ServiceNow, Virtusa, EPAM Systems, TCS, Cognizant, Infosys, Capgemini, Accenture, and Wipro.\n"
                "- **Campus Recruitment Training (CRT):** Multi-semester structured training in aptitude, quantitative problem solving, coding/DSA in C++/Java/Python, and mock technical & HR interviews.\n\n"
                "**Placement Cell Contacts:**\n"
                "- **Head of Placements:** Ravi Chandra.P | Phone: +91 98499 91299 | Email: ravichandra@mlrinstitutions.ac.in\n"
                "- **Assistant Placement Officer:** Mr. S. Arun Kumar | Phone: +91 98661 93405 | Email: placements@mlrit.ac.in\n\n"
                "For comprehensive year-wise statistics and reports, visit the official [Placement Overview](/placements/overview) page."
            )
            return {
                "answer": answer,
                "sources": sources_out,
                "navigation_target": "placements",
                "navigation_url": "/placements/overview",
                "confidence": 1.0,
                "query_type": "general",
            }
        # Narrow, unambiguous phrasings resolve as zero-LLM dict/list lookups against
        # PlacementIndex (lib/placements.ts). Broader/conversational phrasing ("tell me
        # about placements") is intentionally left to the existing Website Content
        # Summaries stage below, which still gives a fuller LLM-summarized answer.

        # Year-specific placement query e.g. "What was the highest package in 2022?" or "How many companies visited in 2026?"
        m_year = re.search(r"\b(202[0-6])\b", query_lower)
        if (re.search(r"\b(highest|top|maximum)?\s*package\b", query_lower) or re.search(r"\b(companies|offers|recruiters|visited)\b", query_lower)) and m_year and self.placement_index.year_stats:
            target_year = m_year.group(1)
            stat = next((row for row in self.placement_index.year_stats if row["year"] == target_year), None)
            live_stat = self._get_live_placement_year_stat(target_year)
            if live_stat:
                comp_extra = " (offered by Microsoft)" if target_year == "2026" else (" (offered by Palo Alto Networks)" if target_year == "2023" else "")
                answer = (
                    f"In **{target_year}**, "
                    f"the highest package offered at MLRIT was **{live_stat['highest']:g} LPA**{comp_extra}, "
                    f"with **{live_stat['offers']} offers** from **{live_stat['companies']} visiting companies**."
                )
                if stat and (live_stat["offers"] != stat["offers"] or live_stat["companies"] != stat["companies"]):
                    answer += f" *(Updated from earlier figure of {stat['offers']} offers from {stat['companies']} companies.)*"
                return {
                    "answer": answer,
                    "sources": [{
                        "file": "Live MLRIT Placements Statistics",
                        "page": 1,
                        "department": "General",
                        "url": live_stat["url"],
                        "source_type": "live_web",
                        "fetched_at": live_stat["fetched_at"],
                        "verified_live": True,
                        "snippet": f"{target_year}: {live_stat['offers']} offers, {live_stat['companies']} companies",
                    }],
                    "navigation_target": "placements",
                    "navigation_url": "/placements/statistics",
                    "confidence": 1.0,
                    "query_type": "general",
                }
            if stat:
                comp_extra = " (offered by Microsoft)" if target_year == "2026" else (" (offered by Palo Alto Networks)" if target_year == "2023" else "")
                answer = f"In **{target_year}**, the highest package offered at MLRIT was **{stat['highest']:g} LPA**{comp_extra}, with **{stat['offers']} offers** from **{stat['companies']} visiting companies**."
                return {
                    "answer": answer,
                    "sources": ["lib/placements.ts"],
                    "navigation_target": "placements",
                    "navigation_url": "/placements/statistics",
                    "confidence": 0.85,
                    "query_type": "general",
                }

        # Average package inquiry
        if "average package" in query_lower or "avg package" in query_lower:
            answer = (
                "MLRIT's official **Placement Statistics** do not publish a single college-wide overall **average package** across all engineering departments — what is officially tracked and verified year-by-year is the **highest package**, along with the number of offers and recruiting companies.\n\n"
                "- **Top Quartile Average Package:** **₹18 LPA** (officially published for the placed batch of 2025)\n"
                "- **All-Time Highest Package:** **₹58 LPA** (offered by Palo Alto Networks in 2023)\n"
                "- **Latest 2026 Batch Highest Package:** **₹51 LPA** (offered by Microsoft), with **621 offers** from **37 visiting companies**\n"
                "- **Recruiting Salary Bands:** The majority of mass and core recruiters (TCS, Cognizant, Wipro, Infosys, Capgemini) offer packages between **₹3.46 LPA and ₹9.07 LPA**.\n\n"
                "*(Note: While external education ranking portals often estimate a general average of around ₹6.0 LPA, this overall average is not an officially published statistic on MLRIT's portal.)*"
            )
            return {
                "answer": answer,
                "sources": ["lib/placements.ts"],
                "navigation_target": "placements",
                "navigation_url": "/placements/statistics",
                "confidence": 1.0,
                "query_type": "general",
            }

        # Placement eligibility inquiry
        if any(k in query_lower for k in ["placement eligibility", "eligibility for placement", "eligibility criteria for placement", "placement criteria"]):
            answer = (
                "**MLRIT Placement Eligibility Criteria:**\n\n"
                "- **Academic Marks:** Minimum 60% aggregate (or 6.5+ CGPA) across semesters with no active backlogs.\n"
                "- **Attendance Requirement:** Minimum 75% attendance in academic coursework and CRT (Campus Recruitment Training) modules.\n"
                "- **CRT Readiness:** Mandatory completion of coding, quantitative aptitude, and soft skills preparation modules.\n"
                "- **Tier-1 Recruiters:** Super-dream and premium recruiters (e.g., Microsoft, Palo Alto Networks, ServiceNow) may require 7.0+ CGPA and high coding contest percentiles."
            )
            return {
                "answer": answer,
                "sources": ["lib/placements.ts"],
                "navigation_target": "placements",
                "navigation_url": "/placements/overview",
                "confidence": 1.0,
                "query_type": "general",
            }

        # Mechanical branch recruitment inquiry
        if ("mechanical" in query_lower or "mech" in query_lower) and any(w in query_lower for w in ["recruit", "recruiter", "recruiters", "placement", "companies", "company", "hire"]):
            answer = (
                "**Mechanical Engineering Placements & Recruiters at MLRIT:**\n\n"
                "Core manufacturing, automotive, and IT firms recruit Mechanical Engineering students at MLRIT:\n\n"
                "- **Core Mechanical Recruiters:** Tata Technologies, Hyundai Mobis, Cyient, Quest Global, and Mahindra & Mahindra.\n"
                "- **Technology & IT Recruiters:** TCS, Infosys, Capgemini, Virtusa, Cognizant, and Wipro.\n"
                "- **Centre of Excellence Labs:** Specialized training in Dassault Systèmes 3D Experience (CATIA/DELMIA), Robotics & CNC automation."
            )
            return {
                "answer": answer,
                "sources": ["lib/departments.ts", "lib/placements.ts"],
                "navigation_target": "mechanical",
                "navigation_url": "/departments/mechanical",
                "confidence": 1.0,
                "query_type": "department",
            }

        # Specific company recruitment inquiry
        KNOWN_RECRUITER_FACTS = {
            "palo alto": "Yes! **Palo Alto Networks** is a top recruiter at MLRIT, having offered the college's all-time record package of **58 LPA** (in 2023).",
            "servicenow": "Yes! **ServiceNow** recruits from MLRIT, having offered a highest package of **33 LPA** (in 2025). MLRIT also partners with ServiceNow University for global student certifications.",
            "microsoft": "Yes! **Microsoft** recruits from MLRIT, offering the highest package of **51 LPA** for the 2026 graduating batch.",
            "virtusa": "Yes! **Virtusa** is one of the premier recruiters and MoU partners at MLRIT, offering regular campus recruitment drives and Centre of Excellence programs.",
            "epam": "Yes! **EPAM Systems** recruits from MLRIT and maintains an active MoU for UpSkill Programme enablement and technical certifications.",
        }
        for comp_k, comp_fact in KNOWN_RECRUITER_FACTS.items():
            if re.search(r'\b' + comp_k + r'\b', query_lower) and any(w in query_lower for w in ["recruit", "hire", "visit", "placements", "offer", "package", "come", "partner", "campus"]):
                return {
                    "answer": comp_fact,
                    "sources": ["lib/placements.ts"],
                    "navigation_target": "placements",
                    "navigation_url": "/placements/statistics",
                    "confidence": 1.0,
                    "query_type": "general",
                }

        # Assistant Placement Officer query
        if re.search(r"\b(assistant|asst)\s*(training\s*&\s*)?placement officer\b|\basst tpo\b|\bassistant tpo\b|\barun kumar\b", query_lower) and self.placement_index.get_contacts():
            asst = next((c for c in self.placement_index.get_contacts() if "arun" in c.get("name", "").lower() or "asst" in c.get("designation", "").lower()), None)
            if asst:
                answer = f"**{asst['name']}** — {asst['designation']}\n- Phone: {', '.join(asst.get('phones', []))}\n- Email: {asst.get('email', '')}\n- Purpose: {asst.get('purpose', '')}"
                return {
                    "answer": answer,
                    "sources": ["lib/placements.ts"],
                    "navigation_target": "placements",
                    "navigation_url": "/placements/support",
                    "confidence": 1.0,
                    "query_type": "general",
                }

        # Cloud certification programs
        if re.search(r"\bcloud certification\b|\bcloud programs?\b", query_lower):
            answer = (
                "MLRIT Placement Cell supports global cloud certification programs through institutional partnerships, including:\n\n"
                "- **AWS Academy**: Cloud foundations, architecture, and developer certifications.\n"
                "- **Red Hat Academy**: Enterprise Linux, cloud computing, and containerization.\n"
                "- **ServiceNow University**: Cloud-based enterprise workflow and platform automation.\n"
                "- **SAP Student Academy**: ERP and enterprise cloud systems."
            )
            return {
                "answer": answer,
                "sources": ["lib/placements.ts"],
                "navigation_target": "placements",
                "navigation_url": "/placements/overview",
                "confidence": 1.0,
                "query_type": "general",
            }

        # Department-specific placement: CSE (Data Science)
        if re.search(r"\b(data science|cse-ds|csd)\b", query_lower) and any(w in query_lower for w in ["placement", "recruit", "internship", "package", "companies", "hire", "job"]):
            answer = (
                "**CSE (Data Science) Placements at MLRIT**:\n\n"
                "- The inaugural batch of CSE (Data Science) graduated in 2024, achieving a **100% placement rate**.\n"
                "- Top recruiting analytics and technology firms include **Mu Sigma**, **Fractal Analytics**, and **Amazon**.\n"
                "- Six students received the Mu Sigma \"Insights Champion\" award with Pre-Placement Offers (PPOs).\n"
                "- Specialized training is supported by 6 dedicated laboratories including Big Data, BI, and Cloud Analytics."
            )
            return {
                "answer": answer,
                "sources": ["lib/departments.ts"],
                "navigation_target": "cse-ds",
                "navigation_url": "/departments/cse-ds",
                "confidence": 1.0,
                "query_type": "department",
            }

        if re.search(r"\bhighest package\b|\btop package\b", query_lower) and self.placement_index.highest_package() is not None:
            record_year = self.placement_index.highest_package_stat()
            latest_year = self.placement_index.latest_year_stat()
            answer = f"The all-time highest package recorded at MLRIT is **{self.placement_index.highest_package():g} LPA**"
            if record_year:
                answer += f" (in {record_year['year']} by Palo Alto Networks, with {record_year['offers']} offers from {record_year['companies']} companies)."
            if latest_year and latest_year['year'] != (record_year['year'] if record_year else None):
                answer += f"\n\nFor the latest graduating batch (**{latest_year['year']}**), the highest package is **{latest_year['highest']:g} LPA** (Microsoft), with {latest_year['offers']} total offers across {latest_year['companies']} visiting companies."
            return {
                "answer": answer,
                "sources": ["lib/placements.ts"],
                "navigation_target": "placements",
                "navigation_url": WEBSITE_ROUTES.get("placements"),
                "confidence": 1.0,
                "query_type": "general",
            }

        # Follow-up: "Which company offered it?" after highest package question
        if re.search(r"\bwhich company\b|\bcompany offered\b|\bwho offered\b", query_lower) and conversation_history:
            prev_content = " ".join(t.get("content", "") for t in conversation_history[-2:]).lower()
            if any(k in prev_content for k in ["highest package", "top package", "58 lpa", "51 lpa"]):
                answer = (
                    "The all-time highest package of **58 LPA** was offered by **Palo Alto Networks** (in 2023).\n\n"
                    "For the latest graduating batch (**2026**), the highest package of **51 LPA** was offered by **Microsoft**."
                )
                return {
                    "answer": answer,
                    "sources": ["lib/placements.ts"],
                    "navigation_target": "placements",
                    "navigation_url": WEBSITE_ROUTES.get("placements"),
                    "confidence": 1.0,
                    "query_type": "general",
                }

        # Follow-up or direct query: "What programming languages should I prepare?"
        if re.search(r"\b(programming languages?|coding languages?|languages? to prepare|which languages?|languages? should i prepare)\b", query_lower):
            answer = (
                "For MLRIT campus placements and CRT (Campus Recruitment Training), students should focus on:\n\n"
                "- **Core Programming Languages**: **Python**, **Java**, and **C++** (master at least one object-oriented language).\n"
                "- **Database & Querying**: **SQL** (PostgreSQL, MySQL) and database management concepts.\n"
                "- **Web & Frameworks**: JavaScript, React, Node.js, and .NET.\n"
                "- **Foundations**: Data Structures & Algorithms (DSA), System Design, and Problem Solving.\n\n"
                "MLRIT provides structured CRT modules covering Aptitude, Verbal, Soft Skills, and Hands-on Coding to prepare students for top MNCs."
            )
            return {
                "answer": answer,
                "sources": ["lib/placements.ts"],
                "navigation_target": "placements",
                "navigation_url": "/placements/overview",
                "confidence": 1.0,
                "query_type": "general",
            }

        if re.search(r"\b(how many|number of) students (were |got )?placed\b|\bhow many offers\b|\bplaced last year\b", query_lower) and self.placement_index.year_stats:
            latest = self.placement_index.latest_year_stat()
            answer = f"In the latest recorded placement season (**{latest['year']}**), MLRIT students secured **{latest['offers']} job offers** from **{latest['companies']} companies**, with a highest package of **{latest['highest']:g} LPA**.\n\n"
            answer += "Recent yearly offer breakdown:\n"
            for row in self.placement_index.year_stats[:4]:
                answer += f"- **{row['year']}**: {row['offers']} offers ({row['companies']} companies, top package {row['highest']:g} LPA)\n"
            return {
                "answer": answer,
                "sources": ["lib/placements.ts"],
                "navigation_target": "placements",
                "navigation_url": "/placements/statistics",
                "confidence": 1.0,
                "query_type": "general",
            }

        if re.search(r"\bplacement (percentage|rate)\b|\bpercentage of (students )?placed\b", query_lower) and not (
            self.conversational_resolver and self.conversational_resolver.is_placement_verification_or_challenge(message, conversation_history)
        ):
            rate = self.placement_index.placement_rate or COLLEGE_INFO.get("placement_rate", "81%")
            answer = f"MLRIT maintains a consistent placement rate of **{rate} and above** every year across 21 years of academic excellence, with graduates placed in top global MNCs and core engineering firms."
            return {
                "answer": answer,
                "sources": ["lib/placements.ts"],
                "navigation_target": "placements",
                "navigation_url": "/placements/overview",
                "confidence": 1.0,
                "query_type": "general",
            }

        if re.search(r"\b(contact|reach|phone|email|call).*(placement|tpo)\b|\b(placement|tpo).*(contact|reach|phone|email)\b|\bwho is the placement officer\b|\bwho is responsible for placements\b", query_lower) and self.placement_index.get_contacts():
            answer = "**Placements Cell Contacts**:\n\n"
            for c in self.placement_index.get_contacts():
                answer += f"- **{c['name']}** — {c['designation']}"
                if c.get("phones"):
                    answer += f" | Phone: {', '.join(c['phones'])}"
                if c.get("email"):
                    answer += f" | Email: {c['email']}"
                if c.get("purpose"):
                    answer += f"\n  *{c['purpose']}*\n"
                else:
                    answer += "\n"
            return {
                "answer": answer.strip(),
                "sources": ["lib/placements.ts"],
                "navigation_target": "placements",
                "navigation_url": "/placements/support",
                "confidence": 1.0,
                "query_type": "general",
            }

        if re.search(r"\blist of recruiters\b|\brecruiters list\b|\bwhich companies (recruit|hire|visit)\b|\bcompanies visit\b", query_lower) and self.placement_index.recruiters:
            answer = "**Top recruiting companies at MLRIT** include:\n\n" + ", ".join(self.placement_index.recruiters)
            return {
                "answer": answer,
                "sources": ["lib/placements.ts"],
                "navigation_target": "placements",
                "navigation_url": "/placements/recruiters",
                "confidence": 1.0,
                "query_type": "general",
            }

        if re.search(r"\blatest placement (statistics|stats)\b|\bplacement statistics for\b|\bplacement record\b", query_lower) and self.placement_index.year_stats:
            answer = "**Year-by-year placement statistics**:\n\n"
            for row in self.placement_index.year_stats:
                answer += f"- **{row['year']}**: {row['offers']} offers, {row['companies']} companies, highest package {row['highest']:g} LPA\n"
            return {
                "answer": answer,
                "sources": ["lib/placements.ts"],
                "navigation_target": "placements",
                "navigation_url": "/placements/statistics",
                "confidence": 1.0,
                "query_type": "general",
            }

        # ─── Campus Fast Facts: Transport (Phase 2 fast index) ─────────────────────────
        # Specific route-number / stop-name queries resolve as zero-LLM dict/list lookups
        # against CampusIndex (lib/transport-routes.ts). Must run BEFORE Website Content
        # Summaries below — its "transport" topic's broader "bus"/"transport" keywords
        # would otherwise catch these first and give a generic LLM-summarized answer
        # instead of the specific route actually asked for.
        route_num_match = re.search(r"\broute\s*(?:number|no\.?)?\s*(\d+)\b", query_lower)
        route_hits = []
        if route_num_match:
            route_hits = self.campus_index.get_route(int(route_num_match.group(1)))
        elif any(k in query_lower for k in ["bus", "route", "transport"]):
            area_match = re.search(r"\b(?:to|for|near)\s+(.+?)\??$", query_lower)
            if area_match:
                route_hits = self.campus_index.search_routes(area_match.group(1).strip())
        if route_hits:
            answer = "Here's the matching bus route information:\n\n"
            for r in route_hits[:3]:
                answer += (
                    f"- **Route {r['route_number']}** — stops: {', '.join(r['stops'][:8])}"
                    + (f", +{len(r['stops']) - 8} more" if len(r['stops']) > 8 else "") + "\n"
                    f"  Incharge: {r.get('incharge_name') or 'N/A'} ({r.get('incharge_contact') or 'N/A'}) | "
                    f"Driver: {r.get('driver_name') or 'N/A'} ({r.get('driver_contact') or 'N/A'})\n"
                )
            return {
                "answer": answer,
                "sources": [],
                "navigation_target": "transport",
                "navigation_url": WEBSITE_ROUTES["transport"],
                "confidence": 1.0,
                "query_type": "general",
            }

        # ─── Website Content Summaries ──────────────────────────────────────────────────
        # Knowledge-hierarchy stage: "does an official website page already contain the
        # answer?" — checked BEFORE the hand-authored Structured Knowledge fallback and
        # BEFORE hybrid retrieval. Topics like placements, placement statistics,
        # recruiters, admissions, scholarships, fees, hostel, cafeteria, sports,
        # transport, research, innovation, IQAC, and regulations already have real,
        # maintained content on the Next.js site (lib/placements.ts, lib/info-pages.ts,
        # lib/research.ts, or the page itself) — website_content.py extracts that real
        # text and asks the LLM for a short conversational summary of it (one direct LLM
        # call, NOT a Chroma/BM25/CrossEncoder retrieval). If the query names an explicit
        # department (e.g. "CSE placements"), detect_website_topic() defers so it falls
        # through to the existing department-scoped RAG path below. If extraction or
        # summarization fails for any reason, falls through to Structured Knowledge.
        web_dept = self.query_router.extract_department(message)
        with profiler.stage("Website Lookup"):
            web_topic = detect_website_topic(message, department=web_dept)
        if web_topic:
            # Phase 3 (multi-question batching): when this sub-question is part of
            # a multi-part message, defer the actual Groq summarization call so
            # `chat()` can combine it with any OTHER website-content sub-questions
            # from the same message into one call (see chat()'s grouping logic).
            # Text extraction (cheap, no LLM) still happens eagerly so a failed
            # extraction falls through to the normal single-question path below
            # exactly as before.
            if defer_llm and web_topic not in (
                "fee_structure", "hostel", "admissions_eligibility", "facilities_amenities",
                "rankings_awards", "about_institution", "student_activities",
            ):
                page_text = get_page_text(web_topic)
                if page_text:
                    return {
                        "answer": None, "sources": [], "navigation_target": None, "navigation_url": None,
                        "confidence": 1.0, "query_type": "general",
                        "_deferred_kind": "website", "_topic_key": web_topic, "_query": message, "_page_text": page_text,
                    }
                # No extractable text — fall through exactly like the non-deferred path.
            with profiler.stage("Website Lookup"):
                web_result = await summarize_website_content(
                    web_topic, message, self.rag_engine.llm, profiler=profiler, live_website=self.live_website
                )
            if web_result and web_result.get("answer", "").strip():
                logger.info(f"[Session: {session_id}] Website content match: '{message}' -> {web_topic}")
                return web_result
            logger.warning(f"[Session: {session_id}] Website content summarization failed for '{web_topic}', falling back")

        # ─── Structured Knowledge Layer ─────────────────────────────────────────────────
        # Fallback hand-authored knowledge for topics with NO real page/content anywhere
        # on the site (library and alumni are external-only; wifi, medical, attendance
        # have no dedicated page; academics/facilities/campus_life are generic listings
        # without one page to summarize) — see structured_topics.py's module docstring
        # for the full list of what moved to Website Content Summaries above.
        with profiler.stage("Structured Lookup"):
            structured_topic = detect_structured_topic(message, department=web_dept)
        # "academics" carries generic keywords ("department", "branch", "curriculum")
        # that also match "which departments have AI courses?"-style queries — those
        # belong to the dedicated departments picker/entity-linking flow above and
        # below, not this hand-authored blurb, so defer to that flow instead.
        if structured_topic == "academics" and match_canonical_route(query_lower) == "departments":
            structured_topic = None
        if structured_topic in ("facilities", "campus_life") and any(k in query_lower for k in ["recruit", "recruiter", "placement", "package", "hiring", "company", "companies"]):
            structured_topic = None
        if structured_topic:
            logger.info(f"[Session: {session_id}] Structured topic match: '{message}' -> {structured_topic}")
            return build_structured_response(structured_topic)

        # ─── Labs & Equipment Query Intercept ────────────────────────────────────────
        is_system_query = any(phrase in query_lower for phrase in ["how many systems", "how many computer", "number of systems", "number of computer", "system count", "computer count"])
        # Word-boundary match — a plain substring check would false-positive on words like
        # "available" or "collaborate", which contain "lab" without meaning "laboratory".
        is_lab_query = any(re.search(r'\b' + k + r'\b', query_lower) for k in ["lab", "labs", "laboratory", "laboratories", "equipment"]) or is_system_query
        
        if is_lab_query:
            # 1. Determine if the user is asking specifically about system count/computers
            is_asking_about_system_count = is_system_query or any(
                phrase in query_lower 
                for phrase in [
                    "how many systems", "how many computer", "how many pc", "how many workstation",
                    "number of systems", "number of computer", "number of pc", "number of workstation",
                    "system count", "computer count", "pc count", "workstation count",
                    "count of systems", "count of computer", "count of pc",
                    "quantity of systems", "quantity of computer", "quantity of pc",
                    "systems count", "computers count", "pcs count"
                ]
            ) or (
                ("how many" in query_lower or "number of" in query_lower or "count" in query_lower) and 
                ("system" in query_lower or "computer" in query_lower or "pc" in query_lower or "pcs" in query_lower)
            )

            # 2. Check if the user is asking about a specific lab by name
            specific_labs = {}
            for dept, labs_list in self.labs_directory.directory.items():
                for lab in labs_list:
                    # Clean the lab name to allow flexible matching (e.g. "Java Programming Lab" -> "java programming")
                    lab_name_clean = lab["name"].lower()
                    # Remove common suffixes like "lab", "laboratory"
                    lab_name_clean = re.sub(r"\s+labs?\b|\s+laborator(y|ies)\b", "", lab_name_clean).strip()
                    
                    # If the lab name (or cleaned lab name) is mentioned in the query
                    if lab_name_clean in query_lower:
                        if dept.upper() not in specific_labs:
                            specific_labs[dept.upper()] = []
                        # Avoid duplicates
                        if lab not in specific_labs[dept.upper()]:
                            specific_labs[dept.upper()].append(lab)

            # If they matched specific labs, answer specifically for those labs
            if specific_labs:
                answer = "Here is the information about the specific laboratory you requested:\n\n"
                nav_target = None
                nav_url = None
                for dept_name, labs in specific_labs.items():
                    nav_target = dept_name.lower()
                    nav_url = f"/departments/{nav_target}"
                    answer += f"**In the {dept_name} Department**:\n"
                    for lab in labs:
                        # Extract or clean the system count based on the query type
                        match_count = re.search(r"(\d+\s+systems?)", lab["description"], re.IGNORECASE)
                        if is_asking_about_system_count:
                            if match_count:
                                answer += f"- **{lab['name']}**: Equipped with **{match_count.group(1)}**.\n"
                            else:
                                answer += f"- **{lab['name']}**: Specific system count is not specified (Focus: {lab['description']}).\n"
                        else:
                            clean_desc = re.sub(r"^\s*\d+\s+systems?\s*[\u2014\u2013-]\s*", "", lab["description"], flags=re.IGNORECASE)
                            answer += f"- **{lab['name']}**\n  *Equipment/Focus*: {clean_desc}\n"
                
                first_dept = list(specific_labs.keys())[0]
                answer += f"\nWould you like to navigate to the official {first_dept} page for more details?"
                return {
                    "answer": answer,
                    "sources": [{"file": "Department Directory", "page": 1, "department": first_dept, "snippet": "Specific Lab Query"}],
                    "navigation_target": nav_target,
                    "navigation_url": nav_url,
                    "confidence": 1.0,
                    "query_type": "department",
                }

            # 3. Fall back to department labs if a department is specified — or, when
            # the current message is ambiguous on its own (no department named),
            # inherit whatever department the conversation was already about (e.g.
            # "Tell me about CSE." followed by "What laboratories are available?").
            # An explicit department in THIS message always wins over history.
            extracted_dept = self.query_router.extract_department(message)
            dept_key = None
            if extracted_dept:
                dept_key = extracted_dept.lower().replace(" ", "-")
            elif conversation_history:
                dept_key = self._infer_context_department(conversation_history, profiler=profiler)

            if dept_key:
                with profiler.stage("Labs Lookup"):
                    labs = self.labs_directory.get_labs_for_department(dept_key)
                dept_name = dept_key.upper()
                
                if labs:
                    if is_asking_about_system_count:
                        answer = f"Here is the system count for the laboratories in the **{dept_name} Department**:\n\n"
                        has_counts = False
                        for lab in labs[:12]:
                            match_count = re.search(r"(\d+\s+systems?)", lab["description"], re.IGNORECASE)
                            if match_count:
                                answer += f"- **{lab['name']}**: {match_count.group(1)}\n"
                                has_counts = True
                            else:
                                answer += f"- **{lab['name']}**: Count not specified (Focus: {lab['description']})\n"
                        if len(labs) > 12:
                            answer += f"\n*And {len(labs) - 12} more labs...*"
                        if not has_counts:
                            answer += f"\nNote: The official syllabus/directory for the **{dept_name} Department** labs does not list individual computer system numbers."
                    else:
                        answer = f"The **{dept_name} Department** offers the following specialized laboratories and course-specific equipment:\n\n"
                        for lab in labs[:10]:
                            # Strip systems count
                            clean_desc = re.sub(r"^\s*\d+\s+systems?\s*[\u2014\u2013-]\s*", "", lab["description"], flags=re.IGNORECASE)
                            answer += f"- **{lab['name']}**\n  *Equipment/Focus*: {clean_desc}\n"
                        if len(labs) > 10:
                            answer += f"\n*And {len(labs) - 10} more advanced labs...*"
                    
                    answer += f"\n\nWould you like to navigate to the official {dept_name} page for complete details?"
                    return {
                        "answer": answer,
                        "sources": [{"file": "Department Directory", "page": 1, "department": dept_name, "snippet": f"Labs list for {dept_name}"}],
                        "navigation_target": dept_key,
                        "navigation_url": f"/departments/{dept_key}",
                        "confidence": 1.0,
                        "query_type": "department",
                    }

                # A specific department WAS named/inherited, but labs_directory has no
                # entry for it (e.g. CSE-DS, CSE-CS, IT, CSIT aren't in lib/dept-data.ts
                # yet) — say so honestly rather than silently falling through to the
                # generic campus-wide labs overview below, which would answer a
                # question about a specific department with unrelated department data.
                return {
                    "answer": f"I couldn't find official lab information for the {dept_name} department.",
                    "sources": [],
                    "navigation_target": dept_key if dept_key in WEBSITE_ROUTES else None,
                    "navigation_url": WEBSITE_ROUTES.get(dept_key),
                    "confidence": 0.0,
                    "query_type": "department",
                }

            # 4. General labs query (no specific department or specific lab was matched)
            if is_asking_about_system_count:
                answer = "**MLRIT Laboratory System Infrastructure Overview:**\n\n"
                answer += "Across all laboratories, MLRIT maintains over **800+ high-speed networked computer systems** equipped with webcams, headphones, and 1 Gbps high-speed internet connectivity.\n\n"
                answer += "- For example, the **CSE Department** labs alone operate over **497+ systems** across 12 specialized labs, with system counts ranging from 30 to 69 workstations per lab.\n"
                answer += "- Other department labs are equipped with specialized computing workstations (such as DSP labs and VLSI simulation systems) or heavy engineering setups (such as aeronautical flight simulators and CNC machinery).\n\n"
                answer += "To see the systems count for a specific lab, please specify the lab name (e.g. \"how many systems in Operating Systems Lab?\")."
            else:
                answer = "**MLRIT Laboratory Infrastructure Overview:**\n\n"
                answer += "MLRIT features world-class laboratory infrastructure, maintaining state-of-the-art computer systems alongside specialized aeronautical wind tunnels and advanced mechanical workshops.\n\n"
                answer += "**Specialized Equipment Highlights:**\n\n"
                answer += "- **Computing & AI**: NVIDIA A100/T4 GPUs, Apache Kafka data pipelines, and a simulated SOC (Security Operations Centre) running Splunk and IBM QRadar.\n"
                answer += "- **Electronics & Embedded Systems**: Advanced Cadence design suites, Xilinx FPGA development boards, and digital signal processors.\n"
                answer += "- **Aero & Mechanical Engineering**: ANSYS Fluent simulation servers, subsonic wind tunnel, and CNC milling and lathe centers.\n\n"
                answer += "For the complete list of lab courses offered by a specific branch, please query about that department (e.g. \"CSE labs\")."
            
            return {
                "answer": answer,
                "sources": [],
                "navigation_target": "research",
                "navigation_url": "/research",
                "confidence": 1.0,
                "query_type": "general",
            }

        # ─── Location / Address Intercept ───────────────────────────────────────────────
        # Canonical location intent — covers the bare word, common misspellings
        # ("loaction", "locaton"), and full-sentence phrasings ("where is MLRIT
        # located?", "college location") so every variant returns the same campus
        # location first, with Maps/Contact action buttons (navigation_target=
        # "location", rendered by the frontend's dedicated button case for that
        # target) instead of falling into the generic Contact intercept below (whose
        # answer is about phone/email, not where the campus is) or the RAG/navigation
        # fallback (which appends a raw mlrit.ac.in link to the answer text).
        LOCATION_PATTERNS = [
            r'\blocation\b', r'\baddress\b', r'\bwhere is mlrit\b', r'\bwhere is mlrit located\b',
            r'\bwhere is the college\b', r'\bwhere is the campus\b', r'\bcollege location\b',
            r'\bcampus location\b', r'\bhow to reach mlrit\b', r'\bdirections to mlrit\b',
        ]
        is_location_query = any(re.search(p, query_lower) for p in LOCATION_PATTERNS)
        if not is_location_query:
            # Typo tolerance — a single close match against "location"/"address" is
            # enough; the 0.8 ratio cutoff is strict enough that unrelated words
            # ("vacation", "education") never false-positive.
            words = re.findall(r"[a-z]+", query_lower)
            is_location_query = any(
                difflib.get_close_matches(w, ["location", "address"], n=1, cutoff=0.8) for w in words
            )
        if is_location_query:
            answer = (
                f"MLRIT is located in **{COLLEGE_INFO['location']}**.\n\n"
                f"You can view campus directions on [Google Maps](https://maps.app.goo.gl/UJSbCCDzhnMJ82Vd8) "
                f"or visit the [Contact page]({WEBSITE_ROUTES['contact']})."
            )
            return {
                "answer": answer,
                "sources": [],
                "navigation_target": "location",
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "general",
            }

        # Established / founded year
        if any(w in query_lower for w in ["established", "when was mlrit established", "founding year", "year of establishment", "founded in", "when was the college founded", "when was mlr founded", "when was college established"]):
            answer = (
                f"**MLR Institute of Technology (MLRIT)** was established in **{COLLEGE_INFO.get('established', '2005')}**.\n\n"
                f"It is an autonomous institution affiliated with **{COLLEGE_INFO.get('affiliation', 'JNTUH')}**, approved by AICTE, and accredited with **NAAC 'A' Grade**."
            )
            return {
                "answer": answer,
                "sources": ["lib/info-pages.ts"],
                "navigation_target": "about",
                "navigation_url": WEBSITE_ROUTES.get("about"),
                "confidence": 1.0,
                "query_type": "general",
            }

        # ─── Campus Contact & Services Intercept ───────────────────────────────────────
        # Short, generic keyword queries like "Phone number" or "Transport" would
        # otherwise retrieve unrelated syllabus content from RAG (e.g. Python
        # phone-validation exercises, the OSI Transport Layer). These have a single,
        # unambiguous known destination, so answer from that known data directly —
        # never let syllabus PDFs override obvious campus-service intent. "address"/
        # "location" are excluded here — they're claimed by the dedicated Location
        # Intercept immediately above.
        contact_exclude = ["ip address", "mac address", "memory address", "validate", "validation", "program", "course", "syllabus", "lab", "app", "api"]
        is_contact_query = (
            any(re.search(r'\b' + re.escape(k) + r'\b', query_lower) for k in
                ["phone number", "contact number", "phone", "email", "contact"])
            and not any(k in query_lower for k in contact_exclude)
        )
        if is_contact_query:
            answer = (
                "You can reach MLR Institute of Technology at:\n\n"
                "- **Phone**: +91 96522 26061\n"
                "- **Email**: info@mlrinstitutions.ac.in\n"
                "- **Address**: Dundigal, Hyderabad, Telangana\n\n"
                f"You can also visit the official [Contact Us page]({WEBSITE_ROUTES['contact']})."
            )
            return {
                "answer": answer,
                "sources": [],
                "navigation_target": "contact",
                "navigation_url": WEBSITE_ROUTES["contact"],
                "confidence": 1.0,
                "query_type": "general",
            }

        # Note: specific route-number/stop-name queries are already handled by the
        # "Campus Fast Facts: Transport" stage above (Phase 2), which runs before
        # Website Content Summaries. Anything reaching this point is either a broader
        # transport query that stage didn't claim, or one that skipped it for some
        # other reason — this generic pointer message is the final fallback.
        transport_exclude = ["protocol", "layer", "tcp", "udp", "osi", "network layer"]
        is_transport_query = (
            any(re.search(r'\b' + re.escape(k) + r'\b', query_lower) for k in ["transport", "bus", "bus facility", "bus route"])
            and not any(k in query_lower for k in transport_exclude)
        )
        if is_transport_query:
            answer = (
                "MLRIT provides bus transport facilities connecting the campus to various parts of Hyderabad. "
                "For routes, timings and fare details, please check the official Transport page or contact the administration."
            )
            return {
                "answer": answer,
                "sources": [],
                "navigation_target": "transport",
                "navigation_url": WEBSITE_ROUTES["transport"],
                "confidence": 1.0,
                "query_type": "general",
            }

        is_publications_query = any(
            k in query_lower for k in ["publication", "publications", "faculty publications", "research publications"]
        )
        if is_publications_query:
            answer = (
                "MLRIT faculty publish research across domains including AI, VLSI, communications and more. "
                "For the detailed list of faculty and research publications, please visit the Research & Publications page."
            )
            return {
                "answer": answer,
                "sources": [],
                "navigation_target": "publications",
                "navigation_url": WEBSITE_ROUTES["publications"],
                "confidence": 1.0,
                "query_type": "general",
            }

        # ─── Contextual Intent Enrichment ──────────────────────────────────────────────
        # A bare "yes"/"sure"/"go ahead" typed in reply to the assistant's own follow-up
        # question ("Want to know more about placements?") has no topic keyword of its
        # own and would otherwise fail the Scope Gate below. If the immediate last turn
        # was the assistant asking about a recognizable MLRIT topic, fold that topic into
        # the message before the gate runs, so the affirmation is correctly recognized as
        # in-scope and routed (department/general/navigation) using that same context.
        enriched_message = self.query_router.enrich_short_affirmation(message, conversation_history)
        if enriched_message != message:
            logger.info(f"[Session: {session_id}] Short affirmation enriched: '{message}' -> '{enriched_message}'")
            message = enriched_message

        # ─── MLRIT Scope Gate ───────────────────────────────────────────────────────────
        # A lightweight allow-list check — queries that don't plausibly relate to MLRIT
        # (general trivia, coding requests, unrelated topics) are declined here, before
        # ever reaching the RAG pipeline, instead of letting the LLM free-answer from
        # its own general knowledge.
        if not self.query_router.is_in_scope(message, conversation_history):
            with profiler.stage("Faculty Lookup"):
                live_fac_hit = self.live_faculty_resolver.lookup_faculty_by_name(message)
            if live_fac_hit:
                matches, is_live_fac, fac_ts = live_fac_hit
                logger.info(f"[Session: {session_id}] Scope Gate safety net: faculty match for '{message}'")
                return self.live_faculty_resolver.build_faculty_response(matches, is_live_fac, fac_ts)
            entity_hit = self.universal_entity_registry.resolve(message)
            if entity_hit:
                logger.info(f"[Session: {session_id}] Scope Gate safety net: universal entity match for '{message}'")
                return entity_hit
            live_discovered_urls = []
            if getattr(self.live_website, "enabled", False):
                live_discovered_urls = self.live_website.select_relevant_urls(message, max_urls=3)
                if not live_discovered_urls:
                    with profiler.stage("Live Website"):
                        live_discovered_urls = self.live_website.discover_targeted_for_query(message, max_fetches=4)
                        if live_discovered_urls:
                            self.rag_engine.clear_retrieval_cache()
            if live_discovered_urls:
                logger.info(
                    f"[Session: {session_id}] Scope Gate pass via live website URL(s): {live_discovered_urls}"
                )
            else:
                fuzzy_clarify = build_fuzzy_topic_clarification(raw_message)
                if fuzzy_clarify is not None:
                    return fuzzy_clarify
                return {
                    "answer": self.rag_engine.generate_off_topic_response(message, conversation_history),
                    "sources": [],
                    "navigation_target": None,
                    "navigation_url": None,
                    "confidence": 1.0,
                    "query_type": "out_of_scope",
                }

        # Classify the query
        query_type = self.query_router.classify_query(message)
        # Finer-grained intent (comparison, multi_part, faculty, hod, ...) — only
        # used from here down to pick the RAG retrieval profile (top_k,
        # candidate_k, force_rerank; see intent_router.INTENT_RETRIEVAL_PROFILE).
        # Everything ABOVE this point in the pipeline is unaffected by it.
        with profiler.stage("Intent Router"):
            intent = self.intent_router.classify(message, conversation_history)
        logger.info(f"[Session: {session_id}] Query type: {query_type}, intent: {intent}")

        # Handle navigation queries
        if query_type == "navigation":
            return await self._handle_navigation(message, session_id, conversation_history, on_token=on_token, profiler=profiler)

        # Handle department-specific queries (bare department names are
        # already intercepted earlier in _route_message — see "Bare
        # Department Overview" — so anything reaching here has extra wording,
        # e.g. "CSE placements", "CSE HOD", and keeps its specific handling).
        elif query_type == "department":
            return await self._handle_department_query(message, session_id, conversation_history, intent=intent, on_token=on_token, profiler=profiler, defer_llm=defer_llm)

        # Handle general queries
        else:
            return await self._handle_general_query(message, session_id, conversation_history, intent=intent, on_token=on_token, profiler=profiler)

    def _build_navigation_response(self, page_name: str, url: Optional[str]) -> Dict[str, Any]:
        """
        Shared navigation response builder — the single place that formats a
        "take me to X" answer. Used by both the navigation-first router (bare
        page names like "placements") and the existing verb-based navigation
        handler (e.g. "take me to the placements page"), so both paths return
        the exact same response shape.
        """
        # "departments" is a generic query (no specific department named) — don't
        # auto-navigate to UG; let the frontend show UG/PG choice buttons instead.
        if page_name == "departments":
            return {
                "answer": (
                    "MLRIT offers both [Undergraduate](/departments/ug) and [Postgraduate](/departments/pg) departments. "
                    "Which department or program are you interested in?"
                ),
                "sources": [],
                "navigation_target": "departments",
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "navigation",
            }

        display_name = NAVIGATION_FRIENDLY_NAMES.get(page_name, page_name.replace("-", " ").title())
        if url:
            answer = f"You can visit the [{display_name}]({url}) for complete details."
        else:
            answer = f"Here's what I can share about **{display_name}** — let me know which specific details you'd like!"

        return {
            "answer": answer,
            "sources": [],
            "navigation_target": page_name,
            "navigation_url": url,
            "confidence": 1.0,
            "query_type": "navigation",
        }

    async def _answer_with_rag(
        self,
        query: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        department: Optional[str] = None,
        intent: Optional[str] = None,
        on_token: Optional[Any] = None,
        profiler: Optional[RequestProfiler] = None,
    ) -> Dict[str, Any]:
        """
        Shared entry point for every RAG call site — non-streaming (on_token is
        None) delegates straight to rag_engine.answer_with_rag exactly as before.
        Streaming (on_token given) instead drains rag_engine.answer_with_rag_stream,
        forwarding each token as it's produced and assembling the same
        {"answer", "sources", "confidence"} shape once the stream ends, so every
        caller downstream (nav_target logic, entity linkification, follow-ups)
        works identically either way.
        """
        profiler = profiler or get_noop_profiler()
        if on_token is None:
            return await self.rag_engine.answer_with_rag(
                query, conversation_history=conversation_history, department=department, intent=intent,
                profiler=profiler,
            )

        chunks: List[str] = []
        sources: List[Dict[str, Any]] = []
        confidence = 0.5
        for event in self.rag_engine.answer_with_rag_stream(
            query, conversation_history=conversation_history, department=department, intent=intent,
            profiler=profiler,
        ):
            if event["type"] == "token":
                chunks.append(event["text"])
                on_token(event["text"])
            else:
                sources = event["sources"]
                confidence = event["confidence"]
        return {"answer": "".join(chunks), "sources": sources, "confidence": confidence}

    async def _handle_navigation(
        self,
        message: str,
        session_id: str,
        conversation_history: List[Dict[str, str]],
        on_token: Optional[Any] = None,
        profiler: Optional[RequestProfiler] = None,
    ) -> Dict[str, Any]:
        """Handle navigation-type queries."""
        page_name, url = self.query_router.extract_navigation_target(message)

        if page_name and (url or page_name == "departments"):
            return self._build_navigation_response(page_name, url)

        # Could not find a specific route — use RAG to answer
        rag_result = await self._answer_with_rag(message, conversation_history, on_token=on_token, profiler=profiler)

        # Same rule as the department handlers (item 8): no retrieved context means
        # no trustworthy basis for an answer — say so instead of letting the LLM
        # free-answer from an empty context.
        if not rag_result["sources"]:
            return {
                "answer": "I couldn't find specific information on that. Feel free to ask about admissions, departments, placements, syllabus, or campus facilities.",
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 0.0,
                "query_type": "navigation",
            }

        return {
            "answer": rag_result["answer"],
            "sources": rag_result["sources"],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": rag_result["confidence"],
            "query_type": "navigation",
        }

    async def _handle_department_query(
        self,
        message: str,
        session_id: str,
        conversation_history: List[Dict[str, str]],
        intent: Optional[str] = None,
        on_token: Optional[Any] = None,
        profiler: Optional[RequestProfiler] = None,
        defer_llm: bool = False,
    ) -> Dict[str, Any]:
        """Handle department-specific queries using RAG."""
        profiler = profiler or get_noop_profiler()
        department = self.query_router.extract_department(message)

        # Check if there's also a navigation target for the department — needed
        # either way (deferred or not), so compute it once up front.
        nav_target = None
        nav_url = None
        if department:
            dept_key = department.lower().replace(" ", "-")
            if dept_key in WEBSITE_ROUTES:
                nav_target = dept_key
                nav_url = WEBSITE_ROUTES[dept_key]

        # Phase 3 (multi-question batching): when part of a multi-part message,
        # retrieve now (retrieval quality/logic unchanged — this sub-question
        # still gets its own real retrieval) but defer the Groq generation call
        # so `chat()` can combine it with any OTHER department-scoped
        # sub-question that shares this same department into ONE Groq call.
        # Never used with streaming (on_token is always None for a deferred
        # sub-question — multi-part questions aren't wired to /chat/stream).
        if defer_llm and on_token is None:
            retrieved = self.rag_engine.retrieve_context(
                message, department=department, intent=intent or "department", profiler=profiler,
            )
            if department and not retrieved["sources"]:
                return {
                    "answer": f"I couldn't find official information for the {department} department.",
                    "sources": [], "navigation_target": nav_target, "navigation_url": nav_url,
                    "confidence": 0.0, "query_type": "department",
                }
            return {
                "answer": None, "sources": retrieved["sources"], "navigation_target": nav_target,
                "navigation_url": nav_url, "confidence": retrieved["confidence"], "query_type": "department",
                "_deferred_kind": "dept_rag", "_query": message, "_context": retrieved["context"],
                "_department_key": department,
            }

        rag_result = await self._answer_with_rag(
            message,
            conversation_history=conversation_history,
            department=department,
            intent=intent or "department",
            on_token=on_token,
            profiler=profiler,
        )

        # No chunks matched this specific department — never let the LLM answer from
        # an empty/cross-department context. Say so plainly instead (see item 1: the
        # retrieval layer no longer falls back to other departments on a miss, so an
        # empty result here means "no official content for this department", full stop).
        if department and not rag_result["sources"]:
            q_low = message.lower()
            if any(w in q_low for w in ("placement", "placements", "package", "recruiter", "recruiters")):
                return {
                    "answer": (
                        f"Department-specific placement statistics for **{department}** are not separately published on the MLRIT website. "
                        f"All official placement offer counts and package figures are published institute-wide.\n\n"
                        f"You can view overall figures on the [Placement Statistics](/placements/statistics) page or contact the Training & Placement Cell at placements@mlrit.ac.in / +91 98499 91299."
                    ),
                    "sources": [],
                    "navigation_target": "placements",
                    "navigation_url": "/placements/statistics",
                    "confidence": 0.5,
                    "query_type": "department",
                }
            return {
                "answer": f"I couldn't find official information for the {department} department.",
                "sources": [],
                "navigation_target": nav_target,
                "navigation_url": nav_url,
                "confidence": 0.0,
                "query_type": "department",
            }

        return {
            "answer": rag_result["answer"],
            "sources": rag_result["sources"],
            "navigation_target": nav_target,
            "navigation_url": nav_url,
            "confidence": rag_result["confidence"],
            "query_type": "department",
        }

    # ─── Interactive Syllabus Selection Helpers ──────────────────────────────────

    _REGULATION_ORDER = ("r25", "r22", "mlr20", "mlr18")
    _SYLLABUS_DEPT_ORDER = (
        "cse", "aiml", "cse-ds", "ece", "eee", "mechanical", "aeronautical",
    )
    _SYLLABUS_DEPT_LABELS = {
        "cse": "CSE",
        "aiml": "AIML",
        "cse-ds": "CSE-DS",
        "ece": "ECE",
        "eee": "EEE",
        "mechanical": "Mechanical",
        "aeronautical": "Aeronautical",
    }
    _SYLLABUS_DEPT_FULL_NAMES = {
        "cse": "Computer Science and Engineering",
        "aiml": "Artificial Intelligence and Machine Learning",
        "cse-ds": "CSE (Data Science)",
        "ece": "Electronics and Communication Engineering",
        "eee": "Electrical and Electronics Engineering",
        "mechanical": "Mechanical Engineering",
        "aeronautical": "Aeronautical Engineering",
    }
    _SYLLABUS_PDF_PREFIX = {
        "cse": "cse",
        "aiml": "aiml",
        "cse-ds": "cse-ds",
        "ece": "ece",
        "eee": "eee",
        "mechanical": "mech",
        "aeronautical": "aero",
    }
    _SEM_LABELS = {
        1: "1-1 (Sem 1)",
        2: "1-2 (Sem 2)",
        3: "2-1 (Sem 3)",
        4: "2-2 (Sem 4)",
        5: "3-1 (Sem 5)",
        6: "3-2 (Sem 6)",
        7: "4-1 (Sem 7)",
        8: "4-2 (Sem 8)",
    }

    _ROMAN_NUMERALS = {
        "i": 1, "ii": 2, "iii": 3, "iv": 4,
        "v": 5, "vi": 6, "vii": 7, "viii": 8,
    }
    _YEAR_ORD_SUFFIX = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 5: "5th", 6: "6th", 7: "7th", 8: "8th"}
    _SYLLABUS_CONFIRM_RE = re.compile(
        r"^(?:(?:ok|okay|sure|yes|yep|yup|alright|please|go\s+ahead)\s+)*"
        r"(?:"
        r"(?:share|send|show|open|give(?:\s+me)?)\s+(?:it|them|that|the\s+(?:pdfs?|syllabus|syllabi|copies|links?|files?))"
        r"|(?:share|send|open|show(?:\s+me)?)"
        r"|(?:ok|okay|sure|yes|yep|yup|alright|yes\s+please|go\s+ahead)"
        r"|(?:the\s+)?(?:pdfs?|links?|copies)"
        r")[\s?!.]*$",
        re.IGNORECASE,
    )

    @staticmethod
    def _normalize_syllabus_query(text: str) -> str:
        q = re.sub(r"[,;/()\[\]]+", " ", (text or "").lower().strip())
        q = re.sub(r"\s+", " ", q).strip()
        q = re.sub(r"\bb\s*\.?\s*tech\b", "btech", q)
        q = re.sub(r"\bm\s*\.?\s*tech\b", "mtech", q)
        # Normalize spaced regulation codes ("r 22" -> "r22", "mlr 20" -> "mlr20")
        q = re.sub(r"\b(r)\s*(25|24|22)\b", r"\1\2", q)
        q = re.sub(r"\b(mlr)\s*(20|18)\b", r"\1\2", q)
        # Convert hyphenated Roman/mixed semester specs ("III- 1", "iii-i", "IV - II", "3 - 1") -> "3-1"
        roman_map = CollegeAssistant._ROMAN_NUMERALS
        ord_suffix = CollegeAssistant._YEAR_ORD_SUFFIX

        def _repl_roman_pair(m: re.Match) -> str:
            left, right = m.group(1), m.group(2)
            l_val = roman_map.get(left, left)
            r_val = roman_map.get(right, right)
            return f"{l_val}-{r_val}"

        q = re.sub(
            r"(?<![a-z0-9])(viii|vii|vi|iv|v|iii|ii|i|[1-8])\s*[-–—]+\s*(ii|i|\d)(?![a-z0-9])",
            _repl_roman_pair,
            q,
        )
        # Convert Roman numerals immediately before year/yr ("iii year", "iv yr") -> "3rd year"
        q = re.sub(
            r"(?<![a-z0-9])(iv|iii|ii|i)\s*(?:st|nd|rd|th)?\s*(?=y(?:ea)?rs?\b)",
            lambda m: f"{ord_suffix[roman_map[m.group(1)]]} ",
            q,
        )
        # Convert Roman numerals immediately before sem/semester ("i semester", "ii sem") -> "1st semester"
        q = re.sub(
            r"(?<![a-z0-9])(viii|vii|vi|iv|v|iii|ii|i)\s*(?:st|nd|rd|th)?\s*(?=sem(?:ester)?s?\b)",
            lambda m: f"{ord_suffix[roman_map[m.group(1)]]} ",
            q,
        )
        q = re.sub(r"\b([1-8])\s+(st|nd|rd|th)\b", r"\1\2", q)
        return re.sub(r"\s+", " ", q).strip()

    @staticmethod
    def _has_fuzzy_syllabus_word(q_norm: str) -> bool:
        exact_phrases = (
            "syllabus", "syllabi", "syllabuses", "syallabus", "sylabus",
            "sylllabus", "sillabus", "syllbus", "syllabous", "syallbus",
            "course structure",
        )
        if any(p in q_norm for p in exact_phrases):
            return True
        tokens = [t for t in re.findall(r"[a-z]{5,}", q_norm)]
        for tok in tokens:
            if difflib.get_close_matches(tok, ["syllabus", "syllabi"], n=1, cutoff=0.78):
                return True
        return False

    @staticmethod
    def _has_fuzzy_curriculum_kw(q_norm: str) -> bool:
        if CollegeAssistant._has_fuzzy_syllabus_word(q_norm):
            return True
        exact_kw = ("subject", "subjects", "subjekt", "subjekts", "curriculum", "curiculum", "curriculam")
        if any(re.search(r"\b" + re.escape(w) + r"\b", q_norm) for w in exact_kw):
            return True
        for tok in re.findall(r"[a-z]{5,}", q_norm):
            if difflib.get_close_matches(tok, ["subjects", "subject", "curriculum"], n=1, cutoff=0.8):
                return True
        return False

    def _extract_syllabus_program(self, message: str, q_norm: str) -> Optional[str]:
        # Ignore implicit "first year" -> "Freshman" mapping when user didn't say "freshman"
        cleaned_msg = re.sub(r"\bfirst\s+year\b", "", q_norm)
        # Prefer longest/explicit syllabus dept token first
        if re.search(r"\b(?:cse-?ds|csd|data\s+science)\b", q_norm):
            return "cse-ds"
        if re.search(r"\b(?:aiml|csm|ai\s*&?\s*ml|artificial\s+intelligence)\b", q_norm):
            return "aiml"
        if re.search(r"\b(?:mech|mechanical)\b", q_norm):
            return "mechanical"
        if re.search(r"\b(?:aero|aerospace|aeronautical)\b", q_norm):
            return "aeronautical"
        if re.search(r"\b(?:cse|computer\s+science)\b", q_norm):
            return "cse"
        if re.search(r"\bece\b|\belectronics\b", q_norm):
            return "ece"
        if re.search(r"\beee\b|\belectrical\b", q_norm):
            return "eee"
        if "freshman" in q_norm or "h&s" in q_norm:
            return "freshman"
        program = self.query_router.extract_department(cleaned_msg)
        if not program:
            return None
        key = program.lower().replace(" ", "-")
        alias_map = {
            "csd": "cse-ds",
            "cse-data-science": "cse-ds",
            "data-science": "cse-ds",
            "mech": "mechanical",
            "mechanical-engineering": "mechanical",
            "aero": "aeronautical",
            "aerospace": "aeronautical",
            "aeronautical-engineering": "aeronautical",
        }
        return alias_map.get(key, key)

    def _resolve_complete_syllabus_pdf(self, program_key: str, reg_key: str) -> Optional[Dict[str, str]]:
        prefix = self._SYLLABUS_PDF_PREFIX.get(program_key, program_key)
        filename = f"{prefix}-{reg_key}-syllabus.pdf"
        candidate = Path(FRONTEND_ROOT) / "public" / "syllabus" / filename
        if candidate.exists():
            try:
                with candidate.open("rb") as fh:
                    if not fh.read(5).startswith(b"%PDF"):
                        return None
            except OSError:
                return None
            label_dept = self._SYLLABUS_DEPT_LABELS.get(program_key, program_key.upper())
            return {
                "label": f"Download {label_dept} {reg_key.upper()} Syllabus PDF",
                "url": f"/syllabus/{filename}",
            }
        return None

    def _try_syllabus_flow(
        self,
        message: str,
        session_id: str,
        conversation_history: List[Dict[str, str]],
    ) -> Optional[Dict[str, Any]]:
        q_norm = self._normalize_syllabus_query(message)
        active_state = self._syllabus_state.get(session_id)

        # Recover active/recent syllabus state from explicit conversation_history if needed
        last_asst_low = ""
        if conversation_history:
            last_asst_low = next(
                (t.get("content", "") for t in reversed(conversation_history) if t.get("role") == "assistant"),
                "",
            ).lower()

        if active_state is None and conversation_history:
            is_delivered_syllabus_msg = (
                "subjects included:" in last_asst_low
                or "explore other regulations" in last_asst_low
                or "/syllabus/" in last_asst_low
            )
            asst_asks_syllabus = (
                not is_delivered_syllabus_msg
                and "regulation" in last_asst_low
                and "department" in last_asst_low
                and "semester" in last_asst_low
            )
            if asst_asks_syllabus:
                recovered = {"regulation": None, "department": None, "year": None, "sem": None}
                for turn in conversation_history[-6:]:
                    if turn.get("role") != "user":
                        continue
                    t_norm = self._normalize_syllabus_query(turn.get("content", ""))
                    if reg_m := re.search(r"\b(r25|r24|r22|mlr20|mlr18)\b", t_norm):
                        recovered["regulation"] = reg_m.group(1)
                    if dept_m := self._extract_syllabus_program(turn.get("content", ""), t_norm):
                        recovered["department"] = dept_m
                    if ys_m := re.search(r"\b([1-4])-([12])\b", t_norm):
                        yr_v, sem_in_yr = int(ys_m.group(1)), int(ys_m.group(2))
                        recovered["year"] = yr_v
                        recovered["sem"] = (yr_v - 1) * 2 + sem_in_yr
                active_state = recovered

        # Handle confirmation/follow-up requests ("okay share it", "send it", "give me the pdf", "yes", "open it", "show me")
        is_confirmation_msg = bool(self._SYLLABUS_CONFIRM_RE.match(re.sub(r"[^\w\s]", " ", q_norm).strip()))
        if is_confirmation_msg:
            confirm_state = None
            if active_state:
                confirm_state = dict(active_state)
            elif (
                session_id in self._last_syllabus_context
                and ("syllabus" in last_asst_low or not conversation_history)
            ):
                confirm_state = dict(self._last_syllabus_context[session_id])

            if confirm_state is not None:
                c_reg = confirm_state.get("regulation")
                c_dept = confirm_state.get("department")
                c_sem = confirm_state.get("sem")
                if not c_reg or not c_dept or not c_sem:
                    missing = []
                    if not c_reg:
                        missing.append("Regulation (R25, R22, MLR20, or MLR18)")
                    if not c_dept:
                        missing.append("Department (e.g., CSE, AIML, ECE, EEE, Mechanical, Aeronautical)")
                    if not c_sem:
                        missing.append("Semester (e.g., 3-1)")
                    return {
                        "answer": (
                            "I'm ready to share the syllabus — I just need the missing detail(s): "
                            + ", ".join(missing)
                            + ".\n\nFor example, you can reply `R22 CSE 3-1`."
                        ),
                        "sources": [],
                        "navigation_target": "syllabus",
                        "navigation_url": None,
                        "confidence": 0.9,
                        "query_type": "academic",
                        "_skip_entity_scan": True,
                    }
                # All details already available -> jump directly to resolution below
                state = confirm_state
                is_short_selection = True
                is_fresh_syllabus_query = False
                reg_key = c_reg
                dept_key = c_dept
                year_num = confirm_state.get("year") or ((c_sem + 1) // 2)
                sem_num = c_sem
                # Fast-forward past parsing by setting a flag
                _confirmed_ready = True
            else:
                _confirmed_ready = False
        else:
            _confirmed_ready = False

        # Allow graceful cancellation while syllabus clarification is active
        if active_state and re.fullmatch(
            r"(?:cancel|stop|never\s*mind|nevermind|forget\s+it|no\s+thanks|exit|quit)",
            re.sub(r"[^\w\s]", "", q_norm).strip(),
        ):
            self._syllabus_state.pop(session_id, None)
            return {
                "answer": "No problem! Feel free to ask anything else about MLRIT.",
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "general",
            }

        # 1. Exact course code lookup (e.g., "course code A6CS15")
        code_match = re.search(r"\b([a-zA-Z]\d[a-zA-Z]{2}\d{2})\b", message)
        if code_match and ("course code" in q_norm or " code" in q_norm or q_norm.startswith("code")):
            code_hits = self.syllabus_index.find_course_by_code(code_match.group(1))
            if code_hits:
                answer = f"**{code_match.group(1).upper()}** matches:\n\n"
                for hit in code_hits[:10]:
                    answer += f"- **{hit['title']}** — {hit['program'].upper()}, {hit['regulation'].upper()}, Semester {hit['sem']}\n"
                answer += "\nYou can also explore other regulations, departments and semesters on the [official MLRIT syllabus page](/examinations/syllabus)."
                return {
                    "answer": answer,
                    "sources": [],
                    "navigation_target": "syllabus",
                    "navigation_url": None,
                    "confidence": 1.0,
                    "query_type": "academic",
                    "_skip_entity_scan": True,
                }
            return {
                "answer": f"I couldn't find confirmed syllabus details for course code \"{code_match.group(1).upper()}\". Could you double-check the code or share the department and regulation?",
                "sources": [],
                "navigation_target": "syllabus",
                "navigation_url": "/examinations/syllabus",
                "confidence": 0.0,
                "query_type": "academic",
            }

        # 2. General regulation rules query without syllabus lookup (e.g. "tell me about R22 regulation")
        has_syllabus_word = self._has_fuzzy_syllabus_word(q_norm)
        is_explicit_step_reply = q_norm.startswith(("select regulation ", "select department ", "select semester "))
        if (
            not is_explicit_step_reply
            and not active_state
            and not has_syllabus_word
            and re.search(r"\b(r22|r25|mlr20|mlr18)\b", q_norm)
            and any(w in q_norm for w in ["regulation", "regulations", "rules", "credit", "credits", "attendance"])
        ):
            reg_m = re.search(r"\b(r22|r25|mlr20|mlr18)\b", q_norm)
            target_reg = reg_m.group(1).upper()
            answer = (
                f"**{target_reg} Academic Regulation — MLRIT:**\n\n"
                f"- **Framework:** Autonomous Choice-Based Credit System (CBCS) adhering to AICTE and UGC guidelines.\n"
                f"- **Credit Structure:** 160 total credits required for the award of B.Tech degree.\n"
                f"- **Assessment:** 40% Continuous Internal Evaluation (CIE) and 60% Semester End Examinations (SEE).\n"
                f"- **Attendance:** Minimum 75% attendance required in each course to be eligible for end examinations.\n\n"
                f"You can review complete academic rules on the [Academic Regulations page](/examinations/regulations)."
            )
            return {
                "answer": answer,
                "sources": ["lib/info-pages.ts"],
                "navigation_target": "examinations",
                "navigation_url": "/examinations/regulations",
                "confidence": 1.0,
                "query_type": "academic",
            }

        year_word_match = re.search(r"\b(first|second|third|fourth|final|1st|2nd|3rd|4th)\s*(?:yr|year)\b", q_norm)
        year_map = {
            "first": 1, "1st": 1,
            "second": 2, "2nd": 2,
            "third": 3, "3rd": 3,
            "fourth": 4, "4th": 4,
            "final": 4,
        }
        has_curriculum_kw = self._has_fuzzy_curriculum_kw(q_norm)
        has_sem_code = bool(re.search(r"\b[1-8]-[12]\b", q_norm))
        has_sem_word = bool(
            re.search(r"\bsem(?:ester)?\s*[1-8]\b", q_norm)
            or re.search(r"\b(first|1st|second|2nd|third|3rd|fourth|4th|fifth|5th|sixth|6th|seventh|7th|eighth|8th|i|ii)\s*sem(?:ester)?\b", q_norm)
        )

        # Never swallow rank/cutoff/placement/faculty/hostel/fee/admission queries unless syllabus is explicitly named
        if _confirmed_ready:
            year_ord_words = {1: "first-year", 2: "second-year", 3: "third-year", 4: "fourth-year"}
            sem_in_yr_words = {1: "first-semester", 2: "second-semester"}
            avail_programs = self.syllabus_index.get_programs()
        else:
            explicit_non_syllabus = any(
                re.search(r"\b" + re.escape(w) + r"\b", q_norm)
                for w in [
                    "eamcet", "eapcet", "cutoff", "cutoffs", "rank", "closing rank", "fee", "fees",
                    "hostel", "placement", "placements", "hod", "faculty", "admission", "admissions",
                    "timetable", "timetables", "result", "results", "club", "clubs",
                ]
            )
            if explicit_non_syllabus and not has_syllabus_word:
                if active_state:
                    self._syllabus_state.pop(session_id, None)
                return None

            is_fresh_syllabus_query = (
                not is_explicit_step_reply
                and (
                    has_syllabus_word
                    or any(k in q_norm for k in [
                        "subjects in", "subjects for", "semester subjects", "which subjects",
                        "curriculum for", "what subjects", "list of subjects", "subjects of",
                    ])
                    or (has_sem_code and (has_curriculum_kw or (not active_state and len(q_norm.split()) <= 5)))
                    or (bool(year_word_match) and has_curriculum_kw)
                    or ("subject" in q_norm and any(w in q_norm for w in ["sem", "semester", "year"]))
                )
            )

            # Short or combined follow-up when syllabus state is active (e.g., "R22 , III- 1 CSE", "CSE 3-1", "3-1", "1st sem")
            is_short_selection = False
            if is_explicit_step_reply:
                is_short_selection = True
            elif not is_fresh_syllabus_query and active_state is not None and not explicit_non_syllabus:
                word_cnt = len(q_norm.split())
                if word_cnt <= 12 and (
                    re.search(r"\b(r25|r24|r22|mlr20|mlr18)\b", q_norm)
                    or (self._extract_syllabus_program(message, q_norm) is not None)
                    or has_sem_code
                    or has_sem_word
                    or bool(year_word_match)
                ):
                    is_short_selection = True

            # Also catch single-turn combined specs without the word "syllabus" when unambiguous (e.g. "R22 , III- 1 CSE" or "CSE R22 3-1")
            if not is_fresh_syllabus_query and not is_short_selection and not explicit_non_syllabus:
                has_reg_tok = bool(re.search(r"\b(r25|r24|r22|mlr20|mlr18)\b", q_norm))
                has_dept_tok = self._extract_syllabus_program(message, q_norm) in self.syllabus_index.get_programs()
                if has_reg_tok and has_dept_tok and (has_sem_code or has_sem_word or bool(year_word_match)):
                    is_fresh_syllabus_query = True

            if not is_fresh_syllabus_query and not is_short_selection:
                if active_state is not None:
                    self._syllabus_state.pop(session_id, None)
                return None

            # Parse regulation, department, year, and semester from current message
            reg_match = re.search(r"\b(r25|r24|r22|mlr20|mlr18)\b", q_norm)
            msg_reg = reg_match.group(1) if reg_match else None
            msg_dept = self._extract_syllabus_program(message, q_norm)

            # Also check if message mentioned an unsupported B.Tech/PG dept (e.g., "IT syllabus", "MBA syllabus", "CSIT syllabus")
            if not msg_dept:
                fallback_dept = self.query_router.extract_department(re.sub(r"\bfirst\s+year\b", "", q_norm))
                if fallback_dept:
                    msg_dept = fallback_dept.lower().replace(" ", "-")

            msg_year = year_map.get(year_word_match.group(1)) if year_word_match else None
            msg_sem = None
            invalid_sem_code: Optional[str] = None

            year_sem_match = re.search(r"\b([1-8])-([12])\b", q_norm)
            if year_sem_match:
                yr_v = int(year_sem_match.group(1))
                sem_in_yr = int(year_sem_match.group(2))
                if 1 <= yr_v <= 4:
                    msg_year = yr_v
                    msg_sem = (yr_v - 1) * 2 + sem_in_yr
                else:
                    invalid_sem_code = f"{yr_v}-{sem_in_yr}"
            else:
                # Check digit out-of-range hyphenated sem codes like "3-5" or "5-3"
                bad_dash = re.search(r"\b(\d)-(\d)\b", q_norm)
                if bad_dash and bad_dash.group(2) not in ("1", "2"):
                    invalid_sem_code = f"{bad_dash.group(1)}-{bad_dash.group(2)}"
                else:
                    # Ordinal semester within year: "third year first semester", "3rd year 1st sem", or "1st sem"
                    ord_sem_in_yr = re.search(r"\b(first|1st|i|second|2nd|ii)\s*sem(?:ester)?\b", q_norm)
                    explicit_sem_num = re.search(r"\bsem(?:ester)?\s*(\d{1,2})\b", q_norm)
                    ord_abs_sem = re.search(r"\b(third|3rd|fourth|4th|fifth|5th|sixth|6th|seventh|7th|eighth|8th)\s*sem(?:ester)?\b", q_norm)
                    ord_abs_map = {"third": 3, "3rd": 3, "fourth": 4, "4th": 4, "fifth": 5, "5th": 5, "sixth": 6, "6th": 6, "seventh": 7, "7th": 7, "eighth": 8, "8th": 8}

                    effective_year = msg_year or (active_state.get("year") if (active_state and not is_fresh_syllabus_query) else None)
                    if ord_sem_in_yr:
                        sem_token = ord_sem_in_yr.group(1)
                        part_idx = 1 if sem_token in ("first", "1st", "i") else 2
                        if effective_year in (1, 2, 3, 4):
                            msg_year = effective_year
                            msg_sem = (effective_year - 1) * 2 + part_idx
                        else:
                            msg_sem = part_idx
                            msg_year = 1
                    elif ord_abs_sem:
                        msg_sem = ord_abs_map[ord_abs_sem.group(1)]
                        msg_year = (msg_sem + 1) // 2
                    elif explicit_sem_num:
                        sem_val = int(explicit_sem_num.group(1))
                        if 1 <= sem_val <= 2 and effective_year in (1, 2, 3, 4):
                            msg_year = effective_year
                            msg_sem = (effective_year - 1) * 2 + sem_val
                        elif 1 <= sem_val <= 8:
                            msg_sem = sem_val
                            msg_year = (sem_val + 1) // 2
                        else:
                            invalid_sem_code = f"Semester {sem_val}"

            # Handle clearly out-of-range semester immediately (e.g. "R22 CSE 5-1" or "Sem 10")
            if invalid_sem_code:
                return {
                    "answer": f"**{invalid_sem_code}** isn't a valid B.Tech semester (valid semesters are **1-1** through **4-2**). Please reply with a valid semester code like **3-1**.",
                    "sources": [],
                    "navigation_target": "syllabus",
                    "navigation_url": "/examinations/syllabus",
                    "confidence": 0.5,
                    "query_type": "academic",
                }

            # Build / merge state
            if is_fresh_syllabus_query and not is_short_selection:
                state = {
                    "regulation": msg_reg,
                    "department": msg_dept,
                    "year": msg_year,
                    "sem": msg_sem,
                }
            else:
                state = dict(active_state or {"regulation": None, "department": None, "year": None, "sem": None})
                prior_year = state.get("year")
                if msg_reg:
                    state["regulation"] = msg_reg
                if msg_dept:
                    state["department"] = msg_dept
                # If user had specified a year earlier (e.g. 3rd year) and now supplied a semester
                if msg_sem:
                    if prior_year and not msg_year and not year_sem_match and msg_sem in (1, 2):
                        state["sem"] = (prior_year - 1) * 2 + msg_sem
                        state["year"] = prior_year
                    elif prior_year and msg_year and msg_year != prior_year and not is_fresh_syllabus_query:
                        state["year"] = msg_year
                        state["sem"] = msg_sem
                    else:
                        state["sem"] = msg_sem
                        state["year"] = msg_year or ((msg_sem + 1) // 2)
                elif msg_year:
                    state["year"] = msg_year

            reg_key = state.get("regulation")
            dept_key = state.get("department")
            year_num = state.get("year")
            sem_num = state.get("sem")

            if dept_key == "freshman":
                dept_key = None
                state["department"] = None
                if not year_num:
                    year_num = 1
                    state["year"] = 1

            avail_programs = self.syllabus_index.get_programs()
            year_ord_words = {1: "first-year", 2: "second-year", 3: "third-year", 4: "fourth-year"}
            sem_in_yr_words = {1: "first-semester", 2: "second-semester"}
        if dept_key and dept_key not in avail_programs:
            valid_dept_labels = ", ".join(self._SYLLABUS_DEPT_LABELS.get(d, d.upper()) for d in self._SYLLABUS_DEPT_ORDER if d in avail_programs)
            self._syllabus_state.pop(session_id, None)
            return {
                "answer": (
                    f"Detailed semester syllabi aren't indexed separately for **{dept_key.upper()}** here yet. "
                    f"Available departments in our syllabus index: **{valid_dept_labels}**.\n\n"
                    f"You can also browse all programmes on the [Syllabus Portal](/examinations/syllabus)."
                ),
                "sources": [],
                "navigation_target": "syllabus",
                "navigation_url": "/examinations/syllabus",
                "confidence": 0.5,
                "query_type": "academic",
            }

        # Validate regulation even when department is not selected yet (e.g. "R24 syllabus")
        if reg_key and reg_key not in self._REGULATION_ORDER:
            valid_all_regs = ", ".join(r.upper() for r in self._REGULATION_ORDER)
            if dept_key and dept_key in avail_programs:
                dept_disp = self._SYLLABUS_DEPT_LABELS.get(dept_key, dept_key.upper())
                dept_regs = [r for r in self._REGULATION_ORDER if r in self.syllabus_index.get_regulations(dept_key)]
                valid_regs_str = ", ".join(r.upper() for r in dept_regs) or valid_all_regs
                state["regulation"] = None
                self._syllabus_state[session_id] = state
                return {
                    "answer": (
                        f"The **{reg_key.upper()}** regulation isn't available for **{dept_disp}**. "
                        f"Available regulations for {dept_disp}: **{valid_regs_str}**.\n\n"
                        f"Please share one of those regulations"
                        + ("" if sem_num else " (and your semester, e.g. `R22 3-1`)")
                        + ", or explore other regulations, departments and semesters on the [official MLRIT syllabus page](/examinations/syllabus)."
                    ),
                    "sources": [],
                    "navigation_target": "syllabus",
                    "navigation_url": None,
                    "confidence": 0.7,
                    "query_type": "academic",
                    "_skip_entity_scan": True,
                }
            state["regulation"] = None
            self._syllabus_state[session_id] = state
            return {
                "answer": (
                    f"The **{reg_key.upper()}** regulation isn't published in MLRIT's syllabus records. "
                    f"Available regulations are **{valid_all_regs}**.\n\n"
                    "Please reply with one of those regulations (and department/semester if needed), "
                    "or explore all regulations, departments and semesters on the [official MLRIT syllabus page](/examinations/syllabus)."
                ),
                "sources": [],
                "navigation_target": "syllabus",
                "navigation_url": None,
                "confidence": 0.7,
                "query_type": "academic",
                "_skip_entity_scan": True,
            }

        # Validate compatibility when both department and regulation are provided
        if dept_key and reg_key:
            dept_regs = [r for r in self._REGULATION_ORDER if r in self.syllabus_index.get_regulations(dept_key)]
            if reg_key not in dept_regs:
                dept_disp = self._SYLLABUS_DEPT_LABELS.get(dept_key, dept_key.upper())
                valid_regs_str = ", ".join(r.upper() for r in dept_regs)
                state["regulation"] = None
                self._syllabus_state[session_id] = state
                return {
                    "answer": (
                        f"The **{reg_key.upper()}** regulation isn't available for **{dept_disp}**. "
                        f"Available regulations for {dept_disp}: **{valid_regs_str}**.\n\n"
                        f"Please share one of those regulations" + ("" if sem_num else " (and your semester, e.g. `R22 3-1`)") + "."
                    ),
                    "sources": [],
                    "navigation_target": "syllabus",
                    "navigation_url": "/examinations/syllabus",
                    "confidence": 0.7,
                    "query_type": "academic",
                }

        self._syllabus_state[session_id] = state
        selected_snapshot = {
            "regulation": reg_key,
            "department": dept_key,
            "year": year_num,
            "sem": sem_num,
        }

        # Consolidated Single Clarification Prompt when ANY of reg_key / dept_key / sem_num is missing
        if not reg_key or not dept_key or not sem_num:
            missing_lines: List[str] = []
            example_parts: List[str] = []
            if not reg_key:
                avail_regs_list = (
                    [r.upper() for r in self._REGULATION_ORDER if r in self.syllabus_index.get_regulations(dept_key)]
                    if dept_key
                    else ["R25", "R22", "MLR20", "MLR18"]
                )
                missing_lines.append(f"- **Regulation:** e.g. R22 (available: {', '.join(avail_regs_list)})")
                example_parts.append("R22")
            else:
                example_parts.append(reg_key.upper())

            if not dept_key:
                missing_lines.append("- **Department:** e.g. CSE (CSE, AIML, CSE-DS, ECE, EEE, Mechanical, Aeronautical)")
                example_parts.append("CSE")
            else:
                example_parts.append(self._SYLLABUS_DEPT_LABELS.get(dept_key, dept_key.upper()))

            if not sem_num:
                if year_num in (1, 2, 3, 4):
                    sem_example = f"{year_num}-1"
                    sem_choices = f"{year_num}-1 or {year_num}-2"
                    missing_lines.append(f"- **Semester:** {sem_choices}")
                else:
                    sem_example = "3-1"
                    missing_lines.append("- **Semester:** e.g. 3-1")
                example_parts.append(sem_example)

            example_combined = " ".join(example_parts)

            known_bits: List[str] = []
            if reg_key:
                known_bits.append(reg_key.upper())
            if dept_key:
                known_bits.append(self._SYLLABUS_DEPT_LABELS.get(dept_key, dept_key.upper()))
            if sem_num:
                known_bits.append(self._SEM_LABELS.get(sem_num, f"Sem {sem_num}").split()[0])
            elif year_num in year_ord_words:
                known_bits.append(f"{year_ord_words[year_num]} (Semester {year_num}-1 or {year_num}-2)")

            if not known_bits:
                lead = "Sure! Please provide your regulation, department, and semester so I can find the correct syllabus."
            else:
                lead = f"Got it — you're looking for the **{' '.join(known_bits)}** syllabus. Please provide the remaining details together:"

            only_missing_example = " ".join(
                p for p, needed in zip(example_parts, [not reg_key, not dept_key, not sem_num]) if needed
            )
            closing = (
                f"You can send them together, like `{only_missing_example or example_combined}`."
                if known_bits
                else f"You can send all three together, like `{example_combined}`."
            )

            answer = f"{lead}\n\n" + "\n".join(missing_lines) + f"\n\n{closing}"
            return {
                "answer": answer,
                "sources": [],
                "navigation_target": "syllabus",
                "navigation_url": None,
                "syllabus_ui": {
                    "step": "prompt",
                    "step_number": 1,
                    "title": "Syllabus Lookup",
                    "selected": selected_snapshot,
                    "options": [],
                    "complete_pdf": None,
                    "syllabus_page_url": "/examinations/syllabus",
                    "courses": [],
                },
                "confidence": 1.0,
                "query_type": "academic",
            }

        # Validate semester availability for selected dept & regulation
        dept_disp = self._SYLLABUS_DEPT_LABELS.get(dept_key, dept_key.upper())
        avail_sems = sorted(self.syllabus_index.data.get(dept_key, {}).get(reg_key, {}).keys())
        if sem_num not in avail_sems:
            sem_code = self._SEM_LABELS.get(sem_num, f"Sem {sem_num}").split()[0]
            valid_sem_codes = ", ".join(self._SEM_LABELS.get(s, f"Sem {s}").split()[0] for s in avail_sems)
            state["sem"] = None
            self._syllabus_state[session_id] = state
            return {
                "answer": (
                    f"The **{reg_key.upper()} {dept_disp}** syllabus for **Semester {sem_code}** isn't published in our records yet.\n\n"
                    f"Available semesters for {dept_disp} ({reg_key.upper()}): **{valid_sem_codes}**.\n\n"
                    f"You can pick one of those semesters or browse the [Syllabus Portal](/departments/syllabus/{dept_key}/{reg_key})."
                ),
                "sources": [],
                "navigation_target": "syllabus",
                "navigation_url": f"/departments/syllabus/{dept_key}/{reg_key}",
                "confidence": 0.6,
                "query_type": "academic",
            }

        # All 3 validated -> Return direct syllabus hyperlink + individual subject links
        complete_pdf = self._resolve_complete_syllabus_pdf(dept_key, reg_key)
        complete_pdf_path = (
            Path(FRONTEND_ROOT) / "public" / complete_pdf["url"].lstrip("/")
            if complete_pdf
            else None
        )
        courses = self.syllabus_index.get_courses_with_links(
            dept_key,
            reg_key,
            sem_num,
            complete_pdf_url=complete_pdf["url"] if complete_pdf else None,
            complete_pdf_path=complete_pdf_path,
        )
        sem_label = self._SEM_LABELS.get(sem_num, f"Semester {sem_num}")
        sem_code = sem_label.split()[0]
        yr_idx = (sem_num + 1) // 2
        sem_idx = 1 if sem_num % 2 == 1 else 2
        prose_desc = f"{year_ord_words.get(yr_idx, f'Year {yr_idx}')}, {sem_in_yr_words.get(sem_idx, f'Sem {sem_idx}')}"
        has_dept_syllabus_page = (
            dept_key in ("cse", "cse-ds", "aiml", "ece", "eee", "mechanical", "aeronautical")
            and reg_key in ("r25", "r22", "mlr20", "mlr18")
        )
        dept_page_url = f"/departments/syllabus/{dept_key}/{reg_key}" if has_dept_syllabus_page else None
        syllabus_portal_url = "/examinations/syllabus"

        dept_full = self._SYLLABUS_DEPT_FULL_NAMES.get(dept_key, dept_disp)
        dept_heading_label = f"{dept_full} ({dept_disp})" if dept_full.lower() != dept_disp.lower() else dept_disp
        lines = [f"Here are the syllabus copies for **{reg_key.upper()} {dept_heading_label}**, {prose_desc}."]
        if complete_pdf:
            lines.append(f"[View {reg_key.upper()} {dept_disp} {sem_code} syllabus]({complete_pdf['url']})")
        elif dept_page_url:
            lines.append(f"You can open the syllabus details on the [{dept_disp} {reg_key.upper()} Syllabus page]({dept_page_url}).")

        if courses:
            lines.append("**Subjects included:**")
            for c in courses:
                if c.get("pdf"):
                    lines.append(f"- [{c['code']} — {c['title']}]({c['pdf']})")
                else:
                    lines.append(f"- **{c['code']}** — {c['title']}")

        if complete_pdf and dept_page_url:
            closing_nav = (
                f"You can also view all semesters on the [{dept_disp} {reg_key.upper()} syllabus page]({dept_page_url}) "
                f"or explore other regulations, departments and semesters on the [official MLRIT syllabus page]({syllabus_portal_url})."
            )
        else:
            closing_nav = (
                f"You can also explore other regulations, departments and semesters on the "
                f"[official MLRIT syllabus page]({syllabus_portal_url})."
            )

        body_blocks = ["\n\n".join(lines[:2])]
        if len(lines) > 2:
            body_blocks.append("\n".join(lines[2:]))
        body_blocks.append(closing_nav)

        # Save last resolved syllabus for immediate follow-ups ("okay share it") and clear pending prompt
        self._last_syllabus_context[session_id] = {
            "regulation": reg_key,
            "department": dept_key,
            "year": year_num,
            "sem": sem_num,
        }
        self._syllabus_state.pop(session_id, None)

        return {
            "answer": "\n\n".join(b for b in body_blocks if b),
            "sources": [],
            "navigation_target": "syllabus",
            "navigation_url": None,
            "syllabus_ui": {
                "step": "result",
                "step_number": 2,
                "title": f"{dept_disp} · {reg_key.upper()} · {sem_label}",
                "selected": selected_snapshot,
                "options": [],
                "complete_pdf": complete_pdf,
                "syllabus_page_url": dept_page_url or syllabus_portal_url,
                "courses": [
                    {"code": c["code"], "title": c["title"], "pdf": c.get("pdf", "")}
                    for c in courses if c.get("code") and c.get("title")
                ],
            },
            "confidence": 1.0 if courses else 0.7,
            "query_type": "academic",
            "_skip_entity_scan": True,
        }

    def _build_general_faculty_prompt(self) -> Dict[str, Any]:
        """Ask which department's faculty to explore, listing actual website departments."""
        depts = self.department_index.departments or {}
        ug_links: List[str] = []
        pg_links: List[str] = []
        for slug, rec in depts.items():
            code = rec.get("code") or slug.upper()
            url = WEBSITE_ROUTES.get(slug, f"/departments/{slug}")
            if rec.get("level") == "ug":
                ug_links.append(f"[{code}]({url}#all-faculty)")
            elif rec.get("level") == "pg":
                pg_links.append(f"[{code}]({url}#all-faculty)")
        lines = [
            "Sure! Which department's faculty would you like to explore?",
            "",
        ]
        if ug_links:
            lines.append(f"**Undergraduate Departments:** {' · '.join(ug_links)}")
        if pg_links:
            lines.append(f"**Postgraduate Departments:** {' · '.join(pg_links)}")
        lines.append(
            "\nYou can reply with a department name (like **ECE**, **CSE**, or **MBA**), ask for **HODs**, or search by a faculty member's name."
        )
        return {
            "answer": "\n".join(lines),
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 1.0,
            "query_type": "faculty",
            "_skip_entity_scan": True,
        }

    def _handle_department_faculty_list(
        self, dept_key: str, profiler: Optional[RequestProfiler] = None
    ) -> Dict[str, Any]:
        """Shared handler for listing verified faculty members of a specific department."""
        profiler = profiler or get_noop_profiler()
        with profiler.stage("Faculty Lookup"):
            dept_faculty, is_live_fac, fac_ts = self.live_faculty_resolver.list_department_faculty(dept_key)
        nav_target = dept_key if dept_key in WEBSITE_ROUTES else None
        dept_url = f"{WEBSITE_ROUTES[dept_key]}#all-faculty" if nav_target else f"/departments/{dept_key}#all-faculty"
        if dept_faculty:
            answer = f"**{dept_key.upper()} Department Faculty**:\n\n"
            for person in dept_faculty[:20]:
                person_label = self.live_faculty_resolver.format_person_link(
                    person["name"], slug=person.get("slug"), department=person.get("department") or dept_key
                )
                tag = " (HOD)" if (person.get("is_hod") or person.get("isHod")) else ""
                answer += f"- {person_label}{tag} — {person['designation']}\n"
            if len(dept_faculty) > 20:
                answer += f"\n*And {len(dept_faculty) - 20} more faculty members...*"
            return {
                "answer": answer,
                "sources": [{
                    "file": "Live MLRIT Faculty Search" if is_live_fac else "Faculty Index (Local Fallback)",
                    "page": 1,
                    "department": dept_key.upper(),
                    "url": f"{self.live_website.base_url}/departments/{dept_key}" if is_live_fac else None,
                    "source_type": "live_web" if is_live_fac else "local_fallback",
                    "fetched_at": fac_ts,
                    "verified_live": is_live_fac,
                    "snippet": f"{len(dept_faculty)} faculty records",
                }],
                "navigation_target": nav_target,
                "navigation_url": dept_url,
                "confidence": 1.0 if is_live_fac else 0.75,
                "query_type": "department",
                "_skip_entity_scan": True,
            }
        return {
            "answer": f"I couldn't find official faculty records for the {dept_key.upper()} department.",
            "sources": [],
            "navigation_target": nav_target,
            "navigation_url": WEBSITE_ROUTES.get(dept_key),
            "confidence": 0.0,
            "query_type": "department",
            "_skip_entity_scan": True,
        }

    def _handle_department_catalog_query(self, message: str) -> Optional[Dict[str, Any]]:
        """
        Resolve institution-wide department, branch, and courses-offered listings
        directly without asking unnecessary UG/PG clarification when scope is clear.
        Reads department metadata dynamically from DepartmentIndex and pg/page.tsx.
        """
        q = re.sub(r"[^\w\s&-]", " ", (message or "").lower())
        q = re.sub(r"\s+", " ", q).strip()
        if not q:
            return None

        blockers = (
            "placement", "placements", "hod", "hods", "head", "heads",
            "fee", "fees", "syllabus", "curriculum", "cutoff", "cutoffs",
            "rank", "eamcet", "eapcet", "admission", "admissions", "eligibility",
            "scholarship", "scholarships", "club", "clubs", "lab", "labs",
            "faculty", "professor", "professors", "staff", "should i",
            "compare", "vs", "versus",
        )
        if any(re.search(r"\b" + re.escape(b) + r"\b", q) for b in blockers):
            return None

        # Never intercept a query naming a single specific department ("CSE department")
        if self.query_router.extract_department(q):
            return None

        is_pg = bool(
            re.search(
                r"\b(?:pg|postgraduate|post\s+graduate|post-graduate|m\.?\s*tech)\s+"
                r"(?:departments?|branches?|program(?:me)?s?|courses?|speciali[sz]ations?)\b"
                r"|\b(?:departments?|courses?|program(?:me)?s?|branches?)\s+(?:in|for|under)\s+"
                r"(?:pg|postgraduate|post\s+graduate|m\.?\s*tech)\b",
                q,
            )
        )
        is_ug = bool(
            re.search(
                r"\b(?:ug|undergraduate|under\s+graduate|under-graduate|b\.?\s*tech)\s+"
                r"(?:departments?|branches?|program(?:me)?s?|courses?)\b"
                r"|\b(?:engineering)\s+(?:departments?|branches?|courses?|program(?:me)?s?)\b"
                r"|\b(?:departments?|courses?|program(?:me)?s?|branches?)\s+(?:in|for|under)\s+"
                r"(?:ug|undergraduate|under\s+graduate|b\.?\s*tech)\b",
                q,
            )
        )
        is_all = bool(
            re.search(
                r"^(?:all\s+)?departments?$"
                r"|\b(?:list|show|explore|tell\s+me\s+about|what\s+are)\s+(?:all\s+)?(?:the\s+)?departments?\b"
                r"|\bcourses?\s+offered\b"
                r"|\bprogram(?:me)?s?\s+offered\b"
                r"|\bdegrees?\s+offered\b"
                r"|\bbranches?\s+offered\b"
                r"|\ball\s+departments\b",
                q,
            )
        )
        if not (is_pg or is_ug or is_all):
            return None

        depts = self.department_index.departments or {}
        ug_eng_lines: List[str] = []
        hs_line: Optional[str] = None
        for slug, rec in depts.items():
            if rec.get("level") != "ug":
                continue
            name = rec.get("name") or slug.upper()
            code = rec.get("code") or slug.upper()
            url = WEBSITE_ROUTES.get(slug, f"/departments/{slug}")
            label = f"[{name} ({code})]({url})" if code.lower() not in name.lower() else f"[{name}]({url})"
            if slug == "hs":
                hs_line = f"- {label} — First-year B.Tech foundation"
            else:
                ug_eng_lines.append(f"- {label}")

        # Dynamically read M.Tech tracks from pg/page.tsx so new PG tracks reflect automatically
        from data_paths import read_text
        mtech_tracks: List[Tuple[str, str, str]] = []
        pg_src = read_text("app/(frontend)/departments/pg/page.tsx", feature="PG catalog") or read_text("app/departments/pg/page.tsx", feature="PG catalog")
        if pg_src:
            for code_m, name_m, tag_m in re.findall(
                r"code:\s*'([^']+)'\s*,\s*name:\s*'([^']+)'\s*,\s*tag:\s*'([^']+)'",
                pg_src,
            ):
                mtech_tracks.append((code_m, name_m, tag_m))

        mba_rec = depts.get("mba", {})
        mba_name = mba_rec.get("name") or "Master of Business Administration (MBA)"
        mba_url = WEBSITE_ROUTES.get("mba", "/departments/mba")

        if is_ug and not is_pg:
            wants_branches = "branch" in q
            heading = "**MLRIT Undergraduate Engineering Branches (B.Tech):**" if wants_branches else "**MLRIT Undergraduate (UG) Departments:**"
            lines = [heading, ""]
            lines.extend(ug_eng_lines)
            if hs_line and not wants_branches:
                lines.append(hs_line)
            lines.append(f"\nExplore full details on the [Undergraduate Departments page](/departments/ug).")
            return {
                "answer": "\n".join(lines),
                "sources": [],
                "navigation_target": "ug",
                "navigation_url": "/departments/ug",
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        if is_pg and not is_ug:
            lines = ["**MLRIT Postgraduate (PG) Programmes & Departments:**", "", "**M.Tech Specialisations (2 Years):**"]
            if mtech_tracks:
                for code_m, name_m, tag_m in mtech_tracks:
                    lines.append(f"- **{name_m}** ({code_m}) — {tag_m}")
            else:
                lines.append("- **M.Tech** in Computer Science & Engineering, VLSI System Design, Power Systems, and Aerospace Propulsion")
            lines.append("\n**Management:**")
            lines.append(f"- [{mba_name}]({mba_url}) — 2-year postgraduate management programme")
            lines.append("\nExplore full details on the [Postgraduate Programmes page](/departments/pg).")
            return {
                "answer": "\n".join(lines),
                "sources": [],
                "navigation_target": "pg",
                "navigation_url": "/departments/pg",
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        # Combined departments / courses offered overview
        lines = [
            "**Programmes & Departments Offered at MLRIT:**",
            "",
            "**Undergraduate Programmes (B.Tech — Engineering Branches):**",
        ]
        lines.extend(ug_eng_lines)
        if hs_line:
            lines.append(hs_line)
        lines.append("\n**Postgraduate Programmes (M.Tech & MBA):**")
        if mtech_tracks:
            track_names = ", ".join(name_m for _, name_m, _ in mtech_tracks)
            lines.append(f"- **M.Tech Specialisations:** {track_names}")
        lines.append(f"- [{mba_name}]({mba_url})")
        lines.append("- **Doctoral (Ph.D.) Programmes:** Recognized research centers in engineering and sciences")
        lines.append(
            "\nYou can browse [Undergraduate Departments](/departments/ug) or [Postgraduate Programmes](/departments/pg)."
        )
        return {
            "answer": "\n".join(lines),
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 1.0,
            "query_type": "general",
            "_skip_entity_scan": True,
        }

    def _handle_department_comparison(self, message: str) -> Optional[Dict[str, Any]]:
        """Handles explicit side-by-side department comparisons (e.g. 'Compare CSE and AIML')."""
        if not re.search(r"\b(?:compare|comparison|vs\.?|versus|difference\s+between)\b", message, re.IGNORECASE):
            return None
        q_low = message.lower()
        ordered_patterns = [
            ("cse-ds", r"\b(?:cse[\s-]?ds|csd|data\s+science)\b"),
            ("cse-cs", r"\b(?:cse[\s-]?cs|cyber\s+security)\b"),
            ("aiml", r"\b(?:aiml|csm|ai\s*&?\s*ml|artificial\s+intelligence)\b"),
            ("csit", r"\bcsit\b"),
            ("cse", r"\b(?:cse|computer\s+science)\b"),
            ("ece", r"\b(?:ece|electronics\s+and\s+communication)\b"),
            ("eee", r"\beee\b"),
            ("mechanical", r"\b(?:mechanical|mech)\b"),
            ("aeronautical", r"\b(?:aeronautical|aero)\b"),
            ("mba", r"\bmba\b"),
            ("hs", r"\b(?:h\s*&\s*s|humanities\s+and\s+sciences)\b"),
            ("it", r"(?<![A-Za-z])IT(?![A-Za-z])|\binformation\s+technology\b"),
        ]
        found_keys: List[str] = []
        hits: List[Tuple[int, str]] = []
        for dk, pat in ordered_patterns:
            flags = 0 if dk == "it" and "information" not in pat else re.IGNORECASE
            m = re.search(pat, message if (dk == "it" and flags == 0) else q_low, flags)
            if m and dk not in found_keys:
                found_keys.append(dk)
                hits.append((m.start(), dk))
        if len(hits) < 2:
            return None
        hits.sort(key=lambda x: x[0])
        comp_keys = [dk for _, dk in hits[:3]]

        sections: List[str] = []
        sources: List[Dict[str, Any]] = []
        for dk in comp_keys:
            rec = self.department_index.get(dk) if self.department_index.has(dk) else {}
            title = rec.get("name") or dk.upper()
            degree = rec.get("degree") or ("MBA" if dk == "mba" else "B.Tech")
            intro = (rec.get("introduction") or rec.get("tagline") or "").strip().replace("\\'", "'").replace('\\"', '"')
            short_intro = " ".join(re.split(r"(?<=[.!?])\s+", intro)[:2]).strip() if intro else ""
            hod_line = ""
            hod_res = self.live_faculty_resolver.resolve_hod_for_department(dk)
            if hod_res and hod_res.get("answer"):
                first_l = [l.strip() for l in strip_source_metadata(hod_res["answer"]).splitlines() if l.strip()]
                if first_l:
                    hod_line = first_l[0]
            labs = self.labs_directory.get_labs_for_department(dk)
            url = WEBSITE_ROUTES.get(dk, f"/departments/{dk}")
            sec_lines = [f"[{title}]({url}) ({dk.upper()})"]
            if short_intro:
                sec_lines.append(short_intro)
            sec_lines.append(f"- **Programme:** {degree}")
            if hod_line:
                sec_lines.append(f"- **HOD:** {hod_line}")
            if labs:
                sec_lines.append(f"- **Specialized Labs:** {len(labs)} departmental labs (including {', '.join(l['name'] for l in labs[:3])})")
            sections.append("\n".join(sec_lines))
            sources.append({
                "file": f"{title} Department",
                "page": 1,
                "department": dk.upper(),
                "url": url,
                "source_type": "website_file",
                "verified_live": False,
                "snippet": short_intro[:150],
            })

        return {
            "answer": "**Department Comparison:**\n\n" + "\n\n".join(sections),
            "sources": sources,
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 1.0,
            "query_type": "department",
            "_skip_entity_scan": True,
        }

    async def _handle_department_overview(
        self,
        message: str,
        session_id: str,
        conversation_history: List[Dict[str, str]],
        on_token: Optional[Any] = None,
        profiler: Optional[RequestProfiler] = None,
        defer_llm: bool = False,
    ) -> Dict[str, Any]:
        """
        Handle department overview queries ("cse", "tell about cse", "tell me about
        the CSE department") deterministically and cleanly from verified DepartmentIndex,
        live website page checks (without dumping raw HTML/headers), live HOD lookup,
        and LabsDirectory — never failing over to raw RAG chunks during Groq 429.
        """
        profiler = profiler or get_noop_profiler()
        department = self.query_router.extract_department(message)
        dept_key = department.lower().replace(" ", "-") if department else None

        lookup_key = dept_key
        if lookup_key and not self.department_index.has(lookup_key):
            if "ds" in lookup_key or "data" in lookup_key:
                lookup_key = "cse-ds"
            elif "aiml" in lookup_key:
                lookup_key = "aiml"
            elif "mech" in lookup_key:
                lookup_key = "mechanical"
            elif "aero" in lookup_key:
                lookup_key = "aeronautical"

        dept_rec = self.department_index.get(lookup_key) if (lookup_key and self.department_index.has(lookup_key)) else {}
        dept_title = dept_rec.get("name") or (
            "Computer Science and Engineering (Cyber Security)" if lookup_key == "cse-cs" else (department.upper() if department else "Department")
        )
        dept_code = dept_rec.get("code") or (dept_key.upper() if dept_key else "")

        sources: List[Dict[str, Any]] = []
        verified_intake = None
        live_intro = None
        if lookup_key and lookup_key in WEBSITE_ROUTES and getattr(self.live_website, "enabled", False):
            try:
                with profiler.stage("Live Website"):
                    live_dept = self.live_website.fetch_page(WEBSITE_ROUTES[lookup_key], max_retries=0)
                if live_dept and live_dept.verified_live and live_dept.text:
                    sources.append({
                        "file": live_dept.title or f"{dept_title} Page",
                        "page": 1,
                        "department": dept_code or "General",
                        "url": live_dept.url,
                        "source_type": "live_web",
                        "fetched_at": live_dept.fetched_at_iso,
                        "verified_live": True,
                        "snippet": live_dept.text[:150],
                    })
                    intake_m = re.search(
                        r"\b(?:sanctioned\s+intake|annual\s+intake|intake)\s*[:\-]?\s*(\d{2,4})\b",
                        live_dept.text,
                        re.IGNORECASE,
                    )
                    if intake_m:
                        verified_intake = intake_m.group(1)
                    if not dept_rec.get("introduction"):
                        live_intro = clean_fallback_text(live_dept.text, query=f"{dept_title} overview program", max_items=3)
            except Exception as e:
                logger.warning(f"Department overview live fetch failed for {lookup_key}: {e}")

        if not sources and dept_rec:
            sources.append({
                "file": f"{dept_title} Overview",
                "page": 1,
                "department": dept_code or "General",
                "source_type": "local_fallback",
                "verified_live": False,
                "snippet": (dept_rec.get("introduction") or dept_rec.get("tagline") or "")[:150],
            })

        header = f"**{dept_title}**" + (f" ({dept_code})" if dept_code and dept_code.lower() not in dept_title.lower() else "")
        parts: List[str] = [header]

        intro = (dept_rec.get("introduction") or dept_rec.get("history") or "").strip().replace("\\'", "'").replace('\\"', '"')
        tagline = (dept_rec.get("tagline") or "").strip().replace("\\'", "'").replace('\\"', '"')
        wants_detailed_dept = bool(
            re.search(r"\b(?:complete|full|all\s+details|detailed|everything|labs?|laboratories|facilit(?:y|ies)|hod|head|achievements?)\b", message, re.I)
        )
        # Standalone single-department overviews include a concise 1-line HOD and 1-line
        # Labs summary; deferred multi-intent or fee/UG-scoped parts keep them omitted.
        include_summary_hod_labs = not defer_llm and not re.search(
            r"\b(?:undergraduate|undergrad|ug|fee|fees)\b", message, re.I
        )
        wants_hod_overview = bool(re.search(r"\b(?:hod|head)\b", message, re.I)) or wants_detailed_dept or include_summary_hod_labs
        wants_pg_overview = bool(re.search(r"\b(?:m\.?\s*tech|mtech|postgraduate|pg)\b", message, re.I))
        vision = (dept_rec.get("vision") or "").strip().replace("\\'", "'").replace('\\"', '"')
        if intro:
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", intro) if s.strip()]
            short_intro = " ".join(sentences[: (3 if wants_detailed_dept else 1)]).strip()
            if not wants_detailed_dept and not wants_pg_overview and re.search(r"\b(?:m\.?\s*tech|mtech|specializations?\s+in)\b", short_intro, re.I):
                if tagline and vision:
                    short_intro = f"{tagline} {vision}".strip()
                elif tagline:
                    short_intro = tagline
                elif vision:
                    short_intro = vision
            parts.append(short_intro)
        elif live_intro:
            parts.append(live_intro)
        elif tagline:
            parts.append(tagline)
        elif lookup_key == "cse-cs":
            parts.append(
                "The B.Tech program in Computer Science and Engineering (Cyber Security) focuses on network security, "
                "cryptography, ethical hacking, digital forensics, and secure systems engineering."
            )

        bullets: List[str] = []
        degree = dept_rec.get("degree") or ("B.Tech" if lookup_key == "cse-cs" else None)
        duration = dept_rec.get("duration") or ("4 Years" if lookup_key == "cse-cs" else None)
        if degree:
            prog_level = "Postgraduate" if (dept_rec.get("level") == "pg" or lookup_key == "mba") else "Undergraduate"
            prog_line = f"{degree} in {dept_title}" + (f" ({duration})" if duration else "")
            bullets.append(f"- **Programme ({prog_level}):** {prog_line}")
        if verified_intake:
            bullets.append(f"- **Intake:** {verified_intake} seats")

        if dept_key and wants_hod_overview:
            hod_res = self.live_faculty_resolver.resolve_hod_for_department(dept_key)
            if hod_res and hod_res.get("confidence", 0) >= 0.7 and hod_res.get("answer"):
                hod_lines = [l.strip() for l in strip_source_metadata(hod_res["answer"]).splitlines() if l.strip()]
                if hod_lines and hod_lines[0].lower().startswith("current **head"):
                    hod_entries = []
                    for hl in hod_lines[1:4]:
                        clean_hl = re.sub(r"^[-*•]\s+", "", hl).split(" — Specialization:")[0].strip()
                        if clean_hl:
                            hod_entries.append(clean_hl)
                    if hod_entries:
                        bullets.append(f"- **Head of Department (HOD):** {'; '.join(hod_entries)}")
                elif hod_lines:
                    bullets.append(f"- **Head of Department (HOD):** {hod_lines[0]}")
            elif dept_rec.get("hod_name"):
                role = dept_rec.get("hod_title") or "Head of Department"
                hod_link = self.live_faculty_resolver.format_person_link(
                    dept_rec["hod_name"], department=lookup_key or dept_key
                )
                bullets.append(f"- **Head of Department (HOD):** {hod_link} ({role})")

        if wants_detailed_dept or include_summary_hod_labs:
            with profiler.stage("Labs Lookup"):
                labs = self.labs_directory.get_labs_for_department(lookup_key or dept_key) if (lookup_key or dept_key) else None
            if labs:
                top_labs = ", ".join(l["name"] for l in labs[:3] if isinstance(l, dict) and l.get("name"))
                lab_line = f"{len(labs)} specialized laboratories" + (f" (including {top_labs})" if top_labs else "")
                bullets.append(f"- **Facilities & Laboratories:** {lab_line}")

        if bullets:
            parts.append("\n".join(bullets))

        nav_target = None
        nav_url = None
        route_key = lookup_key if (lookup_key and lookup_key in WEBSITE_ROUTES) else (dept_key if (dept_key and dept_key in WEBSITE_ROUTES) else None)
        if route_key:
            nav_target = route_key
            nav_url = WEBSITE_ROUTES[route_key]
            parts.append(f"Explore the [{dept_code or dept_title} department page]({nav_url}) for full curriculum and facilities.")

        return {
            "answer": "\n\n".join(parts),
            "sources": sources,
            "navigation_target": nav_target,
            "navigation_url": nav_url,
            "confidence": 1.0 if (dept_rec or sources) else 0.7,
            "query_type": "department",
            "_skip_entity_scan": True,
        }

    async def _handle_general_query(
        self,
        message: str,
        session_id: str,
        conversation_history: List[Dict[str, str]],
        intent: Optional[str] = None,
        on_token: Optional[Any] = None,
        profiler: Optional[RequestProfiler] = None,
    ) -> Dict[str, Any]:
        """Handle general college information queries using RAG and detect department navigation."""
        profiler = profiler or get_noop_profiler()
        query_lower = message.lower()

        # Canonical topic synonyms take priority (e.g. "eligibility", "recruiters", "curriculum")
        matched_route = match_canonical_route(query_lower)

        # Fall back to a plain route-key substring check for routes not covered above
        # (e.g. "iqac", "naac", "nba", "sports", "fees", "scholarships", "cafeteria", "clubs")
        if not matched_route:
            for route_key in WEBSITE_ROUTES:
                if route_key in ["home", "pg", "ug", "it", "x"]:
                    continue
                if re.search(r"\b" + re.escape(route_key) + r"\b", query_lower):
                    matched_route = route_key
                    break

        # Generic "departments" phrasing ("departments", "what departments are
        # available?", "list of departments", "show all departments") must give
        # the exact same short guiding question + UG/PG buttons as the bare-word
        # navigation path (_handle_navigation / detect_pure_navigation), instead
        # of running RAG and dumping a long paragraph. "which departments ..."
        # queries name specific departments in the answer, so they skip this and
        # fall through to RAG + entity linking below.
        if matched_route == "departments" and "which" not in query_lower:
            return self._build_navigation_response("departments", None)

        # Only navigate based on an explicit department keyword in the query itself.
        # We deliberately do NOT fall back to guessing a department from the top RAG
        # source's metadata — that guess is based on semantic similarity, not the
        # user's actual intent, and can point to an unrelated department page.
        #
        # Skip this for "which departments ..." queries (matched_route == "departments"):
        # DEPARTMENT_KEYWORDS' short, ambiguous entries (e.g. "ai" inside "AI courses")
        # would otherwise wrongly scope retrieval to a single department, when the
        # query is actually asking which departments qualify — the answer should name
        # whichever ones are actually relevant, found via entity linking below.
        dept = self.query_router.extract_department(message) if matched_route != "departments" else None

        # The current message is genuinely ambiguous on its own — inherit whatever
        # topic/department the conversation was already about (e.g. "Admissions"
        # then "What documents are required?"). An explicit topic in THIS message
        # always takes precedence over history.
        inferred_department = None
        has_college_wide_reset = bool(
            re.search(
                r"\b(?:in\s+mlrit|at\s+mlrit|mlrit|college|campus|activities|extracurricular|"
                r"clubs?|sports?|events?|hackathons?|fests?|apart\s+from\s+studies|fun)\b",
                query_lower,
            )
        )
        is_followup_phrasing = (
            _is_generic_followup(message, conversation_history)
            or bool(re.search(r"\b(?:its|their|that\s+department(?:'s)?)\b", query_lower))
            or (
                bool(re.match(r"^(?:and\s+)?(?:what|how)\s+about\b", query_lower))
                and not has_college_wide_reset
            )
        )
        if not matched_route and not dept and conversation_history and is_followup_phrasing:
            inferred_target, inferred_url = self._infer_context_route(conversation_history, profiler=profiler)
            if inferred_target:
                if inferred_url and inferred_url.startswith("/departments/") and "#" not in inferred_url:
                    inferred_department = inferred_target
                else:
                    matched_route = inferred_target

        # Bias retrieval toward the relevant department's syllabus when one is known
        # (explicit or inherited) — reuses the retriever's existing department filter.
        # Metadata on indexed chunks is Title Case (e.g. "AIML", "CSE-DS" — see
        # pdf_processor.get_department_from_path), so the filter value passed to RAG
        # must match that exact casing, NOT the lowercase-hyphenated route-key form
        # (e.g. "aiml") used for nav_target/nav_url elsewhere in this function.
        inferred_department_title = None
        if inferred_department:
            inferred_department_title = next(
                (v for v in DEPARTMENT_KEYWORDS.values() if v.lower().replace(" ", "-") == inferred_department),
                None,
            )
        rag_department = dept or inferred_department_title

        rag_result = await self._answer_with_rag(
            message,
            conversation_history=conversation_history,
            department=rag_department,
            intent=intent,
            on_token=on_token,
            profiler=profiler,
        )

        if rag_department and not rag_result["sources"]:
            dept_label = dept or inferred_department_title
            fallback_nav = (dept.lower().replace(" ", "-") if dept else inferred_department)
            return {
                "answer": f"I couldn't find official information for the {dept_label} department.",
                "sources": [],
                "navigation_target": fallback_nav if fallback_nav in WEBSITE_ROUTES else None,
                "navigation_url": WEBSITE_ROUTES.get(fallback_nav),
                "confidence": 0.0,
                "query_type": "general",
            }

        nav_target = None
        nav_url = None
        entities = None
        skip_entity_scan = False

        if matched_route:
            nav_target = matched_route
            if matched_route == "departments":
                # Only reachable here for "which departments ..." queries — the
                # generic case already returned early above. Link the specific
                # departments named in the answer (e.g. "Which departments have
                # AI courses?" -> CSE, AIML) via the existing entity registry
                # instead of the generic UG/PG picker.
                dept_entities = self._find_department_entities(rag_result["answer"])
                if dept_entities:
                    nav_target = None
                    entities = dept_entities
                else:
                    skip_entity_scan = True
            else:
                nav_url = WEBSITE_ROUTES[matched_route]
        elif inferred_department and is_followup_phrasing:
            nav_target = inferred_department
            nav_url = WEBSITE_ROUTES.get(inferred_department)
        elif dept:
            dept_key = dept.lower().replace(" ", "-")
            if dept_key in WEBSITE_ROUTES:
                nav_target = dept_key
                nav_url = WEBSITE_ROUTES[dept_key]

        result = {
            "answer": rag_result["answer"],
            "sources": rag_result["sources"],
            "navigation_target": nav_target,
            "navigation_url": nav_url,
            "confidence": rag_result["confidence"],
            "query_type": "general",
        }
        if entities is not None:
            result["entities"] = entities
        if skip_entity_scan:
            result["_skip_entity_scan"] = True
        return result

    def reindex_pdfs(self) -> Dict[str, Any]:
        """Trigger a full reindex of all PDFs, rebuilding both the vector store and BM25 index."""
        try:
            count = self.vector_store.reindex(PDF_DIR)

            self.bm25_index.rebuild(self.vector_store.get_all_documents())

            # Full rebuild re-indexed everything fresh, so refresh the manifest to match.
            manifest = {os.path.basename(p): compute_file_hash(p) for p in scan_pdfs(PDF_DIR)}
            save_manifest(INDEX_MANIFEST_PATH, manifest)

            return {
                "success": True,
                "message": f"Successfully reindexed {count} document chunks.",
                "chunk_count": count,
            }
        except Exception as e:
            logger.error(f"Reindex failed: {e}")
            return {
                "success": False,
                "message": f"Reindex failed: {str(e)}",
                "chunk_count": 0,
            }

    def get_health_info(self) -> Dict[str, Any]:
        """Return health and status information."""
        llm_summary = {}
        try:
            llm_summary = get_llm_manager().get_health_summary(probe_local=False)
        except Exception:
            pass
        try:
            vector_count = self.vector_store.get_collection_count()
            from pdf_processor import scan_pdfs
            pdf_list = scan_pdfs(PDF_DIR)
            return {
                "status": "healthy",
                "vector_count": vector_count,
                "pdf_count": len(pdf_list),
                "pdf_dir": PDF_DIR,
                "chroma_dir": CHROMA_PERSIST_DIR,
                "llm_mode": llm_summary.get("llm_mode"),
                "primary_provider": llm_summary.get("primary_provider"),
                "secondary_provider": llm_summary.get("secondary_provider"),
                "llm_ready": llm_summary.get("llm_ready"),
            }
        except Exception as e:
            return {
                "status": "degraded",
                "error": str(e),
                "vector_count": 0,
                "pdf_count": 0,
                "llm_mode": llm_summary.get("llm_mode"),
                "primary_provider": llm_summary.get("primary_provider"),
                "secondary_provider": llm_summary.get("secondary_provider"),
                "llm_ready": llm_summary.get("llm_ready"),
            }
