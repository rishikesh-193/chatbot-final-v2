"""
Context-Aware Conversational Intelligence & Grounded Synthesis Resolver for MLRIT Assistant.

Handles natural-language conversational intents that previously fell through to generic
institutional summaries, scope-gate rejections, or unrelated keyword matches:
  1. Abbreviation / full-form resolution (e.g. MLR vs MLRIT, STEM, AICTE, NBA, NAAC, NIRF)
  2. Campus safety & student welfare synthesis (Policies, Hostels, Committees, Hospital)
  3. Career growth & skill development synthesis (CRT, Certifications, CoEs, STI Hub, Internships)
  4. Placement methodology & metric-basis verification (honest audit of 81% / 98% / offers)
  5. Challenging institutional claims & cross-page discrepancies (20+ years + 98% vs 81%)
  6. Engineering & future conceptual explanations connected to MLRIT opportunities
  7. Unified person resolution & disambiguation (Leadership, Governing Body, Committees, Faculty)
  8. Contextual follow-up resolution across turns ("Which STEM?", "On what basis?", "Who is he?", etc.)
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

from groq_metrics import call_groq
from profiler import get_noop_profiler
from response_formatter import strip_source_metadata
from website_content import get_page_text, _read_file, _extract_info_pages_slug

logger = logging.getLogger(__name__)


# Verified official acronym expansions — sourced from MLRIT's layout, departments,
# accreditation pages, committees, and statutory documents.
ABBREVIATION_REGISTRY: Dict[str, Dict[str, Any]] = {
    "MLR": {
        "full_form": "Marri Laxman Reddy",
        "answer": (
            "**MLR** stands for **Marri Laxman Reddy** — the college is named after its Founder & Chairman, "
            "**Sri Marri Laxman Reddy**.\n\n"
            "Note the distinction: **MLR** refers to Marri Laxman Reddy, while **MLRIT** stands for "
            "**MLR Institute of Technology** (also written in full as **Marri Laxman Reddy Institute of Technology**)."
        ),
        "nav_target": "about",
        "nav_url": "/about/legacy",
    },
    "MLRIT": {
        "full_form": "MLR Institute of Technology (Marri Laxman Reddy Institute of Technology)",
        "answer": (
            "**MLRIT** stands for **MLR Institute of Technology**, also referred to in full as "
            "**Marri Laxman Reddy Institute of Technology** (Dundigal, Hyderabad), established in 2005 under the "
            "**KMR Educational Society**."
        ),
        "nav_target": "about",
        "nav_url": "/about",
    },
    "KMR": {
        "full_form": "KMR Educational Society",
        "answer": (
            "In MLRIT governance records, **KMR** refers to the **KMR Educational Society**, the sponsoring trust/society "
            "that founded MLR Institute of Technology in 2005."
        ),
        "nav_target": "about",
        "nav_url": "/about/legacy",
    },
    "STEM": {
        "full_form": "Science, Technology, Engineering, and Mathematics",
        "answer": (
            "**STEM** stands for **Science, Technology, Engineering, and Mathematics**.\n\n"
            "At MLRIT, STEM education is emphasized right from the first-year [Humanities & Sciences (H&S)](/departments/hs) "
            "department — connecting mathematics, applied sciences, and computing fundamentals to real-world engineering problem-solving "
            "across B.Tech programmes."
        ),
        "nav_target": "hs",
        "nav_url": "/departments/hs",
    },
    "AICTE": {
        "full_form": "All India Council for Technical Education",
        "answer": (
            "**AICTE** stands for the **All India Council for Technical Education**, the national statutory regulatory body "
            "that approves MLRIT's B.Tech, M.Tech, and MBA programmes."
        ),
        "nav_target": "about",
        "nav_url": "/mandatory-disclosures",
    },
    "NBA": {
        "full_form": "National Board of Accreditation",
        "answer": (
            "**NBA** stands for the **National Board of Accreditation**, which accredits eligible engineering programmes "
            "at MLRIT (such as CSE, ECE, EEE, Mechanical, and IT) for programme-level quality standards."
        ),
        "nav_target": "nba",
        "nav_url": "/accreditation/nba",
    },
    "NAAC": {
        "full_form": "National Assessment and Accreditation Council",
        "answer": (
            "**NAAC** stands for the **National Assessment and Accreditation Council**, which provides institutional "
            "quality accreditation to MLRIT (Grade 'A')."
        ),
        "nav_target": "naac",
        "nav_url": "/about/rankings-awards",
    },
    "NIRF": {
        "full_form": "National Institutional Ranking Framework",
        "answer": (
            "**NIRF** stands for the **National Institutional Ranking Framework** (Ministry of Education, Government of India), "
            "in which MLRIT has been ranked in the engineering category (201–300 band)."
        ),
        "nav_target": "nirf",
        "nav_url": "/about/rankings-awards",
    },
    "JNTUH": {
        "full_form": "Jawaharlal Nehru Technological University, Hyderabad",
        "answer": (
            "**JNTUH** stands for **Jawaharlal Nehru Technological University, Hyderabad** — MLRIT's affiliating university "
            "that awards degrees under MLRIT's UGC autonomous regulations."
        ),
        "nav_target": "about",
        "nav_url": "/about",
    },
    "UGC": {
        "full_form": "University Grants Commission",
        "answer": (
            "**UGC** stands for the **University Grants Commission**, which conferred autonomous status on MLRIT "
            "(allowing MLRIT to design its own curriculum and conduct independent examinations under JNTUH affiliation)."
        ),
        "nav_target": "about",
        "nav_url": "/about",
    },
    "IQAC": {
        "full_form": "Internal Quality Assurance Cell",
        "answer": (
            "**IQAC** stands for the **Internal Quality Assurance Cell**, which monitors academic quality, accreditation "
            "processes, outcome-based education (OBE), and continuous institutional improvement at MLRIT."
        ),
        "nav_target": "iqac",
        "nav_url": "/iqac",
    },
    "ICC": {
        "full_form": "Internal Complaints Committee",
        "answer": (
            "**ICC** stands for the **Internal Complaints Committee**, constituted under the POSH Act (2013) to address "
            "and prevent workplace/campus sexual harassment confidentially."
        ),
        "nav_target": "icc",
        "nav_url": "https://files.mlrit.ac.in/ICC_Committee.pdf",
    },
    "POSH": {
        "full_form": "Prevention of Sexual Harassment (Sexual Harassment of Women at Workplace Act, 2013)",
        "answer": (
            "**POSH** refers to the **Sexual Harassment of Women at Workplace (Prevention, Prohibition and Redressal) Act, 2013**, "
            "under which MLRIT constitutes its Internal Complaints Committee (ICC)."
        ),
        "nav_target": "icc",
        "nav_url": "https://files.mlrit.ac.in/ICC_Committee.pdf",
    },
    "WEC": {
        "full_form": "Women Empowerment Cell",
        "answer": (
            "**WEC** stands for the **Women Empowerment Cell** at MLRIT, which leads safety, health, mentoring, and leadership "
            "initiatives for women students and faculty."
        ),
        "nav_target": "women-cell",
        "nav_url": "https://files.mlrit.ac.in/uploads/Committees/Women's_Empowerment_Cell.pdf",
    },
    "IIC": {
        "full_form": "Institution Industry Cell",
        "answer": (
            "**IIC** stands for **Institution Industry Cell**, which coordinates industry MoUs, internships, guest talks, "
            "and collaborative projects at MLRIT."
        ),
        "nav_target": "iic",
        "nav_url": "https://files.mlrit.ac.in/uploads/Committees/Institution_Industry_Cell.pdf",
    },
    "CRT": {
        "full_form": "Campus Recruitment Training",
        "answer": (
            "**CRT** stands for **Campus Recruitment Training** — MLRIT's structured multi-semester training in aptitude, "
            "verbal skills, soft skills, DSA/coding (`C++`, `Java`, `Python`), and mock interviews for placements."
        ),
        "nav_target": "placements",
        "nav_url": "/placements/overview",
    },
    "EAPCET": {
        "full_form": "Engineering, Agriculture and Pharmacy Common Entrance Test (TG EAPCET, formerly EAMCET)",
        "answer": (
            "**TG EAPCET** stands for **Telangana Engineering, Agriculture and Pharmacy Common Entrance Test** "
            "(formerly known as **EAMCET** — Engineering, Agriculture and Medical Common Entrance Test). "
            "MLRIT's main Dundigal campus uses college code **MLID**."
        ),
        "nav_target": "admissions",
        "nav_url": "/admissions",
    },
    "EAMCET": {
        "full_form": "Engineering, Agriculture and Medical Common Entrance Test (now TG EAPCET)",
        "answer": (
            "**EAMCET** stood for **Engineering, Agriculture and Medical Common Entrance Test**, which is now officially called "
            "**TG EAPCET** (**Telangana Engineering, Agriculture and Pharmacy Common Entrance Test**). "
            "MLRIT's main campus code is **MLID**."
        ),
        "nav_target": "admissions",
        "nav_url": "/admissions",
    },
    "MLID": {
        "full_form": "MLRIT Main Campus TG EAPCET Counselling Code",
        "answer": (
            "**MLID** is the official **TG EAPCET** counselling code for MLR Institute of Technology's main campus at "
            "Dundigal, Hyderabad."
        ),
        "nav_target": "admissions",
        "nav_url": "/admissions",
    },
    "CSE": {"full_form": "Computer Science and Engineering", "nav_target": "cse", "nav_url": "/departments/cse"},
    "ECE": {"full_form": "Electronics and Communication Engineering", "nav_target": "ece", "nav_url": "/departments/ece"},
    "EEE": {"full_form": "Electrical and Electronics Engineering", "nav_target": "eee", "nav_url": "/departments/eee"},
    "IT": {"full_form": "Information Technology", "nav_target": "it", "nav_url": "/departments/it"},
    "CSIT": {"full_form": "Computer Science and Information Technology", "nav_target": "csit", "nav_url": "/departments/csit"},
    "AIML": {"full_form": "Artificial Intelligence and Machine Learning", "nav_target": "aiml", "nav_url": "/departments/aiml"},
    "CSE-DS": {"full_form": "Computer Science and Engineering (Data Science)", "nav_target": "cse-ds", "nav_url": "/departments/cse-ds"},
    "CSE-CS": {"full_form": "Computer Science and Engineering (Cyber Security)", "nav_target": "cse-cs", "nav_url": "/departments/cse-cs"},
    "MBA": {"full_form": "Master of Business Administration", "nav_target": "mba", "nav_url": "/departments/mba"},
    "H&S": {"full_form": "Humanities and Sciences", "nav_target": "hs", "nav_url": "/departments/hs"},
    "OBE": {"full_form": "Outcome-Based Education", "nav_target": "iqac", "nav_url": "/iqac"},
    "LMS": {"full_form": "Learning Management System", "nav_target": "lms", "nav_url": "https://lms.mlrit.ac.in/"},
    "RTI": {"full_form": "Right to Information", "nav_target": "rti", "nav_url": "https://files.mlrit.ac.in/uploads/Committees/RTI_Committee.pdf"},
    "STI HUB": {
        "full_form": "Student Technology and Innovation Hub",
        "answer": (
            "**STI Hub** stands for the **Student Technology and Innovation Hub** at MLRIT, supported by the "
            "**Atal Innovation Mission (AIM)** to support prototyping, robotics, and startup incubation."
        ),
        "nav_target": "student-life",
        "nav_url": "/student-life/facilities",
    },
}


_GROUNDED_SYNTHESIS_SYSTEM_PROMPT = """You are MLRIT's intelligent campus advisor. Answer the user's EXACT question naturally, directly, and factually using ONLY the verified institutional evidence provided below and the conversation history.

Strict rules:
1. Address the user's actual phrasing, angle, skepticism, or follow-up referent directly in your opening sentence. Never replace their question with a generic institutional overview or irrelevant statistics.
2. NEVER fabricate statistics, calculation formulas, batch denominators, unique-vs-total offer ratios, security guard counts, CCTV camera counts, or guarantees. Do not speculate with "In practice such rates are usually..." — state strictly what is published vs what is not disclosed.
3. For safety questions, present verified institutional safeguards factually without giving blanket safety guarantees.
4. If an exact calculation methodology, denominator, or verified record does not exist in the provided evidence, state that gap clearly and honestly rather than guessing or extrapolating.
5. Preserve verified facts accurately: distinct individuals must NEVER be merged into one role/name; discrepant numbers across different pages must be explained honestly when questioned, and confirm valid timeline facts (such as 2005 establishment = 20+ years).
6. Keep a calm, helpful, factual, non-promotional tone (3–6 concise lines or crisp bullets). Never start with "So,", "Actually,", "Basically,", or "Unfortunately,". Never output "[Source ...]", "Verified from live website", or raw retrieval headers.
7. Only include helpful internal markdown links when directly relevant and explicitly verified in the evidence."""


class ConversationalIntelligenceResolver:
    """Grounded semantic & context-aware resolver for complex natural-language queries."""

    def __init__(self, assistant: Any):
        self.assistant = assistant

    async def _synthesize_with_llm(
        self,
        user_query: str,
        evidence_text: str,
        fallback_answer: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        profiler=None,
        label: str = "conv_synthesis",
    ) -> str:
        """Synthesize a tailored natural response grounded strictly in verified evidence, with deterministic fallback."""
        profiler = profiler or get_noop_profiler()
        llm = getattr(getattr(self.assistant, "rag_engine", None), "llm", None)
        if llm is None:
            return fallback_answer

        try:
            from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

            messages: List[Any] = [SystemMessage(content=_GROUNDED_SYNTHESIS_SYSTEM_PROMPT)]
            if conversation_history:
                for turn in conversation_history[-4:]:
                    role = turn.get("role", "user")
                    content = (turn.get("content") or "").strip()
                    if not content:
                        continue
                    if role == "user":
                        messages.append(HumanMessage(content=content))
                    elif role == "assistant":
                        messages.append(AIMessage(content=content))

            messages.append(
                HumanMessage(
                    content=(
                        f"Verified institutional evidence:\n---\n{evidence_text}\n---\n\n"
                        f"User question: {user_query}\n\n"
                        f"Formulate a direct, natural answer tailored specifically to the user's wording and intent above."
                    )
                )
            )
            profiler.count("Groq API Calls")
            with profiler.stage("Groq API"):
                resp = await call_groq(llm.invoke, messages, profiler=profiler, label=label)
            answer = strip_source_metadata((getattr(resp, "content", "") or "").strip())
            return answer if answer else fallback_answer
        except Exception as exc:
            logger.warning(f"{label}: LLM synthesis failed ({exc}); using deterministic grounded fallback")
            return fallback_answer

    def _fetch_live_snippet(self, path: str, max_chars: int = 2500) -> Optional[str]:
        lw = getattr(self.assistant, "live_website", None)
        if not lw or not getattr(lw, "enabled", False):
            return None
        try:
            rec = lw.fetch_page(path, max_retries=0)
            if rec and rec.text and len(rec.text.strip()) >= 80:
                return rec.text[:max_chars]
        except Exception:
            pass
        return None

    # ── 1. Abbreviation / Full-Form Resolver ────────────────────────────────

    def resolve_abbreviation_query(self, query: str) -> Optional[Dict[str, Any]]:
        q = (query or "").strip()
        if not q:
            return None
        q_low = q.lower()

        m = re.search(
            r"(?i)(?:what(?:'s| is)\s+(?:the\s+)?(?:full\s*form|meaning|expansion)\s+(?:of|for)\s+|"
            r"full\s*form\s+(?:of|for)\s+|expand\s+|abbreviation\s+(?:of|for)\s+)"
            r"[\"']?([a-z0-9&.\-\s]{2,14}?)[\"']?(?:\?|\s*$)",
            q_low,
        )
        if not m:
            m = re.search(
                r"(?i)what\s+does\s+[\"']?([a-z0-9&.\-\s]{2,14}?)[\"']?\s+(?:stands?\s+for|mean)\b",
                q_low,
            )
        if not m:
            m = re.search(
                r"(?i)\b([a-z0-9&\-]{2,12})\s+(?:full\s*form|stands?\s+for|abbreviation|meaning)\b",
                q_low,
            )
        if not m:
            return None

        raw_term = m.group(1).strip(" ?.!\"'").upper()
        # Normalize variants like "CSE DS", "H & S", "STI HUB", "TS EAPCET", "TG EAPCET"
        term_norm = re.sub(r"\s+", " ", raw_term)
        if term_norm in ("TG EAPCET", "TS EAPCET", "EAPCET", "TG EAMCET", "TS EAMCET"):
            term_norm = "EAPCET"
        elif term_norm in ("CSE DS", "CSE-DS", "CSD"):
            term_norm = "CSE-DS"
        elif term_norm in ("CSE CS", "CSE-CS"):
            term_norm = "CSE-CS"
        elif term_norm in ("H & S", "H&S", "S&H", "S & H"):
            term_norm = "H&S"

        entry = ABBREVIATION_REGISTRY.get(term_norm)
        if not entry:
            return None

        answer = entry.get("answer")
        if not answer:
            answer = f"**{term_norm}** stands for **{entry['full_form']}** at MLR Institute of Technology."

        return {
            "answer": answer,
            "sources": [{"file": "MLRIT Institutional Registry", "page": 1, "department": "General", "snippet": entry["full_form"]}],
            "navigation_target": entry.get("nav_target"),
            "navigation_url": entry.get("nav_url"),
            "confidence": 1.0,
            "query_type": "general",
            "_skip_entity_scan": True,
        }

    # ── 2. Campus Safety & Student Welfare Resolver ─────────────────────────

    def is_safety_query(self, query: str) -> bool:
        q = (query or "").lower()
        has_safety_term = bool(
            re.search(
                r"\b(?:safe|safety|security|secure|unsafe|protection|cctv|guards?|warden|wardens|helpline|emergency)\b",
                q,
            )
        )
        if not has_safety_term:
            return False
        # Avoid intercepting CS Cyber Security department / research publications about IoT/network security
        if re.search(r"\b(?:cyber\s*security|cse-cs|network\s+security|information\s+security|iot|machine\s+learning|cryptographic|syllabus|subjects?)\b", q):
            return False
        return True

    async def resolve_safety_query(
        self,
        query: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        profiler=None,
    ) -> Dict[str, Any]:
        live_why = self._fetch_live_snippet("/admissions/why-mlrit", 2000) or ""
        live_pol = self._fetch_live_snippet("/admissions/policies", 2000) or ""
        live_hostel = self._fetch_live_snippet("/campus/hostels", 1500) or ""

        verified_safety_evidence = (
            "VERIFIED CAMPUS SAFETY & WELFARE MEASURES AT MLRIT:\n"
            "1. Anti-Ragging Commitment (/admissions/policies & /admissions/why-mlrit):\n"
            "   - Zero-tolerance stance under UGC Regulations (2009) and Prohibition of Ragging Act (Act 26 of 1997).\n"
            "   - Mandatory anti-ragging undertaking signed by students and separate declaration by parents/guardians at admission.\n"
            "   - Active Anti-Ragging Committee and department-level monitoring squads covering academic blocks, hostels, canteen, and buses.\n"
            "   - 24x7 Helplines: MLRIT Anti-Ragging Helpline +91 40 2398 8101 | National Anti-Ragging Helpline 1800-180-5522.\n"
            "2. Women's Safety & Grievance Redressal:\n"
            "   - Internal Complaints Committee (ICC) constituted under the POSH Act (2013) for confidential workplace/campus redressal.\n"
            "   - Women Grievance Cell (grievance@mlrit.ac.in) and Women Empowerment Cell (WEC, icesh@mlrit.ac.in) providing mentoring and confidential support.\n"
            "   - Online Grievance Redressal Portal (https://mlrit.edugrievance.com/) for academic, campus, and welfare concerns.\n"
            "   - Student Counsellor Committee with designated department faculty counsellors across every department.\n"
            "3. Hostel Security & Supervision (/campus/hostels):\n"
            "   - Separate hostels for boys (Blocks A & B) and girls (Blocks A & B).\n"
            "   - Resident wardens on each floor, CCTV coverage, biometric entry, and round-the-clock security personnel.\n"
            "4. Health & Emergency Care:\n"
            "   - 24x7 on-campus hospital with free medical treatment and ambulance support for students and hostel residents.\n"
            "IMPORTANT BOUNDARY: Never guarantee absolute safety or invent specific camera counts, guard headcounts, or unverified crime/incident statistics."
        )
        if any((live_why, live_pol, live_hostel)):
            verified_safety_evidence += "\n\nLIVE WEBSITE EXCERPTS:\n" + "\n".join(x for x in (live_why, live_pol, live_hostel) if x)[:2500]

        fallback = (
            "MLRIT maintains documented safety, anti-ragging, and student-support mechanisms across campus and residential hostels:\n\n"
            "- **Zero-Tolerance Anti-Ragging Policy:** Mandatory student and parent undertakings at admission, active Anti-Ragging Committee & department monitoring squads across academic blocks, canteen, hostels, and buses, plus 24×7 helplines (MLRIT: **+91 40 2398 8101**, National UGC Helpline: **1800-180-5522**).\n"
            "- **Women's Safety & Confidential Redressal:** POSH-compliant **Internal Complaints Committee (ICC)**, **Women Grievance Cell** (`grievance@mlrit.ac.in`), and **Women Empowerment Cell** (`icesh@mlrit.ac.in`).\n"
            "- **Hostel & Campus Security:** Separate boys' and girls' hostel blocks with **resident wardens on each floor**, **CCTV coverage**, **biometric entry**, and **24×7 security personnel**.\n"
            "- **Medical & Counselling Support:** A **24×7 on-campus hospital** with ambulance access, designated **Student Counsellors** in every department, and the online [Grievance Portal](https://mlrit.edugrievance.com/).\n\n"
            "You can read the full guidelines on the [Admissions Policies](/admissions/policies) and [Hostels](/campus/hostels) pages."
        )

        answer = await self._synthesize_with_llm(
            query, verified_safety_evidence, fallback, conversation_history, profiler=profiler, label="safety_synthesis"
        )
        return {
            "answer": answer,
            "sources": [
                {"file": "MLRIT Safety & Admissions Policies", "page": 1, "department": "General", "url": "/admissions/policies", "snippet": "Anti-ragging, ICC, grievance portal, and hostel security"}
            ],
            "navigation_target": "policies",
            "navigation_url": "/admissions/policies",
            "confidence": 0.95,
            "query_type": "general",
            "_skip_entity_scan": True,
        }

    # ── 3. Career Growth & Development Resolver ─────────────────────────────

    def is_career_growth_query(self, query: str) -> bool:
        q = (query or "").lower()
        return bool(
            re.search(
                r"\b(?:career\s+growth|good\s+career|career\s+development|grow\s+(?:my|a|their|your|his|her)\s+career|"
                r"career\s+prospects|career\s+opportunities|shape\s+(?:my|a|their|your)\s+career|"
                r"build\s+(?:my|a|their|your|his|her|students'?)\s+career)\b",
                q,
            )
            and not re.search(r"\b(?:highest\s+package|placement\s+statistics|how\s+many\s+offers|placement\s+officer)\b", q)
        )

    async def resolve_career_growth_query(
        self,
        query: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        profiler=None,
    ) -> Dict[str, Any]:
        live_place = self._fetch_live_snippet("/placements/overview", 1800) or ""
        live_why = self._fetch_live_snippet("/admissions/why-mlrit", 1200) or ""

        evidence = (
            "VERIFIED CAREER DEVELOPMENT & SKILL-BUILDING ECOSYSTEM AT MLRIT:\n"
            "1. Structured Training (CRT — Campus Recruitment Training):\n"
            "   - Multi-semester modules covering aptitude, quantitative reasoning, verbal/soft skills, DSA & coding (C++, Java, Python), and mock interviews.\n"
            "2. Global Certifications & Industry Academies (/placements/global-certification):\n"
            "   - Student certification pathways through SAP, AWS Academy, Red Hat, and ServiceNow University.\n"
            "3. Industry Collaborations & Centres of Excellence (/placements/mous):\n"
            "   - Partnerships and Centres of Excellence including Virtusa, EPAM Systems, and Cisco ThingQbator for domain training and hands-on projects.\n"
            "4. Internships & Pre-Placement Offers (PPOs):\n"
            "   - Summer/winter and full-semester internships with visiting IT and core companies that can convert into full-time offers.\n"
            "5. Research, Patents & Entrepreneurship (/research, STI Hub):\n"
            "   - Student Technology & Innovation Hub (STI Hub, supported by Atal Innovation Mission), Intellectual Property Facilitation Centre (IPFC; 42+ patents filed across R&D initiatives), JNTUH research centres, and technical/startup clubs (SCOPE, CIE, Robotics, CSI, IEEE).\n"
            "6. Placement Support Context (/placements/overview):\n"
            "   - Central Training & Placement Cell works with 200+ recruiting partners across software and core engineering sectors.\n"
            "IMPORTANT: Emphasize that career growth depends on student skill building, projects, and active participation — never promise or guarantee jobs."
        )
        if live_place or live_why:
            evidence += "\n\nLIVE EXCERPTS:\n" + (live_place + "\n" + live_why)[:1800]

        fallback = (
            "At MLRIT, career development focuses on building industry-ready skills alongside your degree rather than relying on classroom academics alone:\n\n"
            "- **Campus Recruitment Training (CRT):** Structured multi-semester preparation in programming (`Python`, `Java`, `C++`), DSA, aptitude, communication, and mock interviews.\n"
            "- **Global Certifications & Centres of Excellence:** Hands-on industry tracks through **SAP**, **AWS Academy**, **Red Hat**, and **ServiceNow University**, plus Centres of Excellence with **Virtusa** and **EPAM Systems** (visit [Global Certifications](/placements/global-certification) and [MoUs & CoEs](/placements/mous)).\n"
            "- **Internships & Practical Projects:** Summer, winter, and full-semester industry internships that give real project exposure and Pre-Placement Offer (PPO) pathways.\n"
            "- **Innovation, Research & Student Clubs:** Prototyping and startup mentoring at the **STI Hub** (Atal Innovation Mission), patent support via **IPFC**, and active technical communities such as **SCOPE**, **CIE**, and **Robotics**.\n\n"
            "While the [Training & Placement Cell](/placements/overview) connects students with 200+ recruiting partners, strong long-term career growth depends on consistently applying these training, project, and internship opportunities."
        )

        answer = await self._synthesize_with_llm(
            query, evidence, fallback, conversation_history, profiler=profiler, label="career_growth_synthesis"
        )
        return {
            "answer": answer,
            "sources": [
                {"file": "MLRIT Career, Training & Placement Ecosystem", "page": 1, "department": "General", "url": "/placements/overview", "snippet": "CRT, certifications, CoEs, STI Hub, and internships"}
            ],
            "navigation_target": "placements",
            "navigation_url": "/placements/overview",
            "confidence": 0.95,
            "query_type": "general",
            "_skip_entity_scan": True,
        }

    # ── 4. Placement Verification, Basis & Claim Challenges ─────────────────

    def is_placement_verification_or_challenge(
        self,
        query: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> bool:
        q = (query or "").lower()
        has_skeptic_or_basis = bool(
            re.search(
                r"\b(?:on\s+what\s+basis|how\s+can\s+we\s+assume|how\s+do\s+(?:you|they|we)\s+calculate|"
                r"how\s+(?:is|are)\s+.{0,35}?\b(?:calculated|computed|derived|measured)|"
                r"is\s+(?:there|it|that)\s+really|really\s+(?:a\s+)?\d+\s*%|"
                r"verify|methodology|formula|basis|assume|assumption|calculated|calculation|"
                r"unique\s+offers|total\s+offers|graduating|eligible\s+students|discrepancy|"
                r"another\s+say\s+(?:81|98))\b",
                q,
            )
        )
        if not has_skeptic_or_basis:
            return False

        if (
            re.search(r"(?:81|98)\s*%", q)
            or re.search(r"\b(?:placement|placements|placed|excellence)\b", q)
            or re.search(r"\b20\s*\+?\s*years?\b", q)
        ):
            return True

        # Contextual follow-up (e.g. "On what basis?" / "Is that really true?" after a placement reply)
        if conversation_history:
            recent_text = " ".join((t.get("content") or "").lower() for t in conversation_history[-4:])
            if any(w in recent_text for w in ("placement", "81%", "98%", "offers", "placed")):
                return True
        return False

    async def resolve_placement_verification(
        self,
        query: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        profiler=None,
    ) -> Dict[str, Any]:
        live_stats = self._fetch_live_snippet("/placements/statistics", 1800) or ""
        live_over = self._fetch_live_snippet("/placements/overview", 1200) or ""

        placement_index = getattr(self.assistant, "placement_index", None)
        latest = placement_index.latest_year_stat() if placement_index else {"year": "2026", "offers": 621, "companies": 37, "highest": 51.0}
        stats_lines = ""
        if placement_index and getattr(placement_index, "year_stats", None):
            stats_lines = "\n".join(
                f"  - {r['year']}: {r['offers']} total job offers across {r['companies']} companies, highest ₹{r['highest']:g} LPA"
                for r in placement_index.year_stats[:5]
            )

        evidence = (
            "AUDIT OF VERIFIED MLRIT PLACEMENT & INSTITUTIONAL METRICS (across all website files):\n"
            "1. Establishment & Years of Excellence:\n"
            "   - Founded in 2005 under KMR Educational Society -> completed 20–21 years of operation by 2025–2026.\n"
            "   - Placements Overview highlights '21 Years of experience'; About page marks '20+ Years of excellence'.\n"
            "2. Conflicting / Different Placement Percentage Figures on Different Pages:\n"
            "   - Placements Overview (/placements/overview), Statistics (/placements/statistics), and Why MLRIT consistently cite '81%' ('Students getting placed — Consistently every year' / '81% and above placements every year').\n"
            "   - Homepage/site metadata tagline & Batch of 2025 counter highlight and certain department cards (CSE, AIML) cite '98%' ('98% Placement Rate · Batch of 2025').\n"
            "3. Published Annual Offer Totals (total offers, not broken down into unique vs multiple offers or batch denominator):\n"
            f"{stats_lines}\n"
            "   - All-time highest package: ₹58 LPA (Palo Alto Networks, 2023); Batch 2025–26 highest: ₹51 LPA (Microsoft, 2 offers).\n"
            "   - Official institute-wide average package is NOT published (Batch 2025 top-quartile average listed on homepage as ₹18 LPA).\n"
            "4. CRITICAL METHODOLOGY AUDIT (WHAT IS MISSING FROM PUBLIC RECORDS):\n"
            "   - The official MLRIT website does NOT publish the calculation formula or cohort denominator behind either the '81%' or '98%' headline figures.\n"
            "   - Specifically, the public site does NOT publish: (a) total graduating batch strength vs eligible-for-placement count, "
            "(b) whether higher-studies/non-opted students are excluded from the denominator, or (c) unique placed student count vs total job offers (e.g., 621 offers in 2025–26).\n"
            "   - For verified cohort-wise breakdown and calculation basis, students/parents should contact the Training & Placement Cell directly: placements@mlrit.ac.in or +91 98499 91299 / +91 96522 26061."
        )
        if live_stats or live_over:
            evidence += "\n\nLIVE PAGE TEXT:\n" + (live_stats + "\n" + live_over)[:1800]

        q_low = (query or "").lower()
        asks_98_and_20 = ("98" in q_low or "20" in q_low)
        if asks_98_and_20:
            fallback = (
                "Here is what MLRIT's published records confirm and where the placement percentages differ across pages:\n\n"
                "- **20+ Years of Excellence (Verified):** MLRIT was established in **2005** at Dundigal, Hyderabad — completing **20–21 years** of operation by 2025–2026.\n"
                "- **98% vs. 81% Placement Rate Discrepancy:** Different pages report different headline percentages. Site metadata, a homepage Batch-of-2025 highlight, and select department summaries (such as CSE and AIML) cite **98%**, whereas the dedicated [Placements Overview](/placements/overview) and [Placement Statistics](/placements/statistics) pages consistently state **81%+**.\n"
                "- **What the Published Numbers Actually Show:** Year-wise tables publish **total job offers** (for example, **621 offers** across **37 companies** in **2025–26**, and **536 offers** across **62 companies** in **2024–25**), not the batch denominator.\n"
                "- **Methodology Not Publicly Published:** The website does **not** disclose whether 98% or 81% is calculated against eligible/registered students versus the entire graduating batch, or how multiple offers per student are counted.\n\n"
                "For audited cohort-wise placement counts and exact calculation basis, please check directly with the Training & Placement Cell at `placements@mlrit.ac.in` or `+91 98499 91299`."
            )
        else:
            fallback = (
                "You're right to ask for the basis — MLRIT's public website does **not** publish the calculation formula or cohort denominator behind the **81%** headline placement figure.\n\n"
                "What the official [Placements Overview](/placements/overview) and [Placement Statistics](/placements/statistics) pages **do** publish:\n"
                "- **Headline Figure:** State **81%+** ('Students getting placed — Consistently every year'), while homepage/department highlights separately cite **98%**.\n"
                f"- **Annual Offer Counts:** Year-wise records publish total offers (e.g., **{latest['year']}: {latest['offers']} job offers** across **{latest['companies']} companies**, top package **₹{latest['highest']:g} LPA**).\n\n"
                "**What is NOT published publicly:**\n"
                "- Graduating class size vs. eligible/registered student count used as the denominator.\n"
                "- Breakdown of **unique placed students** vs. **total offers** (since one student can receive multiple offers).\n\n"
                "To verify exact cohort denominators and unique student placement counts for a branch or batch, contact the Training & Placement Cell at `placements@mlrit.ac.in` or `+91 98499 91299`."
            )

        answer = await self._synthesize_with_llm(
            query, evidence, fallback, conversation_history, profiler=profiler, label="placement_verification"
        )
        return {
            "answer": answer,
            "sources": [
                {"file": "MLRIT Placement Statistics Audit", "page": 1, "department": "General", "url": "/placements/statistics", "snippet": "Placement rates (81% vs 98%), annual offer totals, and methodology disclosure gap"}
            ],
            "navigation_target": "placement-statistics",
            "navigation_url": "/placements/statistics",
            "confidence": 0.95,
            "query_type": "general",
            "_skip_entity_scan": True,
        }

    # ── 5. Engineering & Future Conceptual Resolver ─────────────────────────

    def is_engineering_future_query(self, query: str) -> bool:
        q = (query or "").lower()
        return bool(
            re.search(r"\bengineering\b", q)
            and re.search(r"\b(?:future|career|role|shape|important|importance|why\s+study|how\s+does|in\s+what\s+way|way\s+engineering)\b", q)
            and not re.search(r"\b(?:fee|fees|cutoff|rank|syllabus|hod|faculty|admission|eamcet|eapcet)\b", q)
        )

    async def resolve_engineering_future_query(
        self,
        query: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        profiler=None,
    ) -> Dict[str, Any]:
        evidence = (
            "VERIFIED ENGINEERING & STEM LEARNING CONTEXT AT MLRIT:\n"
            "- STEM Foundation (Humanities & Sciences / Freshman Department — /departments/hs): "
            "Tagline explicitly highlights 'STEM — Science, Technology, Engineering and Math: education for global leadership.' "
            "Engineering applies science and mathematics practically to solve real-world problems, developing critical thinking and problem-management skills.\n"
            "- Undergraduate & Emerging Engineering Branches at MLRIT (/departments/ug):\n"
            "  Core branches (CSE, ECE, EEE, IT, CSIT, Mechanical, Aeronautical) alongside specialized emerging tracks (AI & ML, Data Science, Cyber Security).\n"
            "- Practical & Industry Integration:\n"
            "  Hands-on department labs, global certifications (SAP, AWS Academy, Red Hat, ServiceNow), Centres of Excellence (Virtusa, EPAM, Cisco ThingQbator), internships, and Campus Recruitment Training (CRT).\n"
            "- Innovation & Prototyping:\n"
            "  Student Technology & Innovation Hub (STI Hub, supported by Atal Innovation Mission), Intellectual Property Facilitation Centre (IPFC), and technical clubs like SCOPE, CIE, and Robotics."
        )

        fallback = (
            "Engineering shapes future careers and technology by turning **STEM** foundations (**Science, Technology, Engineering, and Mathematics**) into practical solutions for real-world problems.\n\n"
            "At MLRIT, students prepare for emerging industry roles through:\n"
            "- **Strong Core & Emerging Specializations:** Foundational analytical training in [Humanities & Sciences (STEM)](/departments/hs) followed by core engineering (CSE, ECE, EEE, Mechanical, Aeronautical, IT, CSIT) and specialized tracks in **AI & ML**, **Data Science**, and **Cyber Security** ([UG Programmes](/departments/ug)).\n"
            "- **Hands-On Applied Learning:** Laboratory coursework, mini/major projects, technical clubs (**SCOPE**, **Robotics**, **CIE**), and prototyping at the **STI Hub**.\n"
            "- **Industry Readiness:** Global certification tracks (**AWS Academy**, **SAP**, **Red Hat**, **ServiceNow**), internships, and structured **CRT** training.\n\n"
            "If you'd like to explore a specific branch or technology area, let me know which discipline interests you!"
        )

        answer = await self._synthesize_with_llm(
            query, evidence, fallback, conversation_history, profiler=profiler, label="engineering_future"
        )
        return {
            "answer": answer,
            "sources": [
                {"file": "MLRIT STEM & Engineering Programmes", "page": 1, "department": "General", "url": "/departments/ug", "snippet": "STEM curriculum, emerging branches, labs, STI Hub, and industry training"}
            ],
            "navigation_target": "ug",
            "navigation_url": "/departments/ug",
            "confidence": 0.9,
            "query_type": "general",
            "_skip_entity_scan": True,
        }

    # ── 6. Unified Person Lookup & Disambiguation ───────────────────────────

    @staticmethod
    def is_person_lookup_query(query: str) -> bool:
        q = (query or "").strip()
        q_low = q.lower()
        if re.search(r"\b(?:full\s*form|stands?\s+for|abbreviation|meaning\s+of)\b", q_low):
            return False
        if re.search(r"^(?:who\s+is|who's|do\s+you\s+know|is\s+there\s+(?:anyone|a\s+person)\s+named|profile\s+of)\s+", q_low):
            # Exclude non-person generic pronouns resolved by followup handler ("who is he?")
            if re.match(r"^(?:who\s+is|who's)\s+(?:he|she|they|it|that)\b", q_low):
                return False
            # Exclude generic "who is eligible" / "who founded" (caught by dedicated/admin routes)
            if re.search(r"\bwho\s+is\s+eligible\b", q_low):
                return False
            return True
        if re.search(r"^(?:tell\s+me\s+about|about)\s+(?:dr|prof|mr|mrs|ms|shri|sri|smt)\.?\s+", q_low):
            return True
        # Bare name with initial or honorific or Reddy/surname: e.g. "M. Dhiren Reddy?"
        if re.match(r"^(?:(?:dr|prof|mr|mrs|ms|shri|sri|smt)\.?\s+)?[a-z]\.?\s+[a-z]{3,}(?:\s+[a-z]{2,})?\??$", q_low):
            return True
        return False

    def resolve_person_query(self, query: str) -> Optional[Dict[str, Any]]:
        admin_dir = getattr(self.assistant, "administration_directory", None)
        fac_resolver = getattr(self.assistant, "live_faculty_resolver", None)
        comm_resolver = getattr(self.assistant, "committees_resolver", None)

        # 1. AdministrationDirectory role / named officer exact match
        if admin_dir:
            role_key = admin_dir.detect_role(query)
            if role_key:
                info = admin_dir.get_role(role_key)
                if info:
                    nav_target = info.get("nav_target")
                    nav_url = info.get("nav_url_override")
                    from config import WEBSITE_ROUTES
                    if not nav_url and nav_target:
                        nav_url = WEBSITE_ROUTES.get(nav_target)
                    if role_key in ("vice_chairman", "secretary"):
                        answer = f"**{info['designation']} at MLRIT:**\n\n{info['description']}"
                    elif info.get("name"):
                        answer = f"**{info['name']}** is listed as **{info['designation']}** at MLRIT."
                        if info.get("description"):
                            answer += f"\n\n{info['description']}"
                        bits = []
                        if info.get("phone") and info["phone"] != "To be updated":
                            bits.append(f"Phone: {info['phone']}")
                        if info.get("email"):
                            bits.append(f"Email: {info['email']}")
                        if bits:
                            answer += "\n\n" + " | ".join(bits)
                    else:
                        answer = f"**{info['designation']}** — {info.get('description', '')}"
                    return {
                        "answer": answer.strip(),
                        "sources": [{"file": "MLRIT Administration & Governance Directory", "page": 1, "department": "General", "url": nav_url or "/about/legacy", "snippet": answer[:150]}],
                        "navigation_target": nav_target,
                        "navigation_url": nav_url,
                        "confidence": 1.0,
                        "query_type": "general",
                        "_skip_entity_scan": True,
                    }

            # 2. Governing Body full roster check (all nominees/members from lib/info-pages.ts)
            gb_hits = admin_dir.search_governing_body_member(query)
            if gb_hits["exact"]:
                exact = gb_hits["exact"]
                if len(exact) == 1:
                    m = exact[0]
                    ans = (
                        f"**{m['name']}** serves as **{m['detail']}** ({m['tag']}) on the official MLRIT "
                        f"Governing Body ([Legacy & Governance](/about/legacy))."
                    )
                else:
                    lines = [f"- **{m['name']}** — {m['detail']} ({m['tag']})" for m in exact]
                    ans = "**Matching MLRIT Governing Body Members:**\n\n" + "\n".join(lines)
                return {
                    "answer": ans,
                    "sources": [{"file": "MLRIT Governing Body Roster", "page": 1, "department": "General", "url": "/about/legacy", "snippet": ans[:150]}],
                    "navigation_target": "about",
                    "navigation_url": "/about/legacy",
                    "confidence": 0.95,
                    "query_type": "general",
                    "_skip_entity_scan": True,
                }

        # 3. Live + Local Faculty search
        if fac_resolver:
            fac_res = fac_resolver.lookup_faculty_by_name(query)
            if fac_res:
                matches, is_live_fac, fac_ts = fac_res
                return fac_resolver.build_faculty_response(matches, is_live_fac, fac_ts)

        # 4. Statutory Committee member mentions (only if distinctive token appears)
        if comm_resolver:
            from committees_resolver import _COMMITTEES
            q_clean = re.sub(r"^(?:who\s+is|who's|tell\s+me\s+about|about)\s+", "", query.lower()).strip(" ?.!")
            q_clean = re.sub(r"\b(?:dr|prof|mr|mrs|ms|shri|sri|smt)\.?\b", " ", q_clean)
            q_toks = [t for t in re.findall(r"[a-z]{4,}", q_clean) if t not in {"reddy", "kumar", "sharma", "mlrit", "college"}]
            comm_matches = []
            if q_toks:
                for c_key, c_data in _COMMITTEES.items():
                    for field_key in ("members", "contacts"):
                        for line in c_data.get(field_key, []) or []:
                            if all(re.search(r"\b" + re.escape(t) + r"\b", line.lower()) for t in q_toks):
                                comm_matches.append((c_data["name"], line, c_data.get("url")))
            if comm_matches:
                lines = [f"- **{cname}:** {cline}" for cname, cline, _ in comm_matches[:5]]
                return {
                    "answer": "**Verified Committee Directory Match:**\n\n" + "\n".join(lines),
                    "sources": [{"file": "MLRIT Statutory Committees", "page": 1, "department": "General", "snippet": lines[0][:150]}],
                    "navigation_target": "committees",
                    "navigation_url": "/about/internal-governance",
                    "confidence": 0.9,
                    "query_type": "general",
                    "_skip_entity_scan": True,
                }

        # 5. If this is clearly an explicit person question ("Who is M. Shreya Reddy?")
        # report honest gap + close Governing Body disambiguation (never fabricate!).
        if self.is_person_lookup_query(query):
            cleaned_name = re.sub(
                r"^(?:who\s+is|who's|tell\s+(?:me\s+)?about|about|do\s+you\s+know|is\s+there\s+(?:anyone|a\s+person)\s+named|profile\s+of)\s+",
                "",
                query.strip(),
                flags=re.IGNORECASE,
            ).strip(" ?.!\"'")
            near_list = admin_dir.search_governing_body_member(query).get("near", []) if admin_dir else []
            answer = (
                f"I searched MLRIT's published leadership, Governing Body, committee circulars, and faculty directories, "
                f"and there is **no exact verified record for \"{cleaned_name}\"**."
            )
            if near_list:
                suggestions = "; ".join(f"**{m['name']}** ({m['detail']})" for m in near_list[:3])
                answer += (
                    f"\n\nIf you meant a closely matching Governing Body member, official records list: {suggestions}."
                )
            else:
                answer += (
                    "\n\nPlease verify the spelling or let me know their department or role, and I can check further."
                )
            return {
                "answer": answer,
                "sources": [],
                "navigation_target": "about",
                "navigation_url": "/about/internal-governance",
                "confidence": 0.6,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        return None

    # ── 7. Contextual Follow-Up Resolver ────────────────────────────────────

    async def resolve_contextual_followup(
        self,
        query: str,
        session_id: str,
        conversation_history: Optional[List[Dict[str, str]]],
        profiler=None,
    ) -> Optional[Dict[str, Any]]:
        """
        Resolves elliptical, pronominal, skeptical, or referential follow-ups using the
        prior user + assistant exchange instead of treating them in isolation.
        """
        if not conversation_history:
            return None

        q = (query or "").strip()
        q_low = q.lower().strip(" ?!.")
        if not q_low:
            return None

        last_asst = next(
            (t.get("content", "") for t in reversed(conversation_history) if t.get("role") == "assistant"),
            "",
        )
        last_user = next(
            (t.get("content", "") for t in reversed(conversation_history) if t.get("role") == "user"),
            "",
        )
        last_asst_low = last_asst.lower()

        # A. "Which STEM?" / "What is STEM?" right after STEM was mentioned
        if re.match(r"^(?:which|what(?:'s| is)?|explain)\s+stem\b", q_low) or (
            q_low == "stem" and "stem" in last_asst_low
        ):
            prefix = (
                "Earlier I mentioned **STEM**, which stands for"
                if "stem" in last_asst_low
                else "**STEM** stands for"
            )
            ans = (
                f"{prefix} **Science, Technology, Engineering, and Mathematics**.\n\n"
                "At MLRIT, STEM forms the core analytical foundation taught from the first-year "
                "[Humanities & Sciences (H&S)](/departments/hs) department — connecting physics, chemistry, calculus, "
                "and programming fundamentals directly into engineering branches (CSE, AIML, Data Science, Cyber Security, ECE, EEE, Mechanical, Aeronautical)."
            )
            return {
                "answer": ans,
                "sources": [{"file": "MLRIT H&S Department (STEM)", "page": 1, "department": "H&S", "url": "/departments/hs", "snippet": "STEM — Science, Technology, Engineering and Math"}],
                "navigation_target": "hs",
                "navigation_url": "/departments/hs",
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        # B. Skeptical / basis follow-up right after a placement / percentage reply
        is_basis_or_truth_followup = bool(
            re.match(
                r"^(?:on\s+what\s+basis|what(?:'s| is)\s+the\s+basis|how\s+can\s+we\s+assume(?:\s+that)?|"
                r"is\s+(?:that|this|it)\s+(?:really\s+)?(?:true|accurate|verified)|really|proof|source|how\s+calculated)\b",
                q_low,
            )
        )
        if is_basis_or_truth_followup and any(
            k in last_asst_low for k in ("81%", "98%", "placement", "placed", "offers", "lpa")
        ):
            return await self.resolve_placement_verification(
                f"{q} (regarding previous answer: {last_asst[:220]})",
                conversation_history=conversation_history,
                profiler=profiler,
            )

        # C. Safety follow-up ("Is that really safe?" / "What about hostel safety?")
        if (
            re.search(r"\b(?:safe|safety|security|girls|hostel)\b", q_low)
            and any(k in last_asst_low for k in ("safe", "anti-ragging", "hostel", "icc", "warden"))
        ):
            return await self.resolve_safety_query(
                f"{q} (follow-up to: {last_user})", conversation_history=conversation_history, profiler=profiler
            )

        # D. Pronoun follow-up ("Who is he?", "Who is she?", "What is his role?", "What does she do?")
        if re.match(
            r"^(?:who\s+is\s+(?:he|she|they)|what\s+(?:is|are)\s+(?:his|her|their)\s+(?:role|designation|department|qualifications?)|tell\s+(?:me\s+)?more\s+about\s+(?:him|her))\b",
            q_low,
        ):
            # Look back across last 4 conversation turns for the most recent named person
            for turn in reversed(conversation_history[-4:]):
                txt = turn.get("content", "")
                for line_cand in re.findall(r"(?:Sri|Shri|Smt|Dr|Prof|Mr|Ms|Mrs)\.?\s+[A-Z][A-Za-z.\s]{2,40}", txt):
                    hit = self.resolve_person_query(line_cand.strip())
                    if hit and "no exact verified record" not in hit["answer"].lower():
                        return hit
                # Also try bare user turn directly
                if turn.get("role") == "user":
                    hit = self.resolve_person_query(txt)
                    if hit and "no exact verified record" not in hit["answer"].lower():
                        return hit

        # E. "What about other branches?" / "Other departments?"
        if re.match(
            r"^(?:what|how)\s+about\s+(?:other|the\s+other|remaining|all\s+other)\s+(?:branches|departments?|courses?|programmes?)\b|"
            r"^other\s+(?:branches|departments?)\b",
            q_low,
        ):
            if any(k in last_asst_low for k in ("placement", "81%", "98%", "lpa", "offers", "recruiter")):
                ans = (
                    "Across all engineering branches at MLRIT — **CSE, AIML, CSE (Data Science), CSE (Cyber Security), "
                    "IT, CSIT, ECE, EEE, Mechanical, and Aeronautical** — students participate through the central **Training & Placement Cell**.\n\n"
                    "- Official placement statistics publish aggregate institute-wide totals (**621 offers** across **37 companies** in 2025–26) rather than a separate branch-by-branch percentage breakdown.\n"
                    "- While software/IT recruiters hire heavily from CSE, IT, CSIT, AIML, and Data Science, ECE, EEE, Mechanical, and Aeronautical students also sit for core engineering drives and cross-eligible software roles.\n\n"
                    "Which specific branch would you like to check?"
                )
                return {
                    "answer": ans,
                    "sources": [{"file": "MLRIT Branches & Placements", "page": 1, "department": "General", "url": "/placements/statistics", "snippet": "Central placement participation across UG/PG branches"}],
                    "navigation_target": "departments",
                    "navigation_url": "/departments/ug",
                    "confidence": 0.9,
                    "query_type": "general",
                    "_skip_entity_scan": True,
                }
            # Otherwise synthesize directly against last assistant exchange + department list
            evidence = (
                f"Previous question: {last_user}\nPrevious assistant answer: {last_asst[:1200]}\n\n"
                "MLRIT Branches: B.Tech (CSE, ECE, EEE, IT, CSIT, Mechanical, Aeronautical, AIML, CSE-CS, CSE-DS) and PG (M.Tech, MBA)."
            )
            fallback = (
                "Alongside **CSE**, **AIML**, **CSE (Data Science)**, **CSE (Cyber Security)**, **IT**, and **CSIT**, "
                "MLRIT also offers B.Tech programmes in **ECE**, **EEE**, **Mechanical**, and **Aeronautical Engineering**, "
                "plus postgraduate **M.Tech** and **MBA** programmes (see [Undergraduate Departments](/departments/ug)). "
                "Let me know which branch you'd like details on!"
            )
            ans = await self._synthesize_with_llm(q, evidence, fallback, conversation_history, profiler=profiler, label="other_branches_followup")
            return {
                "answer": ans,
                "sources": [],
                "navigation_target": "ug",
                "navigation_url": "/departments/ug",
                "confidence": 0.9,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        # F. Short "Why?" / "How?" / "Explain that?" / "Is that really true?" anchored directly on prior answer
        # Only match genuinely short explanatory probes — never full action queries like
        # "How can I join?" or "What activities do they conduct?".
        is_pure_explanatory_followup = bool(
            re.match(
                r"^(?:why(?:\s+is\s+that|\s+so|\s+do\s+you\s+say\s+that)?|"
                r"how(?:\s+so|\s+come|\s+is\s+that|\s+does\s+that\s+work)?|"
                r"really|is\s+that\s+(?:really\s+)?true|is\s+that\s+true|"
                r"explain(?:\s+(?:that|this|more))?|can\s+you\s+explain(?:\s+(?:that|this|more))?|on\s+what\s+basis)$",
                q_low,
            )
        )
        if is_pure_explanatory_followup and last_asst.strip():
            # Only defer to active syllabus slot-filling when assistant asked for syllabus parameters
            is_syllabus_slot_prompt = bool(
                ("regulation" in last_asst_low and "semester" in last_asst_low)
                or re.search(r"\bchoose a regulation\b|\bwhich regulation\b", last_asst_low)
            )
            if not is_syllabus_slot_prompt:
                if any(k in last_asst_low for k in ("anti-ragging", "anti‑ragging", "posh", "hostel", "warden", "cctv", "safety")):
                    topic_fallback = (
                        "Those safety measures come directly from MLRIT's published [Admissions Policies](/admissions/policies), "
                        "[Hostels](/campus/hostels), and statutory committee circulars (Anti-Ragging Committee under UGC Regulations 2009 and ICC under POSH Act 2013).\n\n"
                        "While policies, biometric/CCTV hostel checks, resident wardens, and 24×7 helplines (**+91 40 2398 8101** / **1800-180-5522**) are officially documented, "
                        "public pages do not publish independent incident audit logs or guarantee absolute zero risk."
                    )
                elif any(k in last_asst_low for k in ("career", "crt", "certifications", "coe", "sti hub", "internship")):
                    topic_fallback = (
                        "Career growth at MLRIT works step by step across your four years:\n\n"
                        "1. **Foundations & CRT:** Multi-semester Campus Recruitment Training builds coding (`C++`, `Java`, `Python`), DSA, aptitude, and interview skills.\n"
                        "2. **Certifications & CoEs:** Students can pursue **AWS Academy**, **SAP**, **Red Hat**, and **ServiceNow** certifications alongside **Virtusa** and **EPAM** Centres of Excellence.\n"
                        "3. **Projects & Internships:** Prototyping in the **STI Hub**, technical clubs (**SCOPE**, **CIE**, **Robotics**), and summer/final-year internships help translate classroom learning into real work experience."
                    )
                else:
                    topic_fallback = (
                        "Those points come from MLRIT's published institutional pages for that topic. "
                        "If you'd like to verify a specific breakdown or policy not detailed publicly, please reach out to MLRIT at `+91 96522 26061` or `info@mlrinstitutions.ac.in`."
                    )
                evidence = (
                    f"Prior user turn: {last_user}\n"
                    f"Prior assistant answer:\n{last_asst[:1800]}\n\n"
                    "Rule: Explain, clarify, or honestly note any unverified/missing details directly relative to the prior assistant response. "
                    "Never invent numbers or methodology details that weren't in official sources."
                )
                ans = await self._synthesize_with_llm(q, evidence, topic_fallback, conversation_history, profiler=profiler, label="generic_why_how_followup")
                return {
                    "answer": ans,
                    "sources": [],
                    "navigation_target": None,
                    "navigation_url": None,
                    "confidence": 0.85,
                    "query_type": "general",
                    "_skip_entity_scan": True,
                }

        return None
