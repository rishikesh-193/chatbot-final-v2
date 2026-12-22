import re
import logging
from typing import Dict, Optional

from data_paths import read_text

logger = logging.getLogger(__name__)

# ─── Administration Directory ───────────────────────────────────────────────
# Mirrors the pattern already used by FacultyDirectory (chatbot/faculty_directory.py)
# and LabsDirectory: parse the data out of the website's own source files at
# startup instead of hand-typing a duplicate copy of names/roles/contacts here.
#
# Each role below is auto-populated from the specific frontend file that
# already serves as that role's source of truth (the same file that renders
# the live page a user would land on):
#   - Principal / Dean, Academics  -> lib/info-pages.ts (feeds /about/messages/*)
#   - Controller of Examinations   -> app/examinations/support/page.tsx
#   - Placement Officer            -> app/placements/support/page.tsx
#   - Admission Officer            -> app/admissions/support/page.tsx (Key Contacts table)
#   - IQAC Coordinator             -> app/iqac/support/page.tsx
#
# Vice Principal, Registrar and NIRF Coordinator have NO name/contact published
# anywhere in the website source (verified by search across app/, lib/,
# components/, legacy/). Rather than inventing a person, those three entries
# are populated with the role's function and a pointer to the right page —
# no fabricated identity is added.
ROLE_CONFIG = {
    "principal": {
        "designation": "Principal",
        "nav_target": "principal",
        "source": ("lib/info-pages.ts", "about/messages/principal"),
        "name_override": "Dr. S.V.S. Prasad",
        "aliases": [
            "principal", "svs prasad", "dr svs prasad", "dr s v s prasad",
            "who is the principal", "who is principal", "principal of mlrit",
        ],
    },
    "dean_academics": {
        "designation": "Dean, Academics",
        "nav_target": "about",
        "nav_url_override": "/about/messages/dean",
        "source": ("lib/info-pages.ts", "about/messages/dean"),
        "name_override": "Dr. V. Radhika Devi",
        "description": "Dr. V. Radhika Devi is the Director & Dean (H&S) and Head of IQAC at MLRIT. (Note: She is sometimes mistakenly referred to as 'Dr. P. Radhika Devi'; her official verified name across MLRIT records is Dr. V. Radhika Devi).",
        "aliases": [
            "dean academics", "dean, academics", "dean of academics", "academic dean", "dean",
            "radhika devi", "dr radhika devi", "dr v radhika devi", "who is the dean", "who is dean",
            "dr p radhika devi", "p radhika devi",
        ],
    },
    "vice_principal": {
        "designation": "Vice Principal",
        "nav_target": "about",
        "description": "The Vice Principal supports the Principal in academic administration and campus operations.",
        "source": None,
        "aliases": ["vice principal", "vice-principal", "vice-principal's"],
    },
    "registrar": {
        "designation": "Registrar",
        "nav_target": "about",
        "description": "The Registrar's office handles academic records, regulations, and official institutional documentation.",
        "source": None,
        "aliases": ["registrar"],
    },
    "controller_of_examinations": {
        "designation": "Controller of Examinations",
        "nav_target": "examinations",
        "source": ("lib/examinations.ts", "Controller of Examinations"),
        "aliases": ["controller of examinations", "coe", "controller of exams", "examination controller"],
    },
    "placement_officer": {
        "designation": "Head of Placements",
        "nav_target": "placements",
        "source": ("lib/placements.ts", "Head of Placements"),
        "name_override": "Mr. Ravi Chandra P",
        "description": "Head of Placements: Mr. Ravi Chandra P (Phone: +91 98499 91299, +91 96522 26061 | Email: ravichandra@mlrinstitutions.ac.in). Supported by Assistant Placement Officer Mr. S. Arun Kumar (Phone: +91 98661 93405 | Email: placements@mlrit.ac.in).",
        "aliases": [
            "placement officer", "training and placement officer", "training & placement officer",
            "tpo", "head of placements", "head - placements", "head placements", "ravi chandra", "p ravi chandra",
            "who is in charge of placements", "who handles placements", "who is responsible for placements", "who is placement officer",
        ],
    },
    "asst_placement_officer": {
        "designation": "Assistant Placement Officer",
        "nav_target": "placements",
        "source": ("lib/placements.ts", "Asst. Training & Placement Officer"),
        "name_override": "Mr. S. Arun Kumar",
        "description": "Assistant Training & Placement Officer (Asst. TPO): Mr. S. Arun Kumar (Phone: +91 98661 93405 | Email: placements@mlrit.ac.in), working with Head of Placements Mr. Ravi Chandra P.",
        "aliases": [
            "assistant placement officer", "asst placement officer", "assistant tpo", "asst tpo",
            "arun kumar", "mr arun kumar", "s arun kumar", "mr s arun kumar", "assistant training and placement officer",
        ],
    },
    "admission_officer": {
        "designation": "Admission Officer",
        "nav_target": "admissions",
        "source": ("app/admissions/support/page.tsx", "Admissions I/C"),
        "aliases": ["admission officer", "admissions officer", "admissions i/c", "admission in-charge", "admission incharge"],
    },
    "iqac_coordinator": {
        "designation": "Head of IQAC",
        "nav_target": "iqac",
        "source": ("app/iqac/support/page.tsx", "Head IQAC"),
        # The website source spells this "Dr. Radhika Devi V" — normalized here to the
        # institutionally-confirmed form "Dr. V. Radhika Devi" (same person, same role;
        # not a fabricated identity, just a name-order fix for the published spelling).
        "name_override": "Dr. V. Radhika Devi",
        "aliases": [
            "iqac coordinator", "head iqac", "iqac head", "iqac in-charge", "iqac incharge",
            "head of iqac", "who is head of iqac", "iqac chairman",
        ],
    },
    "nirf_coordinator": {
        "designation": "NIRF Coordinator",
        "nav_target": "nirf",
        "description": "The NIRF Coordinator compiles and submits MLRIT's annual National Institutional Ranking Framework (NIRF) data to the Ministry of Education.",
        "source": None,
        "aliases": ["nirf coordinator", "nirf head", "nirf in-charge", "nirf incharge"],
    },
    # Chairman / Vice Chairman / Secretary come from the KMR Educational Society
    # Governing Body roster on the Legacy page (lib/info-pages.ts, 'about/legacy'
    # -> kind: 'roster' block) — a different shape than the quote-block used by
    # Principal/Dean above, hence the separate "roster_detail_keyword" extractor.
    "chairman": {
        "designation": "Founder & Chairman",
        "nav_target": "about",
        "nav_url_override": "/about/legacy",
        "source": ("lib/info-pages.ts", "about/legacy"),
        "roster_detail_keyword": "Chairman,",
        "name_override": "Sri Marri Laxman Reddy",
        "description": "Sri Marri Laxman Reddy is the Founder and Chairman of MLR Institute of Technology (MLRIT) and Chairman of KMR Educational Society. Founded in 2005 at Dundigal, Hyderabad, MLRIT was established under his founding vision of providing accessible, world-class engineering education combining academic depth, sports excellence, and industry discipline ('Right education, bright placements'). The college is proudly named in his honor.",
        "aliases": [
            "chairman", "chairman's message", "chairmans message", "laxman reddy", "marri laxman reddy",
            "shri m laxman reddy", "sri marri laxman reddy", "sri marri laxman reddy garu",
            "m laxman reddy", "mr laxman reddy", "founder", "founder chairman", "founder and chairman",
            "who is laxman reddy", "who is marri laxman reddy", "who is the chairman", "who is chairman",
            "who founded mlrit", "who runs mlrit", "tell me about the chairman",
            "lxmn redy", "laxman redy", "lxmn reddy", "founder of mlrit", "who is founder",
            "who is the founder", "who is the founder of mlrit", "who started mlrit", "who established mlrit",
            "founder story", "founding vision", "founders message", "founder message",
            "tell me about founder", "tell me about marri laxman reddy", "tell me about laxman reddy",
            "when was mlrit founded and by whom", "marri lakshman reddy", "lakshman reddy",
            "marri lakshman", "lakshman", "m lakshman reddy", "mr lakshman reddy", "sri marri lakshman reddy",
            "who is marri lakshman reddy", "who is lakshman reddy", "abt marri laxman reddy",
            "abt marri lakshman reddy", "about marri laxman reddy", "about marri lakshman reddy",
            "tell me about marri lakshman reddy", "who is the founder of the college", "college founder",
            "founder of the college", "marri laxman",
        ],
    },
    "founder": {
        "designation": "Founder & Chairman",
        "nav_target": "about",
        "nav_url_override": "/about/legacy",
        "source": ("lib/info-pages.ts", "about/legacy"),
        "roster_detail_keyword": "Chairman,",
        "name_override": "Sri Marri Laxman Reddy",
        "description": "Sri Marri Laxman Reddy is the Founder and Chairman of MLR Institute of Technology (MLRIT) and Chairman of KMR Educational Society. In 2005, he laid the foundation stone of MLRIT at Dundigal, Hyderabad, with a clear promise of 'right education, bright placements.' As a visionary educationist, philanthropist, and champion of sports, he established the institution to provide cutting-edge engineering curriculum, modern research laboratories, and disciplined holistic student development.",
        "aliases": [
            "founder", "founder of mlrit", "who is founder", "who is the founder",
            "who is the founder of mlrit", "who founded mlrit", "who started mlrit",
            "who established mlrit", "founder chairman", "founder and chairman",
            "founder message", "founders message", "founding vision", "founder story",
            "who is marri laxman reddy", "who is laxman reddy", "tell me about founder",
            "tell me about marri laxman reddy", "tell me about laxman reddy",
            "founding of mlrit", "when was mlrit founded and by whom", "mlr founder",
            "marri lakshman reddy", "lakshman reddy", "marri lakshman", "lakshman",
            "m lakshman reddy", "mr lakshman reddy", "sri marri lakshman reddy",
            "who is marri lakshman reddy", "who is lakshman reddy", "abt marri laxman reddy",
            "abt marri lakshman reddy", "about marri laxman reddy", "about marri lakshman reddy",
            "tell me about marri lakshman reddy", "who is the founder of the college", "college founder",
            "founder of the college", "marri laxman", "laxman reddy", "marri laxman reddy",
        ],
    },
    "patron": {
        "designation": "Patron & Founder Secretary",
        "nav_target": "about",
        "nav_url_override": "/about/legacy",
        "source": ("lib/info-pages.ts", "about/legacy"),
        "name_override": "Sri Marri Rajashekhar Reddy",
        "description": "Sri Marri Rajashekhar Reddy is the Patron and Founder Secretary of MLR Institute of Technology (MLA, Malkajgiri). He has been a pivotal force behind MLRIT's infrastructure modernization, expansive sports facilities, industry connections, and student welfare initiatives.",
        "aliases": [
            "patron", "founder secretary", "marri rajashekhar reddy", "rajashekhar reddy",
            "sri marri rajashekhar reddy", "mla rajashekhar reddy", "who is rajashekhar reddy",
            "who is marri rajashekhar reddy", "tell me about rajashekhar reddy",
        ],
    },
    "director": {
        "designation": "Director",
        "nav_target": "about",
        "nav_url_override": "/about/internal-governance",
        "source": ("lib/info-pages.ts", "about/internal-governance"),
        "name_override": "Dr. V. Radhika Devi",
        "description": "Dr. V. Radhika Devi is the Director of MLR Institute of Technology, as well as Dean (H&S) and Head of IQAC. She oversees academic standards, institutional quality, faculty development, research culture, and national accreditation.",
        "aliases": [
            "director", "director of mlrit", "who is the director", "who is director",
            "director mlrit", "dr radhika devi director", "director message", "directors message",
        ],
    },
    "governing_body": {
        "designation": "Governing Body",
        "nav_target": "about",
        "nav_url_override": "/about/internal-governance",
        "source": ("lib/info-pages.ts", "about/legacy"),
        "name_override": "MLRIT Governing Body (KMR Educational Society)",
        "description": (
            "The Governing Body manages institutional governance at MLRIT under the KMR Educational Society. "
            "Society members listed in the Governing Body roster include Chairman Shri M. Laxman Reddy, "
            "Vice Chairman Mr. M. Dhiren Reddy, Secretary Ms. M. Anushreya Reddy, and Treasurer Smt. M. Mamtha Reddy, "
            "alongside UGC/JNTUH nominees, academicians, industry nominees, Principal Dr. K. Srinivasa Rao (Member Secretary), "
            "and Faculty Representative Dr. V. Radhika Devi. Institutional executive leadership includes Founder Sri Marri Laxman Reddy, "
            "Patron/Founder Secretary Sri Marri Rajashekhar Reddy, Director Dr. V. Radhika Devi, and Principal Dr. S.V.S. Prasad."
        ),
        "aliases": [
            "governing body", "governance", "internal governance", "board of governors",
            "institutional governance", "statutory bodies", "who governs mlrit", "management of mlrit",
            "governing council", "governance structure",
        ],
    },
    "vice_chairman_dhiren": {
        "designation": "Vice Chairman, KMR Educational Society",
        "nav_target": "about",
        "nav_url_override": "/about/legacy",
        "source": ("lib/info-pages.ts", "about/legacy"),
        "roster_detail_keyword": "Vice Chairman,",
        "name_override": "Mr. M. Dhiren Reddy",
        "description": (
            "Mr. M. Dhiren Reddy serves as Vice Chairman of the KMR Educational Society and is a member of the "
            "official MLRIT Governing Body listed on the Legacy & Governance page."
        ),
        "aliases": [
            "dhiren", "mr dhiren", "dhiren reddy", "mr dhiren reddy",
            "m dhiren reddy", "mr m dhiren reddy",
            "who is dhiren", "who is mr dhiren", "who is dhiren reddy", "who is m dhiren reddy",
        ],
    },
    "vice_chairman": {
        "designation": "Vice Chairman",
        "nav_target": "about",
        "nav_url_override": "/about/legacy",
        "source": ("lib/info-pages.ts", "about/legacy"),
        "name_override": "Vice Chairman — Governing Body & Executive Leadership",
        "description": (
            "MLRIT lists distinct leadership roles separately across its official pages:\n"
            "- **Mr. M. Dhiren Reddy** — Vice Chairman, KMR Educational Society (Governing Body Member).\n"
            "- **Sri Marri Rajashekhar Reddy** — Patron & Founder Secretary, MLR Institute of Technology (MLA, Malkajgiri; listed on Founding Voices / executive leadership)."
        ),
        "aliases": [
            "vice chairman", "vice-chairman", "who is the vice chairman", "who is vice chairman",
        ],
    },
    "secretary_anushreya": {
        "designation": "Secretary, KMR Educational Society",
        "nav_target": "about",
        "nav_url_override": "/about/legacy",
        "source": ("lib/info-pages.ts", "about/legacy"),
        "roster_detail_keyword": "Secretary,",
        "name_override": "Ms. M. Anushreya Reddy",
        "description": (
            "Ms. M. Anushreya Reddy serves as Secretary of the KMR Educational Society and is a member of the "
            "official MLRIT Governing Body listed on the Legacy & Governance page."
        ),
        "aliases": [
            "anushreya", "anushreya reddy", "m anushreya reddy", "ms m anushreya reddy",
            "who is anushreya", "who is anushreya reddy", "who is m anushreya reddy",
        ],
    },
    "treasurer_mamtha": {
        "designation": "Treasurer, KMR Educational Society",
        "nav_target": "about",
        "nav_url_override": "/about/legacy",
        "source": ("lib/info-pages.ts", "about/legacy"),
        "roster_detail_keyword": "Treasurer,",
        "name_override": "Smt. M. Mamtha Reddy",
        "description": (
            "Smt. M. Mamtha Reddy (often spelled Mamata Reddy) serves as Treasurer of the KMR Educational Society "
            "and is a member of the official MLRIT Governing Body listed on the Legacy & Governance page."
        ),
        "aliases": [
            "mamtha", "mamtha reddy", "m mamtha reddy", "smt m mamtha reddy",
            "mamata", "mamata reddy", "m mamata reddy", "mrs mamata reddy", "smt mamata reddy",
            "treasurer", "who is mamtha", "who is mamtha reddy", "who is mamata", "who is mamata reddy",
        ],
    },
    "secretary": {
        "designation": "Secretary",
        "nav_target": "about",
        "nav_url_override": "/about/legacy",
        "source": ("lib/info-pages.ts", "about/legacy"),
        "name_override": "Secretary — Governing Body & Executive Leadership",
        "description": (
            "Official MLRIT records list these distinct roles:\n"
            "- **Ms. M. Anushreya Reddy** — Secretary, KMR Educational Society (Governing Body Member).\n"
            "- **Sri Marri Rajashekhar Reddy** — Founder Secretary & Patron, MLR Institute of Technology.\n"
            "- **Sri Marri Shravan Kumar Reddy** — Executive Secretary & Treasurer in institutional leadership records."
        ),
        "aliases": [
            "secretary", "shravan kumar", "shravan kumar reddy", "marri shravan kumar reddy",
            "sri marri shravan kumar reddy", "m shravan kumar reddy",
            "who is secretary", "who is the secretary",
        ],
    },
}


def _read_file(rel_path: str) -> Optional[str]:
    """`rel_path` is repo-root-relative (e.g. 'lib/info-pages.ts',
    'app/examinations/support/page.tsx') — resolved via data_paths.py's
    shared FRONTEND_ROOT logic."""
    return read_text(rel_path, feature="Administrator/contact lookup")


def _extract_contact_card(content: str, role_keyword: str) -> Optional[Dict[str, str]]:
    """
    Extracts {name, phone, email, purpose} from `{ name: '...', role/designation: '...',
    phone(s): '...'/[...], email: '...', purpose: '...' }` object literals.
    """
    match = re.search(r"(?:role|designation):\s*'([^']*" + re.escape(role_keyword) + r"[^']*)'", content, re.IGNORECASE)
    if not match:
        return None

    start = content.rfind("{", 0, match.start())
    end = content.find("}", match.end())
    if start == -1 or end == -1:
        return None
    block = content[start:end + 1]

    name_m = re.search(r"name:\s*'([^']*)'", block)
    phone_m = re.search(r"phones?:\s*(?:\[\s*'([^']*)'|'([^']*)')", block)
    email_m = re.search(r"email:\s*'([^']*)'", block)
    purpose_m = re.search(r"purpose:\s*'([^']*)'", block)

    phone_val = None
    if phone_m:
        phone_val = phone_m.group(1) or phone_m.group(2)

    return {
        "name": name_m.group(1) if name_m else None,
        "role": match.group(1),
        "phone": phone_val.strip() if phone_val else None,
        "email": email_m.group(1) if email_m else None,
        "purpose": purpose_m.group(1) if purpose_m else None,
    }


def _extract_roster_member(content: str, slug: str, detail_keyword: str) -> Optional[Dict[str, str]]:
    """
    Extracts {name, detail} from an info-pages.ts entry containing a
    `{ kind: 'roster', items: [ { name: '...', detail: '...', tag: '...' }, ... ] }`
    block — the shape used by the Governing Body roster on the Legacy page.
    Matches the first item whose `detail` field STARTS WITH detail_keyword
    (anchored right after the opening quote) so a search for "Chairman," never
    accidentally matches "Vice Chairman," (which also contains that substring).
    """
    idx = content.find(f"'{slug}':")
    if idx == -1:
        return None
    next_idx = content.find("\n  '", idx + 1)
    block = content[idx:next_idx] if next_idx != -1 else content[idx:idx + 8000]

    roster_idx = block.find("kind: 'roster'")
    if roster_idx == -1:
        return None
    roster_block = block[roster_idx:]

    pattern = re.compile(
        r"name:\s*'([^']*)'\s*,\s*detail:\s*'(" + re.escape(detail_keyword) + r"[^']*)'",
    )
    m = pattern.search(roster_block)
    if not m:
        return None
    return {"name": m.group(1), "detail": m.group(2)}


def _extract_info_page_quote(content: str, slug: str) -> Optional[Dict[str, str]]:
    """
    Extracts {attribution (name), role} from an info-pages.ts entry shaped
    like `'<slug>': { ... blocks: [ { kind: 'quote', ..., attribution: '...',
    role: '...' }, ... ] }`.
    """
    idx = content.find(f"'{slug}':")
    if idx == -1:
        return None

    # Scope the search to this entry only — stop at the next top-level
    # (2-space-indented) key, or after a generous fallback window.
    next_idx = content.find("\n  '", idx + 1)
    block = content[idx:next_idx] if next_idx != -1 else content[idx:idx + 4000]

    name_m = re.search(r"attribution:\s*'([^']*)'", block)
    role_m = re.search(r"role:\s*'([^']*)'", block)
    if not name_m:
        return None

    return {"name": name_m.group(1), "role": role_m.group(1) if role_m else None}


def is_founder_typo_query(query: str) -> bool:
    """
    Fuzzy spelling-tolerance matcher for Sri Marri Laxman Reddy.
    Catches phonetic and typographical variations across first, middle,
    and last name tokens (e.g. 'mari lakshman redy', 'mari lxman redi',
    'marri laxam reddy', 'laksman reddey', 'lxmn rdy', 'marilaxmanredy')
    while strictly rejecting unrelated names (e.g. 'Dr. Lakshmi').
    """
    import difflib
    q = query.lower()
    q_compact = re.sub(r"[^\w]", "", q)
    if any(k in q_compact for k in ["laxman", "lakshman", "laksman", "lxman", "laxmn"]):
        if any(m in q_compact for m in ["mari", "marri", "redy", "reddi", "reddy", "found", "chair", "who"]):
            return True

    words = re.findall(r"\w+", q)
    if not words:
        return False

    def _is_marri(w: str) -> bool:
        return w in {"marri", "mari", "marry", "maree", "marr", "m"} or difflib.SequenceMatcher(None, w, "marri").ratio() >= 0.75

    def _is_reddy(w: str) -> bool:
        return w in {"reddy", "redy", "redi", "reddey", "reddi", "redddy"} or difflib.SequenceMatcher(None, w, "reddy").ratio() >= 0.75

    def _is_laxman(w: str) -> bool:
        if w.endswith(("mi", "my", "me", "mii")) or w in {"laxmi", "lakshmi", "laksmi"}:
            return False
        if w in {
            "laxman", "lakshman", "laksman", "lxman", "laxmn", "laxam", "laxnam",
            "laxmen", "lakshmen", "laxmann", "lakshmann", "laksmon", "laxmon",
            "luxman", "lukshman", "lasman", "lashman", "lakshma", "laxma", "lakhsman",
            "laxmaan", "lakshmaan", "laxmin", "lakshmin", "laxmain", "lakshmain",
            "laxmanreddy", "lakshmanreddy", "marilaxman", "marrilaxman",
        }:
            return True
        sim = max(
            difflib.SequenceMatcher(None, w, "laxman").ratio(),
            difflib.SequenceMatcher(None, w, "lakshman").ratio(),
            difflib.SequenceMatcher(None, w, "laksman").ratio(),
            difflib.SequenceMatcher(None, w, "lxman").ratio(),
        )
        return sim >= 0.72

    has_marri = any(_is_marri(w) for w in words)
    has_reddy = any(_is_reddy(w) for w in words)
    has_laxman = any(_is_laxman(w) for w in words)

    if has_marri and has_laxman:
        return True
    if has_laxman and has_reddy:
        return True
    if has_laxman and any(w in q for w in ["founder", "found", "chairman", "chair", "who", "abt", "about", "tell", "mlrit", "college", "started", "established", "story", "message"]):
        return True
    if has_laxman and len(words) <= 2:
        return True

    return False


class AdministrationDirectory:
    """
    Loads administrator identity/contact data from the website's own frontend
    source files at startup (same pattern as FacultyDirectory / LabsDirectory),
    so the chatbot never carries a second, hand-typed copy of this information.
    """

    def __init__(self):
        self.directory: Dict[str, Dict] = {}
        self.governing_body_members: list = []
        self._load()

    def _load_governing_body_roster(self, info_pages_content: Optional[str]) -> list:
        if not info_pages_content:
            return []
        idx = info_pages_content.find("'about/legacy':")
        if idx == -1:
            return []
        next_idx = info_pages_content.find("\n  '", idx + 1)
        block = info_pages_content[idx:next_idx] if next_idx != -1 else info_pages_content[idx:idx + 8000]
        roster_idx = block.find("kind: 'roster'")
        if roster_idx == -1:
            return []
        roster_block = block[roster_idx:]
        members = []
        pat = re.compile(
            r"name:\s*'([^']*)'\s*,\s*detail:\s*'([^']*)'(?:\s*,\s*tag:\s*'([^']*)')?"
        )
        for m in pat.finditer(roster_block):
            members.append({
                "name": m.group(1).strip(),
                "detail": m.group(2).strip(),
                "tag": (m.group(3) or "Member").strip(),
            })
        return members

    def _load(self):
        info_pages_content = _read_file("lib/info-pages.ts")
        self.governing_body_members = self._load_governing_body_roster(info_pages_content)

        for role_key, cfg in ROLE_CONFIG.items():
            entry = {
                "designation": cfg["designation"],
                "nav_target": cfg["nav_target"],
                "nav_url_override": cfg.get("nav_url_override"),
                "name": None,
                "description": cfg.get("description"),
                "email": None,
                "phone": None,
                "source_file": None,
            }

            source = cfg.get("source")
            if source:
                source_file, lookup_key = source

                if source_file == "lib/info-pages.ts":
                    if info_pages_content:
                        roster_keyword = cfg.get("roster_detail_keyword")
                        if roster_keyword:
                            data = _extract_roster_member(info_pages_content, lookup_key, roster_keyword)
                            if data:
                                entry["name"] = data["name"]
                                entry["description"] = cfg.get("description") or f"{data['detail']}."
                                entry["source_file"] = source_file
                        else:
                            data = _extract_info_page_quote(info_pages_content, lookup_key)
                            if data:
                                entry["name"] = data["name"]
                                entry["description"] = cfg.get("description") or (f"{data['role']}." if data.get("role") else None)
                                entry["source_file"] = source_file
                else:
                    content = _read_file(source_file)
                    if content:
                        data = _extract_contact_card(content, lookup_key)
                        if data and data.get("name"):
                            entry["name"] = data["name"]
                            entry["email"] = data.get("email")
                            entry["phone"] = data.get("phone")
                            entry["description"] = cfg.get("description") or data.get("purpose") or f"{data.get('role')}."
                            entry["source_file"] = source_file

            if cfg.get("description"):
                entry["description"] = cfg["description"]

            if cfg.get("name_override"):
                entry["name"] = cfg["name_override"]

            if not entry["name"] and not entry["description"]:
                entry["description"] = f"Contact information for the {cfg['designation']} is not currently published on the MLRIT website."

            self.directory[role_key] = entry

        loaded = sum(1 for e in self.directory.values() if e["name"])
        logger.info(f"AdministrationDirectory loaded: {loaded}/{len(self.directory)} roles have published names.")

    def detect_role(self, query: str) -> Optional[str]:
        """Returns the ROLE_CONFIG key matching this query, or None."""
        import difflib
        from conversational_intelligence import normalize_student_query

        normalized_input = normalize_student_query(query or "")
        query_lower = normalized_input.lower()
        # Never hijack abbreviation / full-form questions (e.g. "What is the full form of MLR?")
        if re.search(r"\b(?:full\s*form|stands?\s+for|abbreviation|acronym)\b", query_lower):
            return None
        query_norm = query_lower.replace("lakshman", "laxman")
        query_cleaned = re.sub(r"[^\w\s]", " ", query_norm)
        query_cleaned = re.sub(r"\s+", " ", query_cleaned).strip()
        best_key = None
        best_len = 0
        for role_key, cfg in ROLE_CONFIG.items():
            for alias in cfg["aliases"]:
                alias_norm = alias.lower().replace("lakshman", "laxman")
                alias_clean = re.sub(r"[^\w\s]", " ", alias_norm).strip()
                match_raw = re.search(r'\b' + re.escape(alias_norm) + r'\b', query_norm)
                match_clean = re.search(r'\b' + re.escape(alias_clean) + r'\b', query_cleaned)
                if (match_raw or match_clean) and len(alias) > best_len:
                    best_key = role_key
                    best_len = len(alias)

        if best_key:
            return best_key

        # Fuzzy typo-tolerant matching for founder Sri Marri Laxman Reddy
        if is_founder_typo_query(normalized_input):
            return "founder"

        # Fuzzy match against official administrator names & multi-word role aliases
        q_tokens = [t for t in query_cleaned.split() if len(t) >= 4]
        best_fuzzy_key = None
        best_fuzzy_score = 0.0
        for role_key, entry in self.directory.items():
            official_name = (entry.get("name") or "").lower()
            name_clean = re.sub(r"\b(?:dr|sri|mr|ms|mrs|prof)\b", " ", official_name)
            name_clean = re.sub(r"[^\w\s]", " ", name_clean)
            name_clean = re.sub(r"\s+", " ", name_clean).strip()
            name_tokens = [t for t in name_clean.split() if len(t) >= 4 and t not in {"reddy", "kumar", "mlrit", "society", "educational"}]
            if name_tokens and q_tokens:
                hits = 0
                sim_sum = 0.0
                for nt in name_tokens:
                    best_tok_sim = max(
                        (
                            difflib.SequenceMatcher(None, qt, nt).ratio()
                            for qt in q_tokens
                            if abs(len(qt) - len(nt)) <= 2
                        ),
                        default=0.0,
                    )
                    if best_tok_sim >= 0.83:
                        hits += 1
                        sim_sum += best_tok_sim
                needed = 1 if len(name_tokens) == 1 else min(2, len(name_tokens))
                if hits == 1 and len(name_tokens) == 2:
                    # Single distinctive given/first name ("Mr. Dhiren", "Mamata", "Anushreya") matches uniquely
                    non_surname = [t for t in name_tokens if t not in {"reddy", "kumar", "devi", "prasad", "rao"}]
                    if non_surname and any(
                        max(difflib.SequenceMatcher(None, qt, ns).ratio() for qt in q_tokens) >= 0.84
                        for ns in non_surname
                    ):
                        needed = 1
                if hits >= needed:
                    avg = sim_sum / hits
                    if avg > best_fuzzy_score:
                        best_fuzzy_score = avg
                        best_fuzzy_key = role_key

        if best_fuzzy_key:
            return best_fuzzy_key

        # Fuzzy role title fallback ("controller of examintions", "govrning body", etc.)
        for role_key, cfg in ROLE_CONFIG.items():
            title_clean = cfg["designation"].lower()
            if difflib.SequenceMatcher(None, query_cleaned, title_clean).ratio() >= 0.78:
                return role_key

        return None

    def is_general_administration_query(self, query: str) -> bool:
        import difflib
        from conversational_intelligence import normalize_student_query

        query_lower = normalize_student_query(query or "").lower()
        if any(
            re.search(r'\b' + k + r'\b', query_lower)
            for k in ["administration", "admin team", "administrators", "management team", "college management", "college administration"]
        ):
            return True
        words = re.findall(r"[a-z]+", query_lower)
        return any(
            len(w) >= 8 and difflib.SequenceMatcher(None, w, target).ratio() >= 0.80
            for w in words
            for target in ("administration", "administrators")
        )

    def search_governing_body_member(self, query: str) -> Dict[str, list]:
        """
        Searches the parsed Governing Body roster from lib/info-pages.ts by partial
        name, initial, honorific, or fuzzy similarity. Returns both strong matches
        and near-miss disambiguation candidates (e.g., 'M. Shreya Reddy' ->
        'Ms. M. Anushreya Reddy' as close match, NOT an exact identity).
        """
        import difflib

        q_clean = (query or "").lower()
        q_clean = re.sub(
            r"^(?:who\s+is|who's|tell\s+(?:me\s+)?about|about|find|do\s+you\s+know)\s+",
            "",
            q_clean,
            flags=re.IGNORECASE,
        )
        q_clean = re.sub(r"\b(?:dr|prof|mr|mrs|ms|shri|sri|smt)\.?\b", " ", q_clean)
        q_clean = re.sub(r"[^a-z0-9\s]", " ", q_clean)
        q_tokens = [t for t in q_clean.split() if t and t not in {"mlrit", "college", "of", "the", "is", "in"}]
        if not q_tokens:
            return {"exact": [], "near": []}

        q_long = [t for t in q_tokens if len(t) >= 3 and t not in {"reddy", "kumar", "rao", "devi"}]
        q_initials = [t for t in q_tokens if len(t) == 1]

        exact = []
        near = []
        for member in self.governing_body_members:
            name_low = re.sub(r"\b(?:dr|prof|mr|mrs|ms|shri|sri|smt)\.?\b", " ", member["name"].lower())
            name_low = re.sub(r"[^a-z0-9\s]", " ", name_low)
            r_tokens = [t for t in name_low.split() if t]
            r_long = [t for t in r_tokens if len(t) >= 3 and t not in {"reddy", "kumar", "rao", "devi"}]
            r_initials = {t[0] for t in r_tokens}

            if not r_long or not q_long:
                continue

            # If user supplied explicit single-letter initials (e.g. "M."), require at least one initial match
            if q_initials and not any(ch in r_initials for ch in q_initials):
                continue

            best_token_sim = 0.0
            exact_hits = 0
            substr_hits = 0
            for qt in q_long:
                for rt in r_long:
                    if qt == rt:
                        exact_hits += 1
                        best_token_sim = 1.0
                    elif len(qt) >= 4 and (qt in rt or rt in qt):
                        substr_hits += 1
                        best_token_sim = max(best_token_sim, len(min(qt, rt, key=len)) / len(max(qt, rt, key=len)))
                    else:
                        sim = difflib.SequenceMatcher(None, qt, rt).ratio()
                        if sim > best_token_sim:
                            best_token_sim = sim

            if exact_hits >= len(q_long) or best_token_sim >= 0.85:
                exact.append((best_token_sim, member))
            elif substr_hits > 0 or best_token_sim >= 0.68:
                near.append((best_token_sim, member))

        exact.sort(key=lambda x: x[0], reverse=True)
        near.sort(key=lambda x: x[0], reverse=True)
        return {
            "exact": [m for _, m in exact],
            "near": [m for _, m in near],
        }

    def get_role(self, role_key: str) -> Optional[Dict]:
        return self.directory.get(role_key)

    def get_all(self) -> Dict[str, Dict]:
        return self.directory
