"""
Fast (O(1) at each level) syllabus index — program -> regulation ->
semester(1-8) -> course list, built once at startup from
lib/syllabus-data.ts. Never embedded into ChromaDB.
"""
import json
import logging
import os
import re
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config import CHROMA_PERSIST_DIR
from data_paths import FRONTEND_ROOT
from ingest.syllabus_ingest import ingest_syllabus

logger = logging.getLogger(__name__)

_TITLE_STOPWORDS = {"and", "for", "the", "with", "using", "of", "in", "to", "a", "an"}


class SyllabusIndex:
    def __init__(self, ts_file_path: str = "lib/syllabus-data.ts"):
        self.data: Dict[str, Dict[str, Dict[int, List[Dict[str, str]]]]] = ingest_syllabus(ts_file_path)
        self._pdf_pages_cache: Dict[str, List[Tuple[int, str]]] = {}
        self._subject_page_cache: Dict[Tuple[str, str, str], Optional[int]] = {}
        self._pdf_locks: Dict[str, threading.Lock] = {}
        self._pdf_meta_lock = threading.Lock()
        self._prewarm_started = False
        self._disk_cache_path = Path(CHROMA_PERSIST_DIR) / "syllabus_pdf_cache.json"
        self._load_disk_cache()
        total = sum(len(sems) for regs in self.data.values() for sems in regs.values())
        logger.info(f"SyllabusIndex: built {len(self.data)} programs, {total} regulation-semester entries")

    def _get_pdf_lock(self, key: str) -> threading.Lock:
        with self._pdf_meta_lock:
            lock = self._pdf_locks.get(key)
            if lock is None:
                lock = threading.Lock()
                self._pdf_locks[key] = lock
            return lock

    def _load_disk_cache(self) -> None:
        try:
            if not self._disk_cache_path.is_file():
                return
            with open(self._disk_cache_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if not isinstance(raw, dict):
                return
            for key, entry in raw.items():
                if not isinstance(entry, dict):
                    continue
                p = Path(key)
                if not p.is_file():
                    continue
                st = p.stat()
                if entry.get("mtime_ns") == st.st_mtime_ns and entry.get("size") == st.st_size:
                    pages = [(int(item[0]), str(item[1])) for item in entry.get("pages", []) if isinstance(item, list) and len(item) == 2]
                    if pages:
                        self._pdf_pages_cache[str(p.resolve())] = pages
        except Exception as e:
            logger.debug(f"SyllabusIndex: skipped disk cache load: {e}")

    def _save_disk_cache(self) -> None:
        try:
            self._disk_cache_path.parent.mkdir(parents=True, exist_ok=True)
            payload: Dict[str, Any] = {}
            with self._pdf_meta_lock:
                items = list(self._pdf_pages_cache.items())
            for key, pages in items:
                p = Path(key)
                if not p.is_file() or not pages:
                    continue
                st = p.stat()
                payload[key] = {
                    "mtime_ns": st.st_mtime_ns,
                    "size": st.st_size,
                    "pages": [[int(pn), txt] for pn, txt in pages],
                }
            tmp_path = self._disk_cache_path.with_suffix(".tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(payload, f)
            tmp_path.replace(self._disk_cache_path)
        except Exception as e:
            logger.debug(f"SyllabusIndex: failed saving disk cache: {e}")

    def start_background_prewarm(self) -> None:
        """Warm combined syllabus PDFs in background after server readiness."""
        with self._pdf_meta_lock:
            if self._prewarm_started:
                return
            self._prewarm_started = True

        def _worker() -> None:
            syl_dir = Path(FRONTEND_ROOT) / "public" / "syllabus"
            if not syl_dir.is_dir():
                return
            # Prioritize combined syllabus PDFs (top-level public/syllabus/*.pdf)
            combined = sorted(syl_dir.glob("*.pdf"), key=lambda p: (0 if "cse-r22" in p.name else 1, p.name))
            for pdf_file in combined:
                try:
                    self._load_pdf_pages(pdf_file)
                except Exception:
                    pass

        threading.Thread(target=_worker, daemon=True, name="syllabus-pdf-prewarm").start()

    def is_empty(self) -> bool:
        return not self.data

    def get_programs(self) -> List[str]:
        return list(self.data.keys())

    def get_regulations(self, program: str) -> List[str]:
        return list(self.data.get(program.lower(), {}).keys())

    def get_courses(self, program: str, regulation: str, sem: int) -> List[Dict[str, str]]:
        return self.data.get(program.lower(), {}).get(regulation.lower(), {}).get(sem, [])

    def _load_pdf_pages(self, pdf_path: Path) -> List[Tuple[int, str]]:
        key = str(pdf_path.resolve())
        if key in self._pdf_pages_cache:
            return self._pdf_pages_cache[key]
        with self._get_pdf_lock(key):
            if key in self._pdf_pages_cache:
                return self._pdf_pages_cache[key]
            pages: List[Tuple[int, str]] = []
            try:
                import pypdf
                reader = pypdf.PdfReader(str(pdf_path))
                for idx, page in enumerate(reader.pages):
                    pages.append((idx + 1, page.extract_text() or ""))
            except Exception as e:
                logger.warning(f"SyllabusIndex: failed to read PDF pages for {pdf_path}: {e}")
            self._pdf_pages_cache[key] = pages
            if pages:
                self._save_disk_cache()
            return pages

    def _find_subject_start_page(
        self,
        program: str,
        regulation: str,
        code: str,
        title: str,
        pdf_path: Path,
    ) -> Optional[int]:
        cache_key = (str(pdf_path.resolve()), code.upper(), title.lower())
        if cache_key in self._subject_page_cache:
            return self._subject_page_cache[cache_key]

        pages = self._load_pdf_pages(pdf_path)
        if not pages:
            self._subject_page_cache[cache_key] = None
            return None

        all_codes = {
            c["code"].upper()
            for courses in self.data.get(program.lower(), {}).get(regulation.lower(), {}).values()
            for c in courses
            if c.get("code")
        }
        code_up = code.strip().upper()
        title_words = [
            w for w in re.findall(r"[a-z]{3,}", (title or "").lower())
            if w not in _TITLE_STOPWORDS
        ]
        expects_lab = any(k in (title or "").lower() for k in ("lab", "laboratory", "workshop"))

        best_page: Optional[int] = None
        best_score = -1.0

        for phys_p, txt in pages:
            up = txt.upper()
            if code_up not in up:
                continue
            if "COURSE STRUCTURE" in up or "TABLE OF CONTENTS" in up:
                continue
            if sum(1 for k in all_codes if k in up) >= 4:
                continue

            lines = [l.strip() for l in txt.splitlines() if l.strip()]
            head_text = " ".join(lines[:10]).lower()
            top_block_up = " ".join(lines[:15]).upper()

            title_hits = sum(1 for w in title_words if w in head_text)
            title_ratio = title_hits / max(len(title_words), 1)

            # Skip prerequisite/reference mentions when the top header isn't this subject
            if title_ratio < 0.5 and re.search(
                r"pre-?requisites?[^.\n]{0,120}" + re.escape(code_up), up
            ):
                continue

            head_has_lab = bool(re.search(r"\b(?:lab|laboratory|workshop)\b", " ".join(lines[:6]).lower()))
            if not expects_lab and head_has_lab:
                continue

            in_top_code = code_up in top_block_up
            if not (title_ratio >= 0.5 or (in_top_code and title_ratio >= 0.25)):
                continue

            score = (2.5 if in_top_code else 0.0) + (title_ratio * 5.0) - (phys_p * 0.001)
            if score > best_score:
                best_score = score
                best_page = phys_p

        # Only return an actual interior physical starting page (never mass-link to page 1)
        if best_page is not None and best_page <= 1:
            best_page = None
        self._subject_page_cache[cache_key] = best_page
        return best_page

    def get_courses_with_links(
        self,
        program: str,
        regulation: str,
        sem: int,
        complete_pdf_url: Optional[str] = None,
        complete_pdf_path: Optional[Path] = None,
    ) -> List[Dict[str, str]]:
        """
        Return courses with the highest-priority verified destination:
        1) Official individual subject PDF URL if present in syllabus-data.ts
        2) Exact physical starting page `#page=N` inside the combined syllabus PDF
        3) Plain empty `pdf` string when no reliable individual destination exists
        """
        raw_courses = self.get_courses(program, regulation, sem)
        resolved: List[Dict[str, str]] = []
        has_combined = bool(complete_pdf_url and complete_pdf_path and complete_pdf_path.exists())
        for c in raw_courses:
            item = dict(c)
            if not item.get("pdf") and has_combined:
                page_num = self._find_subject_start_page(
                    program, regulation, item["code"], item["title"], complete_pdf_path
                )
                if page_num:
                    item["pdf"] = f"{complete_pdf_url}#page={page_num}"
            resolved.append(item)
        return resolved

    def find_course_by_code(self, code: str) -> List[Dict[str, Any]]:
        """Searches the small, fully in-memory structure for a matching
        course code — still no external I/O or vector search involved."""
        code_norm = code.strip().lower()
        matches: List[Dict[str, Any]] = []
        for program, regs in self.data.items():
            for regulation, sems in regs.items():
                for sem_num, courses in sems.items():
                    for course in courses:
                        if course["code"].strip().lower() == code_norm:
                            matches.append({**course, "program": program, "regulation": regulation, "sem": sem_num})
        return matches
