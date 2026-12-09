import os
import sys

# Ensure chatbot root is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from chatbot import CollegeAssistant
from config import CHROMA_PERSIST_DIR, BM25_INDEX_PATH
import chromadb
from hybrid_retriever import BM25Index

COLLECTION_NAME = "mlrit_knowledge_base"

def test_persistence():
    print("=== TEST 3: PERSISTENCE & FRESH-START AUDIT ===")
    
    # 1. Inspect ChromaDB directly from disk
    print(f"[1] Connecting to ChromaDB directory: {CHROMA_PERSIST_DIR}")
    client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
    collections = client.list_collections()
    col_names = [c.name for c in collections]
    print(f"    Available collections: {col_names}")
    assert COLLECTION_NAME in col_names, f"Missing '{COLLECTION_NAME}' collection in ChromaDB!"
    col = client.get_collection(COLLECTION_NAME)
    chroma_count = col.count()
    print(f"    ChromaDB chunk count: {chroma_count} chunks")
    assert chroma_count == 267, f"Expected 267 chunks, found {chroma_count}"

    # 2. Inspect BM25 directly from disk
    print(f"[2] Loading BM25 Index from disk: {BM25_INDEX_PATH}")
    assert os.path.exists(BM25_INDEX_PATH), f"BM25 index file not found at {BM25_INDEX_PATH}"
    bm25 = BM25Index(persist_path=BM25_INDEX_PATH)
    is_empty = bm25.is_empty()
    print(f"    BM25 is_empty: {is_empty}")
    print(f"    BM25 document count: {len(bm25.documents)}")
    assert is_empty is False, "BM25 index is unexpectedly empty"
    assert len(bm25.documents) == 267, f"Expected 267 BM25 docs, found {len(bm25.documents)}"

    # 3. Instantiate CollegeAssistant cleanly (fresh startup)
    print("[3] Instantiating CollegeAssistant cleanly...")
    assistant = CollegeAssistant()
    print("    CollegeAssistant instantiated.")

    # 4. Verify Placement Index persistence
    p_idx = assistant.placement_index
    print(f"[4] Verifying PlacementIndex:")
    print(f"    Year stats count: {len(p_idx.year_stats)} years (2021-2026)")
    print(f"    All-time top package: {p_idx.highest_package()} LPA")
    print(f"    Latest batch (2026) offers: {p_idx.latest_year_stat()['offers']} offers")
    print(f"    Placement rate: {p_idx.placement_rate}")
    print(f"    Contacts count: {len(p_idx.contacts)}")
    print(f"    Recruiters count: {len(p_idx.recruiters)}")
    assert len(p_idx.year_stats) == 6, f"Expected 6 years of stats, got {len(p_idx.year_stats)}"
    assert p_idx.highest_package() == 58.0, f"Expected 58 LPA, got {p_idx.highest_package()}"
    assert p_idx.placement_rate == "81%", f"Expected 81%, got {p_idx.placement_rate}"
    assert len(p_idx.contacts) >= 2, f"Expected at least 2 contacts, got {len(p_idx.contacts)}"

    # 5. Verify Department & Faculty Index persistence
    print(f"[5] Verifying Faculty & Department Indexes:")
    f_idx = assistant.faculty_index
    d_idx = assistant.department_index
    print(f"    Faculty records count: {len(f_idx.records)}")
    print(f"    Departments count in DepartmentIndex: {len(d_idx.by_slug)}")
    assert len(f_idx.records) > 200, f"Expected >200 faculty records, got {len(f_idx.records)}"
    assert len(d_idx.by_slug) >= 10, f"Expected >=10 departments, got {len(d_idx.by_slug)}"

    # 6. Verify No Duplicate Ingestion
    # Ensure chunk count remains identical after initialization
    post_count = col.count()
    print(f"[6] Checking chunk count after initialization: {post_count}")
    assert post_count == chroma_count, f"Accidental duplicate ingestion detected! Count changed from {chroma_count} to {post_count}"
    print("    No duplicate ingestion confirmed (chunk count stable at 267).")

    print("\n>>> ALL PERSISTENCE CHECKS PASSED SUCCESSFULLY! <<<\n")

if __name__ == "__main__":
    test_persistence()
