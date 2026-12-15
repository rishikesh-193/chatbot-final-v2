"""
Website Resources, Official Social Media & Campus Identification Resolver for MLRIT Assistant.

Dynamically parses shared UI components (components/Footer.tsx, components/SideButtons.tsx,
lib/nav.ts, lib/content/documents-shared.ts) and merges with live Footer/Header links
discovered by LiveWebsiteManager so social media accounts, portals, brochures, and
contact endpoints stay synchronized without polluting RAG prose chunks.

Also handles:
1. Official Social Media queries (Instagram, LinkedIn, Facebook, X/Twitter, YouTube)
2. Shared Website Resource / Portal / Brochure lookups (CampusHub, LMS, Exam Portal, Brochure)
3. Campus Identification & Distinction (Main Campus MLID vs Second Campus MLRS)
4. Cross-Campus Information Contamination Guardrails (never attributing MLID facts to MLRS)
"""
from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# Authoritative fallback baseline aligned directly with components/Footer.tsx,
# components/SideButtons.tsx, and lib/content/documents-shared.ts; overlaid cleanly
# with live parsed component / discovered site resources at runtime.
_DEFAULT_SOCIAL_LINKS: Dict[str, Dict[str, str]] = {
    "linkedin": {
        "label": "LinkedIn",
        "url": "https://www.linkedin.com/school/mlr-institute-of-technology/",
    },
    "instagram": {
        "label": "Instagram",
        "url": "https://www.instagram.com/mlritofficial/",
    },
    "facebook": {
        "label": "Facebook",
        "url": "https://www.facebook.com/Mlrit/",
    },
    "x": {
        "label": "X.com",
        "url": "https://x.com/mlritin",
    },
    "youtube": {
        "label": "YouTube",
        "url": "https://www.youtube.com/channel/UCAfZfemyTCM-965RZy6QiGA",
    },
}

_DEFAULT_PORTALS: Dict[str, Dict[str, str]] = {
    "brochure": {
        "label": "MLRIT Official Brochure 2026",
        "url": "https://files.mlrit.ac.in/uploads/Brochure26.pdf",
        "description": "Downloadable institutional admissions and programme brochure.",
    },
    "campushub": {
        "label": "CampusHub",
        "url": "https://campushub.mlrit.ac.in/",
        "description": "Student campus information portal.",
    },
    "lms": {
        "label": "LMS (Learning Management System)",
        "url": "https://lms.mlrit.ac.in/",
        "description": "Online coursework and digital learning portal.",
    },
    "exam-portal": {
        "label": "Exam Portal",
        "url": "https://exams.mlrinstitutions.ac.in/",
        "description": "Examinations portal for results, hall tickets, and exam updates.",
    },
    "grievance": {
        "label": "MLRIT Grievance Portal",
        "url": "https://mlrit.edugrievance.com/",
        "description": "Online grievance submission and tracking portal.",
    },
    "obe": {
        "label": "OBE Portal",
        "url": "https://103.15.62.235/ioncudos_mlrit_tier1/",
        "description": "Outcome-Based Education (OBE) portal.",
    },
    "naac-ssr": {
        "label": "NAAC SSR Portal",
        "url": "https://naac.mlrit.ac.in/",
        "description": "NAAC Self Study Report portal.",
    },
    "transport-payment": {
        "label": "Transport Fee Payment Portal",
        "url": "https://formbuilder.ccavenue.com/live/kotak-mahindra/kmr-educational-society",
        "description": "Online college transport fee payment link.",
    },
    "alumni": {
        "label": "MLRIT Alumni Portal",
        "url": "https://alumni.mlrit.ac.in/",
        "description": "Official alumni network portal.",
    },
}

_CAMPUS_FACTS = {
    "main_campus": {
        "name": "MLR Institute of Technology (MLRIT)",
        "code": "MLID",
        "website": "https://mlrit.ac.in",
        "location": "Dundigal, Hyderabad – 500043, Telangana",
    },
    "second_campus": {
        "name": "Marri Laxman Reddy Institute of Technology and Management (MLRITM)",
        "code": "MLRS",
        "approx_distance": "approximately 3–4 km from the main campus",
        "location": "Dundigal, Gandimaisamma, Hyderabad",
    },
}


class WebsiteResourcesResolver:
    """Extracts and serves shared Footer/Header/Sidebar website resources & campus identity."""

    def __init__(self, project_root: Optional[Path] = None, live_website: Any = None):
        self.project_root = project_root or Path(__file__).resolve().parent.parent
        self.live_website = live_website
        self.social_links: Dict[str, Dict[str, str]] = {k: dict(v) for k, v in _DEFAULT_SOCIAL_LINKS.items()}
        self.portals: Dict[str, Dict[str, str]] = {k: dict(v) for k, v in _DEFAULT_PORTALS.items()}
        self.header_footer_nav: List[Dict[str, str]] = []
        self.contacts: Dict[str, Any] = {
            "phone": "+91 96522 26061",
            "emails": [
                "info@mlrinstitutions.ac.in",
                "admissions@mlrinstitutions.ac.in",
                "placements@mlrit.ac.in",
                "exambranch@mlrit.ac.in",
                "deanresearch@mlrit.ac.in",
                "icesh@mlrit.ac.in",
            ],
            "address": "Survey No. 444, Laxman Reddy Avenue, Dundigal, Hyderabad - 500043, Telangana",
        }
        self._load_component_resources()

    def _load_component_resources(self) -> None:
        """Dynamically parses Footer.tsx, SideButtons.tsx, documents-shared.ts, and nav.ts."""
        footer_path = self.project_root / "components" / "Footer.tsx"
        if footer_path.exists():
            try:
                content = footer_path.read_text(encoding="utf-8", errors="ignore")
                # Parse Follow Us social entries and general href links
                for m in re.finditer(
                    r"\{\s*label:\s*['\"]([^'\"]+)['\"]\s*,\s*href:\s*['\"]([^'\"]+)['\"]",
                    content,
                ):
                    label, href = m.group(1).strip(), m.group(2).strip()
                    low_l, low_h = label.lower(), href.lower()
                    if "linkedin.com" in low_h or "linkedin" in low_l:
                        self.social_links["linkedin"] = {"label": "LinkedIn", "url": href}
                    elif "instagram.com" in low_h or "instagram" in low_l:
                        self.social_links["instagram"] = {"label": "Instagram", "url": href}
                    elif "facebook.com" in low_h or "facebook" in low_l:
                        self.social_links["facebook"] = {"label": "Facebook", "url": href}
                    elif "x.com" in low_h or "twitter.com" in low_h or low_l == "x.com":
                        self.social_links["x"] = {"label": "X.com", "url": href}
                    elif "youtube.com" in low_h or "youtube" in low_l:
                        self.social_links["youtube"] = {"label": "YouTube", "url": href}
                    elif href.startswith("http"):
                        self.header_footer_nav.append({"label": label, "url": href, "source": "Footer"})
                    elif href.startswith("/"):
                        self.header_footer_nav.append({"label": label, "url": href, "source": "Footer"})
            except Exception as exc:
                logger.warning(f"Failed to parse Footer.tsx resources: {exc}")

        docs_path = self.project_root / "lib" / "content" / "documents-shared.ts"
        if docs_path.exists():
            try:
                content = docs_path.read_text(encoding="utf-8", errors="ignore")
                m = re.search(r"DEFAULT_BROCHURE\s*=\s*['\"]([^'\"]+)['\"]", content)
                if m:
                    self.portals["brochure"]["url"] = m.group(1).strip()
            except Exception as exc:
                logger.warning(f"Failed to parse documents-shared.ts: {exc}")

        side_path = self.project_root / "components" / "SideButtons.tsx"
        if side_path.exists():
            try:
                content = side_path.read_text(encoding="utf-8", errors="ignore")
                for m in re.finditer(
                    r"label:\s*['\"]([^'\"]+)['\"]\s*,\s*href:\s*['\"]([^'\"]+)['\"]",
                    content,
                ):
                    label, href = m.group(1).strip(), m.group(2).strip()
                    self.header_footer_nav.append({"label": label, "url": href, "source": "SideButtons"})
                    if "exams.mlrinstitutions" in href.lower():
                        self.portals["exam-portal"]["url"] = href
                    elif "campushub.mlrit" in href.lower():
                        self.portals["campushub"]["url"] = href
                    elif "lms.mlrit" in href.lower():
                        self.portals["lms"]["url"] = href
            except Exception as exc:
                logger.warning(f"Failed to parse SideButtons.tsx: {exc}")

        nav_path = self.project_root / "lib" / "nav.ts"
        if nav_path.exists():
            try:
                content = nav_path.read_text(encoding="utf-8", errors="ignore")
                for m in re.finditer(
                    r"label:\s*['\"]([^'\"]+)['\"]\s*,\s*href:\s*['\"]([^'\"]+)['\"]",
                    content,
                ):
                    self.header_footer_nav.append({
                        "label": m.group(1).strip(),
                        "url": m.group(2).strip(),
                        "source": "HeaderNav",
                    })
            except Exception as exc:
                logger.warning(f"Failed to parse lib/nav.ts: {exc}")

    def sync_live_resources(self) -> None:
        """Overlays freshly discovered Footer/Header links from LiveWebsiteManager if available."""
        if not self.live_website or not hasattr(self.live_website, "get_discovered_resources"):
            return
        try:
            res = self.live_website.get_discovered_resources() or {}
            for key, url in (res.get("social") or {}).items():
                if key in self.social_links and isinstance(url, str) and url.startswith("http"):
                    self.social_links[key]["url"] = url
            for key, url in (res.get("portals") or {}).items():
                if key in self.portals and isinstance(url, str) and url.startswith("http"):
                    self.portals[key]["url"] = url
        except Exception:
            pass

    def get_registry_summary(self) -> Dict[str, Any]:
        self.sync_live_resources()
        return {
            "social_links": self.social_links,
            "portals": self.portals,
            "header_footer_nav_count": len(self.header_footer_nav),
            "contacts": self.contacts,
        }

    # ─── 1. Social Media Resolution ──────────────────────────────────────────

    @staticmethod
    def _pick_variant(
        variants: List[str],
        query: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> str:
        """Selects a natural, non-repetitive phrasing without any extra LLM call."""
        recent_openers: List[str] = []
        if conversation_history:
            for turn in conversation_history[-6:]:
                if turn.get("role") == "assistant" and turn.get("content"):
                    words = turn["content"].strip().lower().split()[:4]
                    if words:
                        recent_openers.append(" ".join(words))

        candidates = [
            v for v in variants
            if " ".join(v.strip().lower().split()[:4]) not in recent_openers
        ] or variants

        if not conversation_history:
            return candidates[0]
        digest = hashlib.md5((query or "").strip().lower().encode("utf-8")).hexdigest()
        return candidates[int(digest, 16) % len(candidates)]

    def resolve_social_query(
        self,
        query: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> Optional[Dict[str, Any]]:
        self.sync_live_resources()
        q = (query or "").strip()
        q_low = q.lower()

        platform_patterns: List[Tuple[str, str]] = [
            ("instagram", r"\b(?:instagram|insta|ig)\b"),
            ("linkedin", r"\b(?:linkedin|linked\s+in)\b"),
            ("facebook", r"\b(?:facebook|fb)\b"),
            ("youtube", r"\b(?:youtube|yt)\b"),
            ("x", r"\b(?:twitter|x\.com|tweet)\b|^(?:mlrit\s+)?x\??$|\bofficial\s+x\s+(?:account|page|handle|id)\b|\bon\s+x\b"),
        ]
        matched_platforms: List[str] = [
            key for key, pat in platform_patterns if re.search(pat, q_low)
        ]
        is_general_social = bool(
            re.search(
                r"\b(?:social\s+media|social\s+(?:accounts?|pages?|links?|handles?|channels?)|"
                r"follow\s+mlrit|where\s+can\s+i\s+follow|connect\s+with\s+mlrit)\b",
                q_low,
            )
        )

        # Avoid hijacking course/coding/exam questions like "X.509" or "Solve for X"
        if matched_platforms == ["x"] and re.search(r"\b(?:solve|equation|algebra|x\.509|linux|window)\b", q_low):
            return None

        if not matched_platforms and not is_general_social:
            return None

        if len(matched_platforms) == 1 and not is_general_social:
            pk = matched_platforms[0]
            info = self.social_links[pk]
            label = info["label"]
            url = info["url"]

            variants_by_platform: Dict[str, List[str]] = {
                "instagram": [
                    f"Of course! You can follow MLRIT on [Instagram]({url}) for campus highlights, events, and student life.",
                    f"Here's MLRIT's [official Instagram page]({url}) for campus moments, fests, and student activities.",
                    f"You'll find campus reels, student highlights, and event updates on MLRIT's [official Instagram page]({url}).",
                ],
                "linkedin": [
                    f"Looking to stay connected professionally? Check out MLRIT's [official LinkedIn page]({url}).",
                    f"You can follow MLRIT on [LinkedIn]({url}) for institutional updates, industry partnerships, and achievements.",
                    f"Here's MLRIT's [official LinkedIn page]({url}) to connect with our academic and alumni community.",
                ],
                "youtube": [
                    f"Explore MLRIT's [official YouTube channel]({url}) for campus videos, events, and academic showcases.",
                    f"You can watch campus highlights and event coverage on MLRIT's [official YouTube channel]({url}).",
                    f"Check out MLRIT's [official YouTube channel]({url}) for campus stories and institutional videos.",
                ],
                "facebook": [
                    f"You can stay connected with the MLRIT community through our [official Facebook page]({url}).",
                    f"Check out MLRIT's [official Facebook page]({url}) for campus announcements, photos, and events.",
                ],
                "x": [
                    f"Follow MLRIT on [X.com]({url}) for quick announcements and campus news.",
                    f"You can catch official MLRIT announcements and news updates on [X]({url}).",
                ],
            }
            answer = self._pick_variant(
                variants_by_platform.get(pk, [f"You can follow MLRIT on its [official {label} page]({url})."]),
                q,
                conversation_history=conversation_history,
            )
            return {
                "answer": answer,
                "sources": [{
                    "file": f"MLRIT Official {label}",
                    "page": 1,
                    "department": "General",
                    "url": url,
                    "source_type": "website_file",
                    "verified_live": False,
                    "snippet": f"Official {label} link in website footer: {url}",
                }],
                "navigation_target": pk,
                "navigation_url": url,
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        # Multiple platforms or general social media inquiry
        targets = matched_platforms if matched_platforms else ["instagram", "linkedin", "facebook", "x", "youtube"]
        intros = [
            "You can follow MLRIT across our official social media channels:",
            "Here are MLRIT's official social media pages:",
        ]
        intro = self._pick_variant(intros, q, conversation_history=conversation_history)
        lines = [intro + "\n"]
        sources: List[Dict[str, Any]] = []
        for pk in targets:
            info = self.social_links[pk]
            lines.append(f"- [{info['label']}]({info['url']})")
            sources.append({
                "file": f"MLRIT Official {info['label']}",
                "page": 1,
                "department": "General",
                "url": info["url"],
                "source_type": "website_file",
                "verified_live": False,
                "snippet": info["url"],
            })

        return {
            "answer": "\n".join(lines),
            "sources": sources,
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 1.0,
            "query_type": "general",
            "_skip_entity_scan": True,
        }

    # ─── 2. Shared Website Portals & Brochure Resolution ───────────────────────

    def resolve_resource_query(self, query: str) -> Optional[Dict[str, Any]]:
        self.sync_live_resources()
        q_low = (query or "").lower().strip()

        if re.search(r"^(?:mlrit\s+)?(?:download\s+)?(?:college\s+|admission\s+|2026\s+)?(?:brochure|prospectus)s?\??$", q_low) or (
            re.search(r"\b(?:brochure|prospectus)\b", q_low)
            and not re.search(r"\b(?:fees?|eligibility|admissions?|placements?|syllabus)\b", q_low)
        ):
            br = self.portals["brochure"]
            return {
                "answer": (
                    f"You can download or view the [{br['label']}]({br['url']}) for an overview of programmes, "
                    "facilities, placements, and admissions at MLRIT."
                ),
                "sources": [{
                    "file": br["label"],
                    "page": 1,
                    "department": "General",
                    "url": br["url"],
                    "source_type": "website_file",
                    "verified_live": False,
                    "snippet": br["description"],
                }],
                "navigation_target": "brochure",
                "navigation_url": br["url"],
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        portal_checks: List[Tuple[str, str]] = [
            ("campushub", r"\bcampushub\b|\bcampus\s+hub\b"),
            ("lms", r"\blms\b|\blearning\s+management\s+system\b"),
            ("exam-portal", r"\bexam\s+portal\b|\bexamination\s+portal\b"),
            ("obe", r"\bobe\s+portal\b|\bioncudos\b"),
            ("naac-ssr", r"\bnaac\s+ssr\b"),
        ]
        for pk, pat in portal_checks:
            if re.search(pat, q_low):
                p = self.portals[pk]
                return {
                    "answer": f"You can access the [{p['label']}]({p['url']}) directly. {p['description']}",
                    "sources": [{
                        "file": p["label"],
                        "page": 1,
                        "department": "General",
                        "url": p["url"],
                        "source_type": "website_file",
                        "verified_live": False,
                        "snippet": p["description"],
                    }],
                    "navigation_target": pk,
                    "navigation_url": p["url"],
                    "confidence": 1.0,
                    "query_type": "general",
                    "_skip_entity_scan": True,
                }

        if re.search(r"^(?:mlrit\s+)?(?:semester\s+|exam\s+|examination\s+)?results?(?:\s+portal)?\??$", q_low):
            ex_p = self.portals["exam-portal"]
            return {
                "answer": (
                    f"You can check official semester results, fee notifications, and examination updates via the "
                    f"[{ex_p['label']}]({ex_p['url']}) or the [Exam Fee & Results page](/examinations/fee-results)."
                ),
                "sources": [{
                    "file": "Exam Fee & Results",
                    "page": 1,
                    "department": "General",
                    "url": ex_p["url"],
                    "source_type": "website_file",
                    "verified_live": False,
                    "snippet": ex_p["description"],
                }],
                "navigation_target": "results",
                "navigation_url": "/examinations/fee-results",
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        if re.search(r"\b(?:student\s+portals?|online\s+portals?|college\s+portals?|useful\s+links)\b", q_low):
            lines = ["**Official MLRIT Student & Institutional Portals:**\n"]
            for pk in ("campushub", "lms", "exam-portal", "grievance", "obe", "naac-ssr", "alumni", "brochure"):
                p = self.portals[pk]
                lines.append(f"- [{p['label']}]({p['url']}) — {p['description']}")
            return {
                "answer": "\n".join(lines),
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        return None

    # ─── 3. Campus Identification (MLID vs MLRS) & Contamination Guard ───────

    def resolve_campus_query(
        self,
        query: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Deterministically handles campus identification, EAMCET/college code questions
        (MLID vs MLRS), 1st/2nd campus queries according to exact user intent, and
        guards against attributing MLID facts to MLRS.
        """
        q_low = (query or "").lower().strip()
        if not q_low:
            return None

        # Only provide main website URL if explicitly asked for website URL/link
        if re.fullmatch(r"(?:what\s+is\s+(?:the\s+|mlrit(?:'?s)?\s+)?)?(?:official\s+)?website(?:\s+(?:url|link|address))?\??", q_low):
            return {
                "answer": "You're already browsing MLRIT's official site (`https://mlrit.ac.in`). Let me know what section or information I can help you find!",
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        # Explain TG EAPCET / former EAMCET terminology ONLY when explicitly asked
        if re.search(
            r"\b(?:what\s+is\s+(?:tg\s+|ts\s+)?(?:eapcet|eamcet)|(?:eapcet|eamcet)\s+full\s+form|"
            r"difference\s+between\s+(?:eamcet|ts\s+eamcet)\s+and\s+(?:eapcet|tg\s+eapcet)|why\s+(?:eamcet|eapcet)\s+(?:renamed|changed))\b",
            q_low,
        ):
            return {
                "answer": (
                    "**TG EAPCET** stands for **Telangana Engineering, Agriculture and Pharmacy Common Entrance Test**.\n\n"
                    "It was formerly known as **EAMCET** (*Engineering, Agriculture and Medical Common Entrance Test*). "
                    "B.Tech admissions at MLRIT (TG EAPCET college code **MLID**) are conducted through TG EAPCET counselling."
                ),
                "sources": [],
                "navigation_target": "admissions",
                "navigation_url": "/admissions",
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        # Never interfere with academic year/semester syllabus queries ("1st year", "2nd semester")
        if re.search(r"\b(?:year|yr|sem|semester|syllabus|syallabus|regulation|subject|subjects|mid)\b", q_low) and not re.search(
            r"\b(?:campus|mlid|mlrs|college\s+code|eamcet\s+code)\b", q_low
        ):
            return None

        # Never swallow actual EAMCET rank / cutoff queries ("what cutoff rank for CSE", "I got 35000 rank in EAMCET")
        has_cutoff_ask = bool(
            re.search(r"\b(?:cutoff|cutoffs|closing\s+rank|opening\s+rank|rank\s+required|\d{3,6}\s*rank|my\s+rank)\b", q_low)
        )
        if has_cutoff_ask and not re.search(r"\b(?:campus|mlrs|second\s+campus|2nd\s+campus|college\s+code|eamcet\s+code)\b", q_low):
            return None

        mentions_mlid = bool(re.search(r"\bmlid\b", q_low))
        mentions_mlrs = bool(re.search(r"\bmlrs\b|\bmlritm\b|\bmarri\s+laxman\s+reddy\s+institute\s+of\s+technology\s+and\s+management\b", q_low))
        mentions_campus_num = bool(
            re.search(
                r"\b(?:1st|first|2nd|second|main|other)\s+campus\b"
                r"|\b(?:1st|first|2nd|second)\b\s*(?:campus\s*)?\bor\b\s*(?:the\s+)?(?:1st|first|2nd|second)\b"
                r"|\bcampus\s*[12](?:\s+or\s+(?:campus\s*)?[12])?\b"
                r"|\bwhich\s+(?:campus|college)\s+is\s+this\b"
                r"|\bis\s+this\s+(?:the\s+)?main\s+campus\b"
                r"|^main\s+campus\??$"
                r"|\bare\s+both\s+campuses\b"
                r"|\bboth\s+(?:the\s+)?campuses\b"
                r"|\bcampuses?\s+(?:same|different)\b",
                q_low,
            )
        )
        mentions_code = bool(
            re.search(
                r"\b(?:eamcet|eapcet|ts[\s\-]?eamcet|ts[\s\-]?eapcet|counsell?ing|college)\s+codes?\b"
                r"|^college\s+code\??$|^eamcet\s+code\??$",
                q_low,
            )
        )

        # Cross-campus contamination guard: refuse to substitute MLID facts for MLRS
        mlrs_detail_topics = bool(
            re.search(
                r"\b(?:placements?|package|recruiters?|fees?|fee\s+structure|tuition|"
                r"faculty|professors?|hod|hods|cutoff|cutoffs|closing\s+rank|opening\s+rank|"
                r"rank|syllabus|labs?|laboratories|hostel|hostels|transport|bus|admissions?|seats?|intake|courses?|branches?)\b",
                q_low,
            )
        )
        is_second_campus_target = bool(
            mentions_mlrs or (
                re.search(r"\b(?:2nd|second)\s+campus\b|\bcampus\s*2\b", q_low)
                and not re.search(r"\b(?:1st|first|main)\b|\bcampus\s*1\b", q_low)
            )
        )
        if is_second_campus_target and mlrs_detail_topics:
            return {
                "answer": (
                    "I can help with details for MLRIT's main campus (**MLID**). **MLRS** belongs to "
                    "**Marri Laxman Reddy Institute of Technology and Management (MLRITM)**, which is a separate "
                    "institution — I don't have verified placements, fees, faculty, or cutoff details for MLRS, "
                    "so I can't substitute MLID numbers for it."
                ),
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        if not (mentions_mlid or mentions_mlrs or mentions_campus_num or mentions_code):
            return None

        # 1) Distance / Location of second campus (ONLY mention 3-4 km when asked about distance/location/proximity)
        if is_second_campus_target and re.search(r"\b(?:where|far|distance|located|location|reach|km|kilomet|nearby|close)\b", q_low):
            if re.search(r"\b(?:how\s+far|distance|km|kilomet|close|nearby)\b", q_low) and not re.search(r"\b(?:where|location|located|address)\b", q_low):
                ans = "The second campus (**MLRITM**, TG EAPCET code **MLRS**) is approximately **3–4 km** from the main campus."
            else:
                ans = (
                    "The second campus is **Marri Laxman Reddy Institute of Technology and Management (MLRITM)** "
                    "(TG EAPCET code **MLRS**), located in Dundigal, Gandimaisamma, Hyderabad — approximately **3–4 km** "
                    "from the main campus."
                )
            return {
                "answer": ans,
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        # 2) Difference / comparison ("What is the difference between MLID and MLRS?", "Are both campuses the same?")
        if re.search(r"\b(?:difference|different|same|compare|vs)\b", q_low) and (mentions_mlid or mentions_mlrs or mentions_campus_num):
            return {
                "answer": (
                    "**MLID** and **MLRS** are two distinct institutions:\n\n"
                    "- **MLID** — **MLR Institute of Technology (MLRIT)**, commonly known as the first or main campus.\n"
                    "- **MLRS** — **Marri Laxman Reddy Institute of Technology and Management (MLRITM)**, commonly known as the second campus."
                ),
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        # 3) Direct TG EAPCET / college code query
        if mentions_code and not (mentions_mlrs or re.search(r"\b(?:2nd|second)\s+campus\b", q_low)):
            if re.search(r"\bor\b", q_low) and mentions_mlid and mentions_mlrs:
                ans = "Our TG EAPCET college code is **MLID** (**MLRS** is the second campus, MLRITM)."
            else:
                ans = "Our TG EAPCET college code is **MLID**."
            return {
                "answer": ans,
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        # 4) Asking specifically about the second campus ("What is the second campus?", "Tell me about MLRS", "Is it the 2nd campus?")
        asking_which_or_both = bool(
            re.search(r"\b(?:1st|first|main)\b.*\b(?:2nd|second)\b|\b(?:2nd|second)\b.*\b(?:1st|first|main)\b|\bmlid\b.*\bmlrs\b|\bcampus\s*1\b.*\bcampus\s*2\b", q_low)
        )
        if is_second_campus_target and not asking_which_or_both:
            if re.search(r"^(?:is\s+it|is\s+this)\b", q_low):
                ans = (
                    "No, you're at **MLRIT's** main campus (first campus), with TG EAPCET code **MLID**. "
                    "The second campus is **Marri Laxman Reddy Institute of Technology and Management (MLRITM)**, with code **MLRS**."
                )
            else:
                ans = (
                    "The second campus is **Marri Laxman Reddy Institute of Technology and Management (MLRITM)**, "
                    "with the TG EAPCET college code **MLRS**."
                )
            return {
                "answer": ans,
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        # 5) Comparing "1st campus or 2nd campus" / "MLID or MLRS" vs direct "Which campus is this?"
        if asking_which_or_both and mentions_mlrs:
            return {
                "answer": (
                    "This is MLRIT's main campus, also known as the first campus. Our TG EAPCET college code is **MLID** "
                    "(the second campus, **MLRITM**, uses **MLRS**)."
                ),
                "sources": [],
                "navigation_target": None,
                "navigation_url": None,
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        return {
            "answer": "This is MLRIT's main campus, also known as the first campus. Our TG EAPCET college code is **MLID**.",
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 1.0,
            "query_type": "general",
            "_skip_entity_scan": True,
        }
