"""
Phase 4/5 Performance & Concurrency Benchmark — measures actual cold startup,
deterministic latency, cached vs uncached latency, live retrieval latency,
concurrent stampede coalescing, median & p95 timings, and memory RSS.
"""
import asyncio
import os
import statistics
import sys
import time

os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from chatbot import CollegeAssistant


def _percentile(values, p):
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, int(round((p / 100.0) * (len(s) - 1))))
    return s[idx]


def _get_rss_mb() -> float:
    try:
        import psutil
        return psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            counters = _PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(counters)
            ctypes.windll.kernel32.GetCurrentProcess.restype = wintypes.HANDLE
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return counters.WorkingSetSize / (1024 * 1024)
        except Exception:
            pass
    try:
        import subprocess
        out = subprocess.check_output(
            ["tasklist", "/FI", f"PID eq {os.getpid()}", "/FO", "CSV", "/NH"],
            text=True,
        )
        # "python.exe","1234","Console","1","456,789 K"
        kb_str = out.strip().split('","')[-1].replace(",", "").replace(" K", "").replace('"', "").strip()
        return float(kb_str) / 1024.0
    except Exception:
        pass
    return 0.0


async def run_benchmark():
    t_cpu0 = time.process_time()
    t_init0 = time.perf_counter()
    assistant = CollegeAssistant()
    cold_startup_s = time.perf_counter() - t_init0

    rss_mb = _get_rss_mb()

    det_queries = [
        "Hi",
        "Thank you",
        "R22 CSE 3-1",
        "Python",
        "asdfqwer",
        "What is the EAMCET cutoff rank for CSE BC-B?",
        "SCOPE club",
    ]
    det_times_ms = []
    for i, q in enumerate(det_queries):
        t0 = time.perf_counter()
        await assistant.chat(q, session_id=f"bench_det_{i}")
        det_times_ms.append((time.perf_counter() - t0) * 1000)

    # Cached vs uncached live/RAG queries
    uncached_queries = [
        "Who is the current CSE HOD?",
        "Tell me about CSE department",
        "Tell me about admissions.",
        "What is the highest package in 2026?",
    ]
    uncached_ms = []
    for i, q in enumerate(uncached_queries):
        t0 = time.perf_counter()
        await assistant.chat(q, session_id=f"bench_uncached_{i}")
        uncached_ms.append((time.perf_counter() - t0) * 1000)

    cached_ms = []
    for i, q in enumerate(uncached_queries):
        t0 = time.perf_counter()
        await assistant.chat(q, session_id=f"bench_cached_{i}")
        cached_ms.append((time.perf_counter() - t0) * 1000)

    # Concurrent mixed burst (12 requests)
    burst_queries = [
        "Hi", "R22 CSE 3-1", "Who is the current CSE HOD?", "SCOPE club",
        "Python", "Tell about ECE", "Who is Marri Laxman Reddy?", "Fees",
        "Tell me about admissions.", "Cricket", "AIML HOD", "R22 AIML 2-1",
    ]
    t_burst0 = time.perf_counter()
    await asyncio.gather(*(assistant.chat(q, session_id=f"bench_burst_{i}") for i, q in enumerate(burst_queries)))
    burst_total_ms = (time.perf_counter() - t_burst0) * 1000

    cpu_elapsed_s = time.process_time() - t_cpu0
    rss_end_mb = _get_rss_mb()
    all_warm = det_times_ms + cached_ms
    print("\n=== MEASURED PERFORMANCE REPORT ===")
    print(f"Cold CollegeAssistant startup: {cold_startup_s:.2f}s | Initial RSS: {rss_mb:.1f} MB | Peak/End RSS: {rss_end_mb:.1f} MB | CPU time: {cpu_elapsed_s:.2f}s")
    print(f"Deterministic/ambiguous/syllabus (n={len(det_times_ms)}): median={statistics.median(det_times_ms):.1f}ms, p95={_percentile(det_times_ms, 95):.1f}ms, max={max(det_times_ms):.1f}ms")
    print(f"Uncached live/RAG (n={len(uncached_ms)}): median={statistics.median(uncached_ms):.1f}ms, p95={_percentile(uncached_ms, 95):.1f}ms, max={max(uncached_ms):.1f}ms")
    print(f"Cached response hits (n={len(cached_ms)}): median={statistics.median(cached_ms):.1f}ms, p95={_percentile(cached_ms, 95):.1f}ms, max={max(cached_ms):.1f}ms")
    print(f"All warm/deterministic (n={len(all_warm)}): median={statistics.median(all_warm):.1f}ms, p95={_percentile(all_warm, 95):.1f}ms")
    print(f"Concurrent 12-request burst wall time: {burst_total_ms:.1f}ms ({burst_total_ms/len(burst_queries):.1f}ms avg)")


if __name__ == "__main__":
    asyncio.run(run_benchmark())
