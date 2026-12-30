"""
Dynamic MLRIT Clubs & Societies Resolver (Live-First + Structured Fallback).

Covers all official clubs on /campus/clubs and their /campus/clubs/<id> detail pages:
- Dynamically parses local website data files (lib/clubs.ts and app/(frontend)/campus/clubs/*)
  without maintaining a duplicate hardcoded Python club database.
- Fetches and merges live updates from https://mlrit.ac.in/campus/clubs and
  https://mlrit.ac.in/campus/clubs/<id>, automatically discovering newly added clubs.
- Supports individual club lookup with acronyms, full names, aliases, fuzzy typos,
  focused sub-questions (activities, events, achievements, coordinators, joining),
  category filtering, and multi-turn follow-ups.
"""
from __future__ import annotations

import difflib
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from data_paths import FRONTEND_ROOT
from ingest.ts_utils import extract_const, split_top_level_objects, str_field

logger = logging.getLogger(__name__)

# Department association hints inferred strictly from verified text when not explicit
_KNOWN_DEPT_RE = re.compile(
    r"\b(?:under\s+the\s+|department[- ]level\s+|for\s+|the\s+)?"
    r"(ECE|CSE[-–\s]?AIML|CSE[-–\s]?DS|CSE|Mechanical Engineering|EEE|Aeronautical Engineering)"
    r"(?:\s+Department)?\b",
    re.IGNORECASE,
)

# Tokens that match departments or generic words unless accompanied by club/society context
_AMBIGUOUS_SINGLE_TOKENS = {
    "code", "aim", "mech", "eee", "aero", "lit", "cse", "ece", "it",
    "cse-ds", "cse ds", "cse-aiml", "aiml",
}

_SUBINTENT_ORDER = [
    ("coordinator", re.compile(
        r"\b(coordinates?|coordinator|coordinators|faculty|lead|leads|president|head|incharge|in-charge|contact|email|phone|reach|who\s+runs)\b",
        re.IGNORECASE,
    )),
    ("join", re.compile(
        r"\b(join|joining|apply|register|registration|membership|member|enroll|sign\s*up|how\s+to\s+be\s+part|how\s+can\s+i\s+enter)\b",
        re.IGNORECASE,
    )),
    ("events", re.compile(
        r"\b(event|events|fest|fests|achievement|achievements|award|awards|recognition|zenith|init\s*saga|hellenic|navrat|mun|tedx|cloud\s*trek)\b",
        re.IGNORECASE,
    )),
    ("activities", re.compile(
        r"\b(activit(?:y|ies)|workshop|workshops|conduct|conducts|sessions?|projects?|hackathon|hackathons|competitions?|contests?|built|tool|tools|codestats)\b",
        re.IGNORECASE,
    )),
]

def _unescape_ts(text: str) -> str:
    return (text or "").replace("\\'", "'").replace('\\"', '"').strip()

_CLUB_NAV_BLACKLIST = re.compile(
    r"\b(go\s+to\s+clubs?\s+page|open\s+(?:the\s+)?clubs?\s+page|take\s+me\s+to\s+clubs?)\b",
    re.IGNORECASE,
)


def _norm_club_token(text: str) -> str:
    return re.sub(r"[^a-z0-9\s-]", "", (text or "").lower()).strip()


def _parse_nested_objects(block: str, key: str) -> List[Dict[str, str]]:
    """Extract list of simple {title, description/blurb/tag} JS objects under `key: [ ... ]`."""
    m = re.search(rf"\b{re.escape(key)}\s*:\s*\[", block)
    if not m:
        return []
    start = m.end() - 1
    depth = 0
    end = -1
    in_str = None
    i = start
    while i < len(block):
        ch = block[i]
        if in_str:
            if ch == "\\" and i + 1 < len(block):
                i += 2
                continue
            if ch == in_str:
                in_str = None
        else:
            if ch in ("'", '"', "`"):
                in_str = ch
            elif ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        i += 1
    if end == -1:
        return []
    arr_body = block[start + 1 : end - 1]
    items: List[Dict[str, str]] = []
    for obj in split_top_level_objects(arr_body):
        item = {}
        for fld in ("id", "title", "description", "tag", "blurb", "name", "tagline", "url", "label", "value"):
            val = str_field(obj, fld)
            if val:
                item[fld] = _unescape_ts(val)
        if item:
            items.append(item)
    return items


def _scan_subpage_metadata(club_dir: Path) -> Dict[str, Any]:
    """Read custom TSX subpage components dynamically for extra emails, subtitle, dept, join info."""
    if not club_dir.exists() or not club_dir.is_dir():
        return {}
    emails: List[str] = []
    subtitle = ""
    established = ""
    dept_hint = ""
    extra_join = ""
    extra_desc = ""

    for tsx in sorted(club_dir.rglob("*.tsx")):
        try:
            src = tsx.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for em in re.findall(r"[\w.+-]+@(?:mlrit\.ac\.in|mlrinstitutions\.ac\.in)", src, re.I):
            if em.lower() not in [e.lower() for e in emails]:
                emails.append(em)
        # Hero subtitle pattern like "MLRIT · SCOPE · School of Programming Excellence"
        hero_m = re.search(r"MLRIT\s*·\s*[A-Z0-9-]+\s*·\s*([^<\n'\"]+)", src)
        if hero_m and not subtitle:
            subtitle = hero_m.group(1).strip().replace("&amp;", "&")
        if not established:
            est_m = re.search(r"\['Established',\s*'([^']+)'\]", src)
            if est_m:
                established = est_m.group(1).strip()
        if not dept_hint:
            d_m = re.search(r"(?:Under the|under the)\s+([A-Za-z &/-]+Department)", src)
            if d_m:
                dept_hint = d_m.group(1).strip()
        if not extra_join:
            j_m = re.search(r"(Join a club meeting[^<\"'\n]+)", src)
            if j_m:
                extra_join = j_m.group(1).strip()
        # Capture updated page metadata description from page.tsx if available
        if tsx.name == "page.tsx" and not extra_desc:
            m_desc = re.search(r"description:\s*\n?\s*['\"]([^'\"]{40,320})['\"]", src)
            if m_desc:
                extra_desc = m_desc.group(1).strip()

    return {
        "emails": emails,
        "subtitle": subtitle,
        "established": established,
        "department_hint": dept_hint,
        "join_note": extra_join,
        "page_meta_desc": extra_desc,
    }


class ClubsResolver:
    """Live-first resolver over all MLRIT student clubs and societies."""

    def __init__(self, live_website=None) -> None:
        self.live_website = live_website
        self.categories: List[str] = []
        self.local_clubs: Dict[str, Dict[str, Any]] = {}
        self.session_club: Dict[str, str] = {}
        self._load_local_clubs()

    def _load_local_clubs(self) -> None:
        root = Path(FRONTEND_ROOT)
        clubs_path = root / "lib" / "clubs.ts"
        if not clubs_path.exists():
            logger.warning(f"ClubsResolver: {clubs_path} not found")
            return

        content = clubs_path.read_text(encoding="utf-8", errors="ignore")
        cats_src = extract_const(content, "CLUB_CATEGORIES")
        if cats_src:
            self.categories = re.findall(r"'([^']+)'|\"([^\"]+)\"", cats_src)
            self.categories = [a or b for a, b in self.categories if (a or b)]

        arr_src = extract_const(content, "CLUBS")
        if not arr_src:
            logger.warning("ClubsResolver: CLUBS array not found in lib/clubs.ts")
            return

        clubs_app_dir = root / "app" / "(frontend)" / "campus" / "clubs"
        if not clubs_app_dir.exists():
            clubs_app_dir = root / "app" / "campus" / "clubs"

        for obj in split_top_level_objects(arr_src):
            cid = str_field(obj, "id")
            if not cid:
                continue
            name = _unescape_ts(str_field(obj, "name") or cid.upper())
            short_name = _unescape_ts(str_field(obj, "shortName") or name)
            category = _unescape_ts(str_field(obj, "category") or "Other")
            description = _unescape_ts(str_field(obj, "description") or "")
            tagline = _unescape_ts(str_field(obj, "tagline") or "")
            members = str_field(obj, "members") or ""
            fac_coord = _unescape_ts(str_field(obj, "facultyCoordinator") or "")
            student_lead = _unescape_ts(str_field(obj, "studentLead") or "")
            join_url = str_field(obj, "joinUrl") or ""
            ig_url = str_field(obj, "instagramUrl") or ""
            li_url = str_field(obj, "linkedinUrl") or ""

            about_what = ""
            about_why = ""
            recognition = ""
            activities: List[Dict[str, str]] = []
            about_m = re.search(r"\babout\s*:\s*\{", obj)
            if about_m:
                about_block = obj[about_m.start() :]
                about_what = _unescape_ts(str_field(about_block, "what") or "")
                about_why = _unescape_ts(str_field(about_block, "why") or "")
                recognition = _unescape_ts(str_field(about_block, "recognition") or "")
                activities = _parse_nested_objects(about_block, "activities")

            events = _parse_nested_objects(obj, "events")
            built_tool = None
            bt_m = re.search(r"\bbuiltTool\s*:\s*\{(.*?)\n\s*\}", obj, re.S)
            if bt_m:
                bt_src = bt_m.group(1)
                bt_name = str_field(bt_src, "name")
                if bt_name:
                    built_tool = {
                        "name": bt_name,
                        "tagline": str_field(bt_src, "tagline") or "",
                        "description": str_field(bt_src, "description") or "",
                        "url": str_field(bt_src, "url") or "",
                    }

            sub_meta = _scan_subpage_metadata(clubs_app_dir / cid)

            # Determine associated department strictly from available facts
            dept = sub_meta.get("department_hint") or ""
            if not dept:
                combined_for_dept = f"{name} {description} {about_what}"
                if category == "Department" or "department" in combined_for_dept.lower():
                    dm = _KNOWN_DEPT_RE.search(combined_for_dept)
                    if dm:
                        dept = dm.group(1).strip()

            full_form = sub_meta.get("subtitle") or ""
            if not full_form and "—" in description:
                prefix = description.split("—", 1)[0].strip()
                if 4 < len(prefix) < 90 and prefix.lower() != name.lower():
                    full_form = prefix
            elif not full_form and "—" in name:
                parts = [p.strip() for p in name.split("—", 1)]
                if len(parts) == 2:
                    full_form = parts[1]

            self.local_clubs[cid] = {
                "id": cid,
                "name": name,
                "short_name": short_name,
                "full_form": full_form,
                "category": category,
                "department": dept,
                "description": description,
                "tagline": tagline,
                "members": members,
                "about_what": about_what,
                "about_why": about_why,
                "activities": activities,
                "events": events,
                "recognition": recognition,
                "built_tool": built_tool,
                "faculty_coordinator": fac_coord,
                "student_lead": student_lead,
                "emails": sub_meta.get("emails", []),
                "established": sub_meta.get("established", ""),
                "join_url": join_url,
                "join_note": sub_meta.get("join_note", ""),
                "instagram_url": ig_url,
                "linkedin_url": li_url,
                "page_meta_desc": sub_meta.get("page_meta_desc", ""),
                "url_path": f"/campus/clubs/{cid}",
            }

        logger.info(f"ClubsResolver: loaded {len(self.local_clubs)} clubs across {len(self.categories)} categories")

    def _discover_live_directory(self) -> Tuple[Dict[str, Dict[str, Any]], Optional[Any]]:
        """
        Fetch live /campus/clubs page (using short cache in LiveWebsiteManager)
        and parse club cards + /campus/clubs/<slug> links so newly added live
        clubs are discovered automatically.
        """
        if self.live_website is None or not getattr(self.live_website, "enabled", False):
            return {}, None

        rec = self.live_website.fetch_page("/campus/clubs")
        if rec is None or rec.deleted or not rec.text:
            return {}, None

        live_entries: Dict[str, Dict[str, Any]] = {}
        known_cats = set(self.categories) | {"Technical", "Department", "Cultural", "Social Service", "Society"}
        lines = [l.strip() for l in rec.text.splitlines() if l.strip()]

        # Extract cards matching "<Category>\n## <Club Name>\n<Description>\nExplore club"
        i = 0
        while i + 2 < len(lines):
            cat_candidate = lines[i]
            heading = lines[i + 1]
            if cat_candidate in known_cats and heading.startswith("## "):
                cname = heading[3:].strip()
                desc_lines = []
                j = i + 2
                while j < len(lines) and lines[j] != "Explore club" and lines[j] not in known_cats and not lines[j].startswith("## "):
                    desc_lines.append(lines[j])
                    j += 1
                desc = " ".join(desc_lines).strip()
                # Match existing local club or derive slug
                matched_id = self._slug_for_name(cname)
                if not matched_id:
                    # Also match against discovered links on /campus/clubs
                    matched_id = self._slug_from_links(cname, rec.links)
                if matched_id:
                    live_entries[matched_id] = {
                        "id": matched_id,
                        "name": cname,
                        "category": cat_candidate,
                        "description": desc,
                        "url_path": f"/campus/clubs/{matched_id}",
                        "discovered_live": True,
                    }
                i = j
                continue
            i += 1

        # Also ensure every /campus/clubs/<slug> link in rec.links is represented
        for link in rec.links or []:
            m = re.search(r"/campus/clubs/([a-z0-9-]+)$", link.rstrip("/"), re.I)
            if m:
                slug = m.group(1).lower()
                if slug not in live_entries and slug not in self.local_clubs:
                    pretty = slug.replace("-", " ").title()
                    live_entries[slug] = {
                        "id": slug,
                        "name": pretty,
                        "category": "Other",
                        "description": "",
                        "url_path": f"/campus/clubs/{slug}",
                        "discovered_live": True,
                    }
        return live_entries, rec

    def _slug_for_name(self, cname: str) -> Optional[str]:
        cn = _norm_club_token(cname)
        for cid, c in self.local_clubs.items():
            if _norm_club_token(c["name"]) == cn or _norm_club_token(c["short_name"]) == cn or cid == cn.replace(" ", "-"):
                return cid
        return None

    @staticmethod
    def _slug_from_links(cname: str, links: List[str]) -> Optional[str]:
        tokens = [t for t in re.findall(r"[a-z0-9]+", cname.lower()) if len(t) >= 2]
        for link in links or []:
            m = re.search(r"/campus/clubs/([a-z0-9-]+)$", link.rstrip("/"), re.I)
            if not m:
                continue
            slug = m.group(1).lower()
            if any(t in slug for t in tokens):
                return slug
        return re.sub(r"[^a-z0-9]+", "-", cname.lower()).strip("-") or None

    def get_all_clubs(self) -> Tuple[Dict[str, Dict[str, Any]], Optional[Any]]:
        """Merge local parsed clubs with live /campus/clubs updates and newly discovered clubs."""
        live_map, main_rec = self._discover_live_directory()
        merged = {cid: dict(data) for cid, data in self.local_clubs.items()}
        for cid, ldata in live_map.items():
            if cid in merged:
                if ldata.get("name"):
                    merged[cid]["name"] = ldata["name"]
                if ldata.get("category"):
                    merged[cid]["category"] = ldata["category"]
                if ldata.get("description") and len(ldata["description"]) > 25:
                    merged[cid]["description"] = ldata["description"]
                merged[cid]["live_listed"] = bool(main_rec and main_rec.verified_live)
            else:
                # Newly discovered club from live site!
                merged[cid] = {
                    "id": cid,
                    "name": ldata["name"],
                    "short_name": ldata["name"],
                    "full_form": "",
                    "category": ldata.get("category", "Other"),
                    "department": "",
                    "description": ldata.get("description", ""),
                    "tagline": "",
                    "members": "",
                    "about_what": "",
                    "about_why": "",
                    "activities": [],
                    "events": [],
                    "recognition": "",
                    "built_tool": None,
                    "faculty_coordinator": "",
                    "student_lead": "",
                    "emails": [],
                    "established": "",
                    "join_url": "",
                    "join_note": "",
                    "instagram_url": "",
                    "linkedin_url": "",
                    "page_meta_desc": "",
                    "url_path": f"/campus/clubs/{cid}",
                    "live_listed": True,
                }
        return merged, main_rec

    def _enrich_club_with_live_page(self, club: Dict[str, Any]) -> Tuple[Dict[str, Any], Optional[Any]]:
        """Fetch live /campus/clubs/<id> page and extract fresh live details when available."""
        if self.live_website is None or not getattr(self.live_website, "enabled", False):
            return club, None

        cid = club["id"]
        rec = self.live_website.fetch_page(f"/campus/clubs/{cid}")
        if rec is None or rec.deleted or not rec.text:
            return club, None

        enriched = dict(club)
        txt = rec.text
        lines = [l.strip() for l in txt.splitlines() if l.strip()]

        # Extract live title tagline like "MLRIT · APEX · Esports & Game Development"
        for line in lines[:18]:
            m_sub = re.search(r"MLRIT\s*·\s*(?:[A-Z0-9-]+\s*·\s*)?([A-Za-z0-9 &,–—-]+)$", line)
            if m_sub:
                sub = m_sub.group(1).strip()
                if len(sub) > 3 and "mlrit" not in sub.lower():
                    enriched["full_form"] = sub
                    break

        # Extract live emails if published on page
        live_emails = []
        for em in re.findall(r"[\w.+-]+@(?:mlrit\.ac\.in|mlrinstitutions\.ac\.in)", txt, re.I):
            if em.lower() not in [e.lower() for e in live_emails]:
                live_emails.append(em)
        if live_emails:
            enriched["emails"] = live_emails

        # Extract established / members facts if updated live
        for idx, line in enumerate(lines):
            if line == "Established" and idx + 1 < len(lines):
                enriched["established"] = lines[idx + 1]
            elif line == "Members" and idx + 1 < len(lines):
                enriched["members"] = lines[idx + 1]
            elif line.endswith("members") and len(line) < 25:
                enriched["members"] = line.replace("members", "").strip()

        # Extract "What is <CLUB>?" section dynamically when updated on live site
        what_lines: List[str] = []
        for idx, line in enumerate(lines):
            if re.match(r"^(?:##\s*)?What is\s+", line, re.I) or line == "## About the club":
                j = idx + 1
                while j < len(lines) and not lines[j].startswith(("## ", "How it works", "Why ", "Event posters", "What We Do", "What we do", "Established", "Location", "Members", "Focus", "Built", "Want in")):
                    if not any(lines[j].startswith(p) for p in ("MLRIT ·", "← ", "Contact the Institute", "“", '"')):
                        what_lines.append(lines[j])
                    j += 1
                break
        if what_lines:
            joined_what = " ".join(what_lines).strip()
            if len(joined_what) >= 40:
                enriched["live_what"] = joined_what

        # Capture additional live headings/items in case a newly added club has no local entry
        if not enriched.get("description") and enriched.get("live_what"):
            enriched["description"] = enriched["live_what"][:280]
        elif rec.title and not enriched.get("name"):
            enriched["name"] = rec.title.split("|")[0].strip()

        # Extract any live faculty coordinator / lead notice if present
        for idx, line in enumerate(lines):
            if re.search(r"\b(Faculty Coordinator|Programme Officer|Club Coordinator)\b", line, re.I):
                if not enriched.get("faculty_coordinator"):
                    enriched["faculty_coordinator"] = line

        return enriched, rec

    def _build_alias_table(self, clubs: Dict[str, Dict[str, Any]]) -> Dict[str, List[str]]:
        """Build alias -> [matching keywords] map dynamically from loaded clubs."""
        aliases: Dict[str, List[str]] = {}
        extra_synonyms = {
            "scope": ["scope", "school of programming excellence", "codestats"],
            "apex": ["apex", "esports club", "game development club", "esports"],
            "cie": ["cie", "centre for innovation and entrepreneurship", "center for innovation and entrepreneurship", "incubator club"],
            "ewb": ["ewb", "ewb-iucee-ieee", "ewb iucee ieee", "iucee", "ieee student chapter", "ieee student chapters", "ieee chapter", "engineers without borders"],
            "came": ["came", "creating aspirations for meeting elevation"],
            "aws-sbg": ["aws sbg", "aws student builder group", "aws builder group", "aws club", "aws cloud club"],
            "robotics": ["robotics club", "robotics", "robotic club"],
            "cse-ds": ["cse-ds society", "cse ds society", "cse-ds club", "cse ds club", "data science society", "data science club"],
            "cse-aiml": ["aim club", "aim — aspiring intellectual minds", "aspiring intellectual minds", "aiml club", "aiml society", "aim society", "cse-aiml society", "cse-aiml club"],
            "code": ["code club", "code — department programming home", "department programming club"],
            "mech": ["mechanical engineering society", "mechanical society", "mech society", "mech club", "mechanical club"],
            "eee": ["eee department society", "eee society", "eee club", "electrical society"],
            "aero": ["aeronautical engineering society", "aeronautical society", "aero society", "aero club", "aeromodelling club"],
            "lit": ["club literati", "literati", "literary club", "debate club", "mlritmun", "tedx mlrit"],
            "nss": ["nss", "nss unit", "national service scheme"],
            "csi": ["csi", "csi student chapter", "computer society of india", "csi club"],
        }
        for cid, c in clubs.items():
            items = list(extra_synonyms.get(cid, []))
            for field in (cid, c["name"], c["short_name"], c.get("full_form", "")):
                norm = _norm_club_token(field)
                if norm and norm not in _AMBIGUOUS_SINGLE_TOKENS and norm not in items:
                    items.append(norm)
            aliases[cid] = sorted(set(items), key=len, reverse=True)
        return aliases

    def match_club_id(self, query: str, clubs: Dict[str, Dict[str, Any]]) -> Optional[str]:
        """Match an individual club by exact name, acronym, alias, or typo-tolerant fuzzy match."""
        q_raw = query.lower().strip()
        # Normalize punctuation inside tokens like "scope cl;ub" -> "scope club"
        q_clean = re.sub(r"[;:,!?]+", "", q_raw)
        q_norm = re.sub(r"\s+", " ", q_clean).strip()
        q_no_punct = re.sub(r"[^a-z0-9\s-]", " ", q_norm)
        q_no_punct = re.sub(r"\s+", " ", q_no_punct).strip()

        aliases = self._build_alias_table(clubs)
        has_club_ctx = bool(re.search(r"\b(club|clubs|society|societies|chapter|unit|join|activit(?:y|ies)|events?|coordinator)\b", q_no_punct))
        has_non_club_blocker = bool(re.search(r"\b(course\s+code|syllabus|syallabus|cutoff|eamcet|rank|fee|fees|hod|admissions?|placement|placements)\b", q_no_punct))
        if has_non_club_blocker:
            return None

        # 1. Exact & phrase matching (longest alias first)
        best_cid = None
        best_len = 0
        for cid, patterns in aliases.items():
            for pat in patterns:
                if not pat:
                    continue
                if pat in _AMBIGUOUS_SINGLE_TOKENS and not (has_club_ctx or (q_no_punct == pat and pat not in ("cse-ds", "cse ds", "cse-aiml", "aiml", "mech", "eee", "aero", "cse", "ece", "it"))):
                    continue
                # Word-boundary regex match
                pat_re = r"\b" + re.escape(pat).replace(r"\ ", r"[\s–—-]+") + r"\b"
                if re.search(pat_re, q_no_punct):
                    if len(pat) > best_len:
                        best_cid = cid
                        best_len = len(pat)
        if best_cid:
            return best_cid

        # 2. Ambiguous short names allowed only when bare ("code", "aim") or paired with club words
        for cid in ("code", "cse-aiml", "lit"):
            if cid not in clubs:
                continue
            token = "literati" if cid == "lit" else ("aim" if cid == "cse-aiml" else "code")
            if q_no_punct == token or (has_club_ctx and re.search(r"\b" + token + r"\b", q_no_punct)):
                return cid

        # 3. Fuzzy typo matching over query tokens (e.g. "scpoe", "apxe", "literatti", "robotic")
        candidate_map: Dict[str, str] = {}
        for cid, c in clubs.items():
            for k in (cid, _norm_club_token(c["short_name"]), _norm_club_token(c["name"])):
                if k and " " not in k and len(k) >= 4 and k not in ("code", "mech", "aero", "unit"):
                    candidate_map[k] = cid
            if cid == "cse-aiml" and has_club_ctx:
                candidate_map["aiml"] = cid
        dept_words = {"cse", "ece", "eee", "aiml", "mech", "mechanical", "aero", "aeronautical", "csit", "data", "science"}
        for word in re.findall(r"[a-z0-9]{4,}", q_no_punct):
            if word in ("club", "clubs", "tell", "about", "what", "how", "join", "mlrit", "society", "events", "activities", "does", "conduct", "with"):
                continue
            if not has_club_ctx and word in dept_words:
                continue
            hits = difflib.get_close_matches(word, list(candidate_map.keys()), n=1, cutoff=0.75)
            if hits:
                return candidate_map[hits[0]]

        return None

    @staticmethod
    def _detect_category_filter(query: str, categories: List[str]) -> Optional[str]:
        ql = query.lower()
        for cat in categories:
            if re.search(r"\b" + re.escape(cat.lower()) + r"\b", ql):
                return cat
        if "cultural" in ql:
            return "Cultural"
        if "technical" in ql:
            return "Technical"
        if "department" in ql or "departmental" in ql:
            return "Department"
        if "social" in ql or "service" in ql:
            return "Social Service"
        if "society" in ql or "societies" in ql:
            return "Society"
        return None

    def _is_general_clubs_query(self, query: str) -> bool:
        if _CLUB_NAV_BLACKLIST.search(query):
            return False
        ql = re.sub(r"[;:,!?]+", "", query.lower()).strip()
        ql = re.sub(r"\s+", " ", ql)
        if ql in ("club", "clubs", "student clubs", "campus clubs", "all clubs", "mlrit clubs"):
            return True
        if re.search(r"\b(clubs?|societies|society)\b", ql):
            return True
        # Common club typos ("cl;ub", "clb", "clubbs") with overview/list words
        for tok in re.findall(r"[a-z]{4,}", ql):
            if difflib.get_close_matches(tok, ["clubs", "club", "societies"], n=1, cutoff=0.78):
                return True
        return False

    def _build_club_answer(self, club: Dict[str, Any], live_rec: Optional[Any], query: str) -> Dict[str, Any]:
        cid = club["id"]
        sub_intent = None
        for intent_name, pat in _SUBINTENT_ORDER:
            if pat.search(query):
                sub_intent = intent_name
                break

        full_title = club["name"]
        if club.get("full_form") and club["full_form"].lower() not in full_title.lower():
            heading = f"**{full_title}** — {club['full_form']}"
        else:
            heading = f"**{full_title}**"

        lines: List[str] = [heading]

        # Focused sub-intent or full profile overview
        overview_text = (club.get("live_what") or club.get("about_what") or club.get("description") or club.get("page_meta_desc") or "").strip()
        meta_bits: List[str] = [f"- **Category:** {club['category']}"]
        if club.get("department"):
            meta_bits.append(f"- **Department:** {club['department']}")
        if club.get("established"):
            meta_bits.append(f"- **Established:** {club['established']}")
        if club.get("members"):
            meta_bits.append(f"- **Members:** {club['members']}")

        if sub_intent == "join":
            lines.append(f"Here is the available joining and membership information for **{full_title}** ({club['category']}):")
            join_bullets: List[str] = []
            if club.get("join_url"):
                join_bullets.append(f"- **Official Registration / Portal:** [Join {club['short_name']}]({club['join_url']})")
            if club.get("join_note"):
                join_bullets.append(f"- **How to Join:** {club['join_note']}")
            elif not club.get("join_url"):
                join_bullets.append(
                    "- **How to Join:** Attend an on-campus club session or reach out to the club student coordinators / "
                    "supporting department during campus club hours (no separate online registration form is published on the club page)."
                )
            if club.get("emails"):
                join_bullets.append(f"- **Contact Email:** {', '.join(club['emails'])}")
            if club.get("faculty_coordinator"):
                join_bullets.append(f"- **Coordinator:** {club['faculty_coordinator']}")
            if club.get("instagram_url"):
                join_bullets.append(f"- **Instagram:** [{club['instagram_url'].split('/')[-2] or 'Official Page'}]({club['instagram_url']})")
            if club.get("linkedin_url"):
                join_bullets.append(f"- **LinkedIn:** [Club LinkedIn]({club['linkedin_url']})")
            lines.append("\n".join(join_bullets))

        elif sub_intent == "activities":
            if overview_text:
                first_sent = re.split(r"(?<=[.!?])\s+", overview_text)[0]
                lines.append(first_sent)
            acts = club.get("activities") or []
            if acts:
                act_lines = ["**Activities & Focus Areas:**"]
                for a in acts[:6]:
                    desc = a.get("description", "").strip()
                    act_lines.append(f"- **{a.get('title', 'Activity')}:** {desc}" if desc else f"- **{a.get('title', 'Activity')}**")
                lines.append("\n".join(act_lines))
            if club.get("built_tool"):
                bt = club["built_tool"]
                lines.append(f"- **Platform Built ({bt['name']}):** {bt.get('description', bt.get('tagline', ''))}")
            evts = club.get("events") or []
            if evts:
                evt_names = ", ".join(e["title"] for e in evts[:6] if e.get("title"))
                lines.append(f"**Key Events:** {evt_names}")

        elif sub_intent == "events":
            evts = club.get("events") or []
            if evts:
                evt_lines = ["**Events & Flagship Programmes:**"]
                for e in evts[:8]:
                    tag = f" ({e['tag']})" if e.get("tag") else ""
                    blurb = f": {e['blurb']}" if e.get("blurb") else ""
                    evt_lines.append(f"- **{e['title']}**{tag}{blurb}")
                lines.append("\n".join(evt_lines))
            elif overview_text:
                lines.append(overview_text)
            if club.get("recognition"):
                lines.append(f"**Achievements & Recognition:** {club['recognition']}")

        elif sub_intent == "coordinator":
            coord_bullets: List[str] = []
            if club.get("faculty_coordinator"):
                coord_bullets.append(f"- **Faculty Coordinator:** {club['faculty_coordinator']}")
            if club.get("student_lead"):
                coord_bullets.append(f"- **Student Lead:** {club['student_lead']}")
            if club.get("emails"):
                coord_bullets.append(f"- **Official Email:** {', '.join(club['emails'])}")
            if club.get("department"):
                coord_bullets.append(f"- **Associated Department:** {club['department']}")
            if not coord_bullets:
                coord_bullets.append(
                    f"- No individual coordinator name or direct phone number is publicly published on the **{full_title}** page."
                )
            if club.get("join_url"):
                coord_bullets.append(f"- **Club Portal:** [Visit {club['short_name']}]({club['join_url']})")
            if club.get("instagram_url"):
                coord_bullets.append(f"- **Official Social:** [Instagram]({club['instagram_url']})")
            lines.append("\n".join(coord_bullets))

        else:
            # Complete structured overview
            if overview_text:
                sentences = re.split(r"(?<=[.!?])\s+", overview_text)
                lines.append(" ".join(sentences[:3]).strip())
            if club.get("about_why"):
                why_sent = re.split(r"(?<=[.!?])\s+", club["about_why"])[0]
                if why_sent and why_sent not in overview_text:
                    lines.append(f"**Objectives & Purpose:** {why_sent}")

            lines.append("\n".join(meta_bits))

            acts = club.get("activities") or []
            if acts:
                act_summary = "; ".join(f"**{a['title']}**" for a in acts[:5] if a.get("title"))
                lines.append(f"**Key Activities & Workshops:** {act_summary}")

            evts = club.get("events") or []
            if evts:
                evt_summary = ", ".join(e["title"] for e in evts[:5] if e.get("title"))
                lines.append(f"**Events & Flagships:** {evt_summary}")

            if club.get("recognition"):
                lines.append(f"**Achievements:** {club['recognition']}")

            if club.get("built_tool"):
                bt = club["built_tool"]
                lines.append(f"**Platform Built:** **{bt['name']}** — {bt.get('tagline', '')} ({bt.get('url', '')})".rstrip())

            contact_join: List[str] = []
            if club.get("faculty_coordinator"):
                contact_join.append(f"Coordinator: {club['faculty_coordinator']}")
            if club.get("emails"):
                contact_join.append(f"Email: {', '.join(club['emails'])}")
            if club.get("join_url"):
                contact_join.append(f"[Join {club['short_name']}]({club['join_url']})")
            elif club.get("join_note"):
                contact_join.append(club["join_note"])
            else:
                contact_join.append("Open to MLRIT students through campus club sessions")
            lines.append(f"**Coordinators & Joining:** {' | '.join(contact_join)}")

        source_url = (
            live_rec.url
            if (live_rec and live_rec.url)
            else (f"{self.live_website.base_url}/campus/clubs/{cid}" if self.live_website else f"/campus/clubs/{cid}")
        )
        sources = [{
            "file": f"{full_title} — MLRIT Clubs",
            "page": 1,
            "department": club.get("department") or "Campus Life",
            "url": source_url,
            "source_type": "live_web" if (live_rec and live_rec.verified_live) else "local_fallback",
            "fetched_at": live_rec.fetched_at_iso if live_rec else "",
            "verified_live": bool(live_rec and live_rec.verified_live),
            "snippet": overview_text[:150] if overview_text else full_title,
        }]

        quick_options = [
            {"label": "Activities & Workshops", "message": f"What activities does {club['short_name']} conduct?"},
            {"label": "Events", "message": f"What events does {club['short_name']} organize?"},
            {"label": "How to Join", "message": f"How can I join {club['short_name']}?"},
            {"label": "All Clubs", "message": "Show all student clubs"},
        ]

        return {
            "answer": "\n\n".join(p for p in lines if p),
            "sources": sources,
            "navigation_target": "clubs",
            "navigation_url": f"/campus/clubs/{cid}",
            "clubs_ui": {
                "mode": "detail",
                "club_id": cid,
                "club_name": club["short_name"],
                "join_url": club.get("join_url") or None,
                "options": quick_options,
            },
            "confidence": 1.0,
            "query_type": "general",
            "_skip_entity_scan": True,
        }

    def _build_directory_answer(
        self,
        clubs: Dict[str, Dict[str, Any]],
        main_rec: Optional[Any],
        category_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        ordered_cats = list(self.categories or ["Technical", "Department", "Cultural", "Social Service", "Society"])
        for c in clubs.values():
            if c.get("category") and c["category"] not in ordered_cats:
                ordered_cats.append(c["category"])

        if category_filter:
            cats_to_show = [c for c in ordered_cats if c.lower() == category_filter.lower()] or [category_filter]
            header = f"**{cats_to_show[0]} Clubs & Societies at MLRIT:**"
        else:
            cats_to_show = ordered_cats
            header = (
                f"**Student Clubs & Societies at MLRIT ({len(clubs)} Active Clubs):**\n\n"
                "MLRIT has technical, departmental, cultural, and social-service clubs — such as "
                "[SCOPE](/campus/clubs/scope), [APEX](/campus/clubs/apex), and [CAME](/campus/clubs/came). "
                "Are you interested in a particular club? Here's the overview by category:"
            )

        sections: List[str] = [header]
        interactive_options: List[Dict[str, str]] = []

        for cat in cats_to_show:
            items = [c for c in clubs.values() if c.get("category", "Other").lower() == cat.lower()]
            if not items:
                continue
            bullets = [f"**{cat} ({len(items)}):**"]
            for c in items:
                brief = (c.get("description") or "").split("—")[0].split(".")[0].strip()
                if len(brief) > 95:
                    brief = brief[:92].rsplit(" ", 1)[0] + "..."
                desc_part = f" — {brief}" if brief else ""
                bullets.append(f"- **{c['name']}**{desc_part}")
                interactive_options.append({
                    "label": c["short_name"] if len(c["short_name"]) <= 14 else c["name"][:18],
                    "message": f"Tell me about {c['name']}",
                    "category": cat,
                    "url": c.get("url_path", f"/campus/clubs/{c['id']}"),
                })
            sections.append("\n".join(bullets))

        sections.append(
            "You can explore any of these on the [Clubs page](/campus/clubs), or ask about a specific club (like **SCOPE** or **APEX**) for its activities and joining details."
        )

        source_url = (
            main_rec.url
            if (main_rec and main_rec.url)
            else (f"{self.live_website.base_url}/campus/clubs" if self.live_website else "/campus/clubs")
        )
        return {
            "answer": "\n\n".join(sections),
            "sources": [{
                "file": "MLRIT Clubs & Societies Directory",
                "page": 1,
                "department": "Campus Life",
                "url": source_url,
                "source_type": "live_web" if (main_rec and main_rec.verified_live) else "local_fallback",
                "fetched_at": main_rec.fetched_at_iso if main_rec else "",
                "verified_live": bool(main_rec and main_rec.verified_live),
                "snippet": f"{len(clubs)} student clubs across MLRIT",
            }],
            "navigation_target": "clubs",
            "navigation_url": "/campus/clubs",
            "clubs_ui": {
                "mode": "directory",
                "category": category_filter,
                "options": interactive_options,
            },
            "confidence": 1.0,
            "query_type": "general",
            "_skip_entity_scan": True,
        }

    def is_club_query(self, query: str) -> bool:
        if _CLUB_NAV_BLACKLIST.search(query):
            return False
        if self._is_general_clubs_query(query):
            return True
        clubs = self.local_clubs
        return self.match_club_id(query, clubs) is not None

    def resolve_query(
        self,
        query: str,
        session_id: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> Optional[Dict[str, Any]]:
        if _CLUB_NAV_BLACKLIST.search(query):
            return None

        clubs, main_rec = self.get_all_clubs()
        matched_id = self.match_club_id(query, clubs)

        # Multi-turn follow-up resolution when user asks "How can I join?" / "Who coordinates this club?"
        is_anaphoric_club_ref = bool(re.search(r"\b(?:this|that|the)\s+club\b", query, re.I)) and not re.search(
            r"\b(?:all|other|remaining|list|show\s+all)\b", query, re.I
        )
        if not matched_id and (not self._is_general_clubs_query(query) or is_anaphoric_club_ref):
            is_other_entity_q = bool(re.search(
                r"\b(mlrit|college|admission|admissions|cse|ece|eee|aiml|mech|mechanical|aero|aeronautical|"
                r"diploma|b\.?tech|m\.?tech|mba|hostel|transport|fee|fees|cutoff|rank|syllabus|exam|placement|placements)\b",
                query,
                re.I,
            ))
            is_followup_q = any(pat.search(query) for _, pat in _SUBINTENT_ORDER)
            if is_followup_q and len(query.split()) <= 10 and not is_other_entity_q:
                last_id = self.session_club.get(session_id)
                if not last_id and conversation_history:
                    for turn in reversed(conversation_history[-4:]):
                        if turn.get("role") in ("user", "assistant"):
                            inferred = self.match_club_id(turn.get("content", ""), clubs)
                            if inferred:
                                last_id = inferred
                                break
                if last_id and last_id in clubs:
                    matched_id = last_id

        if matched_id and matched_id in clubs:
            self.session_club[session_id] = matched_id
            enriched, live_rec = self._enrich_club_with_live_page(clubs[matched_id])
            return self._build_club_answer(enriched, live_rec, query)

        if self._is_general_clubs_query(query):
            cat_filter = self._detect_category_filter(query, list(self.categories or []))
            return self._build_directory_answer(clubs, main_rec, category_filter=cat_filter)

        # Clear stale club context once user switches to an unrelated topic
        self.session_club.pop(session_id, None)
        return None
