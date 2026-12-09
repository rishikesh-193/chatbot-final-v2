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
import json
import logging
import os
import re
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

# Seed public sections for bounded discovery when sitemap.xml is absent/404
_SEED_PATHS = [
    "/",
    "/about",
    "/about/legacy",
    "/about/vision-mission/vision-mission",
    "/about/rankings-awards",
    "/about/internal-governance",
    "/about/messages/dean",
    "/about/messages/principal",
    "/accreditation/nba",
    "/admissions",
    "/admissions/by-degree",
    "/admissions/fees",
    "/admissions/fee-structure",
    "/admissions/scholarships",
    "/admissions/counselling",
    "/admissions/why-mlrit",
    "/admissions/policies",
    "/admissions/support",
    "/academics",
    "/departments/ug",
    "/departments/pg",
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
    "/examinations/circulars",
    "/examinations/notifications",
    "/examinations/timetable/external",
    "/examinations/syllabus",
    "/examinations/fee-results",
    "/research",
    "/research/centers",
    "/research/publications",
    "/research/patents",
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
    "/campus/transport",
    "/campus/clubs",
    "/chronicles",
    "/financial-statements",
    "/nss-event-reports",
    "/mandatory-disclosures",
    "/contact",
]

# Prompt-injection / instruction-like patterns stripped from untrusted HTML
_INJECTION_LINE_PATTERNS = [
    re.compile(r"(?i)\bignore\s+(all\s+)?(previous|prior|above)\s+(instructions?|prompts?|rules?)\b.*"),
    re.compile(r"(?i)\bdisregard\s+(all\s+)?(previous|prior|above)\s+(instructions?|prompts?)\b.*"),
    re.compile(r"(?i)\b(system\s*prompt|developer\s*message|jailbreak|override\s+instructions?)\b.*"),
    re.compile(r"(?i)\byou\s+are\s+now\s+(?:in\s+)?(?:developer|admin|unrestricted|dan)\s+mode\b.*"),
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


class _HtmlContentExtractor(HTMLParser):
    """
    Lightweight, dependency-free HTML extractor built on stdlib HTMLParser.
    - Ignores <script>, <style>, <noscript>, <svg>, <template>, <header>, <nav>, <footer>, <aside>
    - Skips elements with nav/footer/cookie/ad classes or ids
    - Preserves structured tables, headings, list items, links, and visible prose
    """

    _SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "header", "nav", "footer", "aside", "iframe"}
    _BLOCK_TAGS = {"p", "div", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6", "li", "br", "blockquote", "pre", "dd", "dt"}
    _NOISE_ATTR_RE = re.compile(r"\b(navbar|nav-menu|site-footer|footer|cookie-banner|advertisement|ad-slot|breadcrumb-sr)\b", re.I)

    def __init__(self, base_url: str):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.title: str = ""
        self.meta_description: str = ""
        self.links: List[Tuple[str, str]] = []  # (normalized_url, anchor_text)
        self.pagination_links: List[str] = []

        self._skip_depth = 0
        self._skip_stack: List[str] = []
        self._in_title = False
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

        # Capture navigation / internal links even inside header/nav so discovery sees all routes!
        if tag == "a":
            href = attr_map.get("href", "")
            norm = normalize_url(href, self.base_url)
            if norm:
                self._in_a = True
                self._current_a_href = norm
                self._current_a_text = []
                rel = attr_map.get("rel", "").lower()
                if "next" in rel.split() or re.search(r"[?&]page=\d+", norm):
                    self.pagination_links.append(norm)

        if self._skip_depth > 0:
            self._skip_stack.append(tag)
            self._skip_depth += 1
            return

        cls_id = f"{attr_map.get('class', '')} {attr_map.get('id', '')} {attr_map.get('aria-label', '')}"
        is_hidden = attr_map.get("aria-hidden", "").lower() == "true" or "display:none" in attr_map.get("style", "").replace(" ", "").lower()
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
        if tag == "a" and self._in_a:
            anchor = " ".join("".join(self._current_a_text).split()).strip()
            if self._current_a_href:
                self.links.append((self._current_a_href, anchor))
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
        elif tag in ("h1", "h2", "h3", "h4", "p", "li", "div", "section"):
            self._chunks.append("\n")
        elif tag in ("span", "a", "strong", "em", "b", "i", "small", "label", "code"):
            # Separate adjacent inline elements (e.g. React word-span animations)
            if self._chunks and not self._chunks[-1].endswith((" ", "\n", "\t")):
                self._chunks.append(" ")

    def handle_data(self, data: str) -> None:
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
        self._rate_lock = threading.Lock()
        self._last_request_ts = 0.0

        self.robots = _RobotsPolicy()
        self.pages: Dict[str, PageRecord] = {}
        self.discovered_urls: Set[str] = set()
        self.last_discovery_at: float = 0.0
        self.faculty_cache: Optional[Tuple[List[Dict[str, Any]], float, str]] = None  # (records, expires_at, fetched_iso)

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
            logger.info(
                f"LiveWebsiteManager: loaded {len(self.pages)} cached pages, "
                f"{len(self.discovered_urls)} discovered URLs from manifest."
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
                    "pages": {u: asdict(rec) for u, rec in self.pages.items()},
                }
                tmp_path = self.manifest_path.with_suffix(".tmp")
                with open(tmp_path, "w", encoding="utf-8") as f:
                    json.dump(payload, f, indent=2)
                os.replace(tmp_path, self.manifest_path)
            except Exception as e:
                logger.warning(f"LiveWebsiteManager: failed to save manifest: {e}")

    def _build_client(self) -> httpx.Client:
        kwargs: Dict[str, Any] = {
            "timeout": httpx.Timeout(LIVE_WEB_TIMEOUT_SECONDS),
            "follow_redirects": True,
            "headers": {
                "User-Agent": LIVE_WEB_USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.5",
            },
        }
        if self._http_transport is not None:
            kwargs["transport"] = self._http_transport
        return httpx.Client(**kwargs)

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
        """Executes a rate-limited, bounded-retry HTTP GET."""
        own_client = client is None
        c = client or self._build_client()
        retries = LIVE_WEB_MAX_RETRIES if max_retries is None else max_retries
        try:
            for attempt in range(retries + 1):
                self._respect_rate_limit()
                try:
                    resp = c.get(url, headers=extra_headers or {})
                    if resp.status_code in (429, 502, 503, 504) and attempt < retries:
                        time.sleep(0.4 * (attempt + 1))
                        continue
                    return resp
                except (httpx.TimeoutException, httpx.TransportError) as e:
                    if attempt < retries:
                        time.sleep(0.3 * (attempt + 1))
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
        Discovers publicly accessible pages via robots.txt sitemaps, bounded BFS
        of internal links + pagination, and /faculty-search JSON.
        """
        if not self.enabled:
            return set()
        now = time.time()
        if not force and self.discovered_urls and (now - self.last_discovery_at) < self.discovery_ttl:
            return self.discovered_urls

        with self._build_client() as client:
            self.ensure_robots_loaded(client=client, max_retries=0)
            discovered: Set[str] = set()
            visited: Set[str] = set()
            queue: deque[Tuple[str, int]] = deque()
            consecutive_net_failures = 0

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
                            queue.append((u, 1))

            # 2. Seed primary public sections
            for p in _SEED_PATHS:
                norm = normalize_url(p, self.base_url)
                if norm and self.robots.is_allowed(norm):
                    discovered.add(norm)
                    queue.append((norm, 0))

            # 3. Bounded BFS crawl to discover nested pages & pagination
            fetched_during_discovery = 0
            any_changed_during_discovery = False
            while queue and fetched_during_discovery < min(max_pages, 80) and consecutive_net_failures < 2:
                url, depth = queue.popleft()
                if url in visited or depth > 2:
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
                            if self.robots.is_allowed(child) and child not in discovered:
                                discovered.add(child)
                                if depth + 1 <= 2:
                                    queue.append((child, depth + 1))
                elif url not in self.pages or self.pages[url].status_code == 0:
                    # Only treat as network failure if it was not cleanly recorded as 404/410
                    consecutive_net_failures += 1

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

            # Avoid poisoning discovered_urls with unreachable seed paths when completely offline
            if consecutive_net_failures >= 2 and not any_changed_during_discovery:
                logger.warning("LiveWebsite discovery aborted early: host unreachable after consecutive network failures.")
                return self.discovered_urls

        with self._lock:
            self.discovered_urls.update(discovered)
            self.last_discovery_at = time.time()
            self._save_manifest()

        logger.info(f"LiveWebsite discovery complete: {len(self.discovered_urls)} public URLs tracked.")
        return self.discovered_urls

    def start_background_discovery(self) -> None:
        """Runs initial site discovery asynchronously so startup never blocks."""
        if not self.enabled:
            return
        t = threading.Thread(target=self._safe_discover_bg, daemon=True, name="live-web-discovery")
        t.start()

    def _safe_discover_bg(self) -> None:
        try:
            self.discover_site(force=False)
        except Exception as e:
            logger.warning(f"Background site discovery failed: {e}")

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
        with self._lock:
            existing = self.pages.get(norm)
            if existing and not force and now < existing.expires_at:
                return None if existing.deleted else existing

        req_headers: Dict[str, str] = {}
        if existing and not force:
            if existing.etag:
                req_headers["If-None-Match"] = existing.etag
            if existing.last_modified:
                req_headers["If-Modified-Since"] = existing.last_modified

        resp = self._http_get(norm, extra_headers=req_headers, client=client, max_retries=max_retries)
        if resp is None:
            # Network failure/timeout — mark cached record as unverified fallback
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
        if "html" not in content_type and "xhtml" not in content_type:
            return None

        raw_bytes = resp.content[:LIVE_WEB_MAX_PAGE_BYTES]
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

        changed = existing is None or existing.deleted or existing.content_hash != content_hash
        rec = PageRecord(
            url=norm,
            title=title,
            description=desc,
            section=_infer_section(norm),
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
            for child in all_links:
                self.discovered_urls.add(child)
            if changed:
                self._index_page_chunks(rec, rebuild_bm25=rebuild_bm25)
            self._save_manifest()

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
        if self._chroma is not None:
            try:
                self._chroma._collection.delete(where={"source_url": url})
            except Exception as e:
                logger.warning(f"LiveWebsite failed to delete Chroma chunks for {url}: {e}")
        self._rebuild_live_bm25()

    def _index_page_chunks(self, rec: PageRecord, rebuild_bm25: bool = True) -> None:
        if not rec.text:
            return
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
            base_doc = Document(
                page_content=rec.text,
                metadata={
                    "source": rec.title or rec.url,
                    "source_url": rec.url,
                    "source_type": "live_web",
                    "section": rec.section,
                    "fetched_at": rec.fetched_at_iso,
                    "content_hash": rec.content_hash,
                    "department": "General",
                    "page": 1,
                },
            )
            chunks = splitter.split_documents([base_doc])
            for i, ch in enumerate(chunks):
                ch.metadata["chunk_id"] = i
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
        all_docs: List[Document] = []
        for rec in self.pages.values():
            if rec.deleted or not rec.text:
                continue
            doc = Document(
                page_content=rec.text,
                metadata={
                    "source": rec.title or rec.url,
                    "source_url": rec.url,
                    "source_type": "live_web",
                    "section": rec.section,
                    "fetched_at": rec.fetched_at_iso,
                    "content_hash": rec.content_hash,
                    "department": "General",
                    "page": 1,
                },
            )
            chunks = splitter.split_documents([doc])
            for i, ch in enumerate(chunks):
                ch.metadata["chunk_id"] = i
            all_docs.extend(chunks)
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

        fac_url = f"{self.base_url}/faculty-search"
        resp = self._http_get(fac_url, client=client)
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
        with self._build_client() as client:
            return self._fetch_single_url(norm, client=client, force=force, max_retries=max_retries)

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

        for url in candidates:
            rec = pages_snap.get(url)
            if rec and rec.deleted:
                continue
            path = urlparse(url).path.lower()
            if path.endswith(".pdf"):
                continue
            path_tokens = set(re.findall(r"[a-z0-9]+", path))
            title_l = (rec.title.lower() if rec else "")
            desc_l = (rec.description.lower() if rec else "")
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
                if tok in desc_l:
                    score += 2.0
                if tok in text_l:
                    score += 1.5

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
            with self._build_client() as client:
                for u in selected_urls:
                    rec = self._fetch_single_url(u, client=client, force=False)
                    if rec is not None and not rec.deleted and rec.text:
                        fetched_records.append(rec)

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
