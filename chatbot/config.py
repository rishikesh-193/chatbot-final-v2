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

# Provider-independent LLM orchestration settings
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-20b")
GROQ_MODEL = os.getenv("GROQ_MODEL", LLM_MODEL) or "openai/gpt-oss-20b"


def _default_llm_mode() -> str:
    explicit = os.getenv("LLM_MODE", "").strip().lower()
    if explicit:
        return explicit
    # Backward compatibility: existing deployments that only set GROQ_API_KEY
    # continue running in exact Groq-only mode unless self-hosted/hybrid env vars
    # are explicitly configured.
    if os.getenv("LLM_PRIMARY_PROVIDER") or os.getenv("LLM_SECONDARY_PROVIDER"):
        return "hybrid"
    if GROQ_API_KEY:
        return "groq"
    if os.getenv("OLLAMA_MODEL") or os.getenv("VLLM_BASE_URL"):
        return "self_hosted"
    return "groq"


LLM_MODE = _default_llm_mode()
LLM_PRIMARY_PROVIDER = os.getenv(
    "LLM_PRIMARY_PROVIDER",
    "ollama" if LLM_MODE == "self_hosted" else "groq",
).strip().lower()
LLM_SECONDARY_PROVIDER = os.getenv(
    "LLM_SECONDARY_PROVIDER",
    "ollama" if LLM_MODE == "hybrid" and LLM_PRIMARY_PROVIDER != "ollama" else "",
).strip().lower()

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").strip().rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gpt-oss:20b").strip()
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "4096"))
OLLAMA_NUM_GPU = os.getenv("OLLAMA_NUM_GPU", "").strip()
OLLAMA_KEEP_ALIVE = os.getenv("OLLAMA_KEEP_ALIVE", "5m").strip()
OLLAMA_THINK_LEVEL = os.getenv("OLLAMA_THINK_LEVEL", "low").strip().lower()

VLLM_BASE_URL = os.getenv("VLLM_BASE_URL", "http://127.0.0.1:8002/v1").strip().rstrip("/")
VLLM_MODEL = os.getenv("VLLM_MODEL", "openai/gpt-oss-20b").strip()
VLLM_API_KEY = os.getenv("VLLM_API_KEY", "").strip()

LLM_MAX_OUTPUT_TOKENS = max(128, min(8192, int(os.getenv("LLM_MAX_OUTPUT_TOKENS", "1536"))))
LLM_MAX_CONTEXT_CHARS = max(1000, min(32000, int(os.getenv("LLM_MAX_CONTEXT_CHARS", "3500"))))
LLM_TEMPERATURE = max(0.0, min(1.5, float(os.getenv("LLM_TEMPERATURE", "0.2"))))

LLM_REQUEST_TIMEOUT_SECONDS = max(5.0, float(os.getenv("LLM_REQUEST_TIMEOUT_SECONDS", "120")))
GROQ_REQUEST_TIMEOUT_SECONDS = max(3.0, float(os.getenv("GROQ_REQUEST_TIMEOUT_SECONDS", "12.0")))
GROQ_MAX_CONCURRENCY = max(1, int(os.getenv("GROQ_MAX_CONCURRENCY", "4")))
LLM_MAX_CONCURRENT_REQUESTS = max(1, int(os.getenv("LLM_MAX_CONCURRENT_REQUESTS", "2")))
LLM_MAX_QUEUE_SIZE = max(1, int(os.getenv("LLM_MAX_QUEUE_SIZE", "30")))
LLM_QUEUE_TIMEOUT_SECONDS = max(1.0, float(os.getenv("LLM_QUEUE_TIMEOUT_SECONDS", "30.0")))
LLM_CIRCUIT_FAILURE_THRESHOLD = max(1, int(os.getenv("LLM_CIRCUIT_FAILURE_THRESHOLD", "3")))
LLM_CIRCUIT_COOLDOWN_SECONDS = max(2.0, float(os.getenv("LLM_CIRCUIT_COOLDOWN_SECONDS", "30.0")))

LLM_ENABLE_FAILOVER = os.getenv("LLM_ENABLE_FAILOVER", "true").strip().lower() in ("1", "true", "yes")
LLM_ENABLE_RESPONSE_CACHE = os.getenv("LLM_ENABLE_RESPONSE_CACHE", "false").strip().lower() in ("1", "true", "yes")
LLM_ENABLE_METRICS = os.getenv("LLM_ENABLE_METRICS", "true").strip().lower() in ("1", "true", "yes")

DIAGNOSTICS_API_KEY = os.getenv("DIAGNOSTICS_API_KEY", os.getenv("ADMIN_API_KEY", "")).strip()
DIAGNOSTICS_ALLOW_LOCALHOST = os.getenv("DIAGNOSTICS_ALLOW_LOCALHOST", "true").strip().lower() in ("1", "true", "yes")

# RAG Settings
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
MAX_RETRIEVAL_DOCS = 4
EMBEDDING_MODEL = "all-MiniLM-L6-v2"


def _is_valid_http_url(url: str) -> bool:
    if not url:
        return False
    lower = url.lower()
    return lower.startswith("http://") or lower.startswith("https://")


def validate_llm_config() -> dict:
    """Validate LLM operating mode, providers, endpoints, and credential needs at startup."""
    errors = []
    warnings = []
    valid_modes = {"groq", "self_hosted", "hybrid"}
    valid_providers = {"groq", "ollama", "vllm"}

    if LLM_MODE not in valid_modes:
        errors.append(f"Invalid LLM_MODE='{LLM_MODE}'. Expected one of: groq, self_hosted, hybrid.")

    if LLM_PRIMARY_PROVIDER not in valid_providers:
        errors.append(f"Invalid LLM_PRIMARY_PROVIDER='{LLM_PRIMARY_PROVIDER}'. Expected one of: groq, ollama, vllm.")

    if LLM_SECONDARY_PROVIDER and LLM_SECONDARY_PROVIDER not in valid_providers:
        errors.append(f"Invalid LLM_SECONDARY_PROVIDER='{LLM_SECONDARY_PROVIDER}'. Expected empty or: groq, ollama, vllm.")

    if LLM_MODE == "self_hosted":
        if LLM_PRIMARY_PROVIDER == "groq" or LLM_SECONDARY_PROVIDER == "groq":
            errors.append("Incompatible configuration: LLM_MODE='self_hosted' cannot use 'groq' as primary or secondary provider.")
    elif LLM_MODE == "hybrid":
        if LLM_ENABLE_FAILOVER and not LLM_SECONDARY_PROVIDER:
            warnings.append("LLM_MODE='hybrid' with empty LLM_SECONDARY_PROVIDER has no secondary failover target.")
        if LLM_SECONDARY_PROVIDER and LLM_SECONDARY_PROVIDER == LLM_PRIMARY_PROVIDER:
            errors.append(f"Incompatible configuration: primary and secondary providers cannot both be '{LLM_PRIMARY_PROVIDER}'.")
    elif LLM_MODE == "groq":
        if not GROQ_API_KEY:
            warnings.append(
                "GROQ_API_KEY is not set in LLM_MODE='groq'. LLM-dependent responses will fall back "
                "deterministically until configured (or set LLM_MODE=self_hosted)."
            )

    if LLM_PRIMARY_PROVIDER == "groq" and LLM_MODE == "hybrid" and not GROQ_API_KEY:
        warnings.append("GROQ_API_KEY is empty while primary provider is 'groq' — hybrid mode will fail over to secondary provider.")
    if LLM_SECONDARY_PROVIDER == "groq" and LLM_MODE == "hybrid" and not GROQ_API_KEY:
        warnings.append("GROQ_API_KEY is empty while secondary provider is 'groq' — failover to Groq will be unavailable.")

    if "ollama" in (LLM_PRIMARY_PROVIDER, LLM_SECONDARY_PROVIDER) and not _is_valid_http_url(OLLAMA_BASE_URL):
        errors.append(f"Invalid OLLAMA_BASE_URL='{OLLAMA_BASE_URL}'. Must start with http:// or https://.")
    if "vllm" in (LLM_PRIMARY_PROVIDER, LLM_SECONDARY_PROVIDER) and not _is_valid_http_url(VLLM_BASE_URL):
        errors.append(f"Invalid VLLM_BASE_URL='{VLLM_BASE_URL}'. Must start with http:// or https://.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "mode": LLM_MODE,
        "primary_provider": LLM_PRIMARY_PROVIDER,
        "secondary_provider": LLM_SECONDARY_PROVIDER if LLM_MODE == "hybrid" else "",
    }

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
LIVE_WEB_MAX_PDF_BYTES = int(os.getenv("LIVE_WEB_MAX_PDF_BYTES", str(20 * 1024 * 1024)))
LIVE_WEB_MAX_TEXT_CHARS = int(os.getenv("LIVE_WEB_MAX_TEXT_CHARS", "15000"))
LIVE_WEB_CACHE_TTL_SECONDS = float(os.getenv("LIVE_WEB_CACHE_TTL_SECONDS", "300"))
LIVE_WEB_DISCOVERY_TTL_SECONDS = float(os.getenv("LIVE_WEB_DISCOVERY_TTL_SECONDS", "1800"))
LIVE_WEB_RATE_LIMIT_RPS = float(os.getenv("LIVE_WEB_RATE_LIMIT_RPS", "5.0"))
LIVE_WEB_MAX_DISCOVER_PAGES = int(os.getenv("LIVE_WEB_MAX_DISCOVER_PAGES", "220"))
LIVE_WEB_INDEX_DIR = os.getenv(
    "LIVE_WEB_INDEX_DIR",
    os.path.join(CHROMA_PERSIST_DIR, "live_web_cache"),
)
LIVE_WEB_TRUSTED_HOSTS = [
    h.strip().lower()
    for h in os.getenv(
        "LIVE_WEB_TRUSTED_HOSTS",
        "mlrit.ac.in,www.mlrit.ac.in,files.mlrit.ac.in",
    ).split(",")
    if h.strip()
]

# Website Routes
WEBSITE_ROUTES = {
    "home": "/",
    "admissions": "/admissions",
    "eligibility": "/admissions/eligibility",
    "b-category": "/admissions/b-category",
    "management-quota": "/admissions/b-category",
    "counselling": "/admissions/counselling",
    "how-to-apply": "/admissions/how-to-apply",
    "placements": "/placements",
    "placement-statistics": "/placements/statistics",
    "recruiters": "/placements/recruiters",
    "certifications": "/placements/global-certification",
    "mous": "/placements/mous",
    "contact": "https://mlrit.ac.in/contactus/",
    "fees": "/admissions/fees",
    "fee-structure": "/admissions/fees",
    "scholarships": "/admissions/scholarships",
    "cse": "/departments/cse",
    "ece": "/departments/ece",
    "eee": "/departments/eee",
    "it": "/departments/it",
    "csit": "/departments/csit",
    "hs": "/departments/hs",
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
    "timetable": "/examinations/timetable",
    "syllabus": "/examinations/syllabus",
    "regulations": "/examinations/regulations",
    "results": "/examinations/fee-results",
    "departments": "/departments/ug",
    "iqac": "/iqac",
    "naac": "/iqac/naac",
    "nba": "/iqac/nba",
    "nirf": "https://mlrit.ac.in/nirf-ranked-institution/",
    "research": "/research",
    "publications": "/research/publications",
    "sports": "/student-life/sports",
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
    "committees": "/about/internal-governance",
    "anti-ragging": "https://files.mlrit.ac.in/uploads/Committees/Anti-Ragging_Disciplinary_Committee.pdf",
    "sc-st": "https://files.mlrit.ac.in/uploads/Committees/SC-ST_Committee.pdf",
    "icc": "https://files.mlrit.ac.in/ICC_Committee.pdf",
    "women-cell": "https://files.mlrit.ac.in/uploads/Committees/Women's_Empowerment_Cell.pdf",
    "student-counsellor": "https://files.mlrit.ac.in/uploads/Committees/Student_Counsellor.pdf",
    "iic": "https://files.mlrit.ac.in/uploads/Committees/Institution_Industry_Cell.pdf",
    "rti": "https://files.mlrit.ac.in/uploads/Committees/RTI_Committee.pdf",
    "grievance": "https://mlrit.edugrievance.com/",
    "policies": "/admissions/policies",
    "citizen-charter": "/examinations/citizen-charter",
    "student-life": "/student-life/facilities",
    "instagram": "https://www.instagram.com/mlritofficial/",
    "linkedin": "https://www.linkedin.com/school/mlr-institute-of-technology/",
    "facebook": "https://www.facebook.com/Mlrit/",
    "youtube": "https://www.youtube.com/channel/UCAfZfemyTCM-965RZy6QiGA",
    "twitter": "https://x.com/mlritin",
    "x": "https://x.com/mlritin",
    "brochure": "https://files.mlrit.ac.in/uploads/Brochure26.pdf",
    "campushub": "https://campushub.mlrit.ac.in/",
    "lms": "https://lms.mlrit.ac.in/",
    "exam-portal": "https://exams.mlrinstitutions.ac.in/",
    "obe": "https://103.15.62.235/ioncudos_mlrit_tier1/",
    "naac-ssr": "https://naac.mlrit.ac.in/",
}

# College Knowledge Base
COLLEGE_INFO = {
    "name": "MLR Institute of Technology (MLRIT)",
    "eamcet_code": "MLID",
    "campus": "First / Main Campus (Dundigal, Hyderabad)",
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
