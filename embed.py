"""Milestone 4 — Embedding step.

Loads all chunk JSON files produced by ingest.py, embeds each chunk's text with
the all-MiniLM-L6-v2 sentence-transformer (local, no API key), and stores the
vectors in a persistent ChromaDB collection along with source metadata used
later for attribution.

Run:  python embed.py
"""

import json
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

CHUNKS_DIR      = Path("data") / "chunks"
CHROMA_DIR      = "chroma_db"                 # persistent on-disk store (gitignored)
COLLECTION_NAME = "worldcup_chunks"
MODEL_NAME      = "all-MiniLM-L6-v2"
BATCH_SIZE      = 64


def load_chunks() -> list:
    """Read every *_chunks.json file and flatten into one list of chunk dicts."""
    all_chunks = []
    for path in sorted(CHUNKS_DIR.glob("*_chunks.json")):
        chunks = json.loads(path.read_text(encoding="utf-8"))
        all_chunks.extend(chunks)
    return all_chunks


def build_collection():
    chunks = load_chunks()
    if not chunks:
        print("No chunks found in data/chunks/. Run ingest.py first.")
        return

    print(f"Loaded {len(chunks)} chunks from {CHUNKS_DIR}")

    # --- Embedding model (downloads ~80MB on first run, then cached locally) ---
    print(f"Loading embedding model: {MODEL_NAME} ...")
    model = SentenceTransformer(MODEL_NAME)

    # --- ChromaDB persistent client ---
    client = chromadb.PersistentClient(path=CHROMA_DIR)

    # Start fresh each run so re-ingested chunks don't pile up as duplicates.
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass  # collection didn't exist yet
    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},   # cosine matches MiniLM's normalized vectors
    )

    # --- Build the parallel arrays ChromaDB expects ---
    documents = [c["text"] for c in chunks]
    metadatas = [
        {
            "source_name":  c["source_name"],
            "source_url":   c["source_url"],
            "chunk_index":  c["chunk_index"],
            "token_count":  c["token_count"],
        }
        for c in chunks
    ]
    # Unique, stable id per chunk: "<slug-ish source>__<index>" can collide across
    # sources that share an index, so prefix with the global position too.
    ids = [f"chunk-{i}" for i in range(len(chunks))]

    # --- Embed in batches and add to the collection ---
    print("Embedding and storing chunks ...")
    for start in range(0, len(chunks), BATCH_SIZE):
        end = start + BATCH_SIZE
        batch_docs = documents[start:end]
        embeddings = model.encode(
            batch_docs,
            normalize_embeddings=True,        # unit vectors → cosine distance is clean
            show_progress_bar=False,
        ).tolist()
        collection.add(
            ids=ids[start:end],
            documents=batch_docs,
            embeddings=embeddings,
            metadatas=metadatas[start:end],
        )
        print(f"  stored {min(end, len(chunks))}/{len(chunks)}")

    print(f"\nDone. {collection.count()} chunks embedded in "
          f"collection '{COLLECTION_NAME}' at ./{CHROMA_DIR}")


if __name__ == "__main__":
    build_collection()
