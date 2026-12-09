import os
from dotenv import load_dotenv

_CHATBOT_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.abspath(os.path.join(_CHATBOT_DIR, ".."))

# Load .env from chatbot/ directory first, then repository root, then cwd
load_dotenv(os.path.join(_CHATBOT_DIR, ".env"))
load_dotenv(os.path.join(_REPO_ROOT, ".env"))
load_dotenv()

# API Keys
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

# Paths
env_chroma = os.getenv("CHROMA_PERSIST_DIR")
chatbot_chroma = os.path.join(_CHATBOT_DIR, "chroma_db")
if env_chroma and os.path.exists(os.path.join(env_chroma, "chroma.sqlite3")):
    CHROMA_PERSIST_DIR = env_chroma
elif os.path.exists(os.path.join(chatbot_chroma, "chroma.sqlite3")):
    CHROMA_PERSIST_DIR = chatbot_chroma
elif env_chroma:
    CHROMA_PERSIST_DIR = env_chroma
else:
    CHROMA_PERSIST_DIR = chatbot_chroma

env_pdf = os.getenv("PDF_DIR")
chatbot_pdf = os.path.join(_CHATBOT_DIR, "pdfs")
if env_pdf and os.path.isdir(env_pdf):
    PDF_DIR = env_pdf
elif os.path.isdir(chatbot_pdf):
    PDF_DIR = chatbot_pdf
elif env_pdf:
    PDF_DIR = env_pdf
else:
    PDF_DIR = chatbot_pdf

# Server
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8001"))
CORS_ORIGINS = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "*").split(",") if origin.strip()]

# Performance profiling (Phase 1: instrumentation only — see profiler.py).
# Toggle per-request latency reporting without any code change.
ENABLE_PROFILING = os.getenv("ENABLE_PROFILING", "false").strip().lower() in ("1", "true", "yes")

# Phase 6: max number of Groq requests in flight at once, across every call
# site (RAG answers, batched multi-question answers, website-content
# summaries, streaming). Keeps the app under the account's RPM under load
# without disabling or changing the Groq SDK's own retry behavior — see
# groq_metrics.py.
GROQ_MAX_CONCURRENCY = int(os.getenv("GROQ_MAX_CONCURRENCY", "4"))

# RAG Settings
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
MAX_RETRIEVAL_DOCS = 4
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-20b")

# Hybrid retrieval (BM25 keyword index + re-ranking) settings
BM25_INDEX_PATH = os.getenv("BM25_INDEX_PATH", os.path.join(CHROMA_PERSIST_DIR, "bm25_index.pkl"))
INDEX_MANIFEST_PATH = os.getenv("INDEX_MANIFEST_PATH", os.path.join(CHROMA_PERSIST_DIR, "index_manifest.json"))
RERANK_MODEL = os.getenv("RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
HYBRID_CANDIDATE_K = 8

# Live Website Retrieval & Discovery Settings
LIVE_WEB_ENABLED = os.getenv("LIVE_WEB_ENABLED", "true").strip().lower() in ("1", "true", "yes")
LIVE_WEB_BASE_URL = os.getenv("LIVE_WEB_BASE_URL", "https://mlrit.ac.in").rstrip("/")
LIVE_WEB_USER_AGENT = os.getenv(
    "LIVE_WEB_USER_AGENT",
    "MLRIT-Campus-Assistant/1.0 (+https://mlrit.ac.in/)",
)
LIVE_WEB_TIMEOUT_SECONDS = float(os.getenv("LIVE_WEB_TIMEOUT_SECONDS", "6.0"))
LIVE_WEB_MAX_RETRIES = int(os.getenv("LIVE_WEB_MAX_RETRIES", "2"))
LIVE_WEB_MAX_PAGE_BYTES = int(os.getenv("LIVE_WEB_MAX_PAGE_BYTES", str(2 * 1024 * 1024)))
LIVE_WEB_MAX_TEXT_CHARS = int(os.getenv("LIVE_WEB_MAX_TEXT_CHARS", "15000"))
LIVE_WEB_CACHE_TTL_SECONDS = float(os.getenv("LIVE_WEB_CACHE_TTL_SECONDS", "300"))
LIVE_WEB_DISCOVERY_TTL_SECONDS = float(os.getenv("LIVE_WEB_DISCOVERY_TTL_SECONDS", "1800"))
LIVE_WEB_RATE_LIMIT_RPS = float(os.getenv("LIVE_WEB_RATE_LIMIT_RPS", "5.0"))
LIVE_WEB_MAX_DISCOVER_PAGES = int(os.getenv("LIVE_WEB_MAX_DISCOVER_PAGES", "120"))
LIVE_WEB_INDEX_DIR = os.getenv(
    "LIVE_WEB_INDEX_DIR",
    os.path.join(CHROMA_PERSIST_DIR, "live_web_cache"),
)
LIVE_WEB_TRUSTED_HOSTS = [
    h.strip().lower()
    for h in os.getenv(
        "LIVE_WEB_TRUSTED_HOSTS",
        "mlrit.ac.in,www.mlrit.ac.in",
    ).split(",")
    if h.strip()
]

# Website Routes
WEBSITE_ROUTES = {
    "home": "/",
    "admissions": "/admissions",
    "placements": "/placements",
    "faculty": "/departments/cse#all-faculty",
    "contact": "https://mlrit.ac.in/contactus/",
    "fees": "/admissions",
    "scholarships": "https://mlrit.ac.in/scholarships/",
    "cse": "/departments/cse",
    "ece": "/departments/ece",
    "eee": "/departments/eee",
    "mechanical": "/departments/mechanical",
    "aeronautical": "/departments/aeronautical",
    "aiml": "/departments/aiml",
    "cse-ds": "/departments/cse-ds",
    "mba": "/departments/mba",
    "ug": "/departments/ug",
    "pg": "/departments/pg",
    "chronicles": "/chronicles",
    "academics": "/academics",
    "examinations": "/examinations",
    "departments": "/departments/ug",
    "iqac": "/iqac",
    "naac": "/iqac/naac",
    "nba": "/iqac/nba",
    "nirf": "https://mlrit.ac.in/nirf-ranked-institution/",
    "research": "/research",
    "publications": "/research/publications",
    "sports": "/campus/sports",
    "hostel": "/campus/hostels",
    "cafeteria": "/campus/cafeteria",
    "clubs": "/campus/clubs",
    "library": "https://mlrit.ac.in/campus-life/library/",
    "transport": "/campus/transport",
    "events": "/campus/events",
    "alumni": "https://alumni.mlrit.ac.in/",
    "careers": "https://mlrit.ac.in/careers/",
    "about": "/about",
    "legacy": "/about/legacy",
    "internal-governance": "/about/internal-governance",
    "governance": "/about/internal-governance",
    "vision-mission": "/about/vision-mission/vision-mission",
    "rankings": "/about/rankings-awards",
    "facilities": "/student-life/facilities",
    "mandatory-disclosures": "/mandatory-disclosures",
    "disclosures": "/mandatory-disclosures",
    "principal": "/about/messages/principal",
}

# College Knowledge Base
COLLEGE_INFO = {
    "name": "MLR Institute of Technology (MLRIT)",
    "location": "Dundigal, Hyderabad, Telangana",
    "established": "2005",
    "type": "Private Engineering College",
    "affiliation": "JNTUH (Jawaharlal Nehru Technological University Hyderabad)",
    "approvals": ["AICTE", "NAAC", "NBA"],
    "nirf_rank": "201-300 Band (Engineering Category)",
    "times_rank": "6th in Telangana",
    "careers360": "AAAA Rating",
    "phone": "+91 96522 26061",
    "email": "info@mlrinstitutions.ac.in",
    "website": "https://mlrit.ac.in",
    "departments": ["CSE", "ECE", "EEE", "IT", "CSIT", "Mechanical", "Aeronautical", "AIML", "CSE-CS", "CSE-DS", "MBA", "Freshman"],
    "programs": ["B.Tech", "M.Tech", "MBA", "Ph.D"],
    "placement_rate": "81%",
    "highest_package": "58 LPA",
    "students": "11,000+",
    "recruiters": "200+",
}

# HOD and Key People Directory
HOD_INFO = {
    "cse": {
        "name": "Dr. Ajmeera Kiran",
        "role": "Associate Professor & HOD",
        "specialization": "Deep Learning, Machine Learning, IoT",
        "url": "/departments/cse"
    },
    "cse-cs": {
        "name": "Dr. P. Subhashini",
        "role": "Professor & HOD",
        "specialization": "Cyber Security",
        "url": None
    },
    "cse-ds": {
        "name": "Dr. P. Subhashini",
        "role": "Professor & HOD",
        "specialization": "Data Science",
        "url": "/departments/cse-ds"
    },
    "aiml": {
        "name": "Dr. K Shiva Krishna",
        "role": "Associate Professor & HOD",
        "specialization": "Artificial Intelligence & Machine Learning",
        "url": "/departments/aiml"
    },
    "csit": {
        "name": "Dr. D.B.K. Kamesh",
        "role": "Professor & HOD",
        "specialization": "Computer Science & Information Technology",
        "url": None
    },
    "it": {
        "name": "Dr. N V Raja Sekhar Reddy",
        "role": "Professor & HOD",
        "specialization": "Wireless Networks, Cloud Computing",
        "url": None
    },
    "ece": {
        "name": "Dr. V. Thrimurthulu",
        "role": "Professor & HOD",
        "specialization": "VLSI Design, Signal Processing, Communications",
        "url": "/departments/ece"
    },
    "eee": {
        "name": "Prof. Ashok Kumar Cheeli",
        "role": "Professor & HOD",
        "specialization": "Communication Engineering, VLSI, Fiber Optics",
        "url": "/departments/eee"
    },
    "mechanical": {
        "name": "Dr. J. Krishnaraj",
        "role": "Professor & HOD",
        "specialization": "Manufacturing Engineering, Composites, NDT",
        "url": "/departments/mechanical"
    },
    "aeronautical": {
        "name": "Algam Sai Kumar",
        "role": "Head of Department",
        "specialization": "Aerodynamics, Aircraft Structures, Flight Mechanics",
        "url": "/departments/aeronautical"
    },
    "mba": {
        "name": "Dr. N. Ramanjaneyulu",
        "role": "Professor & HOD",
        "specialization": "Strategic Management, Leadership",
        "url": "/departments/mba"
    },
    "hs": {
        "name": "Dr. Ch. Achi Reddy",
        "role": "Professor & Head of Department",
        "specialization": "Humanities and Sciences",
        "url": "/departments/hs"
    }
}
