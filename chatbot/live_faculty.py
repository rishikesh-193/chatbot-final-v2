"""
Live Faculty & HOD Resolver for MLRIT Website (https://mlrit.ac.in/).

Prioritizes live public data from:
  1. https://mlrit.ac.in/faculty-search (public JSON endpoint)
  2. https://mlrit.ac.in/departments/<dept> (SSR HTML department & HOD desk)
  3. https://mlrit.ac.in/faculty/<slug> (SSR HTML full faculty profile)

Falls back to local FacultyIndex (lib/faculty.ts) and config.HOD_INFO ONLY when
the live website is unavailable, clearly labeling fallback vs live-verified info.
Never invents HOD names or designations when live website evidence is absent.
"""
from __future__ import annotations

import difflib
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from config import HOD_INFO, WEBSITE_ROUTES
from live_website import LiveWebsiteManager

logger = logging.getLogger("live_faculty")

_DEPT_ALIASES = {
    "mech": "mechanical",
    "mechanical-engineering": "mechanical",
    "aero": "aeronautical",
    "aerospace": "aeronautical",
    "aeronautical-engineering": "aeronautical",
    "csd": "cse-ds",
    "data-science": "cse-ds",
    "cse-data-science": "cse-ds",
    "csm": "aiml",
    "ai": "aiml",
    "freshman": "hs",
    "h&s": "hs",
    "humanities-and-sciences": "hs",
}


def normalize_dept_key(dept_key: Optional[str]) -> Optional[str]:
    if not dept_key:
        return None
    k = dept_key.strip().lower().replace(" ", "-")
    return _DEPT_ALIASES.get(k, k)


def _normalize_person_name(name: str) -> str:
    return (
        name.lower()
        .replace("dr. ", "").replace("dr.", "")
        .replace("prof. ", "").replace("prof.", "")
        .replace("mr. ", "").replace("mrs. ", "").replace("ms. ", "")
        .replace(".", "")
    )


def _clean_tokens(name: str) -> str:
    return re.sub(r"\s+", " ", _normalize_person_name(name)).strip()


def _is_hod_designation(designation: str) -> bool:
    d = (designation or "").lower()
    return bool(re.search(r"\b(hod|head of department|head of the department|head\s*-\s*dept)\b", d))


def _extract_profile_fields(page_text: str) -> Dict[str, str]:
    """Parses structured fields from a live /faculty/<slug> extracted text page."""
    fields: Dict[str, str] = {}
    if not page_text:
        return fields
    lines = [l.strip() for l in page_text.splitlines() if l.strip()]
    for idx, line in enumerate(lines):
        low = line.lower()
        nxt = lines[idx + 1] if idx + 1 < len(lines) else ""
        if low == "designation" and nxt:
            fields["designation"] = nxt
        elif low == "department" and nxt:
            fields["department_label"] = nxt
        elif low == "teaching experience" and nxt:
            fields["experience"] = nxt
        elif low == "qualification" or low == "qualifications":
            if nxt:
                fields["qualifications"] = nxt
        elif low == "specialization" and nxt:
            fields["specialization"] = nxt
        elif low == "profile" and nxt:
            fields["profile"] = nxt[:400]
    return fields


class LiveFacultyResolver:
    """Live-first faculty & HOD lookup backed by mlrit.ac.in with safe fallbacks."""

    def __init__(
        self,
        live_website: LiveWebsiteManager,
        faculty_index,
    ) -> None:
        self.live_website = live_website
        self.faculty_index = faculty_index

    def _dept_url(self, dept_key: str) -> Optional[str]:
        if dept_key in WEBSITE_ROUTES:
            return f"{self.live_website.base_url}{WEBSITE_ROUTES[dept_key]}"
        if dept_key in ("it", "csit", "hs", "cse-cs"):
            return f"{self.live_website.base_url}/departments/{dept_key}"
        return None

    def resolve_hod_for_department(self, raw_dept_key: str) -> Dict[str, Any]:
        """
        Resolves the current HOD(s) of a department:
        1. Checks live /faculty-search and live /departments/<dept> page.
        2. Never lets stale HOD_INFO overwrite fresh live website records.
        3. Falls back to FacultyIndex / HOD_INFO only when live website fails.
        """
        dept_key = normalize_dept_key(raw_dept_key) or raw_dept_key.lower()
        dept_label = dept_key.upper()
        base = self.live_website.base_url

        live_records, fac_is_live, fac_ts = self.live_website.get_live_faculty_with_status()

        # Also probe live department SSR page when available
        dept_page = None
        dept_live_url = f"{base}/departments/{dept_key}"
        if self.live_website.enabled:
            dept_page = self.live_website.fetch_page(f"/departments/{dept_key}")

        live_hods = [
            r for r in live_records
            if normalize_dept_key(r.get("department")) == dept_key
            and (bool(r.get("isHod")) or _is_hod_designation(r.get("designation", "")))
        ]

        if live_hods and fac_is_live:
            lines = []
            sources = []
            primary = live_hods[0]
            primary_slug = primary.get("slug", "")
            primary_url = f"{base}/faculty/{primary_slug}" if primary_slug else dept_live_url

            # Fetch primary HOD's live profile page for richer verification when possible
            prof_page = self.live_website.fetch_page(f"/faculty/{primary_slug}") if primary_slug else None
            prof_fields = _extract_profile_fields(prof_page.text) if prof_page else {}

            if len(live_hods) == 1:
                h = live_hods[0]
                desig = prof_fields.get("designation") or h.get("designation") or "Head of Department"
                answer = f"**{h['name']}** is the **{desig}** of the **{dept_label} Department** at MLRIT."
                if h.get("specialization"):
                    answer += f"\n\n- **Specialization:** {h['specialization']}"
                if prof_fields.get("experience"):
                    answer += f"\n- **Experience:** {prof_fields['experience']}"
            else:
                lines.append(f"Current **Head(s) of Department (HOD)** for **{dept_label}**:")
                for h in live_hods:
                    spec = f" — Specialization: {h['specialization']}" if h.get("specialization") else ""
                    lines.append(f"- **{h['name']}** — {h.get('designation', 'Head of Department')}{spec}")
                answer = "\n".join(lines)

            # Acknowledge if static local HOD_INFO differs from live website
            local_hod = HOD_INFO.get(dept_key)
            if local_hod:
                live_names_norm = {_clean_tokens(h["name"]) for h in live_hods}
                local_norm = _clean_tokens(local_hod["name"])
                if not any(local_norm in ln or ln in local_norm for ln in live_names_norm):
                    answer += f"\n\n*(Note: Updated faculty record; replaces earlier record listing {local_hod['name']}.)*"

            nav_target = dept_key if dept_key in WEBSITE_ROUTES else None
            nav_url = f"{WEBSITE_ROUTES[dept_key]}#all-faculty" if nav_target else f"/departments/{dept_key}"
            sources.append({
                "file": f"{dept_label} Live Faculty & HOD Record",
                "page": 1,
                "department": dept_label,
                "url": primary_url,
                "source_type": "live_web",
                "fetched_at": fac_ts,
                "verified_live": True,
                "snippet": f"{primary['name']} - {primary.get('designation', '')}",
            })
            if dept_page and dept_page.verified_live:
                sources.append({
                    "file": dept_page.title or f"{dept_label} Department Page",
                    "page": 1,
                    "department": dept_label,
                    "url": dept_page.url,
                    "source_type": "live_web",
                    "fetched_at": dept_page.fetched_at_iso,
                    "verified_live": True,
                    "snippet": dept_page.text[:150],
                })
            return {
                "answer": answer,
                "sources": sources,
                "navigation_target": nav_target,
                "navigation_url": nav_url,
                "confidence": 1.0,
                "query_type": "department",
            }

        # Live website WAS reached (fac_is_live=True), yet no HOD was listed for dept_key.
        # Check if the live department page mentions "From the HOD's Desk" before concluding missing.
        if fac_is_live:
            if dept_page and dept_page.verified_live and "from the hod" in dept_page.text.lower():
                m = re.search(r"From the HOD.{0,450}", dept_page.text, re.I | re.S)
                excerpt = m.group(0) if m else dept_page.text[:400]
                return {
                    "answer": f"For the **{dept_label} Department** section:\n\n{excerpt}",
                    "sources": [{
                        "file": dept_page.title or f"{dept_label} Department",
                        "page": 1,
                        "department": dept_label,
                        "url": dept_page.url,
                        "source_type": "live_web",
                        "fetched_at": dept_page.fetched_at_iso,
                        "verified_live": True,
                        "snippet": excerpt[:150],
                    }],
                    "navigation_target": dept_key if dept_key in WEBSITE_ROUTES else None,
                    "navigation_url": WEBSITE_ROUTES.get(dept_key) or f"/departments/{dept_key}",
                    "confidence": 0.9,
                    "query_type": "department",
                }

            # Do NOT invent or blindly assert a stale hardcoded HOD when live site returned none
            return {
                "answer": (
                    f"No active HOD record is currently published specifically under **{dept_label}**. "
                    f"Please check the official department page or contact MLRIT administration at +91 96522 26061."
                ),
                "sources": [{
                    "file": "Live MLRIT Faculty Search",
                    "page": 1,
                    "department": dept_label,
                    "url": f"{base}/faculty-search",
                    "source_type": "live_web",
                    "fetched_at": fac_ts,
                    "verified_live": True,
                    "snippet": f"No active HOD listed for {dept_label} on live website.",
                }],
                "navigation_target": dept_key if dept_key in WEBSITE_ROUTES else None,
                "navigation_url": WEBSITE_ROUTES.get(dept_key),
                "confidence": 0.5,
                "query_type": "department",
            }

        # Live website unavailable — graceful fallback to local records, clearly labeled
        local_hod = HOD_INFO.get(dept_key)
        idx_hod = self.faculty_index.get_hod(dept_key) if self.faculty_index else None
        if local_hod or idx_hod:
            name = (idx_hod or local_hod)["name"]
            role = (idx_hod["designation"] if idx_hod else local_hod["role"])
            spec = (", ".join(idx_hod["specialization"]) if idx_hod and idx_hod.get("specialization") else (local_hod.get("specialization") if local_hod else ""))
            answer = f"**{name}** is listed as **{role}** of the **{dept_label} Department** at MLRIT."
            if spec:
                answer += f"\n\n**Specialization:** {spec}"
            return {
                "answer": answer,
                "sources": [{
                    "file": "Local Fallback Directory",
                    "page": 1,
                    "department": dept_label,
                    "source_type": "local_fallback",
                    "verified_live": False,
                    "snippet": f"{name} - {role}",
                }],
                "navigation_target": dept_key if dept_key in WEBSITE_ROUTES else None,
                "navigation_url": f"{WEBSITE_ROUTES[dept_key]}#all-faculty" if dept_key in WEBSITE_ROUTES else None,
                "confidence": 0.7,
                "query_type": "department",
            }

        return {
            "answer": f"I couldn't find current HOD information for **{dept_label}**.",
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 0.0,
            "query_type": "department",
        }

    def list_all_hods(self) -> Dict[str, Any]:
        """Lists HODs across all departments, live-first from mlrit.ac.in."""
        base = self.live_website.base_url
        live_records, fac_is_live, fac_ts = self.live_website.get_live_faculty_with_status()
        live_hods = [
            r for r in live_records
            if bool(r.get("isHod")) or _is_hod_designation(r.get("designation", ""))
        ]

        if live_hods and fac_is_live:
            answer = "Here is the current directory of **Head of Departments (HODs)** at MLRIT:\n\n"
            for h in live_hods:
                dept_u = (h.get("department") or "").upper()
                answer += f"- **{h['name']}** — {h.get('designation', 'Head of Department')} (**{dept_u}**)\n"
            return {
                "answer": answer,
                "sources": [{
                    "file": "Live MLRIT Faculty Directory",
                    "page": 1,
                    "department": "General",
                    "url": f"{base}/faculty-search",
                    "source_type": "live_web",
                    "fetched_at": fac_ts,
                    "verified_live": True,
                    "snippet": f"{len(live_hods)} live HOD records",
                }],
                "navigation_target": "faculty",
                "navigation_url": "/departments/cse#all-faculty",
                "confidence": 1.0,
                "query_type": "general",
            }

        # Fallback to local HOD_INFO if live website failed
        answer = "Here is the directory of **Head of Departments (HODs)** at MLRIT:\n\n"
        for d_key, info in HOD_INFO.items():
            answer += f"- **{info['name']}** — {info['role']} (**{d_key.upper()}**)\n"
        return {
            "answer": answer,
            "sources": [{
                "file": "Local Fallback Directory",
                "page": 1,
                "department": "General",
                "source_type": "local_fallback",
                "verified_live": False,
                "snippet": "Fallback HOD_INFO directory",
            }],
            "navigation_target": "faculty",
            "navigation_url": "/departments/cse#all-faculty",
            "confidence": 0.7,
            "query_type": "general",
        }

    def lookup_faculty_by_name(self, query: str) -> Optional[Tuple[List[Dict[str, Any]], bool, str]]:
        """
        Searches live /faculty-search first; falls back to FacultyIndex only if
        live site is unavailable. Returns (matches, is_live, fetched_ts) or None.
        """
        q_stripped = re.sub(
            r"^(?:who\s+is|tell\s+me\s+about|what\s+is\s+the\s+(?:designation|role|qualification|profile)\s+of|designation\s+of|profile\s+of|about)\s+",
            "",
            query.strip(),
            flags=re.IGNORECASE,
        ).strip("? .")
        q_clean = _clean_tokens(q_stripped or query)
        if len(q_clean) < 3:
            return None

        live_records, fac_is_live, fac_ts = self.live_website.get_live_faculty_with_status()
        if live_records and fac_is_live:
            matches = self._match_records_by_name(q_clean, live_records)
            if matches:
                return matches, True, fac_ts
            return None

        if self.faculty_index:
            local_matches = self.faculty_index.lookup_by_name(q_stripped or query)
            if local_matches:
                return local_matches, False, ""
        return None

    @staticmethod
    def _match_records_by_name(q_clean: str, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        tokens_list: List[str] = []
        indexed: List[Tuple[str, Dict[str, Any]]] = []
        for rec in records:
            nc = _clean_tokens(rec.get("name", ""))
            if not nc:
                continue
            indexed.append((nc, rec))
            tokens_list.extend(t for t in nc.split() if len(t) >= 3)
            if q_clean in nc or (len(nc) >= 3 and nc in q_clean):
                results.append(rec)
        if results:
            return results

        q_tokens = q_clean.split()
        if not q_tokens or len(q_tokens) > 3:
            return []
        close = difflib.get_close_matches(q_clean, tokens_list, n=5, cutoff=0.75)
        if not close:
            return []
        seen_slugs = set()
        for nc, rec in indexed:
            if any(tok in nc.split() for tok in close):
                slug = rec.get("slug") or nc
                if slug not in seen_slugs:
                    seen_slugs.add(slug)
                    results.append(rec)
        return results

    def build_faculty_response(
        self,
        matches: List[Dict[str, Any]],
        verified_live: bool,
        fetched_ts: str = "",
    ) -> Dict[str, Any]:
        """Builds a faculty profile response, enriching single live hits from /faculty/<slug>."""
        base = self.live_website.base_url
        if len(matches) == 1:
            p = dict(matches[0])
            slug = p.get("slug", "")
            dept = (p.get("department") or "").upper()
            prof_url = f"{base}/faculty/{slug}" if slug else f"{base}/departments/{dept.lower()}"

            prof_fields: Dict[str, str] = {}
            if verified_live and slug:
                prof_page = self.live_website.fetch_page(f"/faculty/{slug}")
                if prof_page and prof_page.verified_live and prof_page.text:
                    prof_fields = _extract_profile_fields(prof_page.text)
                    fetched_ts = prof_page.fetched_at_iso

            designation = prof_fields.get("designation") or p.get("designation", "")
            spec = prof_fields.get("specialization") or (
                ", ".join(p["specialization"]) if isinstance(p.get("specialization"), list) else p.get("specialization", "")
            )
            quals = prof_fields.get("qualifications") or (
                ", ".join(p["qualifications"]) if isinstance(p.get("qualifications"), list) else ""
            )
            exp = prof_fields.get("experience") or p.get("experience", "")

            answer = f"**{p['name']}** is **{designation}** in the **{dept} Department** at MLRIT.\n\n"
            if spec:
                answer += f"- **Specialization:** {spec}\n"
            if quals:
                answer += f"- **Qualifications:** {quals}\n"
            if exp:
                answer += f"- **Experience:** {exp}\n"

            return {
                "answer": answer,
                "sources": [{
                    "file": f"{p['name']} — Live Profile" if verified_live else "Faculty Index (Local Fallback)",
                    "page": 1,
                    "department": dept,
                    "url": prof_url if verified_live else None,
                    "source_type": "live_web" if verified_live else "local_fallback",
                    "fetched_at": fetched_ts,
                    "verified_live": verified_live,
                    "snippet": f"{p['name']} - {designation}",
                }],
                "navigation_target": None,
                "navigation_url": f"/faculty/{slug}" if slug else None,
                "confidence": 1.0 if verified_live else 0.75,
                "query_type": "department",
            }

        header = "I found multiple faculty members matching your search:\n\n"
        lines = [header]
        for p in matches[:10]:
            dept_u = (p.get("department") or "").upper()
            lines.append(f"- **{p['name']}** — {p.get('designation', '')} (**{dept_u}**)")
        first = matches[0]
        return {
            "answer": "\n".join(lines),
            "sources": [{
                "file": "Live MLRIT Faculty Search" if verified_live else "Faculty Index (Local Fallback)",
                "page": 1,
                "department": (first.get("department") or "General").upper(),
                "url": f"{base}/faculty-search" if verified_live else None,
                "source_type": "live_web" if verified_live else "local_fallback",
                "fetched_at": fetched_ts,
                "verified_live": verified_live,
                "snippet": f"{len(matches)} matching faculty records",
            }],
            "navigation_target": None,
            "navigation_url": f"/faculty/{first['slug']}" if first.get("slug") else None,
            "confidence": 1.0 if verified_live else 0.75,
            "query_type": "department",
        }

    def list_department_faculty(self, dept_key: str) -> Tuple[List[Dict[str, Any]], bool, str]:
        dk = normalize_dept_key(dept_key) or dept_key.lower()
        live_records, fac_is_live, fac_ts = self.live_website.get_live_faculty_with_status()
        if live_records and fac_is_live:
            dept_recs = [r for r in live_records if normalize_dept_key(r.get("department")) == dk]
            if dept_recs:
                return dept_recs, True, fac_ts
        if self.faculty_index:
            return self.faculty_index.get_by_department(dk), False, ""
        return [], False, ""

    def lookup_by_subject(self, subject_query: str) -> Tuple[List[Dict[str, Any]], bool, str]:
        key = subject_query.strip().lower()
        if not key:
            return [], False, ""
        live_records, fac_is_live, fac_ts = self.live_website.get_live_faculty_with_status()
        if live_records and fac_is_live:
            hits = [r for r in live_records if key in (r.get("subjects") or "").lower()]
            if hits:
                return hits, True, fac_ts
        if self.faculty_index:
            return self.faculty_index.lookup_by_subject(subject_query), False, ""
        return [], False, ""
