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
from live_faculty import LiveFacultyResolver, normalize_dept_key
from clubs_resolver import ClubsResolver
from response_formatter import strip_source_metadata, clean_fallback_text
from conversational_intelligence import (
    normalize_student_query,
    is_prompt_injection_attempt,
    build_security_refusal_response,
    detect_casual_turn,
    detect_ambiguous_or_offtopic,
)

logger = logging.getLogger(__name__)

NAVIGATION_FRIENDLY_NAMES = {
    "home": "Home Page",
    "admissions": "Admissions Page",
    "placements": "Placements Page",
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
    "naac": "NAAC Accreditation Page",
    "nirf": "NIRF Rankings Page",
    "research": "Research Page",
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
    "- **Admissions** — eligibility, EAMCET/ECET, management quota, documents, counselling\n"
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

        # ─── Response Cache ─────────────────────────────────────────────────
        # Stateless (no-conversation-history) questions are cached in-memory,
        # keyed by the normalized message. Frequently repeated factual/entity
        # questions ("placements", "who is the CSE HOD") are then answered
        # without re-running routing, retrieval, or any LLM call at all.
        self._response_cache: "OrderedDict[str, Tuple[Dict[str, Any], float]]" = OrderedDict()
        self._syllabus_state: Dict[str, Dict[str, Any]] = {}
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
        skip_keys = {"home", "search", "ug", "pg", "departments", "faculty"}
        acronyms = {"iqac", "naac", "nirf", "nba"}
        for key, url in WEBSITE_ROUTES.items():
            if key in skip_keys:
                continue
            if key in acronyms:
                label = key.upper()
            elif "-" in key or key in {"cse", "ece", "eee", "aiml", "mba"}:
                label = key.upper()
            else:
                label = key.capitalize()
            registry.setdefault(label, url)

        # Faculty & HODs — reuse the same name/url data used for direct lookups.
        for info in HOD_INFO.values():
            if info.get("name") and info.get("url"):
                registry.setdefault(info["name"], f"{info['url']}#all-faculty")
        for person in self.faculty_index.records:
            if person.get("name") and person.get("slug"):
                registry.setdefault(person["name"], f"/faculty/{person['slug']}")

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
        with profiler.stage("Context"):
            for turn in reversed(conversation_history):
                if turn.get("role") != "user":
                    continue
                content = turn.get("content", "")
                dept = self.query_router.extract_department(content)
                if dept:
                    return dept.lower().replace(" ", "-")
                q_low = content.lower()
                if any(
                    re.search(r"\b" + w + r"\b", q_low)
                    for w in ("hostel", "transport", "cafeteria", "library", "clubs", "admissions")
                ):
                    return None
            return None

    def _infer_context_route(
        self, conversation_history: List[Dict[str, str]], profiler=None
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Looks back through the most recent user turns for a topic (admissions,
        placements, research, examinations, a department, ...) the conversation was
        already about, so an ambiguous follow-up can inherit its navigation target.
        Returns (nav_target, nav_url) — both None if nothing is found. Only ever
        consulted when the current message resolves nothing on its own.
        """
        profiler = profiler or get_noop_profiler()
        with profiler.stage("Context"):
            for turn in reversed(conversation_history):
                if turn.get("role") != "user":
                    continue
                text = turn.get("content", "")
                text_lower = text.lower()
                canonical = match_canonical_route(text_lower)
                if canonical and canonical != "departments" and canonical in WEBSITE_ROUTES:
                    return canonical, WEBSITE_ROUTES[canonical]
                dept = self.query_router.extract_department(text)
                if dept:
                    dept_key = dept.lower().replace(" ", "-")
                    if dept_key in WEBSITE_ROUTES:
                        return dept_key, WEBSITE_ROUTES[dept_key]
            return None, None

    def _attach_entities(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """
        Scans the final answer text for mentions of known navigable entities
        (see `_build_entity_registry`). When 2+ distinct entities are mentioned,
        replaces the single navigation button with individually clickable entity
        links — otherwise the response (and its existing single-entity Smart
        Action navigation) is left untouched.
        """
        if result.get("_skip_entity_scan"):
            return result

        answer = result.get("answer")
        if not answer or not self.entity_regex:
            return result

        # Only bullet-list lines count as an enumerated entity — this is the shape
        # every genuine list response takes (HOD lists, faculty matches, department
        # lists, lab lists, ...) regardless of category. An entity mentioned once in
        # passing inside ordinary prose (e.g. a single-department answer that refers
        # to a related facility) must never downgrade a normal single-entity answer,
        # so free-flowing text is intentionally not scanned here.
        seen = {}
        for line in answer.splitlines():
            stripped = line.strip()
            if not (stripped.startswith("- ") or stripped.startswith("* ")):
                continue
            match = self.entity_regex.search(stripped)
            if match:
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

        cache_key = None
        if not conversation_history:
            cache_key = re.sub(r"\s+", " ", message.strip().lower())
            cached = self._cache_get(cache_key)
            if cached is not None:
                logger.info(f"[Session: {session_id}] Response cache hit for '{message[:60]}'")
                profiler.finalize(REQUEST_PIPELINE_STAGES)
                profiler.report()
                return dict(cached)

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
        sub_queries = None
        if is_prediction_trigger(message):
            with profiler.stage("Scenario Advisory"):
                priority_result = self.scenario_intent.detect(message, conversation_history)
            if priority_result:
                priority_result.pop("scenario_category", None)
                result = priority_result
                with profiler.stage("Response Format"):
                    result = self._attach_entities(result)
                    result = self._append_followups(result, message)
                if cache_key is not None:
                    self._cache_set(cache_key, result)
                profiler.finalize(REQUEST_PIPELINE_STAGES)
                profiler.report()
                return result

        sub_queries = self._split_into_subquestions(message)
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

            result = self._merge_multi_part_results(finished)
        else:
            result = await self._route_message(message, session_id, conversation_history, profiler=profiler)

        with profiler.stage("Response Format"):
            if result.get("answer"):
                result = dict(result)
                result["answer"] = strip_source_metadata(result["answer"])
            result = self._attach_entities(result)
            # For a multi-part message, judge "what was just asked" from its LAST part —
            # that's what the appended navigation/follow-ups are actually keyed off of.
            followup_context = sub_queries[-1] if sub_queries else message
            result = self._append_followups(result, followup_context)

        if cache_key is not None and not result.get("syllabus_ui") and not result.get("clubs_ui"):
            self._cache_set(cache_key, result)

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
            try:
                result = asyncio.run(
                    self._route_message(message, session_id, conversation_history, on_token=on_token, profiler=profiler)
                )
                with profiler.stage("Response Format"):
                    result = self._attach_entities(result)
                    result = self._append_followups(result, message)
                final_result.update(result)
            except Exception as e:
                logger.error(f"[Session: {session_id}] chat_stream worker failed: {e}", exc_info=True)
                final_result.update({
                    "answer": "I'm sorry, something went wrong while generating a response. Please try again.",
                    "sources": [], "navigation_target": None, "navigation_url": None,
                    "confidence": 0.0, "query_type": "general",
                })
            finally:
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
        Conservatively detects a genuinely multi-part message and splits it into
        independent sub-questions. Deliberately narrow — requires at least one '?' in
        the message (a strong multi-intent signal) so ordinary run-on single-intent
        sentences are never split. Returns None (no split) for anything else, so the
        normal single-message path is unaffected.
        """
        if message.count("?") < 1:
            return None
        # Protect honorifics (Dr., Mr., Prof.) and single-letter initials before sentence splitting
        masked = re.sub(
            r"\b(?:Dr|Mr|Mrs|Ms|Prof|Sri|Smt|Er|Hon|[A-Za-z])\.",
            lambda m: m.group(0)[:-1] + "\x00",
            message,
        )
        parts = [p.replace("\x00", ".").strip() for p in re.split(r"(?<=[.?!])\s+", masked) if p.strip()]
        meaningful = [p for p in parts if len(p.split()) >= 2]
        if len(meaningful) < 2 or len(meaningful) > 4:
            return None
        return meaningful

    @staticmethod
    def _merge_multi_part_results(results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Combines independently-routed sub-answers into one response. Navigation
        target/url is taken from the LAST part that resolved one — usually the most
        specific/actionable ask in a multi-part question.

        Sub-questions can independently trigger the same handler (e.g. "I got 25000
        rank." and "Can I get CSE?" both match the rank-prediction scenario), which
        would otherwise duplicate the same closing paragraph twice in the merged
        answer. Near-duplicate answers are collapsed here, keeping whichever
        version is longer/more specific (e.g. the one naming an actual department).
        """
        raw_answers = [r["answer"] for r in results if r.get("answer")]
        answers: List[str] = []
        for ans in raw_answers:
            dup_index = next(
                (i for i, kept in enumerate(answers) if difflib.SequenceMatcher(None, ans, kept).ratio() > 0.5),
                None,
            )
            if dup_index is None:
                answers.append(ans)
            elif len(ans) > len(answers[dup_index]):
                answers[dup_index] = ans

        merged_sources = []
        for r in results:
            merged_sources.extend(r.get("sources") or [])

        nav_target, nav_url = None, None
        for r in reversed(results):
            if r.get("navigation_target"):
                nav_target, nav_url = r["navigation_target"], r.get("navigation_url")
                break

        confidences = [r.get("confidence", 1.0) for r in results]
        return {
            "answer": "\n\n".join(answers),
            "sources": merged_sources,
            "navigation_target": nav_target,
            "navigation_url": nav_url,
            "confidence": min(confidences) if confidences else 1.0,
            "query_type": "general",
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
                if self.rag_engine:
                    self.rag_engine.clear_retrieval_cache()

            self.live_website = LiveWebsiteManager(
                embeddings=self.vector_store.embeddings,
                on_content_changed=_invalidate_caches_on_web_change,
            )
            self.live_faculty_resolver = LiveFacultyResolver(self.live_website, self.faculty_index)
            self.clubs_resolver = ClubsResolver(self.live_website)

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

        # ─── Conversational Greeting / Thanks / Acknowledgement ────────────────────────
        casual_reply = detect_casual_turn(
            raw_message,
            conversation_history=conversation_history,
            has_active_syllabus=bool(self._syllabus_state.get(session_id)),
        )
        if casual_reply is not None:
            return casual_reply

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
                    "[MLRIT Student ERP Portal](https://mlrit.ac.in) using your verified institutional login.\n"
                    "- **Faculty & Staff:** Access institutional administration, payroll, and grading modules via the authenticated "
                    "[MLRIT Faculty / Staff Portal](https://mlrit.ac.in).\n"
                    "- **Examinations Cell:** For formal grade transcripts and verification, contact the Controller of Examinations at `exambranch@mlrit.ac.in`."
                ),
                "sources": [],
                "navigation_target": "examinations",
                "navigation_url": "/academics/examinations",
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
        # Follow-ups like "Faculty", "What about placements?", "How are placements?",
        # or "What about labs?" right after discussing a department ("Tell me about CSE.")
        # inherit that department unless the user names a new department or says "overall".
        q_ctx_clean = re.sub(r"[^\w\s]", "", message.lower()).strip()
        q_ctx_clean = re.sub(r"\s+", " ", q_ctx_clean)
        if conversation_history and not self.query_router.extract_department(message) and not any(
            w in q_ctx_clean for w in ("overall", "all mlrit", "college wide", "entire college")
        ):
            context_dept_key = self._infer_context_department(conversation_history, profiler=profiler)
            if context_dept_key:
                if q_ctx_clean in ("faculty", "what about faculty", "how about faculty", "faculty members", "professors"):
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
                    r"^(?:what|how)\s+(?:about|are)\s+(?:the\s+)?(\w+)$|^(?:tell me about|and)\s+(?:the\s+)?(\w+)$|^(\w+)$",
                    q_ctx_clean,
                )
                matched_topic_word = next((g for g in topic_match.groups() if g), None) if topic_match else None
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

        clubs_result = self.clubs_resolver.resolve_query(message, session_id, conversation_history)
        if clubs_result is not None:
            return clubs_result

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

        # ─── Navigation-First Router ────────────────────────────────────────────────────
        # Runs before intent classification, department detection, and hybrid retrieval
        # (Chroma + BM25 + CrossEncoder + Groq). Only fires on an exact whole-query match
        # against a known page-name synonym (e.g. "placements", "csd", "training and
        # placement"), so information requests ("Tell me about placements.", "Placement
        # statistics") are left untouched and continue through the normal pipeline below.
        nav_page, nav_url = detect_pure_navigation(message)
        if nav_page:
            logger.info(f"[Session: {session_id}] Navigation-first match: '{message}' -> {nav_page}")
            return self._build_navigation_response(nav_page, nav_url)

        # ─── Generic "departments" Listing Query ───────────────────────────────────────
        # Phrased variants of the bare word above ("what departments are available?",
        # "list departments", "show departments") fail detect_pure_navigation's exact
        # whole-query match, and would otherwise fall through to the Website Content /
        # Structured Knowledge layers below — where structured_topics.py's "academics"
        # topic has a generic "department"/"branch" keyword that wins the match and
        # returns its long academics blurb instead of the UG/PG picker. Catch the
        # generic case here, before any of those layers run, so every phrasing gets the
        # exact same short guiding question + buttons. "which departments ..." queries
        # name specific departments in their answer, so they're excluded here and still
        # flow through to RAG + entity linking in _handle_general_query.
        query_lower_early = message.lower()
        if (
            match_canonical_route(query_lower_early) == "departments"
            and "which" not in query_lower_early
        ):
            return self._build_navigation_response("departments", None)

        # ─── Bare Department Overview ───────────────────────────────────────────────────
        # Runs immediately after navigation-first, before any other intercept (HOD/faculty
        # lookup, admin directory, etc.) — a bare department name/abbreviation ("cse",
        # "mba", "csd") is informational-by-default and must win decisively. Placed this
        # early because short abbreviations like "mba" can otherwise false-positive as a
        # substring match inside an unrelated faculty surname in the lookups further down.
        # Exception: if the immediately preceding assistant turn asked for department/semester
        # to clarify a syllabus request, allow the message to route to syllabus lookup instead.
        if self.query_router.is_department_overview_query(message):
            return await self._handle_department_overview(message, session_id, conversation_history, on_token=on_token, profiler=profiler)

        # ─── Admission Rank / Cutoff Intercept ─────────────────────────────────────────
        # Runs before department/HOD classification so a query like "EAMCET ranking
        # required for CSE" isn't captured by the "cse" department keyword and routed
        # into a CSE-only RAG search — which has no admissions-cutoff data and instead
        # surfaces unrelated internal CGPA/merit-rank academic-regulation content.
        query_lower = message.lower()
        STRONG_ADMISSION_RANK_TERMS = [
            "eamcet", "eapcet", "cutoff", "cutoffs", "cutoff rank", "cutoff ranks",
            "closing rank", "closing ranks", "opening rank", "opening ranks",
            "rank required", "last rank", "admission rank", "counselling", "counseling",
            "seat allotment", "category rank", "rank cutoff",
        ]
        CATEGORY_CODE_TERMS = ["oc", "bc", "bc-a", "bc-b", "bc-c", "bc-d", "bc-e", "sc", "st", "ews"]
        RANK_CONTEXT_WORDS = ["rank", "cutoff", "cutoffs", "closing", "opening", "seat", "seats", "quota", "admission", "admissions", "branch", "cse", "ece", "aiml", "eee", "it", "csit", "mech", "mechanical", "aero", "aeronautical", "csd", "csm"]
        MERIT_EXCLUDE_TERMS = ["cgpa", "internal merit", "class rank", "academic merit", "gpa", "syllabus", "syallabus", "sylabus", "curriculum"]
        has_strong_rank_term = any(re.search(r'\b' + re.escape(t) + r'\b', query_lower) for t in STRONG_ADMISSION_RANK_TERMS)
        has_category_with_rank_ctx = (
            any(re.search(r'\b' + re.escape(c) + r'\b', query_lower) for c in CATEGORY_CODE_TERMS)
            and any(re.search(r'\b' + re.escape(w) + r'\b', query_lower) for w in RANK_CONTEXT_WORDS)
        )
        is_admission_rank_query = (
            (has_strong_rank_term or has_category_with_rank_ctx)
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
                    "I have TG EAMCET **2025-26 Final Phase** closing-rank data for MLRIT's CSE, CSE (Data Science), "
                    "CSE (AIML), ECE, EEE, Mechanical, and Aeronautical branches, broken down by category and gender.\n\n"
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
        is_hod_query = any(k in query_lower for k in ["hod", "head of department", "head of the department"])

        # Check if the query matches an HOD name directly (live or hardcoded fallback)
        matched_hod_dept = None
        with profiler.stage("HOD Lookup"):
            if is_hod_query:
                pass
            else:
                for dept_key, info in HOD_INFO.items():
                    name_lower = info["name"].lower()
                    clean_name = name_lower.replace("dr. ", "")
                    if clean_name in query_lower or name_lower in query_lower:
                        matched_hod_dept = dept_key
                        break

        if is_hod_query or matched_hod_dept:
            wants_full_directory = bool(
                re.search(
                    r"\ball hods?\b|\bhod list\b|\blist of hods?\b|\beach department\b|\bevery department\b|\ball departments\b",
                    query_lower,
                )
            )

            dept_key = matched_hod_dept
            if not dept_key and not wants_full_directory:
                extracted_dept = self.query_router.extract_department(message)
                if extracted_dept:
                    dept_key = normalize_dept_key(extracted_dept)
                elif conversation_history:
                    dept_key = self._infer_context_department(conversation_history, profiler=profiler)

            if dept_key and not wants_full_directory:
                with profiler.stage("HOD Lookup"):
                    return self.live_faculty_resolver.resolve_hod_for_department(dept_key)
            elif is_hod_query:
                with profiler.stage("HOD Lookup"):
                    return self.live_faculty_resolver.list_all_hods()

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
                    answer += f"- **{person['name']}** — {person['designation']} ({person['department'].upper()})\n"
                first = subject_hits[0]
                if first.get("slug"):
                    answer += f"\nYou can view [{first['name']}'s profile](/faculty/{first['slug']}) on the website."
                return {
                    "answer": answer,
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
                    "navigation_url": f"/faculty/{first['slug']}",
                    "confidence": 1.0 if is_live_fac else 0.75,
                    "query_type": "department",
                }
            return {
                "answer": f"I couldn't find a faculty member specifically listed as teaching \"{subject_query}\" in our records.",
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 0.0,
                "query_type": "department",
            }

        # 2. Direct name lookup, e.g. "Tell me about Dr. Ajmeera Kiran" or "What is the designation of Dr. X?"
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

        # 3. Department faculty listing: "Show AIML faculty", "List ECE professors"
        if re.search(r"\b(faculty|professors?|staff)\b", query_lower) and not is_hod_query:
            if re.search(r"\b(who is|who's|is there a|tell me about|profile of|designation of)\b", query_lower):
                return {
                    "answer": "I couldn't find a faculty member or professor matching that name in our MLRIT records. Please check the spelling or view the full faculty directory on the college website.",
                    "sources": [],
                    "navigation_target": "faculty",
                    "navigation_url": WEBSITE_ROUTES.get("faculty", "/faculty"),
                    "confidence": 0.0,
                    "query_type": "faculty",
                }

            dept_for_list = self.query_router.extract_department(message)
            dept_key_for_list = normalize_dept_key(dept_for_list) if dept_for_list else None
            if not dept_key_for_list and conversation_history:
                dept_key_for_list = self._infer_context_department(conversation_history, profiler=profiler)
            if dept_key_for_list:
                with profiler.stage("Faculty Lookup"):
                    dept_faculty, is_live_fac, fac_ts = self.live_faculty_resolver.list_department_faculty(dept_key_for_list)
                if dept_faculty:
                    answer = f"**{dept_key_for_list.upper()} Department Faculty**:\n\n"
                    for person in dept_faculty[:20]:
                        tag = " (HOD)" if (person.get("is_hod") or person.get("isHod")) else ""
                        answer += f"- **{person['name']}**{tag} — {person['designation']}\n"
                    if len(dept_faculty) > 20:
                        answer += f"\n*And {len(dept_faculty) - 20} more faculty members...*"
                    nav_target = dept_key_for_list if dept_key_for_list in WEBSITE_ROUTES else None
                    return {
                        "answer": answer,
                        "sources": [{
                            "file": "Live MLRIT Faculty Search" if is_live_fac else "Faculty Index (Local Fallback)",
                            "page": 1,
                            "department": dept_key_for_list.upper(),
                            "url": f"{self.live_website.base_url}/departments/{dept_key_for_list}" if is_live_fac else None,
                            "source_type": "live_web" if is_live_fac else "local_fallback",
                            "fetched_at": fac_ts,
                            "verified_live": is_live_fac,
                            "snippet": f"{len(dept_faculty)} faculty records",
                        }],
                        "navigation_target": nav_target,
                        "navigation_url": f"{WEBSITE_ROUTES[dept_key_for_list]}#all-faculty" if nav_target else f"/departments/{dept_key_for_list}",
                        "confidence": 1.0 if is_live_fac else 0.75,
                        "query_type": "department",
                    }
                return {
                    "answer": f"I couldn't find official faculty information for the {dept_key_for_list.upper()} department.",
                    "sources": [],
                    "navigation_target": dept_key_for_list if dept_key_for_list in WEBSITE_ROUTES else None,
                    "navigation_url": WEBSITE_ROUTES.get(dept_key_for_list),
                    "confidence": 0.0,
                    "query_type": "department",
                }

        # ─── Administration Directory Intercept ────────────────────────────────────────
        # Administrative/leadership roles (Principal, Dean Academics, Vice Principal,
        # Registrar, Controller of Examinations, Placement Officer, Admission Officer,
        # IQAC Coordinator, NIRF Coordinator) are answered directly from
        # self.administration_directory — populated at startup from the website's own
        # source files (see administration_directory.py) — never from hybrid retrieval.
        # The PDFs are department syllabus documents; they don't mention the Principal
        # or Dean, so RAG previously had nothing to retrieve and answered "context does
        # not mention Dean." Runs BEFORE Chroma/BM25/CrossEncoder/Groq are ever touched.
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
        # General placement overview inquiry — instant verified response
        if (
            re.search(r"\b(what about|tell me about|how are|how is|give me|overview of|details of|information on|details about)\s+(mlrit\s+)?placements?\b|\b(mlrit\s+)?placements?\s+(overview|details|stats|statistics)\b|\bwhat about placements\b", query_lower)
            or query_lower.strip() in ["placements", "mlrit placements", "placement", "placement in mlrit", "placements in mlrit", "what about placements in mlrit"]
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
                "MLRIT maintains a consistent **81% placement rate** over 21 years of placement excellence, with over 1,000+ offers in peak recruitment cycles:\n\n"
                "- **All-Time Record Highest Package:** **₹58 LPA** (offered by Palo Alto Networks in 2023).\n"
                f"{latest_line}\n"
                "- **Average Package:** College-wide overall average is not officially published; the official **Top Quartile Average** is **₹18 LPA** (Batch of 2025), with primary recruitment offers between ₹3.46 LPA and ₹9.07 LPA.\n"
                "- **Top Recruiters:** Palo Alto Networks, Microsoft, Amazon, ServiceNow, Virtusa, EPAM Systems, TCS, Cognizant, Infosys, Capgemini, Accenture, and Wipro.\n"
                "- **Campus Recruitment Training (CRT):** Multi-semester structured training in aptitude, quantitative problem solving, coding/DSA in C++/Java/Python, and mock technical & HR interviews.\n\n"
                "**Placement Cell Contacts:**\n"
                "- **Head of Placements:** Mr. P. Ravi Chandra | Phone: +91 98499 91299, +91 96522 26061 | Email: ravichandra@mlrinstitutions.ac.in\n"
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

        if re.search(r"\bplacement (percentage|rate)\b|\bpercentage of (students )?placed\b", query_lower):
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
            if defer_llm:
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
                "answer": "I couldn't find official information regarding that. You can also visit the [MLRIT website](https://mlrit.ac.in) directly.",
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 0.0,
                "query_type": "navigation",
            }

        answer = rag_result["answer"] + "\n\nFor navigation, you can also visit the [MLRIT website](https://mlrit.ac.in) directly."
        return {
            "answer": answer,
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

    @staticmethod
    def _normalize_syllabus_query(text: str) -> str:
        q = text.lower().strip()
        q = re.sub(r"\b([1-4])\s+(st|nd|rd|th)\b", r"\1\2", q)
        q = re.sub(r"\bb\s*\.?\s*tech\b", "btech", q)
        q = re.sub(r"\bm\s*\.?\s*tech\b", "mtech", q)
        q = re.sub(r"\b(\d)\s*-\s*(\d)\b", r"\1-\2", q)
        return re.sub(r"\s+", " ", q)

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
                return {
                    "answer": answer,
                    "sources": [],
                    "navigation_target": "syllabus",
                    "navigation_url": "/examinations/syllabus",
                    "confidence": 1.0,
                    "query_type": "academic",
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

        # Short or combined follow-up when syllabus state is active (e.g., "R22 CSE 3-1", "CSE 3-1", "3-1", "1st sem")
        is_short_selection = False
        if is_explicit_step_reply:
            is_short_selection = True
        elif not is_fresh_syllabus_query and active_state and not explicit_non_syllabus:
            word_cnt = len(q_norm.split())
            if word_cnt <= 10 and (
                re.search(r"\b(r25|r22|mlr20|mlr18)\b", q_norm)
                or (self._extract_syllabus_program(message, q_norm) is not None)
                or has_sem_code
                or has_sem_word
                or bool(year_word_match)
            ):
                is_short_selection = True

        # Also catch single-turn combined specs without the word "syllabus" when unambiguous (e.g. "R22 CSE 3-1" or "CSE R22 3-1")
        if not is_fresh_syllabus_query and not is_short_selection and not explicit_non_syllabus:
            has_reg_tok = bool(re.search(r"\b(r25|r22|mlr20|mlr18)\b", q_norm))
            has_dept_tok = self._extract_syllabus_program(message, q_norm) in self.syllabus_index.get_programs()
            if has_reg_tok and has_dept_tok and (has_sem_code or has_sem_word or bool(year_word_match)):
                is_fresh_syllabus_query = True

        if not is_fresh_syllabus_query and not is_short_selection:
            if active_state:
                self._syllabus_state.pop(session_id, None)
            return None

        # Parse regulation, department, year, and semester from current message
        reg_match = re.search(r"\b(r25|r22|mlr20|mlr18)\b", q_norm)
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
                    # Restrict to prior year if user literally wrote e.g. 1st sem, or allow explicit X-Y while noting if out of year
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
        year_ord_words = {1: "first-year", 2: "second-year", 3: "third-year", 4: "fourth-year"}
        sem_in_yr_words = {1: "first-semester", 2: "second-semester"}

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

        # All 3 validated -> Return direct syllabus hyperlink + subject breakdown
        courses = self.syllabus_index.get_courses(dept_key, reg_key, sem_num)
        complete_pdf = self._resolve_complete_syllabus_pdf(dept_key, reg_key)
        sem_label = self._SEM_LABELS.get(sem_num, f"Semester {sem_num}")
        sem_code = sem_label.split()[0]
        yr_idx = (sem_num + 1) // 2
        sem_idx = 1 if sem_num % 2 == 1 else 2
        prose_desc = f"{year_ord_words.get(yr_idx, f'Year {yr_idx}')}, {sem_in_yr_words.get(sem_idx, f'Sem {sem_idx}')}"
        page_url = f"/departments/syllabus/{dept_key}/{reg_key}"

        lines = [f"Here's your **{reg_key.upper()} {dept_disp}** {prose_desc} syllabus."]
        if complete_pdf:
            lines.append(f"[View {reg_key.upper()} {dept_disp} {sem_code} syllabus]({complete_pdf['url']})")
        else:
            lines.append(f"You can open the syllabus details on the [{dept_disp} {reg_key.upper()} Syllabus page]({page_url}).")

        if courses:
            lines.append("**Subjects included:**")
            for c in courses:
                if c.get("pdf"):
                    lines.append(f"- [{c['code']} — {c['title']}]({c['pdf']})")
                else:
                    lines.append(f"- **{c['code']}** — {c['title']}")

        # Clear active prompt once syllabus lookup completes cleanly
        self._syllabus_state.pop(session_id, None)

        return {
            "answer": "\n\n".join(lines[:2]) + ("\n\n" + "\n".join(lines[2:]) if len(lines) > 2 else ""),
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
                "syllabus_page_url": page_url,
                "courses": [
                    {"code": c["code"], "title": c["title"], "pdf": c.get("pdf", "")}
                    for c in courses if c.get("code") and c.get("title")
                ],
            },
            "confidence": 1.0 if courses else 0.7,
            "query_type": "academic",
        }

    async def _handle_department_overview(
        self,
        message: str,
        session_id: str,
        conversation_history: List[Dict[str, str]],
        on_token: Optional[Any] = None,
        profiler: Optional[RequestProfiler] = None,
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
        if intro:
            # Keep intro crisp (first 2-3 sentences)
            sentences = re.split(r"(?<=[.!?])\s+", intro)
            short_intro = " ".join(sentences[:3]).strip()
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
            prog_line = f"{degree} in {dept_title}" + (f" ({duration})" if duration else "")
            bullets.append(f"- **Programme:** {prog_line}")
        if verified_intake:
            bullets.append(f"- **Intake:** {verified_intake} seats")

        if dept_key:
            hod_res = self.live_faculty_resolver.resolve_hod_for_department(dept_key)
            if hod_res and hod_res.get("confidence", 0) >= 0.7 and hod_res.get("answer"):
                hod_lines = [l.strip() for l in strip_source_metadata(hod_res["answer"]).splitlines() if l.strip()]
                if hod_lines and hod_lines[0].lower().startswith("current **head"):
                    # Multi-HOD response: combine the bullet entries cleanly without repeating header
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
                bullets.append(f"- **Head of Department (HOD):** {dept_rec['hod_name']} ({role})")

        with profiler.stage("Labs Lookup"):
            labs = self.labs_directory.get_labs_for_department(lookup_key or dept_key) if (lookup_key or dept_key) else None
        if labs:
            top_labs = ", ".join(l["name"] for l in labs[:4] if isinstance(l, dict) and l.get("name"))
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
                if route_key in ["home", "pg", "ug"]:
                    continue
                if route_key in query_lower:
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
        if not matched_route and not dept and conversation_history:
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
        elif inferred_department:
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
            }
        except Exception as e:
            return {
                "status": "degraded",
                "error": str(e),
                "vector_count": 0,
                "pdf_count": 0,
            }
