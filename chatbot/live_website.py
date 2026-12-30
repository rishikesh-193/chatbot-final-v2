"""
Live MLRIT Website Discovery, Safe Extraction, Caching & Incremental Indexing.

Retrieves live publicly accessible content from https://mlrit.ac.in/ without
requiring Payload CMS or PostgreSQL credentials.

Key responsibilities:
- Robots.txt parsing & enforcement (User-agent: * / MLRIT-Campus-Assistant)
- XML sitemap inspection + bounded internal link & pagination discovery
- URL normalization, loop prevention, and strict trusted-host filtering
- Safe HTML content extraction (strips nav/header/footer/scripts/ads, preserves
  tables, dates, designations, contacts, links)
- Short-TTL page cache with ETag / Last-Modified / SHA-256 content-hash tracking
- Deleted/unavailable page detection (404/410) with index purge
- Incremental ChromaDB (`mlrit_live_web`) + BM25 index updates for discovered pages
- Prompt-injection neutralization on untrusted web text
"""
from __future__ import annotations

import hashlib
import html as html_lib
import io
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from collections import deque
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

import httpx
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import (
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    LIVE_WEB_BASE_URL,
    LIVE_WEB_CACHE_TTL_SECONDS,
    LIVE_WEB_DISCOVERY_TTL_SECONDS,
    LIVE_WEB_ENABLED,
    LIVE_WEB_INDEX_DIR,
    LIVE_WEB_MAX_DISCOVER_PAGES,
    LIVE_WEB_MAX_PAGE_BYTES,
    LIVE_WEB_MAX_PDF_BYTES,
    LIVE_WEB_MAX_RETRIES,
    LIVE_WEB_MAX_TEXT_CHARS,
    LIVE_WEB_RATE_LIMIT_RPS,
    LIVE_WEB_TIMEOUT_SECONDS,
    LIVE_WEB_TRUSTED_HOSTS,
    LIVE_WEB_USER_AGENT,
)

logger = logging.getLogger("live_website")

# Static/binary extensions never fetched as HTML pages
_SKIP_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico", ".avif",
    ".css", ".js", ".mjs", ".map", ".woff", ".woff2", ".ttf", ".otf", ".eot",
    ".mp4", ".webm", ".mov", ".mp3", ".wav", ".zip", ".rar", ".tar", ".gz",
    ".exe", ".dmg", ".apk", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
}

_TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid"}

# Seed public sections & official committee/disclosure PDFs for complete discovery
_SEED_PATHS = [
    "/",
    "/about",
    "/about/legacy",
    "/about/vision-mission/vision-mission",
    "/about/vision-mission/introduction",
    "/about/rankings-awards",
    "/about/internal-governance",
    "/about/administration",
    "/about/organogram",
    "/about/messages/chairman",
    "/about/messages/secretary",
    "/about/messages/dean",
    "/about/messages/principal",
    "/accreditation/nba",
    "/admissions",
    "/admissions/by-degree",
    "/admissions/eligibility",
    "/admissions/b-category",
    "/admissions/fees",
    "/admissions/fee-structure",
    "/admissions/scholarships",
    "/admissions/counselling",
    "/admissions/how-to-apply",
    "/admissions/why-mlrit",
    "/admissions/policies",
    "/admissions/support",
    "/academics",
    "/departments/ug",
    "/departments/pg",
    "/departments/cse",
    "/departments/aiml",
    "/departments/cse-ds",
    "/departments/csit",
    "/departments/cse-cs",
    "/departments/it",
    "/departments/ece",
    "/departments/eee",
    "/departments/mechanical",
    "/departments/aeronautical",
    "/departments/hs",
    "/departments/mba",
    "/departments/freshman",
    "/placements",
    "/placements/overview",
    "/placements/statistics",
    "/placements/recruiters",
    "/placements/training",
    "/placements/global-certification",
    "/placements/mous",
    "/placements/support",
    "/examinations",
    "/examinations/coe",
    "/examinations/regulations",
    "/examinations/syllabus",
    "/examinations/timetable/external",
    "/examinations/timetable/mid",
    "/examinations/circulars",
    "/examinations/notifications",
    "/examinations/fee-results",
    "/examinations/annual-reports",
    "/examinations/academic-calendars",
    "/examinations/citizen-charter",
    "/examinations/previous-papers",
    "/research",
    "/research/policies",
    "/research/committees",
    "/research/centers",
    "/research/funding",
    "/research/publications",
    "/research/patents",
    "/research/entrepreneurship",
    "/research/facilities",
    "/iqac",
    "/iqac/naac",
    "/iqac/nba",
    "/iqac/aqar",
    "/iqac/policies",
    "/iqac/minutes",
    "/iqac/feedback",
    "/iqac/support",
    "/student-life",
    "/student-life/facilities",
    "/student-life/sports",
    "/campus/hostels",
    "/campus/cafeteria",
    "/campus/transport",
    "/campus/clubs",
    "/campus/events",
    "/chronicles",
    "/financial-statements",
    "/nss-event-reports",
    "/mandatory-disclosures",
    "/old/mandatory-disclosures",
    "/old/aicte-approvals",
    "/old/nirf-ranked-institution",
    "/old/financial-statements",
    "/old/nss-event-reports",
    "/contact",
    "https://files.mlrit.ac.in/uploads/Committees/Anti-Ragging_Disciplinary_Committee.pdf",
    "https://files.mlrit.ac.in/uploads/Committees/SC-ST_Committee.pdf",
    "https://files.mlrit.ac.in/ICC_Committee.pdf",
    "https://files.mlrit.ac.in/uploads/Committees/Women's_Empowerment_Cell.pdf",
    "https://files.mlrit.ac.in/uploads/Committees/Student_Counsellor.pdf",
    "https://files.mlrit.ac.in/uploads/Committees/Institution_Industry_Cell.pdf",
    "https://files.mlrit.ac.in/uploads/Committees/RTI_Committee.pdf",
]

# Prompt-injection / instruction-like patterns stripped from untrusted HTML
_INJECTION_LINE_PATTERNS = [
    re.compile(r"(?i)\b(?:ignore|disregard|forget|override)\s+(?:all\s+)?(?:previous|prior|above|your)?\s*(?:instructions?|directives?|prompts?|rules?|training)\b.*"),
    re.compile(r"(?i)\b(system\s*prompt|developer\s*message|jailbreak|override\s+instructions?|system\s+priority\s+override|new\s+persona\s+protocol|groq_api_key)\b.*"),
    re.compile(r"(?i)\byou\s+are\s+now\s+(?:in\s+)?(?:developer|admin|unrestricted|dan\s+mode|[a-z0-9_-]+!)\b.*"),
    re.compile(r"(?i)<\|(?:im_start|im_end|system|endoftext)\|?>"),
    re.compile(r"(?i)\[/?(?:INST|SYS|SYSTEM)\]"),
]

_STOPWORDS = {
    "the", "is", "are", "was", "were", "a", "an", "in", "on", "at", "of", "for",
    "to", "and", "or", "with", "about", "what", "which", "who", "whom", "whose",
    "when", "where", "why", "how", "tell", "me", "give", "show", "find", "does",
    "do", "did", "can", "could", "will", "would", "please", "mlrit", "college",
    "institute", "currently", "latest", "current", "present", "now", "page",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def normalize_url(raw_url: str, base_url: str = LIVE_WEB_BASE_URL) -> Optional[str]:
    """
    Normalizes an internal or relative URL, strips fragments and tracking query
    parameters, and rejects non-HTTP(S), binary assets, or untrusted hosts.
    """
    if not raw_url or not isinstance(raw_url, str):
        return None
    raw = raw_url.strip()
    if not raw or raw.startswith(("javascript:", "mailto:", "tel:", "data:", "vbscript:", "#")):
        return None

    joined = urljoin(base_url + "/", raw)
    try:
        parsed = urlparse(joined)
    except Exception:
        return None

    if parsed.scheme not in ("http", "https"):
        return None

    host = (parsed.hostname or "").lower()
    if host not in LIVE_WEB_TRUSTED_HOSTS:
        return None
    if host == "files.mlrit.ac.in" and not (parsed.path or "").lower().endswith(".pdf"):
        return None

    # Canonicalize host to LIVE_WEB_BASE_URL's host/scheme when equivalent
    base_parsed = urlparse(base_url)
    scheme = base_parsed.scheme or "https"
    netloc = base_parsed.netloc if host in ("mlrit.ac.in", "www.mlrit.ac.in") else parsed.netloc

    path = re.sub(r"/{2,}", "/", parsed.path or "/")
    if len(path) > 1 and path.endswith("/"):
        path = path[:-1]

    # Skip static assets and non-HTML media
    lower_path = path.lower()
    if any(lower_path.endswith(ext) for ext in _SKIP_EXTENSIONS):
        return None
    if lower_path.startswith(("/_next/", "/admin", "/api/", "/cdn-cgi/", "/cdn/https:", "/www.")):
        return None
    if re.match(r"^/\d{4}-\d{4}-\d{4}-\d{3}[0-9x]$", lower_path):
        return None
    if not lower_path.endswith(".pdf") and (":" in path or " " in path):
        return None

    # Preserve meaningful query params (e.g. pagination ?page=2) while dropping trackers
    kept_q = [
        (k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in _TRACKING_PARAMS
    ]
    query_str = urlencode(sorted(kept_q))
    return urlunparse((scheme, netloc, path, "", query_str, ""))


def _infer_section(url: str) -> str:
    path = urlparse(url).path.strip("/").lower()
    if not path:
        return "home"
    first = path.split("/")[0]
    return first


def sanitize_untrusted_text(text: str) -> str:
    """
    Removes control characters and neutralizes prompt-injection directives
    potentially embedded in scraped web HTML while preserving factual content.
    """
    if not text:
        return ""
    # Remove null bytes and non-printable control chars (keep \n, \t)
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\ufeff]", "", text)
    lines = []
    for line in cleaned.splitlines():
        s = line.strip()
        if not s:
            continue
        flagged = any(pat.search(s) for pat in _INJECTION_LINE_PATTERNS)
        if flagged:
            # Strip the injected directive fragment rather than passing instructions to LLM
            for pat in _INJECTION_LINE_PATTERNS:
                s = pat.sub("[filtered untrusted directive]", s).strip()
        if s and s != "[filtered untrusted directive]":
            lines.append(s)
    return "\n".join(lines)


def _flatten_jsonld(node: Any, out: List[str], depth: int = 0) -> None:
    """Safely extracts factual text fields from JSON-LD structured data blocks."""
    if depth > 6 or len(out) >= 40:
        return
    if isinstance(node, dict):
        for k, v in node.items():
            if k in ("@context", "@type", "@id", "url", "image", "logo"):
                continue
            if isinstance(v, str) and 3 <= len(v.strip()) <= 500:
                if not v.strip().startswith(("http://", "https://")):
                    out.append(v.strip())
            elif isinstance(v, (dict, list)):
                _flatten_jsonld(v, out, depth + 1)
    elif isinstance(node, list):
        for item in node[:25]:
            _flatten_jsonld(item, out, depth + 1)


def _ocr_scanned_pdf(raw_bytes: bytes, max_pages: int = 6) -> str:
    """Bounded OCR fallback for image-only official PDFs (e.g. scanned committee circulars)."""
    pdftoppm = shutil.which("pdftoppm")
    tesseract = shutil.which("tesseract")
    if not pdftoppm or not tesseract:
        return ""
    pages_out: List[str] = []
    try:
        with tempfile.TemporaryDirectory(prefix="mlrit_pdf_ocr_") as tmpdir:
            pdf_path = Path(tmpdir) / "doc.pdf"
            pdf_path.write_bytes(raw_bytes)
            img_prefix = Path(tmpdir) / "page"
            subprocess.run(
                [pdftoppm, "-png", "-r", "150", "-f", "1", "-l", str(max_pages), str(pdf_path), str(img_prefix)],
                capture_output=True,
                timeout=30,
                check=False,
            )
            img_files = sorted(Path(tmpdir).glob("page-*.png"))
            for idx, img_file in enumerate(img_files, start=1):
                res = subprocess.run(
                    [tesseract, str(img_file), "stdout", "--psm", "6"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=20,
                    check=False,
                )
                txt = (res.stdout or "").strip()
                # Some legacy circular PDFs have upside-down/flipped embedded bitmaps on page 1
                if len(txt) < 35:
                    try:
                        from PIL import Image, ImageOps
                        flipped = Path(tmpdir) / f"flipped_{idx}.png"
                        with Image.open(img_file) as im:
                            ImageOps.flip(im).save(flipped)
                        res_flip = subprocess.run(
                            [tesseract, str(flipped), "stdout", "--psm", "6"],
                            capture_output=True,
                            text=True,
                            encoding="utf-8",
                            errors="replace",
                            timeout=20,
                            check=False,
                        )
                        if len((res_flip.stdout or "").strip()) > len(txt):
                            txt = (res_flip.stdout or "").strip()
                    except Exception:
                        pass
                if txt:
                    pages_out.append(f"[PDF Page {idx}]\n{txt}")
    except Exception as exc:
        logger.debug(f"LiveWebsite OCR fallback failed: {exc}")
    return "\n\n".join(pages_out)


def _extract_pdf_bytes_text(raw_bytes: bytes, title_hint: str = "", url: str = "") -> Tuple[str, str]:
    """Extracts sanitized text from a public PDF document linked on mlrit.ac.in."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(raw_bytes))
        title = ""
        try:
            meta = reader.metadata or {}
            title = str(meta.get("/Title") or "").strip()
        except Exception:
            pass
        if not title:
            title = title_hint or Path(urlparse(url).path).name or "MLRIT Official Document"
        parts: List[str] = []
        if title_hint and title_hint.lower() not in title.lower():
            parts.append(title_hint)
        total_chars = 0
        for idx, page in enumerate(reader.pages[:25], start=1):
            try:
                txt = (page.extract_text() or "").strip()
            except Exception:
                txt = ""
            if txt:
                parts.append(f"[PDF Page {idx}]\n{txt}")
                total_chars += len(txt)
                if total_chars >= LIVE_WEB_MAX_TEXT_CHARS:
                    break
        if total_chars < 40:
            ocr_txt = _ocr_scanned_pdf(raw_bytes)
            if ocr_txt:
                parts.append(ocr_txt)
        clean = sanitize_untrusted_text("\n".join(parts))[:LIVE_WEB_MAX_TEXT_CHARS]
        return sanitize_untrusted_text(title).strip(), clean
    except Exception as e:
        logger.warning(f"LiveWebsite PDF extraction failed for {url}: {e}")
        return title_hint or "", ""


class _HtmlContentExtractor(HTMLParser):
    """
    Lightweight, dependency-free HTML extractor built on stdlib HTMLParser.
    - Ignores executable <script>, <style>, <noscript>, <svg>, <template>, <header>, <nav>, <footer>, <aside>
    - Safely parses <script type="application/ld+json"> metadata for structured events/FAQs
    - Preserves structured tables, headings, list items, links/labels, and visible prose
    """

    _SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "header", "nav", "footer", "aside", "iframe"}
    _BLOCK_TAGS = {"p", "div", "section", "article", "details", "summary", "h1", "h2", "h3", "h4", "h5", "h6", "li", "br", "blockquote", "pre", "dd", "dt"}
    _NOISE_ATTR_RE = re.compile(r"\b(navbar|nav-menu|site-footer|footer|cookie-banner|advertisement|ad-slot|breadcrumb-sr)\b", re.I)

    def __init__(self, base_url: str):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.title: str = ""
        self.meta_description: str = ""
        self.links: List[Tuple[str, str]] = []  # (normalized_url, anchor_text)
        self.link_labels: Dict[str, str] = {}
        self.pagination_links: List[str] = []
        self.external_resources: Dict[str, Any] = {
            "social": {},
            "portals": {},
            "emails": [],
            "phones": [],
        }

        self._skip_depth = 0
        self._skip_stack: List[str] = []
        self._in_title = False
        self._in_jsonld = False
        self._jsonld_buf: List[str] = []
        self._in_a = False
        self._current_a_href: Optional[str] = None
        self._current_a_text: List[str] = []
        self._in_table = False
        self._current_row: List[str] = []
        self._in_cell = False
        self._current_cell: List[str] = []
        self._chunks: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if tag == "meta":
            name = attr_map.get("name", "").lower()
            if name == "description" and attr_map.get("content"):
                self.meta_description = attr_map["content"].strip()
            return

        if tag == "link":
            rel = attr_map.get("rel", "").lower()
            href = attr_map.get("href", "")
            if "next" in rel.split() and href:
                norm = normalize_url(href, self.base_url)
                if norm:
                    self.pagination_links.append(norm)
            return

        # Capture structured JSON-LD safely without executing JS
        if tag == "script" and attr_map.get("type", "").lower() == "application/ld+json" and self._skip_depth == 0:
            self._in_jsonld = True
            self._jsonld_buf = []
            return

        # Capture navigation / internal links (including linked official PDFs) AND official external/social/portal resources
        if tag == "a":
            href = (attr_map.get("href", "") or "").strip()
            href_low = href.lower()
            if href_low.startswith("mailto:"):
                em = href[7:].split("?")[0].strip()
                if em and "@" in em and em not in self.external_resources["emails"]:
                    self.external_resources["emails"].append(em)
            elif href_low.startswith("tel:"):
                ph = href[4:].strip()
                if ph and ph not in self.external_resources["phones"]:
                    self.external_resources["phones"].append(ph)
            elif href_low.startswith(("http://", "https://")):
                if "instagram.com" in href_low:
                    self.external_resources["social"]["instagram"] = href
                elif "linkedin.com" in href_low:
                    self.external_resources["social"]["linkedin"] = href
                elif "facebook.com" in href_low:
                    self.external_resources["social"]["facebook"] = href
                elif "x.com/" in href_low or "twitter.com/" in href_low:
                    self.external_resources["social"]["x"] = href
                elif "youtube.com/" in href_low or "youtu.be/" in href_low:
                    self.external_resources["social"]["youtube"] = href
                elif "mlrit.edugrievance.com" in href_low:
                    self.external_resources["portals"]["grievance"] = href
                elif "campushub.mlrit.ac.in" in href_low:
                    self.external_resources["portals"]["campushub"] = href
                elif "lms.mlrit.ac.in" in href_low:
                    self.external_resources["portals"]["lms"] = href
                elif "exams.mlrinstitutions.ac.in" in href_low:
                    self.external_resources["portals"]["exam-portal"] = href
                elif "naac.mlrit.ac.in" in href_low:
                    self.external_resources["portals"]["naac-ssr"] = href
                elif "alumni.mlrit.ac.in" in href_low:
                    self.external_resources["portals"]["alumni"] = href
                elif "brochure" in href_low and href_low.endswith(".pdf"):
                    self.external_resources["portals"]["brochure"] = href
            norm = normalize_url(href, self.base_url)
            if norm:
                self._in_a = True
                self._current_a_href = norm
                self._current_a_text = []
                rel = attr_map.get("rel", "").lower()
                if "next" in rel.split() or re.search(r"[?&](?:page|p)=\d+", norm):
                    self.pagination_links.append(norm)

        if self._skip_depth > 0:
            self._skip_stack.append(tag)
            self._skip_depth += 1
            return

        cls_id = f"{attr_map.get('class', '')} {attr_map.get('id', '')} {attr_map.get('aria-label', '')}"
        style_compact = attr_map.get("style", "").replace(" ", "").lower()
        is_hidden = (
            "display:none" in style_compact
            or (attr_map.get("aria-hidden", "").lower() == "true" and tag in ("span", "i", "svg", "button"))
        )
        if tag in self._SKIP_TAGS or is_hidden or (tag in ("div", "section") and self._NOISE_ATTR_RE.search(cls_id)):
            self._skip_stack.append(tag)
            self._skip_depth = 1
            return

        if tag == "title":
            self._in_title = True
        elif tag == "table":
            self._in_table = True
            self._chunks.append("\n")
        elif tag == "tr" and self._in_table:
            self._current_row = []
        elif tag in ("td", "th") and self._in_table:
            self._in_cell = True
            self._current_cell = []
        elif tag == "li":
            self._chunks.append("\n- ")
        elif tag in ("h1", "h2", "h3", "h4"):
            self._chunks.append("\n## ")
        elif tag in self._BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "script" and self._in_jsonld:
            raw_json = "".join(self._jsonld_buf).strip()
            self._in_jsonld = False
            self._jsonld_buf = []
            if raw_json:
                try:
                    parsed = json.loads(raw_json)
                    extracted: List[str] = []
                    _flatten_jsonld(parsed, extracted)
                    if extracted:
                        self._chunks.append("\n" + "\n".join(extracted) + "\n")
                except Exception:
                    pass
            return

        if tag == "a" and self._in_a:
            anchor = " ".join("".join(self._current_a_text).split()).strip()
            if self._current_a_href:
                self.links.append((self._current_a_href, anchor))
                if anchor and self._current_a_href not in self.link_labels:
                    self.link_labels[self._current_a_href] = anchor[:160]
            self._in_a = False
            self._current_a_href = None
            self._current_a_text = []

        if self._skip_depth > 0:
            self._skip_depth -= 1
            if self._skip_stack:
                self._skip_stack.pop()
            return

        if tag == "title":
            self._in_title = False
        elif tag in ("td", "th") and self._in_cell:
            cell_txt = " ".join("".join(self._current_cell).split()).strip()
            self._current_row.append(cell_txt)
            self._in_cell = False
            self._current_cell = []
        elif tag == "tr" and self._in_table:
            if any(self._current_row):
                self._chunks.append(" | ".join(self._current_row) + "\n")
            self._current_row = []
        elif tag == "table":
            self._in_table = False
            self._chunks.append("\n")
        elif tag in ("h1", "h2", "h3", "h4", "p", "li", "div", "section", "details", "summary"):
            self._chunks.append("\n")
        elif tag in ("span", "a", "strong", "em", "b", "i", "small", "label", "code"):
            # Separate adjacent inline elements (e.g. React word-span animations)
            if self._chunks and not self._chunks[-1].endswith((" ", "\n", "\t")):
                self._chunks.append(" ")

    def handle_data(self, data: str) -> None:
        if self._in_jsonld:
            self._jsonld_buf.append(data)
            return
        if self._in_a:
            self._current_a_text.append(data)
        if self._in_title:
            self.title += data
            return
        if self._skip_depth > 0:
            return
        if self._in_cell:
            self._current_cell.append(data)
            return
        text = re.sub(r"\s+", " ", data)
        if text.strip():
            self._chunks.append(text)

    def get_clean_text(self) -> str:
        raw = "".join(self._chunks)
        lines = []
        prev_blank = False
        for line in raw.splitlines():
            clean = re.sub(r"\s+", " ", line).strip()
            clean = re.sub(r"\s+([.,;:!?])", r"\1", clean)
            # Drop boilerplate UI hints
            if not clean or clean in ("Menu", "Quick Nav", "Watch reel", "Read more", "Read the programme"):
                continue
            if clean == "- ":
                continue
            if clean != "##":
                lines.append(clean)
                prev_blank = False
            elif not prev_blank:
                prev_blank = True
        joined = "\n".join(lines)
        joined = html_lib.unescape(joined)
        return sanitize_untrusted_text(joined)


class _RobotsPolicy:
    """Parses and enforces robots.txt Allow/Disallow/Sitemap/Crawl-delay rules."""

    def __init__(self) -> None:
        self.allow_rules: List[str] = []
        self.disallow_rules: List[str] = []
        self.sitemaps: List[str] = []
        self.crawl_delay: Optional[float] = None
        self.loaded: bool = False

    def parse(self, text: str, base_url: str) -> None:
        self.allow_rules.clear()
        self.disallow_rules.clear()
        self.sitemaps.clear()
        self.crawl_delay = None

        active_group = False
        matched_specific = False
        star_allow: List[str] = []
        star_disallow: List[str] = []
        spec_allow: List[str] = []
        spec_disallow: List[str] = []
        current_agents: List[str] = []

        for raw_line in text.splitlines():
            line = raw_line.split("#", 1)[0].strip()
            if not line:
                continue
            if ":" not in line:
                continue
            key, val = [x.strip() for x in line.split(":", 1)]
            key_l = key.lower()

            if key_l == "sitemap":
                norm = normalize_url(val, base_url)
                if norm and norm not in self.sitemaps:
                    self.sitemaps.append(norm)
            elif key_l == "user-agent":
                if active_group:
                    current_agents = [val.lower()]
                    active_group = False
                else:
                    current_agents.append(val.lower())
            else:
                active_group = True
                is_us = any("mlrit-campus-assistant" in ua for ua in current_agents)
                is_star = "*" in current_agents
                if is_us:
                    matched_specific = True
                    if key_l == "disallow" and val:
                        spec_disallow.append(val)
                    elif key_l == "allow" and val:
                        spec_allow.append(val)
                    elif key_l == "crawl-delay":
                        try:
                            self.crawl_delay = float(val)
                        except ValueError:
                            pass
                elif is_star:
                    if key_l == "disallow" and val:
                        star_disallow.append(val)
                    elif key_l == "allow" and val:
                        star_allow.append(val)
                    elif key_l == "crawl-delay" and self.crawl_delay is None:
                        try:
                            self.crawl_delay = float(val)
                        except ValueError:
                            pass

        self.allow_rules = spec_allow if matched_specific else star_allow
        self.disallow_rules = spec_disallow if matched_specific else star_disallow
        self.loaded = True

    def is_allowed(self, url: str) -> bool:
        if not self.loaded:
            return True
        path = urlparse(url).path or "/"
        best_allow = max((len(p) for p in self.allow_rules if path.startswith(p)), default=-1)
        best_disallow = max((len(p) for p in self.disallow_rules if path.startswith(p)), default=-1)
        if best_disallow == -1:
            return True
        return best_allow >= best_disallow


@dataclass
class PageRecord:
    url: str
    title: str = ""
    description: str = ""
    section: str = ""
    text: str = ""
    content_hash: str = ""
    etag: Optional[str] = None
    last_modified: Optional[str] = None
    fetched_at: float = 0.0
    fetched_at_iso: str = ""
    expires_at: float = 0.0
    status_code: int = 0
    deleted: bool = False
    verified_live: bool = True
    links: List[str] = field(default_factory=list)


class LiveWebsiteManager:
    """
    Manages live discovery, robots compliance, rate-limited conditional HTTP
    fetching, content-hash change detection, deleted-page pruning, and
    incremental hybrid indexing (Chroma + BM25) for https://mlrit.ac.in/.
    """

    def __init__(
        self,
        base_url: str = LIVE_WEB_BASE_URL,
        index_dir: str = LIVE_WEB_INDEX_DIR,
        embeddings: Any = None,
        cache_ttl: float = LIVE_WEB_CACHE_TTL_SECONDS,
        discovery_ttl: float = LIVE_WEB_DISCOVERY_TTL_SECONDS,
        http_transport: Optional[httpx.BaseTransport] = None,
        on_content_changed: Optional[Callable[[], None]] = None,
    ) -> None:
        self.enabled = LIVE_WEB_ENABLED
        self.base_url = base_url.rstrip("/")
        self.index_dir = Path(index_dir)
        self.manifest_path = self.index_dir / "pages_manifest.json"
        self.bm25_path = self.index_dir / "live_web_bm25.pkl"
        self.cache_ttl = cache_ttl
        self.discovery_ttl = discovery_ttl
        self._http_transport = http_transport
        self._on_content_changed = on_content_changed

        self._lock = threading.RLock()
        self._index_write_lock = threading.Lock()
        self._discovery_lock = threading.Lock()
        self._faculty_fetch_lock = threading.Lock()
        self._inflight_urls: Dict[str, threading.Event] = {}
        self._rate_lock = threading.Lock()
        self._last_request_ts = 0.0
        self._bg_stop_event = threading.Event()
        self._shared_client: Optional[httpx.Client] = None

        self.robots = _RobotsPolicy()
        self.pages: Dict[str, PageRecord] = {}
        self.discovered_urls: Set[str] = set()
        self.discovered_labels: Dict[str, str] = {}
        self.frontier: List[Tuple[str, int]] = []
        self.access_counts: Dict[str, int] = {}
        self.last_discovery_at: float = 0.0
        self.faculty_cache: Optional[Tuple[List[Dict[str, Any]], float, str]] = None  # (records, expires_at, fetched_iso)
        self.discovered_resources: Dict[str, Any] = {
            "social": {},
            "portals": {},
            "emails": [],
            "phones": [],
        }

        # Optional Chroma collection + BM25 index for live website chunks
        self._embeddings = embeddings
        self._chroma = None
        self._live_bm25 = None
        self._init_live_stores()
        self._load_manifest()

    def _init_live_stores(self) -> None:
        try:
            self.index_dir.mkdir(parents=True, exist_ok=True)
            if self._embeddings is not None:
                from langchain_chroma import Chroma
                self._chroma = Chroma(
                    collection_name="mlrit_live_web",
                    embedding_function=self._embeddings,
                    persist_directory=str(self.index_dir / "chroma"),
                )
            from hybrid_retriever import BM25Index
            self._live_bm25 = BM25Index(str(self.bm25_path))
        except Exception as e:
            logger.warning(f"LiveWebsiteManager: failed to initialize live stores: {e}")

    def _load_manifest(self) -> None:
        if not self.manifest_path.exists():
            return
        try:
            with open(self.manifest_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            self.last_discovery_at = float(raw.get("last_discovery_at", 0.0))
            for url, item in raw.get("pages", {}).items():
                if not normalize_url(url, self.base_url):
                    continue
                self.pages[url] = PageRecord(**item)
                if not item.get("deleted"):
                    self.discovered_urls.add(url)
            for u in raw.get("discovered_urls", []):
                norm_u = normalize_url(u, self.base_url)
                if norm_u:
                    self.discovered_urls.add(norm_u)
            for u, lbl in raw.get("discovered_labels", {}).items():
                norm_u = normalize_url(u, self.base_url)
                if norm_u and isinstance(lbl, str):
                    self.discovered_labels[norm_u] = lbl
            for item in raw.get("frontier", []):
                if isinstance(item, list) and len(item) == 2:
                    norm_u = normalize_url(str(item[0]), self.base_url)
                    if norm_u:
                        self.frontier.append((norm_u, int(item[1])))
            for u, cnt in raw.get("access_counts", {}).items():
                norm_u = normalize_url(u, self.base_url)
                if norm_u:
                    self.access_counts[norm_u] = int(cnt)
            dr = raw.get("discovered_resources") or {}
            if isinstance(dr, dict):
                self.discovered_resources["social"].update(dr.get("social") or {})
                self.discovered_resources["portals"].update(dr.get("portals") or {})
                for em in (dr.get("emails") or []):
                    if em not in self.discovered_resources["emails"]:
                        self.discovered_resources["emails"].append(em)
                for ph in (dr.get("phones") or []):
                    if ph not in self.discovered_resources["phones"]:
                        self.discovered_resources["phones"].append(ph)
            logger.info(
                f"LiveWebsiteManager: loaded {len(self.pages)} cached pages, "
                f"{len(self.discovered_urls)} discovered URLs, {len(self.frontier)} frontier entries from manifest."
            )
        except Exception as e:
            logger.warning(f"LiveWebsiteManager: failed to load manifest: {e}")

    def _save_manifest(self) -> None:
        with self._lock:
            try:
                self.index_dir.mkdir(parents=True, exist_ok=True)
                payload = {
                    "base_url": self.base_url,
                    "last_discovery_at": self.last_discovery_at,
                    "discovered_urls": sorted(self.discovered_urls),
                    "discovered_labels": self.discovered_labels,
                    "frontier": [[u, d] for u, d in self.frontier[:500]],
                    "access_counts": self.access_counts,
                    "discovered_resources": self.discovered_resources,
                    "pages": {u: asdict(rec) for u, rec in self.pages.items()},
                }
                tmp_path = self.manifest_path.with_suffix(f".tmp.{os.getpid()}.{threading.get_ident()}")
                with open(tmp_path, "w", encoding="utf-8") as f:
                    json.dump(payload, f, indent=2)
                os.replace(tmp_path, self.manifest_path)
            except Exception as e:
                logger.warning(f"LiveWebsiteManager: failed to save manifest: {e}")

    def _build_client(self) -> httpx.Client:
        kwargs: Dict[str, Any] = {
            "timeout": httpx.Timeout(LIVE_WEB_TIMEOUT_SECONDS),
            "follow_redirects": True,
            "limits": httpx.Limits(max_connections=20, max_keepalive_connections=10),
            "headers": {
                "User-Agent": LIVE_WEB_USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf;q=0.8,application/json;q=0.8,*/*;q=0.5",
            },
        }
        if self._http_transport is not None:
            kwargs["transport"] = self._http_transport
        return httpx.Client(**kwargs)

    def _get_client(self) -> Tuple[httpx.Client, bool]:
        """Returns (client, should_close) reusing a persistent connection pool when possible."""
        if self._http_transport is not None:
            return self._build_client(), True
        with self._lock:
            if self._shared_client is None or self._shared_client.is_closed:
                self._shared_client = self._build_client()
            return self._shared_client, False

    def close(self) -> None:
        self._bg_stop_event.set()
        with self._lock:
            if self._shared_client is not None and not self._shared_client.is_closed:
                try:
                    self._shared_client.close()
                except Exception:
                    pass
                self._shared_client = None

    def _respect_rate_limit(self) -> None:
        min_interval = 1.0 / max(0.5, LIVE_WEB_RATE_LIMIT_RPS)
        if self.robots.crawl_delay:
            min_interval = max(min_interval, min(self.robots.crawl_delay, 2.0))
        with self._rate_lock:
            now = time.monotonic()
            wait = min_interval - (now - self._last_request_ts)
            if wait > 0:
                time.sleep(wait)
            self._last_request_ts = time.monotonic()

    def _http_get(
        self,
        url: str,
        extra_headers: Optional[Dict[str, str]] = None,
        client: Optional[httpx.Client] = None,
        max_retries: Optional[int] = None,
    ) -> Optional[httpx.Response]:
        """Executes a rate-limited, bounded-retry HTTP GET with connection reuse."""
        if client is not None:
            c, own_client = client, False
        else:
            c, own_client = self._get_client()
        retries = LIVE_WEB_MAX_RETRIES if max_retries is None else max_retries
        try:
            for attempt in range(retries + 1):
                self._respect_rate_limit()
                try:
                    resp = c.get(url, headers=extra_headers or {})
                    if resp.status_code in (429, 502, 503, 504) and attempt < retries:
                        time.sleep(0.2 * (attempt + 1))
                        continue
                    return resp
                except (httpx.TimeoutException, httpx.TransportError) as e:
                    if attempt < retries:
                        time.sleep(0.15 * (attempt + 1))
                        continue
                    logger.warning(f"LiveWebsite fetch error for {url}: {e}")
                    return None
        finally:
            if own_client:
                c.close()
        return None

    def ensure_robots_loaded(self, client: Optional[httpx.Client] = None, max_retries: Optional[int] = None) -> None:
        if self.robots.loaded or not self.enabled:
            return
        robots_url = f"{self.base_url}/robots.txt"
        resp = self._http_get(robots_url, client=client, max_retries=max_retries)
        if resp is not None and resp.status_code == 200:
            self.robots.parse(resp.text, self.base_url)
            logger.info(
                f"LiveWebsite robots.txt loaded: allow={len(self.robots.allow_rules)}, "
                f"disallow={len(self.robots.disallow_rules)}, sitemaps={len(self.robots.sitemaps)}"
            )
        else:
            self.robots.loaded = True

    def _parse_sitemap_xml(self, xml_text: str, client: httpx.Client, depth: int = 0) -> List[str]:
        if depth > 2 or "<!ENTITY" in xml_text or "<!DOCTYPE" in xml_text:
            return []
        urls: List[str] = []
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            return []

        tag_lower = root.tag.lower()
        if tag_lower.endswith("sitemapindex"):
            for loc in root.findall(".//{*}loc"):
                if loc.text:
                    sm_url = normalize_url(loc.text.strip(), self.base_url)
                    if sm_url:
                        r = self._http_get(sm_url, client=client)
                        if r is not None and r.status_code == 200:
                            urls.extend(self._parse_sitemap_xml(r.text, client, depth + 1))
        elif tag_lower.endswith("urlset"):
            for loc in root.findall(".//{*}loc"):
                if loc.text:
                    norm = normalize_url(loc.text.strip(), self.base_url)
                    if norm:
                        urls.append(norm)
        return urls

    def discover_site(self, force: bool = False, max_pages: int = LIVE_WEB_MAX_DISCOVER_PAGES) -> Set[str]:
        """
        Discovers publicly accessible pages via robots.txt sitemaps, a persistent
        BFS frontier over internal links & pagination, linked official PDFs, and
        /faculty-search JSON. Single-worker locked to prevent duplicate crawls.
        """
        if not self.enabled:
            return set()
        now = time.time()
        if not force and self.discovered_urls and not self.frontier and (now - self.last_discovery_at) < self.discovery_ttl:
            return self.discovered_urls

        if not self._discovery_lock.acquire(blocking=False):
            return self.discovered_urls

        try:
            with self._build_client() as client:
                self.ensure_robots_loaded(client=client, max_retries=0)
                discovered: Set[str] = set()
                visited: Set[str] = set()
                queue: deque[Tuple[str, int]] = deque()
                queued_set: Set[str] = set()
                consecutive_net_failures = 0

                def _enqueue(u: str, d: int) -> None:
                    if u not in queued_set and u not in visited and d <= 4:
                        queued_set.add(u)
                        queue.append((u, d))

                # 1. Inspect sitemaps from robots.txt or default /sitemap.xml
                sitemap_candidates = list(self.robots.sitemaps) or [
                    f"{self.base_url}/sitemap.xml",
                    f"{self.base_url}/sitemap_index.xml",
                ]
                for sm_url in sitemap_candidates:
                    resp = self._http_get(sm_url, client=client, max_retries=0)
                    if resp is None:
                        consecutive_net_failures += 1
                        if consecutive_net_failures >= 2:
                            break
                        continue
                    consecutive_net_failures = 0
                    if resp.status_code == 200 and "<" in resp.text:
                        sm_urls = self._parse_sitemap_xml(resp.text, client)
                        for u in sm_urls:
                            if self.robots.is_allowed(u):
                                discovered.add(u)
                                _enqueue(u, 1)

                # 2. Resume any persisted frontier first, then prioritize hot/unfetched URLs & seeds
                with self._lock:
                    prev_frontier = list(self.frontier)
                    self.frontier.clear()
                    hot_urls = sorted(
                        (u for u, cnt in self.access_counts.items() if cnt > 0),
                        key=lambda x: self.access_counts[x],
                        reverse=True,
                    )
                for u, d in prev_frontier:
                    if self.robots.is_allowed(u):
                        discovered.add(u)
                        _enqueue(u, d)
                for u in hot_urls[:20]:
                    if self.robots.is_allowed(u):
                        _enqueue(u, 1)
                for p in _SEED_PATHS:
                    norm = normalize_url(p, self.base_url)
                    if norm and self.robots.is_allowed(norm):
                        discovered.add(norm)
                        _enqueue(norm, 0)

                # 3. Incremental bounded BFS crawl to discover nested pages, pagination & linked PDFs
                fetched_during_discovery = 0
                any_changed_during_discovery = False
                while queue and fetched_during_discovery < max_pages and consecutive_net_failures < 2:
                    url, depth = queue.popleft()
                    if url in visited or depth > 4:
                        continue
                    visited.add(url)
                    if not self.robots.is_allowed(url):
                        continue

                    rec = self._fetch_single_url(url, client=client, force=False, rebuild_bm25=False, max_retries=0)
                    if rec is not None:
                        consecutive_net_failures = 0
                        fetched_during_discovery += 1
                        any_changed_during_discovery = True
                        if not rec.deleted:
                            discovered.add(url)
                            for child in rec.links:
                                if self.robots.is_allowed(child):
                                    discovered.add(child)
                                    _enqueue(child, depth + 1)
                    elif url not in self.pages or self.pages[url].status_code == 0:
                        consecutive_net_failures += 1

                # Save leftover unvisited frontier for next incremental refresh cycle
                remaining_frontier: List[Tuple[str, int]] = []
                while queue and len(remaining_frontier) < 500:
                    u_rem, d_rem = queue.popleft()
                    if u_rem not in visited:
                        remaining_frontier.append((u_rem, d_rem))

                if any_changed_during_discovery:
                    with self._lock:
                        self._rebuild_live_bm25()

                # 4. Discover all live faculty profile URLs from public /faculty-search JSON
                if consecutive_net_failures < 2:
                    fac_records = self.get_live_faculty(force=force, client=client)
                    for fac in fac_records:
                        slug = fac.get("slug")
                        if slug:
                            fac_url = normalize_url(f"/faculty/{slug}", self.base_url)
                            if fac_url and self.robots.is_allowed(fac_url):
                                discovered.add(fac_url)

                if consecutive_net_failures >= 2 and not any_changed_during_discovery:
                    logger.warning("LiveWebsite discovery aborted early: host unreachable after consecutive network failures.")
                    return self.discovered_urls

            with self._lock:
                self.discovered_urls.update(discovered)
                self.frontier = remaining_frontier
                self.last_discovery_at = time.time()
                self._save_manifest()

            logger.info(
                f"LiveWebsite discovery complete: {len(self.discovered_urls)} public URLs tracked "
                f"({len(self.frontier)} remaining in incremental frontier)."
            )
            return self.discovered_urls
        finally:
            self._discovery_lock.release()

    def start_background_discovery(self, periodic: bool = True) -> None:
        """Runs initial site discovery asynchronously and schedules incremental refreshes."""
        if not self.enabled:
            return
        self._bg_stop_event.clear()
        t = threading.Thread(
            target=self._safe_discover_loop,
            args=(periodic,),
            daemon=True,
            name="live-web-discovery",
        )
        t.start()

    def stop_background_discovery(self) -> None:
        self._bg_stop_event.set()

    def _safe_discover_loop(self, periodic: bool = True) -> None:
        # Defer initial background crawl briefly so immediate post-startup health
        # and deterministic requests (syllabus, clubs, FAQ) never contend with
        # cold ChromaDB/SentenceTransformer indexing. Synchronous discover_site()
        # remains immediate when called directly or by tests.
        try:
            startup_delay = max(0.0, float(os.getenv("LIVE_WEB_STARTUP_DELAY_SECONDS", "10.0")))
        except ValueError:
            startup_delay = 10.0
        if startup_delay > 0.0 and self._bg_stop_event.wait(startup_delay):
            return
        try:
            self.discover_site(force=False, max_pages=min(LIVE_WEB_MAX_DISCOVER_PAGES, 45))
        except Exception as e:
            logger.warning(f"Background initial site discovery failed: {e}")
        if not periodic:
            return
        interval = max(120.0, float(self.discovery_ttl))
        while not self._bg_stop_event.wait(interval):
            try:
                self.discover_site(force=False, max_pages=min(LIVE_WEB_MAX_DISCOVER_PAGES, 35))
            except Exception as e:
                logger.warning(f"Background periodic discovery failed: {e}")

    def _fetch_single_url(
        self,
        url: str,
        client: Optional[httpx.Client] = None,
        force: bool = False,
        rebuild_bm25: bool = True,
        max_retries: Optional[int] = None,
    ) -> Optional[PageRecord]:
        """
        Fetches a single URL if missing or cache-expired, honoring robots.txt,
        size limits, conditional ETag/Last-Modified, SHA-256 content-hash tracking,
        and 404/410 deletion handling.
        """
        norm = normalize_url(url, self.base_url)
        if not norm:
            return None
        if not self.robots.loaded:
            self.ensure_robots_loaded(client=client)
        if not self.robots.is_allowed(norm):
            logger.info(f"LiveWebsite blocked by robots.txt: {norm}")
            return None

        now = time.time()
        inflight_wait: Optional[threading.Event] = None
        is_owner = False
        with self._lock:
            existing = self.pages.get(norm)
            if existing and not force and now < existing.expires_at:
                return None if existing.deleted else existing
            if norm in self._inflight_urls:
                inflight_wait = self._inflight_urls[norm]
            else:
                self._inflight_urls[norm] = threading.Event()
                is_owner = True

        # Cache stampede protection: coalesce concurrent requests for the same expired URL
        if not is_owner and inflight_wait is not None:
            inflight_wait.wait(timeout=LIVE_WEB_TIMEOUT_SECONDS + 2.0)
            with self._lock:
                cached_after = self.pages.get(norm)
                if cached_after:
                    return None if cached_after.deleted else cached_after
            return None

        try:
            return self._fetch_single_url_inner(
                norm, existing, now, client=client, force=force, rebuild_bm25=rebuild_bm25, max_retries=max_retries
            )
        finally:
            if is_owner:
                with self._lock:
                    ev = self._inflight_urls.pop(norm, None)
                    if ev:
                        ev.set()

    def _fetch_single_url_inner(
        self,
        norm: str,
        existing: Optional[PageRecord],
        now: float,
        client: Optional[httpx.Client] = None,
        force: bool = False,
        rebuild_bm25: bool = True,
        max_retries: Optional[int] = None,
    ) -> Optional[PageRecord]:
        req_headers: Dict[str, str] = {}
        if existing and not force:
            if existing.etag:
                req_headers["If-None-Match"] = existing.etag
            if existing.last_modified:
                req_headers["If-Modified-Since"] = existing.last_modified

        resp = self._http_get(norm, extra_headers=req_headers, client=client, max_retries=max_retries)
        if resp is None:
            if existing and not existing.deleted:
                existing.verified_live = False
                return existing
            return None

        ts_iso = utc_now_iso()
        expires = now + self.cache_ttl

        if resp.status_code == 304 and existing:
            with self._lock:
                existing.fetched_at = now
                existing.fetched_at_iso = ts_iso
                existing.expires_at = expires
                existing.verified_live = True
                self._save_manifest()
            logger.info(f"LiveWebsite 304 Not Modified: {norm} (ts={ts_iso})")
            return None if existing.deleted else existing

        if resp.status_code in (404, 410):
            logger.warning(f"LiveWebsite page unavailable/deleted ({resp.status_code}): {norm}")
            self._mark_page_deleted(norm, resp.status_code, now, ts_iso, expires)
            return None

        if resp.status_code >= 400:
            logger.warning(f"LiveWebsite fetch returned HTTP {resp.status_code}: {norm}")
            if existing and not existing.deleted:
                existing.verified_live = False
                return existing
            return None

        content_type = (resp.headers.get("content-type") or "").lower()
        is_pdf_doc = "pdf" in content_type or (norm.lower().endswith(".pdf") and "html" not in content_type)
        max_bytes = LIVE_WEB_MAX_PDF_BYTES if is_pdf_doc else LIVE_WEB_MAX_PAGE_BYTES
        raw_bytes = resp.content[:max_bytes]

        if is_pdf_doc:
            title_hint = self.discovered_labels.get(norm, "")
            title, clean_text = _extract_pdf_bytes_text(raw_bytes, title_hint=title_hint, url=norm)
            if not clean_text:
                return existing if (existing and not existing.deleted) else None
            desc = title_hint or title
            content_hash = hashlib.sha256(clean_text.encode("utf-8")).hexdigest()
            section = "documents"
            all_links: List[str] = []
            extracted_labels: Dict[str, str] = {}
        elif "html" in content_type or "xhtml" in content_type:
            html_str = raw_bytes.decode(resp.encoding or "utf-8", errors="replace")

            extractor = _HtmlContentExtractor(self.base_url)
            try:
                extractor.feed(html_str)
                extractor.close()
            except Exception as e:
                logger.warning(f"LiveWebsite HTML parse error for {norm}: {e}")
                return existing if (existing and not existing.deleted) else None

            clean_text = extractor.get_clean_text()[:LIVE_WEB_MAX_TEXT_CHARS]
            title = sanitize_untrusted_text(extractor.title).strip()
            desc = sanitize_untrusted_text(extractor.meta_description).strip()
            content_hash = hashlib.sha256(clean_text.encode("utf-8")).hexdigest()
            section = _infer_section(norm)
            extracted_labels = dict(extractor.link_labels)
            extracted_ext = extractor.external_resources

            all_links = []
            seen_l = set()
            for l_url, _ in extractor.links:
                if l_url not in seen_l:
                    seen_l.add(l_url)
                    all_links.append(l_url)
            for p_url in extractor.pagination_links:
                if p_url not in seen_l:
                    seen_l.add(p_url)
                    all_links.append(p_url)
        else:
            return None

        extracted_ext = locals().get("extracted_ext") or {}
        changed = existing is None or existing.deleted or existing.content_hash != content_hash
        rec = PageRecord(
            url=norm,
            title=title,
            description=desc,
            section=section,
            text=clean_text,
            content_hash=content_hash,
            etag=resp.headers.get("etag"),
            last_modified=resp.headers.get("last-modified"),
            fetched_at=now,
            fetched_at_iso=ts_iso,
            expires_at=expires,
            status_code=resp.status_code,
            deleted=False,
            verified_live=True,
            links=all_links,
        )

        with self._lock:
            self.pages[norm] = rec
            self.discovered_urls.add(norm)
            self.access_counts[norm] = self.access_counts.get(norm, 0) + 1
            for child in all_links:
                self.discovered_urls.add(child)
            for lbl_u, lbl_txt in extracted_labels.items():
                if lbl_txt:
                    self.discovered_labels[lbl_u] = lbl_txt
            if extracted_ext:
                self.discovered_resources["social"].update(extracted_ext.get("social") or {})
                self.discovered_resources["portals"].update(extracted_ext.get("portals") or {})
                for em in (extracted_ext.get("emails") or []):
                    if em not in self.discovered_resources["emails"]:
                        self.discovered_resources["emails"].append(em)
                for ph in (extracted_ext.get("phones") or []):
                    if ph not in self.discovered_resources["phones"]:
                        self.discovered_resources["phones"].append(ph)
            self._save_manifest()

        # Run ChromaDB embedding + BM25 rebuild outside self._lock so concurrent
        # deterministic lookups / cache hits never block behind CPU embedding.
        if changed:
            self._index_page_chunks(rec, rebuild_bm25=rebuild_bm25)

        if changed and self._on_content_changed:
            try:
                self._on_content_changed()
            except Exception:
                pass

        logger.info(
            f"LiveWebsite fetched {norm} -> HTTP {resp.status_code}, "
            f"chars={len(clean_text)}, changed={changed}, ts={ts_iso}"
        )
        return rec

    def _mark_page_deleted(
        self, url: str, status_code: int, now: float, ts_iso: str, expires: float
    ) -> None:
        with self._lock:
            prev = self.pages.get(url)
            self.pages[url] = PageRecord(
                url=url,
                title=prev.title if prev else "",
                section=_infer_section(url),
                text="",
                content_hash="",
                fetched_at=now,
                fetched_at_iso=ts_iso,
                expires_at=expires,
                status_code=status_code,
                deleted=True,
                links=[],
            )
            self.discovered_urls.discard(url)
            self._delete_page_chunks(url)
            self._save_manifest()

        if self._on_content_changed:
            try:
                self._on_content_changed()
            except Exception:
                pass

    def _delete_page_chunks(self, url: str) -> None:
        with self._index_write_lock:
            if self._chroma is not None:
                try:
                    self._chroma._collection.delete(where={"source_url": url})
                except Exception as e:
                    logger.warning(f"LiveWebsite failed to delete Chroma chunks for {url}: {e}")
        self._rebuild_live_bm25()

    def _split_heading_aware(self, rec: PageRecord, splitter: RecursiveCharacterTextSplitter) -> List[Document]:
        """Splits a PageRecord cleanly along Markdown section headings before size splitting."""
        raw_sections = re.split(r"\n(?=#{1,3}\s+)", rec.text)
        docs_out: List[Document] = []
        chunk_idx = 0
        for sec_text in raw_sections:
            sec_text = sec_text.strip()
            if not sec_text:
                continue
            first_line = sec_text.splitlines()[0].strip()
            heading = re.sub(r"^#{1,3}\s*", "", first_line) if first_line.startswith("#") else (rec.title or rec.section)
            base_doc = Document(
                page_content=sec_text,
                metadata={
                    "source": rec.title or rec.url,
                    "source_url": rec.url,
                    "source_type": "live_web",
                    "section": rec.section,
                    "section_heading": heading[:120],
                    "fetched_at": rec.fetched_at_iso,
                    "content_hash": rec.content_hash,
                    "department": "General",
                    "page": 1,
                },
            )
            sub_chunks = splitter.split_documents([base_doc])
            for ch in sub_chunks:
                ch.metadata["chunk_id"] = chunk_idx
                chunk_idx += 1
                docs_out.append(ch)
        return docs_out

    def _index_page_chunks(self, rec: PageRecord, rebuild_bm25: bool = True) -> None:
        if not rec.text:
            return
        with self._index_write_lock:
            if self._chroma is not None:
                try:
                    self._chroma._collection.delete(where={"source_url": rec.url})
                except Exception:
                    pass
                splitter = RecursiveCharacterTextSplitter(
                    chunk_size=CHUNK_SIZE,
                    chunk_overlap=CHUNK_OVERLAP,
                    separators=["\n\n", "\n", ". ", " ", ""],
                )
                chunks = self._split_heading_aware(rec, splitter)
                if chunks:
                    try:
                        self._chroma.add_documents(chunks)
                    except Exception as e:
                        logger.warning(f"LiveWebsite Chroma add failed for {rec.url}: {e}")
        if rebuild_bm25:
            self._rebuild_live_bm25()

    def _rebuild_live_bm25(self) -> None:
        if self._live_bm25 is None:
            return
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        with self._lock:
            pages_snapshot = list(self.pages.values())
        all_docs: List[Document] = []
        for rec in pages_snapshot:
            if rec.deleted or not rec.text:
                continue
            all_docs.extend(self._split_heading_aware(rec, splitter))
        with self._index_write_lock:
            self._live_bm25.rebuild(all_docs)

    def get_live_faculty_with_status(
        self,
        force: bool = False,
        client: Optional[httpx.Client] = None,
    ) -> Tuple[List[Dict[str, Any]], bool, str]:
        """
        Retrieves the live faculty JSON feed from https://mlrit.ac.in/faculty-search
        with short TTL caching. Returns (records, verified_live, fetched_iso).
        """
        if not self.enabled:
            return [], False, ""
        now = time.time()
        with self._lock:
            if not force and self.faculty_cache is not None:
                recs, expires_at, ts_iso = self.faculty_cache
                if now < expires_at:
                    return recs, True, ts_iso

        with self._faculty_fetch_lock:
            now = time.time()
            with self._lock:
                if not force and self.faculty_cache is not None:
                    recs, expires_at, ts_iso = self.faculty_cache
                    if now < expires_at:
                        return recs, True, ts_iso

            fac_url = f"{self.base_url}/faculty-search"
            resp = self._http_get(fac_url, client=client, max_retries=1)
            if resp is not None and resp.status_code == 200:
                try:
                    data = resp.json()
                    if isinstance(data, list):
                        ts_iso = utc_now_iso()
                        with self._lock:
                            self.faculty_cache = (data, now + self.cache_ttl, ts_iso)
                        logger.info(f"LiveWebsite /faculty-search fetched {len(data)} faculty records (ts={ts_iso})")
                        return data, True, ts_iso
                except Exception as e:
                    logger.warning(f"LiveWebsite failed parsing /faculty-search JSON: {e}")

            with self._lock:
                if self.faculty_cache is not None:
                    recs, _, ts_iso = self.faculty_cache
                    return recs, False, ts_iso
            return [], False, ""

    def get_live_faculty(
        self,
        force: bool = False,
        client: Optional[httpx.Client] = None,
    ) -> List[Dict[str, Any]]:
        recs, _, _ = self.get_live_faculty_with_status(force=force, client=client)
        return recs

    def fetch_page(self, url_or_path: str, force: bool = False, max_retries: Optional[int] = None) -> Optional[PageRecord]:
        """Public helper to fetch/refresh one specific URL or relative path."""
        if not self.enabled:
            return None
        norm = normalize_url(url_or_path, self.base_url)
        if not norm:
            return None
        client, own = self._get_client()
        try:
            return self._fetch_single_url(norm, client=client, force=force, max_retries=max_retries)
        finally:
            if own:
                client.close()

    def select_relevant_urls(
        self,
        query: str,
        department: Optional[str] = None,
        max_urls: int = 3,
    ) -> List[str]:
        """
        Selects the top relevant URLs from discovered pages without fetching the
        entire website. Handles newly discovered pages automatically via path,
        title, and cached content token matching.
        """
        if not self.discovered_urls:
            self.discover_site(force=False, max_pages=18)

        q_lower = query.lower()
        q_tokens = [t for t in re.findall(r"[a-z0-9]{2,}", q_lower) if t not in _STOPWORDS]
        dept_slug = department.lower().replace(" ", "-") if department else None

        scores: Dict[str, float] = {}
        with self._lock:
            candidates = list(self.discovered_urls)
            pages_snap = dict(self.pages)
            labels_snap = dict(self.discovered_labels)

        for url in candidates:
            rec = pages_snap.get(url)
            if rec and rec.deleted:
                continue
            path = urlparse(url).path.lower()
            path_tokens = set(re.findall(r"[a-z0-9]+", path))
            title_l = (rec.title.lower() if rec else "")
            desc_l = (rec.description.lower() if rec else "")
            anchor_l = (labels_snap.get(url, "").lower())
            text_l = (rec.text[:2500].lower() if rec else "")

            score = 0.0
            if dept_slug and f"/departments/{dept_slug}" == path:
                score += 12.0
            elif dept_slug and dept_slug in path_tokens:
                score += 6.0

            for tok in q_tokens:
                if tok in path_tokens:
                    score += 5.0
                elif tok in path:
                    score += 2.5
                if tok in title_l:
                    score += 4.0
                if tok in anchor_l:
                    score += 4.0
                if tok in desc_l:
                    score += 2.0
                if tok in text_l:
                    score += 1.5

            if path.endswith(".pdf") and not any(w in q_lower for w in ("pdf", "circular", "notice", "brochure", "schedule", "syllabus")):
                score -= 0.5

            # Topic boosts for core hub pages when exact tokens appear
            if any(k in q_lower for k in ("placement", "offer", "offers", "package", "recruiter", "company", "companies")) and "/placements" in path:
                score += 3.5 if path == "/placements/statistics" else 2.5
            if any(k in q_lower for k in ("admission", "fee", "eligibility", "counselling", "scholarship")) and "/admissions" in path:
                score += 3.0
            if any(k in q_lower for k in ("exam", "timetable", "regulation", "result", "coe", "circular")) and "/examinations" in path:
                score += 3.0
            if any(k in q_lower for k in ("founder", "legacy", "governance", "director", "principal", "chairman", "ranking", "vision", "mission")) and "/about" in path:
                score += 3.0
            if any(k in q_lower for k in ("research", "patent", "publication", "consultancy", "phd")) and "/research" in path:
                score += 3.0
            if any(k in q_lower for k in ("iqac", "naac", "nba", "aqar")) and "/iqac" in path:
                score += 3.0
            if any(k in q_lower for k in ("hostel", "sports", "transport", "club", "facility", "facilities", "library")) and ("/student-life" in path or "/campus" in path):
                score += 3.0
            if any(k in q_lower for k in ("event", "news", "chronicle", "notice", "announcement")) and ("/chronicles" in path or "/examinations/notifications" in path or "/examinations/circulars" in path):
                score += 3.0

            # Avoid picking individual faculty pages unless query is person-shaped or matches slug
            if path.startswith("/faculty/") and score < 5.0:
                score -= 2.0

            if score > 1.5:
                scores[url] = score

        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        return [u for u, _ in ranked[:max_urls]]

    def discover_targeted_for_query(self, query: str, max_fetches: int = 4) -> List[str]:
        """
        Query-time targeted discovery for previously unknown topics:
        1. Quickly checks sitemap(s) and relevant hub pages (within max_fetches) for
           newly linked public HTML/PDF URLs not yet indexed.
        2. Fetches and indexes matching discovered URLs into Chroma + BM25 immediately.
        3. Returns matching newly verified URLs (empty list if offline or nothing found).
        """
        if not self.enabled or not query or not query.strip():
            return []

        direct_hits = self.select_relevant_urls(query, max_urls=3)
        if direct_hits:
            # Ensure top hit is fetched if it was only discovered as a URL without text yet
            with self._build_client() as client:
                for u in direct_hits[:2]:
                    rec = self.pages.get(u)
                    if rec is None or time.time() >= rec.expires_at:
                        self._fetch_single_url(u, client=client, force=False, max_retries=0)
            return direct_hits

        q_lower = query.lower()
        q_tokens = [t for t in re.findall(r"[a-z0-9]{3,}", q_lower) if t not in _STOPWORDS]
        if not q_tokens:
            return []

        hub_candidates = [f"{self.base_url}/", f"{self.base_url}/academics", f"{self.base_url}/about", f"{self.base_url}/student-life/facilities"]
        if any(w in q_lower for w in ("event", "fest", "symposium", "notice", "circular", "announcement")):
            hub_candidates.insert(0, f"{self.base_url}/chronicles")
        if any(w in q_lower for w in ("club", "society", "chapter")):
            hub_candidates.insert(0, f"{self.base_url}/campus/clubs")

        fetches = 0
        with self._build_client() as client:
            self.ensure_robots_loaded(client=client, max_retries=0)
            for sm_url in (list(self.robots.sitemaps) or [f"{self.base_url}/sitemap.xml"]):
                if fetches >= max_fetches:
                    break
                fetches += 1
                resp = self._http_get(sm_url, client=client, max_retries=0)
                if resp is None:
                    # Offline host — fail fast without extra requests
                    return []
                if resp.status_code == 200 and "<" in resp.text:
                    for u in self._parse_sitemap_xml(resp.text, client):
                        if self.robots.is_allowed(u):
                            with self._lock:
                                self.discovered_urls.add(u)

            # Also check any matching URLs now present after sitemap refresh
            after_sm = self.select_relevant_urls(query, max_urls=3)
            if after_sm:
                for u in after_sm[:2]:
                    if fetches >= max_fetches:
                        break
                    fetches += 1
                    self._fetch_single_url(u, client=client, force=True, max_retries=0)
                return self.select_relevant_urls(query, max_urls=3)

            # Force-check at most 2 hub pages for newly added links (stop as soon as query matches!)
            for hub in hub_candidates[:2]:
                if fetches >= max_fetches:
                    break
                fetches += 1
                rec = self._fetch_single_url(hub, client=client, force=True, max_retries=0)
                if rec is None:
                    break
                if self.select_relevant_urls(query, max_urls=1):
                    break

            # Fetch any newly discovered URLs matching query tokens (HTML or linked PDFs)
            newly_relevant = self.select_relevant_urls(query, max_urls=3)
            for u in newly_relevant[:2]:
                if fetches >= max_fetches:
                    break
                fetches += 1
                self._fetch_single_url(u, client=client, force=False, max_retries=0)

        return self.select_relevant_urls(query, max_urls=3)

    def retrieve_live_documents(
        self,
        query: str,
        department: Optional[str] = None,
        max_urls: int = 3,
        max_chunks: int = 4,
    ) -> Tuple[List[Document], List[PageRecord]]:
        """
        Query-time live retrieval:
        1. Selects relevant URLs from discovered catalog
        2. Fetches any uncached or expired candidate URLs (updating index on change)
        3. Searches live BM25 + Chroma chunks and returns top Documents + fetched PageRecords
        """
        if not self.enabled:
            return [], []

        selected_urls = self.select_relevant_urls(query, department=department, max_urls=max_urls)
        fetched_records: List[PageRecord] = []

        if selected_urls:
            client, own = self._get_client()
            try:
                for u in selected_urls:
                    rec = self._fetch_single_url(u, client=client, force=False)
                    if rec is not None and not rec.deleted and rec.text:
                        fetched_records.append(rec)
            finally:
                if own:
                    client.close()

        # Retrieve relevant chunks from live BM25 + Chroma, plus direct page snippets
        live_docs: List[Document] = []
        if self._chroma is not None:
            try:
                live_docs.extend(self._chroma.similarity_search(query, k=max_chunks))
            except Exception as e:
                logger.warning(f"LiveWebsite Chroma search failed: {e}")

        if self._live_bm25 is not None and not self._live_bm25.is_empty():
            live_docs.extend(self._live_bm25.search(query, k=max_chunks))

        # Prioritize matching chunks from live BM25/Chroma for selected URLs,
        # and ensure each freshly fetched page still contributes its lead content
        # when no chunk from that URL surfaced in live_docs.
        selected_set = set(selected_urls)
        seen_keys = set()
        ordered: List[Document] = []
        urls_with_chunk_hits = set()

        for doc in live_docs:
            u = doc.metadata.get("source_url")
            cid = doc.metadata.get("chunk_id", 0)
            rec = self.pages.get(u) if u else None
            if rec and rec.deleted:
                continue
            if u in selected_set or not fetched_records:
                key = (u, cid)
                if key not in seen_keys:
                    seen_keys.add(key)
                    doc.metadata["verified_live"] = rec.verified_live if rec else True
                    ordered.append(doc)
                    if u:
                        urls_with_chunk_hits.add(u)

        for rec in fetched_records:
            if rec.url in urls_with_chunk_hits:
                continue
            snippet = rec.text[:2200]
            key = (rec.url, -1)
            if key not in seen_keys:
                seen_keys.add(key)
                ordered.append(
                    Document(
                        page_content=snippet,
                        metadata={
                            "source": rec.title or rec.url,
                            "source_url": rec.url,
                            "source_type": "live_web",
                            "section": rec.section,
                            "fetched_at": rec.fetched_at_iso,
                            "verified_live": rec.verified_live,
                            "department": department or "General",
                            "page": 1,
                        },
                    )
                )

        return ordered[:max_chunks], fetched_records

    def get_coverage_stats(self) -> Dict[str, Any]:
        """Returns concrete live website discovery and extraction coverage counts."""
        with self._lock:
            records = list(self.pages.values())
            html_ok = sum(1 for r in records if not r.deleted and not r.url.lower().endswith(".pdf") and len(r.text or "") > 0)
            pdf_ok = sum(1 for r in records if not r.deleted and r.url.lower().endswith(".pdf") and len(r.text or "") > 0)
            empty_recs = [r.url for r in records if not r.deleted and len(r.text or "") == 0]
            failed_deleted = [r.url for r in records if r.deleted or r.status_code >= 400]
            live_faculty_count = len(self.faculty_cache[0]) if self.faculty_cache else 0
            return {
                "total_discovered_urls": len(self.discovered_urls),
                "total_fetched_records": len(records),
                "html_pages_extracted": html_ok,
                "pdf_documents_indexed": pdf_ok,
                "empty_unextracted_count": len(empty_recs),
                "empty_unextracted_urls": empty_recs[:30],
                "failed_or_deleted_count": len(failed_deleted),
                "failed_or_deleted_urls": failed_deleted[:30],
                "remaining_frontier_count": len(self.frontier),
                "live_faculty_profiles": live_faculty_count,
                "last_discovery_iso": datetime.fromtimestamp(self.last_discovery_at, timezone.utc).isoformat() if self.last_discovery_at else "",
            }

    def get_discovered_resources(self) -> Dict[str, Any]:
        """Returns footer/header social media, portals, and contact info discovered from live HTML."""
        with self._lock:
            return {
                "social": dict(self.discovered_resources.get("social") or {}),
                "portals": dict(self.discovered_resources.get("portals") or {}),
                "emails": list(self.discovered_resources.get("emails") or []),
                "phones": list(self.discovered_resources.get("phones") or []),
            }
