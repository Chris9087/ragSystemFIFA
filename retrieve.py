"""Milestone 4 — Retrieval step.

Provides retrieve(query, k) against the ChromaDB collection built by embed.py,
and a test harness that runs the 5 evaluation questions from planning.md so you
can eyeball retrieval quality BEFORE wiring in an LLM (Milestone 5).

Run:  python retrieve.py            # runs the 5 eval questions
      python retrieve.py "your question here"   # ad-hoc single query
"""

import sys

import chromadb
from sentence_transformers import SentenceTransformer

CHROMA_DIR      = "chroma_db"
COLLECTION_NAME = "worldcup_chunks"
MODEL_NAME      = "all-MiniLM-L6-v2"
TOP_K           = 5                  # planning.md: k = 5 per query

# Lazily loaded singletons so importing this module (from M5) is cheap.
_model = None
_collection = None


def _get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def _get_collection():
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(path=CHROMA_DIR)
        _collection = client.get_collection(COLLECTION_NAME)
    return _collection


def retrieve(query: str, k: int = TOP_K) -> list:
    """Return the top-k chunks most relevant to `query`.

    Each result is a dict: {text, source_name, source_url, chunk_index,
    distance}. Lower distance = more similar (cosine).
    """
    model = _get_model()
    collection = _get_collection()

    query_emb = model.encode(
        [query], normalize_embeddings=True
    ).tolist()

    res = collection.query(
        query_embeddings=query_emb,
        n_results=k,
        include=["documents", "metadatas", "distances"],
    )

    # Chroma returns lists-of-lists (one row per query); we sent one query.
    results = []
    for doc, meta, dist in zip(
        res["documents"][0], res["metadatas"][0], res["distances"][0]
    ):
        results.append({
            "text":         doc,
            "source_name":  meta.get("source_name", "?"),
            "source_url":   meta.get("source_url", "?"),
            "chunk_index":  meta.get("chunk_index", -1),
            "distance":     dist,
        })
    return results


# ---------------------------------------------------------------------------
# Evaluation harness — the 5 test questions from planning.md
# ---------------------------------------------------------------------------

EVAL_QUESTIONS = [
    "What do I need to ride NJ TRANSIT or shuttle to the stadium on World Cup matchdays?",
    "What station do fans transfer through to reach Meadowlands service?",
    "When do MetLife parking lots usually open and close for events?",
    "What is the NYC $26 World Cup dining program called?",
    "Name three restaurants mentioned in coverage of the $26 dining program.",
]


def _print_results(query: str, results: list):
    print("\n" + "=" * 78)
    print(f"QUERY: {query}")
    print("=" * 78)
    for rank, r in enumerate(results, 1):
        preview = r["text"][:280].replace("\n", " ")
        if len(r["text"]) > 280:
            preview += "..."
        print(f"\n  [{rank}] {r['source_name']} (chunk #{r['chunk_index']}, "
              f"distance={r['distance']:.4f})")
        print(f"      {preview}")


def run_eval():
    for q in EVAL_QUESTIONS:
        _print_results(q, retrieve(q))
    print("\n" + "=" * 78)
    print("Inspect each result above: does the top-1 chunk actually contain the")
    print("answer? If not, the problem is retrieval/chunking, not generation —")
    print("fix it here before Milestone 5.")
    print("=" * 78)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
        _print_results(query, retrieve(query))
    else:
        run_eval()
