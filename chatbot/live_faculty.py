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
    cleaned = (name or "").lower()
    cleaned = re.sub(r"\b(?:dr|prof|mr|mrs|ms|shri|sri)\.?\b", " ", cleaned)
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _clean_tokens(name: str) -> str:
    return _normalize_person_name(name)


def _collapse_initial_tokens(tokens: List[str]) -> str:
    """Collapse leading single-letter initials cleanly: ['d','b','k','kamesh'] -> 'dbk kamesh'."""
    out: List[str] = []
    buf = ""
    for tok in tokens:
        if len(tok) == 1:
            buf += tok
        else:
            if buf:
                out.append(buf)
                buf = ""
            out.append(tok)
    if buf:
        out.append(buf)
    return " ".join(out)


def _strip_faculty_query_wrapper(query: str) -> Tuple[str, Optional[str]]:
    """Strip conversational wrappers and extract any optional department hint."""
    q = (query or "").strip()
    q_clean = re.sub(
        r"^(?:who\s+is|who's|tell\s+(?:me\s+)?about|what\s+(?:is|are)\s+the\s+"
        r"(?:designation|role|qualification|qualifications|experience|specialization|profile|details)\s+(?:of|for)|"
        r"designation\s+of|profile\s+of|qualifications?\s+of|about|find|show\s+(?:me\s+)?)\s+",
        "",
        q,
        flags=re.IGNORECASE,
    ).strip("? .,")
    # Also handle trailing phrases like "qualification", "specialization", "designation"
    q_clean = re.sub(
        r"\s+(?:qualifications?|designation|role|profile|specialization|experience|department|details|sir|madam|mam)$",
        "",
        q_clean,
        flags=re.IGNORECASE,
    ).strip("? .,")
    return q_clean, None


def match_faculty_records(query: str, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Centralized spelling-tolerant faculty name matcher:
    - Handles honorifics, dots, multiple spaces, missing initials, and reordered initials
    - Collapses separated initials ('D B K Kamesh' <-> 'DBK Kamesh' <-> 'D.B.K. Kamesh')
    - Handles joined/split transliteration ('Raja Sekhar' <-> 'Rajasekhar', 'Ashok Kumar' <-> 'Ashokkumar')
    - Handles minor typos via difflib similarity ('Subhasini' -> 'Subhashini', 'Ajmera' -> 'Ajmeera')
    - Preserves unique strong matches while returning genuine multi-person ambiguities
    """
    stripped, _ = _strip_faculty_query_wrapper(query)
    q_norm = _clean_tokens(stripped or query)
    if len(q_norm) < 3:
        return []

    raw_q_tokens = q_norm.split()
    noise_tokens = {
        "hod", "professor", "faculty", "staff", "teacher", "mlrit", "college",
        "department", "dept", "who", "what", "tell", "about", "profile", "info",
    }
    q_tokens = [t for t in raw_q_tokens if t not in noise_tokens]
    if not q_tokens:
        return []

    q_space_free = "".join(q_tokens)
    q_collapsed = _collapse_initial_tokens(q_tokens)
    q_collapsed_tokens = q_collapsed.split()
    q_long_tokens = [t for t in q_tokens if len(t) >= 3]
    q_initials = [t for t in q_tokens if len(t) == 1]

    # Single bare word that is too generic/short (e.g. "cse", "ece") must not match here
    if len(q_tokens) == 1 and len(q_tokens[0]) < 4:
        return []

    scored: List[Tuple[float, Dict[str, Any]]] = []
    for rec in records:
        name = rec.get("name", "")
        nc = _clean_tokens(name)
        if not nc:
            continue
        r_tokens = nc.split()
        r_collapsed = _collapse_initial_tokens(r_tokens)
        r_collapsed_tokens = r_collapsed.split()
        r_space_free = "".join(r_tokens)

        # Tier 1: exact normalized full match or space-free match
        if q_norm == nc or q_collapsed == r_collapsed or q_space_free == r_space_free:
            scored.append((100.0, rec))
            continue

        # Tier 2: contiguous normalized substring or space-free substring (min len >= 5)
        if (q_norm in nc or (len(nc) >= 4 and nc in q_norm) or (len(q_space_free) >= 5 and q_space_free in r_space_free)):
            # Prefer full-token overlap over accidental partial syllable inside longer surname
            if all(any(qt == rt or rt.startswith(qt) for rt in r_tokens) for qt in q_long_tokens) or q_space_free in r_space_free:
                scored.append((90.0 + min(len(q_tokens), 5), rec))
                continue

        # Tier 3: Per-token fuzzy + joined-pair matching across candidate tokens
        # Candidate token pool includes individual tokens + joined adjacent pairs ("rajasekhar")
        r_pairs = [r_tokens[i] + r_tokens[i + 1] for i in range(len(r_tokens) - 1)]
        q_pairs = [q_tokens[i] + q_tokens[i + 1] for i in range(len(q_tokens) - 1)]
        pool_r = list(dict.fromkeys(r_tokens + r_collapsed_tokens + r_pairs))

        matched_score_sum = 0.0
        matched_long = 0
        for qt in (q_long_tokens or q_collapsed_tokens):
            best_sim = 0.0
            for rt in pool_r:
                if qt == rt:
                    best_sim = 1.0
                    break
                if len(qt) >= 4 and len(rt) >= 4:
                    sim = difflib.SequenceMatcher(None, qt, rt).ratio()
                    if qt[0] == rt[0]:
                        sim = min(1.0, sim + 0.03)
                    if sim > best_sim:
                        best_sim = sim
            # Require stronger match when query is a single token
            min_tok_sim = 0.80 if len(q_long_tokens) <= 1 else 0.76
            if best_sim >= min_tok_sim:
                matched_long += 1
                matched_score_sum += best_sim

        # Also check collapsed initial cluster matches (e.g. "dbk" vs "dbk" or "d","b","k")
        if not q_long_tokens and q_collapsed_tokens:
            for qt in q_collapsed_tokens:
                if qt in pool_r:
                    matched_long += 1
                    matched_score_sum += 1.0

        # Also check joined query pairs against single record token (e.g. "raja sekhar" -> "rajasekhar")
        if matched_long < len(q_long_tokens) and q_pairs:
            for qp in q_pairs:
                if any(difflib.SequenceMatcher(None, qp, rt).ratio() >= 0.85 for rt in pool_r):
                    matched_long = max(matched_long, len(q_long_tokens))
                    matched_score_sum += 0.92

        req_needed = len(q_long_tokens) if len(q_long_tokens) <= 2 else max(2, len(q_long_tokens) - 1)
        if q_long_tokens and matched_long >= req_needed:
            avg_sim = matched_score_sum / max(matched_long, 1)
            # Bonus for matching single-letter initials if user gave them
            initial_bonus = 0.0
            if q_initials:
                r_init_set = {t[0] for t in r_tokens}
                matched_init = sum(1 for ch in q_initials if ch in r_init_set)
                initial_bonus = 2.0 * matched_init
                if len(q_long_tokens) == 1 and matched_init == 0:
                    # User typed specific initial(s) like "B Kiran" that conflict with "A Kiran"
                    continue
            # Also slightly boost exact surname / unique token hits
            scored.append((70.0 + avg_sim * 15.0 + matched_long * 3.0 + initial_bonus, rec))

    if not scored:
        return []

    scored.sort(key=lambda pair: pair[0], reverse=True)
    top_score = scored[0][0]
    if top_score >= 90.0:
        # Keep exact / near-exact hits (handles same person across multiple departments cleanly)
        return [rec for sc, rec in scored if sc >= top_score - 3.0]
    if top_score >= 86.5:
        return [rec for sc, rec in scored if sc >= top_score - 2.0]
    return [rec for sc, rec in scored if sc >= max(78.0, top_score - 5.0)]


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


_UG_FALLBACK_DEPTS = {
    "cse", "cse-ds", "aiml", "csit", "it", "ece", "eee",
    "mechanical", "aeronautical", "hs", "cse-cs", "freshman",
}
_PG_FALLBACK_DEPTS = {"mba"}
_MTECH_PARENT_MAP = [
    ("M.Tech — Computer Science & Engineering", "cse"),
    ("M.Tech — VLSI System Design", "ece"),
    ("M.Tech — Power Systems", "eee"),
    ("M.Tech — Aerospace Propulsion", "aeronautical"),
]


class LiveFacultyResolver:
    """Live-first faculty & HOD lookup backed by mlrit.ac.in with safe fallbacks."""

    def __init__(
        self,
        live_website: LiveWebsiteManager,
        faculty_index,
        department_index=None,
    ) -> None:
        self.live_website = live_website
        self.faculty_index = faculty_index
        self.department_index = department_index
        self._local_slugs = {
            r["slug"]
            for r in (getattr(faculty_index, "records", None) or [])
            if r.get("slug")
        }
        self._remote_verified_slugs: Dict[str, bool] = {}

    def _dept_level(self, dept_key: str) -> str:
        dk = normalize_dept_key(dept_key) or (dept_key or "").lower()
        if self.department_index:
            rec = self.department_index.get(dk)
            if rec and rec.get("level") in ("ug", "pg"):
                return rec["level"]
        if dk in _PG_FALLBACK_DEPTS or "mba" in dk or "mtech" in dk:
            return "pg"
        if dk in _UG_FALLBACK_DEPTS:
            return "ug"
        return "ug"

    def resolve_profile_slug(
        self,
        name: str,
        department: Optional[str] = None,
        live_records: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[str]:
        """Resolve an official verified /faculty/<slug> for a person, preferring exact department match."""
        q_norm = _clean_tokens(name)
        if not q_norm:
            return None
        dept_norm = normalize_dept_key(department)
        pools: List[List[Dict[str, Any]]] = []
        if live_records:
            pools.append(live_records)
        else:
            live_recs, fac_is_live, _ = self.live_website.get_live_faculty_with_status()
            if live_recs:
                pools.append(live_recs)
        if self.faculty_index and getattr(self.faculty_index, "records", None):
            pools.append(self.faculty_index.records)

        for pool in pools:
            candidates = match_faculty_records(name, pool)
            if not candidates:
                continue
            if dept_norm:
                for c in candidates:
                    if normalize_dept_key(c.get("department")) == dept_norm and c.get("slug"):
                        return c["slug"]
            for c in candidates:
                if c.get("slug"):
                    return c["slug"]
        return None

    @staticmethod
    def _clean_display_name(name: str) -> str:
        cleaned = re.sub(r"\s{2,}", " ", (name or "").strip())
        # Normalize ALL-CAPS names (e.g. "AJMEERA KIRAN") to clean Title Case while
        # preserving normal mixed-case records and dotted initials (e.g. "Dr. D.B.K. Kamesh").
        letters = [c for c in cleaned if c.isalpha()]
        if letters and all(c.isupper() for c in letters):
            cleaned = cleaned.title()
        return cleaned

    def resolve_profile_url(
        self,
        slug: Optional[str],
        live_records: Optional[List[Dict[str, Any]]] = None,
        verify_remote: bool = False,
    ) -> Optional[str]:
        """
        Return the exact verified profile URL for `slug`, never guessing or
        synthesizing routes:
        - Local bundled faculty profiles return `/faculty/<slug>` (works in both
          local dev and production).
        - Live CMS-only faculty profiles (e.g. recently added or IT/CSIT profiles
          absent from bundled local fallback) resolve to `{base_url}/faculty/<slug>`
          after confirming existence in live /faculty-search (or live fetch).
        - Returns None if the profile does not genuinely exist anywhere.
        """
        if not slug:
            return None
        if slug in self._local_slugs:
            return f"/faculty/{slug}"

        cached = self._remote_verified_slugs.get(slug)
        if cached is True:
            return f"{self.live_website.base_url}/faculty/{slug}"
        if cached is False:
            return None

        recs = live_records
        fac_is_live = bool(recs)
        if recs is None and getattr(self.live_website, "enabled", False):
            recs, fac_is_live, _ = self.live_website.get_live_faculty_with_status()

        in_live_search = bool(fac_is_live and any(r.get("slug") == slug for r in (recs or [])))
        if verify_remote and getattr(self.live_website, "enabled", False):
            prof_page = self.live_website.fetch_page(f"/faculty/{slug}")
            ok = bool(prof_page and not prof_page.deleted and prof_page.verified_live)
            self._remote_verified_slugs[slug] = ok
            return f"{self.live_website.base_url}/faculty/{slug}" if ok else None

        if in_live_search:
            return f"{self.live_website.base_url}/faculty/{slug}"
        return None

    def format_person_link(
        self,
        name: str,
        slug: Optional[str] = None,
        department: Optional[str] = None,
        live_records: Optional[List[Dict[str, Any]]] = None,
        verify_remote: bool = False,
    ) -> str:
        """Return markdown link to a verified faculty profile, or plain name if unavailable."""
        display = self._clean_display_name(name)
        resolved_slug = slug or self.resolve_profile_slug(display, department=department, live_records=live_records)
        profile_url = self.resolve_profile_url(resolved_slug, live_records=live_records, verify_remote=verify_remote)
        if profile_url:
            return f"[{display}]({profile_url})"
        return display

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
        3. Links every HOD directly to their verified individual /faculty/<slug> profile.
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
            primary_slug = primary.get("slug") or self.resolve_profile_slug(primary.get("name", ""), dept_key, live_records)
            primary_url = f"{base}/faculty/{primary_slug}" if primary_slug else dept_live_url

            prof_page = self.live_website.fetch_page(f"/faculty/{primary_slug}") if primary_slug else None
            prof_fields = _extract_profile_fields(prof_page.text) if prof_page else {}

            if len(live_hods) == 1:
                h = live_hods[0]
                desig = prof_fields.get("designation") or h.get("designation") or "Head of Department"
                verified_url = self.resolve_profile_url(primary_slug, live_records=live_records, verify_remote=True)
                person_link = f"[{self._clean_display_name(h['name'])}]({verified_url})" if verified_url else f"**{self._clean_display_name(h['name'])}**"
                answer = f"{person_link} is the **{desig}** of the **{dept_label} Department** at MLRIT."
                if h.get("specialization"):
                    answer += f"\n\n- **Specialization:** {h['specialization']}"
                if prof_fields.get("experience"):
                    answer += f"\n- **Experience:** {prof_fields['experience']}"
                if verified_url:
                    nav_url_out = verified_url
                    nav_target_out = None
                else:
                    nav_target_out = dept_key if dept_key in WEBSITE_ROUTES else None
                    nav_url_out = f"{WEBSITE_ROUTES[dept_key]}#all-faculty" if nav_target_out else None
            else:
                lines.append(f"Current **Head(s) of Department (HOD)** for **{dept_label}**:")
                for h in live_hods:
                    h_slug = h.get("slug") or self.resolve_profile_slug(h.get("name", ""), dept_key, live_records)
                    p_link = self.format_person_link(h["name"], slug=h_slug, department=dept_key, live_records=live_records)
                    spec = f" — Specialization: {h['specialization']}" if h.get("specialization") else ""
                    lines.append(f"- {p_link} — {h.get('designation', 'Head of Department')}{spec}")
                answer = "\n".join(lines)
                nav_url_out = WEBSITE_ROUTES.get(dept_key)
                nav_target_out = dept_key if dept_key in WEBSITE_ROUTES else None

            # Acknowledge if static local HOD_INFO differs from live website
            local_hod = HOD_INFO.get(dept_key)
            if local_hod:
                live_names_norm = {_clean_tokens(h["name"]) for h in live_hods}
                local_norm = _clean_tokens(local_hod["name"])
                if not any(local_norm in ln or ln in local_norm for ln in live_names_norm):
                    answer += f"\n\n*(Note: Updated faculty record; replaces earlier record listing {local_hod['name']}.)*"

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
                "navigation_target": nav_target_out,
                "navigation_url": nav_url_out,
                "confidence": 1.0,
                "query_type": "department",
                "_skip_entity_scan": True,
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
            slug = (idx_hod.get("slug") if idx_hod else None) or self.resolve_profile_slug(name, dept_key)
            verified_url = self.resolve_profile_url(slug)
            person_link = f"[{self._clean_display_name(name)}]({verified_url})" if verified_url else f"**{self._clean_display_name(name)}**"
            answer = f"{person_link} is listed as **{role}** of the **{dept_label} Department** at MLRIT."
            if spec:
                answer += f"\n\n**Specialization:** {spec}"
            dept_nav = dept_key if dept_key in WEBSITE_ROUTES else None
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
                "navigation_target": None if verified_url else dept_nav,
                "navigation_url": verified_url or (f"{WEBSITE_ROUTES[dept_nav]}#all-faculty" if dept_nav else None),
                "confidence": 0.7,
                "query_type": "department",
                "_skip_entity_scan": True,
            }

        return {
            "answer": f"I couldn't find current HOD information for **{dept_label}**.",
            "sources": [],
            "navigation_target": None,
            "navigation_url": None,
            "confidence": 0.0,
            "query_type": "department",
        }

    def list_all_hods(self, scope: str = "all") -> Dict[str, Any]:
        """Lists HODs across all, undergraduate (UG), or postgraduate (PG) departments, live-first from mlrit.ac.in."""
        base = self.live_website.base_url
        live_records, fac_is_live, fac_ts = self.live_website.get_live_faculty_with_status()
        live_hods = [
            r for r in live_records
            if bool(r.get("isHod")) or _is_hod_designation(r.get("designation", ""))
        ]

        scope_norm = (scope or "all").lower()
        using_live = bool(live_hods and fac_is_live)

        if using_live:
            records = [
                {
                    "name": h["name"],
                    "slug": h.get("slug") or self.resolve_profile_slug(h.get("name", ""), h.get("department"), live_records),
                    "designation": h.get("designation", "Head of Department"),
                    "dept_key": normalize_dept_key(h.get("department")) or (h.get("department") or "").lower(),
                    "dept_label": (h.get("department") or "").upper(),
                }
                for h in live_hods
            ]
        else:
            records = []
            seen_pairs = set()
            if self.faculty_index and getattr(self.faculty_index, "records", None):
                for rec in self.faculty_index.records:
                    if rec.get("is_hod") or _is_hod_designation(rec.get("designation", "")):
                        dk = normalize_dept_key(rec.get("department")) or (rec.get("department") or "").lower()
                        pair = (dk, rec["name"].lower())
                        if pair not in seen_pairs:
                            seen_pairs.add(pair)
                            records.append({
                                "name": rec["name"],
                                "slug": rec.get("slug"),
                                "designation": rec.get("designation", "Head of Department"),
                                "dept_key": dk,
                                "dept_label": (rec.get("department") or dk).upper(),
                            })
            for d_key, info in HOD_INFO.items():
                dk = normalize_dept_key(d_key) or d_key.lower()
                if not any(r["dept_key"] == dk for r in records):
                    records.append({
                        "name": info["name"],
                        "slug": self.resolve_profile_slug(info["name"], dk, live_records),
                        "designation": info["role"],
                        "dept_key": dk,
                        "dept_label": dk.upper(),
                    })

        dept_order = ["cse", "cse-ds", "aiml", "csit", "it", "ece", "eee", "mechanical", "aeronautical", "hs", "mba"]
        order_idx = {k: i for i, k in enumerate(dept_order)}
        records.sort(key=lambda r: (order_idx.get(r["dept_key"], 99), r["name"]))

        if scope_norm == "pg":
            pg_records = [r for r in records if self._dept_level(r["dept_key"]) == "pg"]
            lines = ["Here are the **Postgraduate (PG) Department HODs** at MLRIT:\n"]
            if pg_records:
                for r in pg_records:
                    p_link = self.format_person_link(r["name"], slug=r.get("slug"), department=r["dept_key"], live_records=live_records)
                    lines.append(f"- **MBA:** {p_link} — {r['designation']}")
            else:
                lines.append("- **MBA:** Not currently published in the live faculty directory.")
            lines.append(
                "\nMLRIT's **M.Tech specialisations** are anchored in their parent engineering departments:"
            )
            by_dept: Dict[str, List[Dict[str, Any]]] = {}
            for r in records:
                by_dept.setdefault(r["dept_key"], []).append(r)
            for mtech_label, parent_key in _MTECH_PARENT_MAP:
                parent_hods = by_dept.get(parent_key, [])
                if parent_hods:
                    hod_str = "; ".join(
                        f"{self.format_person_link(h['name'], slug=h.get('slug'), department=h['dept_key'], live_records=live_records)} ({h['designation']})"
                        for h in parent_hods
                    )
                    lines.append(f"- **{mtech_label}** ({parent_key.upper()} Dept): {hod_str}")
            answer = "\n".join(lines) + "\n"
            nav_target, nav_url = "pg", WEBSITE_ROUTES.get("pg", "/departments/pg")
        elif scope_norm in ("ug", "engineering"):
            ug_records = [r for r in records if self._dept_level(r["dept_key"]) == "ug"]
            heading = (
                "**Undergraduate Engineering Department HODs** at MLRIT:"
                if scope_norm == "engineering"
                else "**Undergraduate (B.Tech) Department HODs** at MLRIT:"
            )
            lines = [f"Here are the {heading}\n"]
            for r in ug_records:
                dept_tag = "H&S (1st Year B.Tech)" if r["dept_key"] == "hs" else r["dept_label"]
                p_link = self.format_person_link(r["name"], slug=r.get("slug"), department=r["dept_key"], live_records=live_records)
                lines.append(f"- {p_link} — {r['designation']} (**{dept_tag}**)")
            answer = "\n".join(lines) + "\n"
            nav_target, nav_url = "ug", WEBSITE_ROUTES.get("ug", "/departments/ug")
        else:
            lines = ["Here is the current directory of **Head of Departments (HODs)** at MLRIT:\n"]
            for r in records:
                p_link = self.format_person_link(r["name"], slug=r.get("slug"), department=r["dept_key"], live_records=live_records)
                lines.append(f"- {p_link} — {r['designation']} (**{r['dept_label']}**)")
            answer = "\n".join(lines) + "\n"
            nav_target, nav_url = "ug", WEBSITE_ROUTES.get("ug", "/departments/ug")

        if using_live:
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
                    "snippet": f"{len(records)} live HOD records (scope={scope_norm})",
                }],
                "navigation_target": nav_target,
                "navigation_url": nav_url,
                "confidence": 1.0,
                "query_type": "general",
                "_skip_entity_scan": True,
            }

        return {
            "answer": answer,
            "sources": [{
                "file": "Local Fallback Directory",
                "page": 1,
                "department": "General",
                "source_type": "local_fallback",
                "verified_live": False,
                "snippet": f"Fallback HOD directory (scope={scope_norm})",
            }],
            "navigation_target": nav_target,
            "navigation_url": nav_url,
            "confidence": 0.7,
            "query_type": "general",
            "_skip_entity_scan": True,
        }

    def lookup_faculty_by_name(self, query: str) -> Optional[Tuple[List[Dict[str, Any]], bool, str]]:
        """
        Searches live /faculty-search first; falls back to FacultyIndex only if
        live site is unavailable. Returns (matches, is_live, fetched_ts) or None.
        """
        q_stripped, _ = _strip_faculty_query_wrapper(query)
        q_clean = _clean_tokens(q_stripped or query)
        if len(q_clean) < 3:
            return None

        live_records, fac_is_live, fac_ts = self.live_website.get_live_faculty_with_status()
        if live_records and fac_is_live:
            matches = match_faculty_records(query, live_records)
            if matches:
                return matches, True, fac_ts
            # Fallback to local index only for exact/slug records absent in live subset
            if self.faculty_index:
                local_only = match_faculty_records(query, self.faculty_index.records)
                if local_only:
                    return local_only, False, ""
            return None

        if self.faculty_index:
            local_matches = match_faculty_records(query, self.faculty_index.records)
            if local_matches:
                return local_matches, False, ""
        return None

    @staticmethod
    def _match_records_by_name(q_clean: str, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return match_faculty_records(q_clean, records)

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
            dept_k = normalize_dept_key(p.get("department")) or (p.get("department") or "").lower()
            slug = p.get("slug") or self.resolve_profile_slug(p.get("name", ""), dept_k) or ""
            dept = (p.get("department") or "").upper()
            prof_url = f"{base}/faculty/{slug}" if slug else (f"{base}/departments/{dept_k}" if dept_k else f"{base}/faculty-search")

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

            verified_profile_url = self.resolve_profile_url(slug, verify_remote=True)
            display = self._clean_display_name(p["name"])
            p_link = f"[{display}]({verified_profile_url})" if verified_profile_url else f"**{display}**"
            answer = f"{p_link} is **{designation}** in the **{dept} Department** at MLRIT.\n\n"
            if spec:
                answer += f"- **Specialization:** {spec}\n"
            if quals:
                answer += f"- **Qualifications:** {quals}\n"
            if exp:
                answer += f"- **Experience:** {exp}\n"

            dept_nav = dept_k if dept_k in WEBSITE_ROUTES else None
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
                "navigation_target": None if verified_profile_url else dept_nav,
                "navigation_url": verified_profile_url or (f"{WEBSITE_ROUTES[dept_nav]}#all-faculty" if dept_nav else None),
                "confidence": 1.0 if verified_live else 0.75,
                "query_type": "department",
                "_skip_entity_scan": True,
            }

        distinct_names = {_clean_tokens(m.get("name", "")) for m in matches if m.get("name")}
        if len(distinct_names) == 1:
            # Same person listed across multiple departments/roles (e.g. Dr. D.B.K. Kamesh in CSE Wing 2 & CSIT)
            display_name = self._clean_display_name(matches[0].get("name", ""))
            lines = [f"**{display_name}** serves across multiple departments at MLRIT:\n"]
            first_verified_url = None
            for p in matches:
                dept_k = normalize_dept_key(p.get("department")) or (p.get("department") or "").lower()
                dept_u = (p.get("department") or "").upper()
                slug = p.get("slug") or self.resolve_profile_slug(p.get("name", ""), dept_k)
                v_url = self.resolve_profile_url(slug, verify_remote=True)
                if not first_verified_url and v_url:
                    first_verified_url = v_url
                p_link = f"[{display_name}]({v_url})" if v_url else f"**{display_name}**"
                lines.append(f"- {p_link} — {p.get('designation', '')} (**{dept_u}**)")
            first = matches[0]
            first_slug = first.get("slug") or self.resolve_profile_slug(first.get("name", ""), first.get("department"))
            return {
                "answer": "\n".join(lines),
                "sources": [{
                    "file": "Live MLRIT Faculty Search" if verified_live else "Faculty Index (Local Fallback)",
                    "page": 1,
                    "department": (first.get("department") or "General").upper(),
                    "url": f"{base}/faculty/{first_slug}" if (verified_live and first_slug) else None,
                    "source_type": "live_web" if verified_live else "local_fallback",
                    "fetched_at": fetched_ts,
                    "verified_live": verified_live,
                    "snippet": f"{display_name} multi-department profiles",
                }],
                "navigation_target": None,
                "navigation_url": first_verified_url,
                "confidence": 1.0 if verified_live else 0.75,
                "query_type": "department",
                "_skip_entity_scan": True,
            }

        lines = ["I found multiple faculty members matching your search — which person are you looking for?\n"]
        for p in matches[:8]:
            dept_k = normalize_dept_key(p.get("department")) or (p.get("department") or "").lower()
            dept_u = (p.get("department") or "").upper()
            slug = p.get("slug") or self.resolve_profile_slug(p.get("name", ""), dept_k)
            p_link = self.format_person_link(p.get("name", ""), slug=slug, department=dept_k)
            lines.append(f"- {p_link} — {p.get('designation', '')} (**{dept_u}**)")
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
            "navigation_url": None,
            "confidence": 0.9 if verified_live else 0.7,
            "query_type": "department",
            "_skip_entity_scan": True,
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
