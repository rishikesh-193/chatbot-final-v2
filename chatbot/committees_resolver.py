"""
Official Committees, Cells & Student Welfare Resolver for MLRIT Assistant.

Covers:
- Footer / Statutory Committees & Cells (verified against live files.mlrit.ac.in PDFs):
  1. Anti-Ragging & Disciplinary Committee
  2. SC-ST Committee
  3. Internal Complaints Committee (ICC)
  4. Women Empowerment Cell (WEC)
  5. Student Counsellor Committee
  6. Institution Industry Cell (IIC)
  7. Right to Information (RTI) Committee
- Online Grievance Redressal Portal (https://mlrit.edugrievance.com/)
- Research Committees (RAC & REC at /research/committees)

Combines deterministic official circular data (extracted via OCR from the live
committee PDFs) with live PDF text refreshes from LiveWebsiteManager when available,
and enforces strict safety & factual grounding on ragging / incident / harassment queries.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


_COMMITTEES: Dict[str, Dict[str, Any]] = {
    "anti-ragging": {
        "name": "Anti-Ragging & Disciplinary Committee",
        "short_name": "Anti-Ragging Committee",
        "url": "https://files.mlrit.ac.in/uploads/Committees/Anti-Ragging_Disciplinary_Committee.pdf",
        "portal_url": "https://mlrit.edugrievance.com/",
        "circular": "Circular Date: 11-08-2025 & MLRIT/PRN-OFFICE/GEN/CY-25/112 (27-08-2025)",
        "purpose": (
            "Prevents, monitors, and takes disciplinary action against any form of ragging under the "
            "Prohibition of Ragging in Educational Institutions Act (Act 26 of 1997). Operates institute-wide "
            "and department-level monitoring committees covering academic blocks, hostels, canteen, and transport."
        ),
        "policies": [
            "Zero-tolerance prohibition on physical, verbal, or psychological ragging under Act 26 of 1997.",
            "Mandatory anti-ragging undertakings collected from students and parents.",
            "Department-wise monitoring committees and surprise inspections across campus, canteen, hostels, and buses.",
            "Orientation and awareness programs for incoming freshers and senior students.",
        ],
        "contacts": [
            "**Principal:** Dr. K. Srinivasa Rao (`9949810842`)",
            "**Anti-Ragging Coordinator (MBA):** `9959910282` | **Co-Coordinator (Mech):** `9441423252`",
            "**Department Members:** Dr. A. Balaram (CSE — `9160404642`), Dr. N. V. Rajshekar Reddy (IT — `9848447945`), Dr. K. Sai Prasad (AI&ML — `9505995544`), Dr. P. Subhashini (DS/CS/CSIT — `7680995513`), Dr. S. V. S. Prasad (ECE — `9160404638`), Mr. Ch. Ashok Kumar (EEE — `9949071358`), Prof. M. Venkateswar Reddy (Mech — `9160404635`), Dr. M. Satyanarayana Gupta (Aero — `9160404640`), Dr. N. Ramanjaneyulu (MBA — `9160404639`), Dr. Ch. Achi Reddy (S&H — `9951716702`)",
            "**Administration, Campus & Hostel Support:** Mr. M. Ganesh, A.O (`9866392008`), Mr. O. Naresh, Boys Hostel Warden (`7337035879`), Ms. K. Bramaramba, Girls Hostel Warden (`9866454463`), Mr. Nirmith Kumar Mishra, Transport I/c (`9959984365`), Mr. Sardar Inder Pal Singh, Head Physical Director (`9963631616`), Mr. A. Koti Reddy, Librarian (`9505506387`)",
        ],
        "aliases": [
            "anti-ragging", "anti ragging", "antiragging", "ragging", "disciplinary committee",
            "anti-ragging committee", "anti ragging committee", "anti ragging cell",
        ],
    },
    "sc-st": {
        "name": "SC-ST Committee",
        "short_name": "SC-ST Committee",
        "url": "https://files.mlrit.ac.in/uploads/Committees/SC-ST_Committee.pdf",
        "portal_url": "https://mlrit.edugrievance.com/",
        "circular": "Cir.No: MLRIT/PRN OFFICE/SC/ST Cell/2025-26/1 (Date: 10-06-2025)",
        "purpose": (
            "Constituted as per AICTE and JNTUH guidelines to promote equal opportunity, safeguard the "
            "interests of Scheduled Caste (SC) and Scheduled Tribe (ST) students and staff, assist with "
            "scholarship/welfare awareness, and redress caste-related grievances."
        ),
        "members": [
            "Mrs. M. Anitha — Associate Professor, IT",
            "Mr. M. Raju Naik — Assistant Professor, ECE",
            "Mr. A. Yadagiri — Assistant Professor, EEE",
            "Mr. T. Vinod — Assistant Professor, CSE",
            "Ms. G. Sravanthi — Assistant Professor, Aero",
            "Mr. J. Sunil Kumar — Assistant Professor, Mech",
            "Mr. B. Raj Kumar — Assistant Professor, CSIT",
            "Ms. P. Chandini — Assistant Professor, IT",
            "Mr. Harijana Ramanjineyulu — Assistant Professor, AIML",
            "Ms. Ch. Sharonu Pushpa — Assistant Professor, DS & CS",
            "Mr. N. Vishal — Assistant Professor, H&S",
        ],
        "aliases": [
            "sc-st", "sc st", "sc/st", "sc-st committee", "sc st committee", "sc/st committee",
            "sc-st cell", "sc st cell", "sc/st cell", "scheduled caste", "scheduled tribe",
        ],
    },
    "icc": {
        "name": "Internal Complaints Committee (ICC)",
        "short_name": "ICC",
        "url": "https://files.mlrit.ac.in/ICC_Committee.pdf",
        "portal_url": "https://mlrit.edugrievance.com/",
        "circular": "POSH Act, 2013 (Sections 4 & 21) | Annual Report C.Y. 2025",
        "purpose": (
            "Constituted under the Sexual Harassment of Women at Workplace (Prevention, Prohibition and Redressal) "
            "Act, 2013 (POSH Act) to provide a safe, respectful environment, conduct awareness programs, and inquire "
            "into workplace/campus sexual harassment complaints fairly and confidentially."
        ),
        "members": [
            "**Presiding Officer:** Dr. G. Aruna (Associate Professor, MBA)",
            "**Internal Members:** Dr. T. Vijetha, Dr. Sumana Das, Dr. M. Tirupalaiah",
            "**External Member (NGO):** Mrs. Ravuri Suez (Director, Maarpu Trust)",
            "**Allied Women Empowerment Cell Leadership:** Dr. K. Srinivas Rao (Chairperson) & Dr. V. Radhika Devi (Convener)",
        ],
        "notes": (
            "Complaints can be raised directly with the ICC Presiding Officer / members or submitted through the "
            "[MLRIT Grievance Portal](https://mlrit.edugrievance.com/). (The C.Y. 2025 Annual Report records 0 complaints received.)"
        ),
        "aliases": [
            "icc", "internal complaints committee", "internal complaint committee",
            "posh", "sexual harassment", "harassment", "harassment committee",
        ],
    },
    "women-cell": {
        "name": "Women Empowerment Cell (WEC)",
        "short_name": "Women Empowerment Cell",
        "url": "https://files.mlrit.ac.in/uploads/Committees/Women's_Empowerment_Cell.pdf",
        "portal_url": "https://mlrit.edugrievance.com/",
        "circular": "Cir. No: MLRIT/PRN-OFFICE/GEN/CY-26/39 (Date: 14-02-2026)",
        "purpose": (
            "Revamped for AY 2025-26 to empower women students and faculty through safety, health, leadership, and "
            "career initiatives, while working closely alongside the Internal Complaints Committee (ICC)."
        ),
        "members": [
            "**Chairperson:** Dr. V. Radhika Devi (Principal)",
            "**Member Secretary:** Dr. P. Subhashini (Professor & HOD — CSE (Data Science))",
            "**Faculty Members:** Dr. K. Pushpa Rani (CSE), Dr. B. Varija (IT), Dr. G. Aruna (MBA), N. Tulasi Chitra (CSIT), B. Sireesha (ECE), M. Sujatha (H&S), B. Madhuri (EEE), B. Ammani (CSE-AIML)",
            "**Student Representative:** Kamble Navyasri (III CSD)",
            "**Official Contact Email:** `icesh@mlrit.ac.in`",
        ],
        "aliases": [
            "women empowerment cell", "women empowerment", "women cell", "womens cell",
            "women's empowerment cell", "wec", "women safety cell",
        ],
    },
    "student-counsellor": {
        "name": "Student Counsellor Committee",
        "short_name": "Student Counsellor Committee",
        "url": "https://files.mlrit.ac.in/uploads/Committees/Student_Counsellor.pdf",
        "portal_url": "https://mlrit.edugrievance.com/",
        "circular": "Cir.No: MLRIT/PRN OFFICE/SC/2025-26/1 (Date: 15-07-2025)",
        "purpose": (
            "Provides academic, personal, and emotional mentoring and guidance through designated faculty "
            "counsellors across every department for AY 2025-26."
        ),
        "members": [
            "Mrs. Ch. Tulasi Chitra — CSIT",
            "Ms. G. Sravanthi — Aeronautical",
            "Ms. B. Ammani — AIML",
            "Ms. Hasina Nasrin — DS & CS",
            "Ms. K. Swetha — CSE",
            "Mr. S. Nagaraju — Mechanical",
            "Mr. B. Kiran Kumar — ECE",
            "Ms. T. Mrudula — EEE",
            "Ms. P. Chandini — IT",
            "Dr. Atasi Ray & Ms. Madhuraveni Divya — H&S",
            "Dr. G. Aruna — MBA",
        ],
        "aliases": [
            "student counsellor", "student counselor", "student counsellors", "student counselors",
            "counsellor committee", "counselor committee", "counsellor", "counselor", "mental health",
        ],
    },
    "iic": {
        "name": "Institution Industry Cell (IIC)",
        "short_name": "Institution Industry Cell (IIC)",
        "url": "https://files.mlrit.ac.in/uploads/Committees/Institution_Industry_Cell.pdf",
        "circular": "No: MLRIT/IIC/01/2025-26 (Date: 15-07-2025)",
        "purpose": (
            "Bridges academia and industry by coordinating industrial interactions, MoUs, industry-aligned "
            "training, internships, expert guest talks, and collaborative student/faculty projects across departments."
        ),
        "members": [
            "**Chairman:** Dr. K. Srinivas Rao (Principal)",
            "**Department Coordinators:** Dr. Ajmera Kiran (CSE), Mr. Nirmith Kumar Mishra (Aero), Dr. K. Sai Prasad (CSE-AIML), Mr. A. Kiran Kumar (CSE-DS), Dr. Manoj Kumar (ECE), Mr. A. Yadagiri (EEE), Mr. D. Sandeep (IT), Dr. Jostna Kumar G. (MBA)",
        ],
        "aliases": [
            "iic", "institution industry cell", "industry institution cell", "industry cell",
            "iic cell", "iic committee",
        ],
    },
    "rti": {
        "name": "RTI Committee (Right to Information)",
        "short_name": "RTI Committee",
        "url": "https://files.mlrit.ac.in/uploads/Committees/RTI_Committee.pdf",
        "circular": "Cir.No: MLRIT/PRN-OFFICE/GEN-RTI/A.Y-26/1 (Date: 13-03-2026)",
        "purpose": (
            "Constituted under the Right to Information (RTI) Act, 2005 (as per UGC and JNTUH norms) to ensure "
            "transparency and provide timely responses to RTI requests and appeals."
        ),
        "members": [
            "**Chairman & First Appellate Authority:** Dr. V. Radhika Devi (Principal)",
            "**Convenor:** Mr. M. Ganesh (Asst. Prof.)",
            "**President:** Dr. M. Satyanarayana Gupta",
            "**Members:** Prof. M. Venkateswar Reddy, Mr. MadhuSudhan (Asst. A.O), Mr. D. Bhupal Reddy (Parent Representative)",
        ],
        "procedure": (
            "Submit an RTI application addressed to the Public Information Officer (PIO) / RTI Committee at MLRIT "
            "with required details; under the RTI Act, responses are ordinarily provided within **30 days**, and appeals "
            "are heard by the **First Appellate Authority** (Principal)."
        ),
        "aliases": [
            "rti", "rti committee", "right to information", "rti request", "rti application",
            "pio", "public information officer", "first appellate authority",
        ],
    },
    "grievance": {
        "name": "MLRIT Online Grievance Redressal Portal",
        "short_name": "Grievance Portal",
        "url": "https://mlrit.edugrievance.com/",
        "purpose": (
            "Official online grievance submission and tracking portal (`mlrit.edugrievance.com`) enabling students, "
            "parents, and staff to submit academic, campus, facility, anti-ragging, or welfare grievances and track resolution status."
        ),
        "aliases": [
            "grievance", "grievances", "grievance portal", "grievance redressal",
            "submit grievance", "file complaint", "complaint portal", "edugrievance",
        ],
    },
    "research-committees": {
        "name": "Research Committees (RAC & REC)",
        "short_name": "Research Committees",
        "url": "/research/committees",
        "purpose": (
            "Oversees MLRIT's R&D strategy, quality assurance, and ethical compliance through two apex bodies: "
            "the **Research Advisory Committee (RAC)** and the **Research Ethics Committee (REC)**."
        ),
        "details": [
            "**Research Advisory Committee (RAC):** Guides R&D policy, multi-disciplinary collaborations, grant strategy, and IPR/patent quality.",
            "**Research Ethics Committee (REC):** Reviews research involving human participants, data privacy, plagiarism standards, and academic integrity.",
        ],
        "aliases": [
            "rac", "rec", "research advisory committee", "research ethics committee",
            "research committee", "research committees",
        ],
    },
}


class CommitteesResolver:
    """Handles statutory committees, student support cells, grievances, and anti-ragging queries."""

    def __init__(self, project_root: Optional[Path] = None, live_website: Any = None):
        self.project_root = project_root or Path(__file__).resolve().parent.parent
        self.live_website = live_website

    @staticmethod
    def _strip_leading_markdown(text: str) -> str:
        return re.sub(r"^\s*#{1,4}\s*", "", text).strip()

    def _is_active_incident_report(self, q_lower: str) -> bool:
        return bool(
            re.search(
                r"\b(?:someone|seniors?|they)\s+(?:is|are)\s+(?:ragging|harassing|threatening|bullying)\s+(?:me|my|us|a\s+student)\b"
                r"|\b(?:i\s+am|we\s+are)\s+being\s+(?:ragged|harassed|bullied)\b"
                r"|\b(?:facing|experiencing)\s+(?:ragging|harassment)\b"
                r"|\bhelp\s+ragging\b",
                q_lower,
            )
        )

    def _is_incident_existence_question(self, q_lower: str) -> bool:
        return bool(
            re.search(
                r"\b(?:is|are|does|do)\s+(?:there\s+)?(?:any\s+)?ragging\b"
                r"|\bragging\s+(?:happening|happens?|present|common|there|inside|in\s+mlrit|free)\b"
                r"|\b(?:ragging\s+incidents?|ragging\s+cases?|safe\s+from\s+ragging)\b",
                q_lower,
            )
        )

    def _identify_committees(self, query: str) -> List[str]:
        q_lower = query.lower().strip()
        matched: List[str] = []

        # Strong token-bounded rules so "icc" never collides with "iic" and "ragging" maps cleanly
        checks: List[Tuple[str, str]] = [
            ("anti-ragging", r"\b(?:anti[\s\-]?ragging|antiragging|ragging|ragged|disciplinary\s+committee)\b"),
            ("sc-st", r"\bsc[\s\-/]?st\b|\bscheduled\s+(?:caste|tribe)\b"),
            ("icc", r"\bicc\b|\binternal\s+complaints?\s+committee\b|\bposh\b|\b(?:sexual\s+)?harassment\b"),
            ("women-cell", r"\bwomen(?:'?s)?\s+(?:empowerment|safety|welfare)?\s*cell\b|\bwec\b|\bwomen\s+empowerment\b"),
            ("student-counsellor", r"\bstudent\s+counsell?ors?\b|\bcounsell?or\s+committee\b|\bis\s+there\s+a\s+(?:student\s+)?counsell?or\b|\bcounsell?ing\s+committee\b"),
            ("iic", r"\biic\b|\binstitution\s+industry\s+cell\b|\bindustry\s+cell\b"),
            ("rti", r"\brti\b|\bright\s+to\s+information\b|\bpublic\s+information\s+officer\b|\bfirst\s+appellate\s+authority\b"),
            ("grievance", r"\bgrievance(?:s)?(?:\s+portal|\s+redressal)?\b|\bedugrievance\b|\bsubmit\s+(?:a\s+)?(?:complaint|grievance)\b"),
            ("research-committees", r"\b(?:rac|rec)\b|\bresearch\s+(?:advisory|ethics)\s+committees?\b"),
        ]

        for key, pat in checks:
            if re.search(pat, q_lower):
                matched.append(key)

        return matched

    @staticmethod
    def _is_directory_query(q_lower: str) -> bool:
        return bool(
            re.search(
                r"\b(?:all|list(?:\s+all)?|what\s+are\s+the)\s+(?:college\s+|campus\s+|student\s+|statutory\s+)?(?:committees|cells|welfare\s+cells|support\s+services)\b"
                r"|^(?:committees|cells|student\s+support|welfare\s+cells)\??$",
                q_lower,
            )
        )

    def _maybe_live_committee_note(self, url: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        if not self.live_website or not url.startswith("http"):
            return None, None
        try:
            rec = self.live_website.get_cached_or_seed(url) if hasattr(self.live_website, "get_cached_or_seed") else None
            if rec is None and hasattr(self.live_website, "pages"):
                rec = self.live_website.pages.get(url)
            if rec and rec.text and len(rec.text.strip()) >= 80:
                src = {
                    "file": rec.title or "MLRIT Committee Circular",
                    "page": 1,
                    "department": "General",
                    "url": rec.url,
                    "source_type": "live_web",
                    "fetched_at": rec.fetched_at,
                    "verified_live": bool(rec.verified_live),
                    "snippet": rec.text[:220],
                }
                return rec.text, src
        except Exception as exc:
            logger.debug(f"Live committee lookup skipped for {url}: {exc}")
        return None, None

    def _format_committee(self, key: str, query: str) -> Dict[str, Any]:
        c = _COMMITTEES[key]
        q_lower = query.lower()
        sources: List[Dict[str, Any]] = []
        _, live_src = self._maybe_live_committee_note(c["url"])
        if live_src:
            sources.append(live_src)
        else:
            sources.append({
                "file": c["name"],
                "page": 1,
                "department": "General",
                "url": c["url"],
                "source_type": "website_file",
                "verified_live": False,
                "snippet": c["purpose"][:200],
            })

        # Special handling for Anti-Ragging safety / existence / ongoing reporting queries
        if key == "anti-ragging":
            if self._is_active_incident_report(q_lower):
                answer = (
                    "**Immediate Anti-Ragging Reporting & Support**\n\n"
                    "MLRIT has a strict **zero-tolerance policy** against ragging under Act 26 of 1997. "
                    "If you or another student are facing ragging right now, seek safety and report immediately through official channels:\n"
                    "- **Principal:** Dr. K. Srinivasa Rao — `9949810842`\n"
                    "- **Anti-Ragging Coordinator (MBA):** `9959910282` | **Co-Coordinator (Mech):** `9441423252`\n"
                    "- **Hostel Wardens:** Mr. O. Naresh (Boys Hostel — `7337035879`) | Ms. K. Bramaramba (Girls Hostel — `9866454463`)\n"
                    "- **Administrative Officer:** Mr. M. Ganesh (`9866392008`)\n"
                    "- **Online Reporting:** Submit an urgent grievance directly on the [MLRIT Grievance Portal](https://mlrit.edugrievance.com/).\n\n"
                    "You can also view all department-level committee contacts in the official [Anti-Ragging Committee Circular](https://files.mlrit.ac.in/uploads/Committees/Anti-Ragging_Disciplinary_Committee.pdf)."
                )
                return {
                    "answer": answer,
                    "sources": sources,
                    "navigation_target": "anti-ragging",
                    "navigation_url": c["url"],
                    "confidence": 1.0,
                    "query_type": "general",
                    "_skip_entity_scan": True,
                }

            wants_members = bool(re.search(r"\b(?:member|members|coordinator|contact|list|who|names)\b", q_lower))
            wants_policy = bool(re.search(r"\b(?:polic|rules?|guideline|measure|prevent|act|action|report|complaint)\b", q_lower))
            is_existence = self._is_incident_existence_question(q_lower)

            lines: List[str] = []
            if is_existence:
                lines.append(
                    "MLRIT has an official **Anti-Ragging & Disciplinary Committee** and mechanisms for preventing "
                    "and addressing ragging-related concerns. Ragging is strictly prohibited under applicable regulations "
                    "(Act 26 of 1997).\n"
                )
                lines.append(
                    "I cannot independently confirm whether any ragging incidents have occurred on campus, as absence "
                    "of public reports cannot guarantee zero incidents. If you have concerns or need assistance, you can "
                    "reach out to the committee or file a report online.\n"
                )
            else:
                lines.append(f"**{c['name']}** ({c['circular']})\n")
                lines.append(c["purpose"])

            if wants_policy or is_existence or not wants_members:
                lines.append("\n**Key Policies & Preventive Measures:**")
                for p in c["policies"]:
                    lines.append(f"- {p}")

            if wants_members or wants_policy or is_existence:
                lines.append("\n**Committee Contacts & Reporting Channels:**")
                limit = len(c["contacts"]) if wants_members else 2
                for ct in c["contacts"][:limit]:
                    lines.append(f"- {ct}")

            lines.append(
                f"\nYou can view the full [{c['short_name']} Circular]({c['url']}) or submit an online report through the [MLRIT Grievance Portal]({c['portal_url']})."
            )
            return {
                "answer": "\n".join(lines),
                "sources": sources,
                "navigation_target": "anti-ragging",
                "navigation_url": c["url"],
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        # Standard structured committee response
        lines = [f"**{c['name']}**"]
        if c.get("circular"):
            lines[0] += f" ({c['circular']})"
        lines.append(c["purpose"])

        if c.get("details"):
            lines.append("")
            for d in c["details"]:
                lines.append(f"- {d}")

        if c.get("members"):
            lines.append("\n**Committee Composition & Contacts:**")
            for m in c["members"]:
                lines.append(f"- {m}")

        if c.get("procedure"):
            lines.append(f"\n**How to Submit / Process:** {c['procedure']}")

        if c.get("notes"):
            lines.append(f"\n{c['notes']}")

        link_label = c["short_name"]
        if key == "grievance":
            lines.append(f"\nSubmit or track a grievance directly at the [MLRIT Grievance Portal]({c['url']}).")
        elif key == "research-committees":
            lines.append(f"\nExplore the [Research Committees]({c['url']}) page for more details.")
        else:
            footer_tail = f"\nYou can view the official [{link_label} Circular]({c['url']})"
            if c.get("portal_url"):
                footer_tail += f" or submit a concern via the [MLRIT Grievance Portal]({c['portal_url']})"
            footer_tail += "."
            lines.append(footer_tail)

        return {
            "answer": "\n".join(lines),
            "sources": sources,
            "navigation_target": key,
            "navigation_url": c["url"],
            "confidence": 1.0,
            "query_type": "general",
            "_skip_entity_scan": True,
        }

    def resolve_query(
        self,
        query: str,
        session_id: Optional[str] = None,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Deterministically resolves committee, cell, grievance, and anti-ragging questions.
        Returns None when the query does not target a committee/support cell.
        """
        q_lower = query.lower().strip()
        if not q_lower:
            return None

        # Avoid hijacking multi-intent compound queries that also ask about unrelated topics;
        # the caller's multi-intent splitter will split first and then call resolve_query on
        # the committee clause. However, pure anti-ragging + committee/policy queries inside the
        # same domain should resolve cleanly here.
        if self._is_directory_query(q_lower):
            lines = [
                "**MLRIT Statutory Committees & Student Support Cells**\n",
                "MLRIT maintains dedicated committees and support cells accessible from the website footer and governance sections:",
                "- [**Anti-Ragging & Disciplinary Committee**](https://files.mlrit.ac.in/uploads/Committees/Anti-Ragging_Disciplinary_Committee.pdf) — Anti-ragging enforcement under Act 26 of 1997 and campus monitoring",
                "- [**SC-ST Committee**](https://files.mlrit.ac.in/uploads/Committees/SC-ST_Committee.pdf) — Equal opportunity and SC/ST welfare cell (AICTE/JNTUH guidelines)",
                "- [**Internal Complaints Committee (ICC)**](https://files.mlrit.ac.in/ICC_Committee.pdf) — Workplace & campus harassment redressal under POSH Act 2013",
                "- [**Women Empowerment Cell (WEC)**](https://files.mlrit.ac.in/uploads/Committees/Women's_Empowerment_Cell.pdf) — Women safety, welfare, and empowerment initiatives (`icesh@mlrit.ac.in`)",
                "- [**Student Counsellor Committee**](https://files.mlrit.ac.in/uploads/Committees/Student_Counsellor.pdf) — Department-wise student mentoring and counselling support",
                "- [**Institution Industry Cell (IIC)**](https://files.mlrit.ac.in/uploads/Committees/Institution_Industry_Cell.pdf) — Industry-institute partnerships, internships, and collaborative projects",
                "- [**RTI Committee**](https://files.mlrit.ac.in/uploads/Committees/RTI_Committee.pdf) — Right to Information (RTI Act 2005) disclosures and appeals",
                "- [**MLRIT Grievance Portal**](https://mlrit.edugrievance.com/) — Online grievance submission and resolution tracking",
                "- [**Research Committees (RAC & REC)**](/research/committees) — Research Advisory Committee & Research Ethics Committee",
                "- [**IQAC**](/iqac) & [**Internal Governance**](/about/internal-governance) — Quality assurance and statutory institutional governance",
            ]
            return {
                "answer": "\n".join(lines),
                "sources": [{
                    "file": "MLRIT Statutory Committees & Cells",
                    "page": 1,
                    "department": "General",
                    "url": "/about/internal-governance",
                    "source_type": "website_file",
                    "verified_live": False,
                    "snippet": "Statutory committees, cells, and grievance portal",
                }],
                "navigation_target": "committees",
                "navigation_url": "/about/internal-governance",
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        matches = self._identify_committees(query)
        if not matches:
            return None

        # Prioritize specific primary committee when multiple co-occur naturally
        # (e.g., "how to report ragging on grievance portal" -> anti-ragging covers both cleanly;
        # "icc sexual harassment women cell" -> icc is primary, mention others if explicitly asked)
        if len(matches) == 1:
            return self._format_committee(matches[0], query)

        # If anti-ragging + grievance both appear, anti-ragging response already links Grievance Portal
        if set(matches) == {"anti-ragging", "grievance"}:
            return self._format_committee("anti-ragging", query)

        sections: List[str] = []
        combined_sources: List[Dict[str, Any]] = []
        for k in matches[:3]:
            sub = self._format_committee(k, query)
            sections.append(sub["answer"])
            combined_sources.extend(sub.get("sources") or [])

        return {
            "answer": "\n\n---\n\n".join(sections),
            "sources": combined_sources,
            "navigation_target": matches[0],
            "navigation_url": _COMMITTEES[matches[0]]["url"],
            "confidence": 1.0,
            "query_type": "general",
            "_skip_entity_scan": True,
        }
