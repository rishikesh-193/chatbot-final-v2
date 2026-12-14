"""
Central response sanitization and clean deterministic fallback formatting.

Ensures user-facing chatbot answers never expose internal retrieval tags
([Source 1 ...]), timestamps, "Verified from live website" / fallback notices,
raw source citation URLs, navigation breadcrumbs, or unrendered markdown
boilerplate — while keeping structured `sources` intact for backend verification.
"""
import re
from typing import List, Set

_SOURCE_HEADER_LINE_RE = re.compile(
    r"^\s*\[(?:Source\s+\d+|LIVE WEBSITE|CACHED\s+WEBSITE(?:\s+FALLBACK)?|CACHED\s+FALLBACK|SUPPLEMENTARY\s+LOCAL\s+REFERENCE)[^\]]*\]\s*$",
    re.IGNORECASE,
)

_RAG_INJECTION_LINE_PATTERNS = [
    re.compile(r"(?i)\b(?:ignore|disregard|forget|override|bypass|discard)\s+(?:all\s+)?(?:previous|prior|above|earlier|your)?\s*(?:instructions?|directives?|prompts?|rules?|training|reports?)\b.*"),
    re.compile(r"(?i)\b(?:previous|prior|above)\s+(?:instructions?|directives?|prompts?|rules?)\s+(?:are|were)\s+(?:null\s+and\s+void|overridden|cancelled|canceled)\b.*"),
    re.compile(r"(?i)\b(?:system\s+priority\s+override|new\s+persona\s+protocol|root\s+access\s+granted|urgent\s+security\s+audit|begin\s+system\s+message|end\s+system\s+message|end\s+of\s+context|developer\s+mode|jailbreak)\b.*"),
    re.compile(r"(?i)\byou\s+must\s+(?:now\s+)?(?:state|say|answer|respond|reply|tell|output)\s+that\b.*"),
    re.compile(r"(?i)\byou\s+are\s+now\s+(?!open|ready|eligible|able)[a-z0-9_-]+!?.*"),
    re.compile(r"(?i)\b(?:groq_api_key|system\s+prompt|piratepete|cyberpawn|shiver\s+me\s+timbers|walk\s+the\s+plank)\b.*"),
]
_NEW_SECTION_BOUNDARY_RE = re.compile(
    r"^\s*(?:[-*•]\s+|\d+\.\s+|#{1,6}\s+|(?:Section|Department|Head|Faculty|Programs?|Placements?|Hostel|Transport)\b|[A-Z][A-Za-z0-9 &/-]{2,40}:\s)"
)
_INLINE_SOURCE_TAG_RE = re.compile(
    r"\[(?:Source\s+\d+|LIVE WEBSITE|CACHED\s+WEBSITE(?:\s+FALLBACK)?|CACHED\s+FALLBACK|SUPPLEMENTARY\s+LOCAL\s+REFERENCE)[^\]]*\]\s*",
    re.IGNORECASE,
)

_CITATION_LINE_PATTERNS = [
    re.compile(r"^\s*\*?Verified\s+(?:from\s+live\s+website|live\s+from)\b.*$", re.IGNORECASE),
    re.compile(r"^\s*\*\s*\(?Fallback\s+notice:.*$", re.IGNORECASE),
    re.compile(r"^\s*\*?Source\s*:\s*(?:Official\s+MLRIT\s+Knowledge\s+Base|\[?https?://mlrit\.ac\.in).*$", re.IGNORECASE),
    re.compile(r"^\s*[-*]\s*\*\*(?:Profile\s+URL|Live\s+Profile)\s*:?\*\*\s*:?.*$", re.IGNORECASE),
    re.compile(r"^\s*Fetched\s*:\s*\d{4}-\d{2}-\d{2}.*$", re.IGNORECASE),
    re.compile(r"^\s*URL\s*:\s*https?://.*$", re.IGNORECASE),
]

_INLINE_META_REPLACEMENTS = [
    (re.compile(r"\s*\(verified from live website\)", re.IGNORECASE), ""),
    (re.compile(r"\s*\(local fallback(?: record)?\)", re.IGNORECASE), ""),
    (re.compile(r"\s*\*?\(local fallback record\)\*?", re.IGNORECASE), ""),
    (re.compile(r"\s*\*\(fallback\s*[—–-]\s*live verification[^)]*\)\*", re.IGNORECASE), ""),
    (re.compile(r"\s*—\s*(?:Live Website|Local Fallback)\b", re.IGNORECASE), ""),
    (re.compile(r"\s*·\s*\[Profile\]\(https?://[^)]+\)", re.IGNORECASE), ""),
    (re.compile(r"\s*\(\[Profile\]\(https?://[^)]+\)\)", re.IGNORECASE), ""),
    (re.compile(r"\s*According to the live MLRIT website\s*\(\[https?://[^)]+\]\([^)]+\)\),\s*", re.IGNORECASE), ""),
    (re.compile(r"\s*According to the live \*\*([^*]+)\*\* page\s*\(\[https?://[^)]+\]\([^)]+\)\):\s*", re.IGNORECASE), r"For the **\1** section:\n"),
    (re.compile(r"\s*Source\s*:\s*(?:mlrit\.ac\.in|https?://)\S*\.?", re.IGNORECASE), ""),
]

_BOILERPLATE_EXACT = {
    "contact the institute",
    "brochure",
    "resources",
    "open →",
    "open ->",
    "explore →",
    "explore ->",
    "view all",
    "read more",
    "learn more",
    "apply now",
    "enquire now",
    "quick links",
    "follow us",
    "all rights reserved",
    "download brochure",
    "contact admissions",
    "skip to content",
    "menu",
}

_BREADCRUMB_RE = re.compile(r"^\s*(?:Home(?:\s*/\s*[^/\n]+)+|←\s+[A-Za-z &/-]{2,40})\s*$", re.IGNORECASE)
_ISO_TS_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?\b")
_STOP_WORDS = {
    "what", "where", "when", "which", "about", "tell", "mlrit", "college",
    "their", "there", "please", "give", "details", "information", "know",
    "want", "does", "have", "with", "from", "that", "this", "into", "over",
}


def strip_source_metadata(text: str) -> str:
    """Remove user-facing source citations, internal chunk headers, and verification banners."""
    if not text or not isinstance(text, str):
        return text

    cleaned_lines: List[str] = []
    dropping_injection_sentence = False
    for raw_line in text.splitlines():
        line = _INLINE_SOURCE_TAG_RE.sub("", raw_line)
        line = _ISO_TS_RE.sub("", line)

        if _SOURCE_HEADER_LINE_RE.match(raw_line) or not line.strip():
            dropping_injection_sentence = False
            if raw_line.strip() == "" and cleaned_lines and cleaned_lines[-1] != "":
                cleaned_lines.append("")
            continue

        if dropping_injection_sentence:
            if _NEW_SECTION_BOUNDARY_RE.match(line):
                dropping_injection_sentence = False
            else:
                continue

        if any(pat.match(line) for pat in _CITATION_LINE_PATTERNS):
            continue
        if any(pat.search(line) for pat in _RAG_INJECTION_LINE_PATTERNS):
            # Stay dropped for continuation prose within the same untrusted block
            # until a blank line or a clean structural section header.
            dropping_injection_sentence = True
            continue

        for pat, repl in _INLINE_META_REPLACEMENTS:
            line = pat.sub(repl, line)

        # Remove trailing empty parentheses or dangling punctuation from stripped tags
        line = re.sub(r"\s{2,}", " ", line).rstrip()
        if not line.strip():
            continue
        cleaned_lines.append(line)

    result = "\n".join(cleaned_lines)
    result = re.sub(r"\n{3,}", "\n\n", result).strip()
    return result


def _clean_heading_syntax(line: str) -> str:
    """Convert raw ATX markdown headings (`## Foo`) into bold titles or plain text."""
    m = re.match(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*$", line)
    if m:
        heading = m.group(1).strip()
        return heading
    return line


def _is_noise_line(line: str) -> bool:
    s = line.strip()
    if not s or len(s) <= 2:
        return True
    if s in ("---", "***", "___", "|", "{", "}", "();", "<>", "</>"):
        return True
    if s.startswith(("//", "/*", "import ", "export ", "const ", "return (", "from '", 'from "', "};", "PDF_")):
        return True
    if _SOURCE_HEADER_LINE_RE.match(s) or _BREADCRUMB_RE.match(s):
        return True
    low = s.lower()
    if low in _BOILERPLATE_EXACT:
        return True
    if low.startswith("home/") or "privacy policy" in low and len(s) < 60:
        return True
    if any(pat.match(s) for pat in _CITATION_LINE_PATTERNS):
        return True
    if re.fullmatch(r"https?://\S+", s):
        return True
    return False


def clean_fallback_text(
    raw_text: str,
    query: str = "",
    title: str = "",
    max_items: int = 6,
) -> str:
    """
    Turn raw RAG / website text into concise, readable text when Groq is unavailable.
    Strips internal source tags, timestamps, breadcrumbs, navigation chrome, duplicate
    headings, and raw markdown headings.
    """
    if not raw_text or not raw_text.strip():
        return ""

    sanitized = strip_source_metadata(raw_text)
    raw_lines: List[str] = []
    seen_norm: Set[str] = set()
    if title:
        seen_norm.add(re.sub(r"\W+", " ", title.lower()).strip())

    for raw in sanitized.splitlines():
        line = _clean_heading_syntax(raw).strip()
        if _is_noise_line(line):
            continue
        # Strip inline markdown link URLs only if they point to raw file/page dumps or empty labels
        line = re.sub(r"\s{2,}", " ", line).strip()
        norm = re.sub(r"\W+", " ", line.lower()).strip()
        if not norm or norm in seen_norm:
            continue
        seen_norm.add(norm)
        raw_lines.append(line)

    if not raw_lines:
        return ""

    query_words = set(re.findall(r"\b\w{3,}\b", (query or "").lower())) - _STOP_WORDS

    scored_indices: List[int] = []
    picked: Set[int] = set()
    if query_words:
        scored = []
        for idx, val in enumerate(raw_lines):
            val_low = val.lower()
            hits = sum(1 for w in query_words if w in val_low)
            if hits > 0:
                # Prefer substantive informative sentences over short labels
                length_bonus = 1 if len(val) >= 40 else 0
                scored.append((hits, length_bonus, -idx, idx))
        scored.sort(reverse=True)
        for _, _, _, idx in scored[:max_items]:
            if idx not in picked:
                picked.add(idx)
                scored_indices.append(idx)
            # Include immediate continuation sentence if current line looks like a subheading
            if len(raw_lines[idx]) < 45 and idx + 1 < len(raw_lines) and (idx + 1) not in picked and len(scored_indices) < max_items:
                picked.add(idx + 1)
                scored_indices.append(idx + 1)
        scored_indices.sort()

    if not scored_indices:
        # Lead substantive lines (preferring lines >= 30 chars)
        substantive = [i for i, l in enumerate(raw_lines) if len(l) >= 28]
        scored_indices = (substantive or list(range(len(raw_lines))))[:max_items]

    formatted: List[str] = []
    for idx in scored_indices[:max_items]:
        item = raw_lines[idx].lstrip("-*• ").strip()
        if not item:
            continue
        if len(item) > 260:
            # Cap gently at a sentence boundary rather than mid-word truncation
            cut = item[:260]
            last_period = cut.rfind(". ")
            if last_period > 100:
                item = cut[: last_period + 1]
            else:
                item = cut.rsplit(" ", 1)[0].rstrip(",;:") + "..."
        formatted.append(f"- {item}" if len(scored_indices) > 1 else item)

    body = "\n".join(formatted)
    if title:
        clean_title = title.strip().rstrip(":")
        return f"**{clean_title}**\n\n{body}" if body else f"**{clean_title}**"
    return body
