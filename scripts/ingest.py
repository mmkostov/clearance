"""Standalone script to chunk, embed, and index all 45 knowledge documents into Qdrant."""

import argparse
import sys
import uuid
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct

# Ensure backend package is importable when invoked as a script.
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.config import get_settings  # noqa: E402
from app.retrieval.loader import chunk_document, load_all_documents  # noqa: E402
from app.retrieval.qdrant_store import (  # noqa: E402
    OpenAIEmbeddingAdapter,
    PermissionFilteredRetriever,
)


def ingest(
    *,
    knowledge_dir: Path,
    recreate: bool = False,
    batch_size: int = 32,
) -> int:
    """Load, chunk, embed, and upsert documents into Qdrant."""
    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY must be set in .env or the environment to run ingestion.")

    docs = load_all_documents(knowledge_dir)
    if not docs:
        raise RuntimeError(f"No markdown documents found in {knowledge_dir}")

    chunks = []
    for doc in docs:
        chunks.extend(chunk_document(doc))

    print(f"Loaded {len(docs)} documents -> {len(chunks)} chunks.")

    embedder = OpenAIEmbeddingAdapter(
        api_key=settings.openai_api_key,
        model=settings.openai_embedding_model,
    )
    client = QdrantClient(
        url=settings.qdrant_url,
        api_key=settings.qdrant_api_key or None,
    )
    retriever = PermissionFilteredRetriever(
        client=client,
        collection_name=settings.qdrant_collection,
        embedder=embedder,
        default_top_k=settings.retrieval_top_k,
    )
    retriever.ensure_collection(vector_size=1536, recreate=recreate)

    total_upserted = 0
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        vectors = embedder.embed_documents([c.content for c in batch])
        points = [
            PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_URL, chunk.chunk_id)),
                vector=vec,
                payload={
                    "doc_id": chunk.doc_id,
                    "chunk_id": chunk.chunk_id,
                    "title": chunk.title,
                    "authorized_groups": chunk.authorized_groups,
                    "version": chunk.version,
                    "last_updated": chunk.last_updated,
                    "content": chunk.content,
                },
            )
            for chunk, vec in zip(batch, vectors, strict=True)
        ]
        client.upsert(collection_name=settings.qdrant_collection, points=points)
        total_upserted += len(points)
        print(f"Indexed {total_upserted}/{len(chunks)} chunks...")

    print(
        f"Done. Collection '{settings.qdrant_collection}' now contains {total_upserted} indexed chunks."
    )
    return total_upserted


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest Clearance knowledge documents into Qdrant.")
    parser.add_argument(
        "--knowledge-dir",
        type=Path,
        default=ROOT_DIR / "knowledge",
        help="Path to the knowledge directory containing markdown files.",
    )
    parser.add_argument(
        "--recreate",
        action="store_true",
        help="Drop and recreate the Qdrant collection before indexing.",
    )
    args = parser.parse_args()
    ingest(knowledge_dir=args.knowledge_dir, recreate=args.recreate)


if __name__ == "__main__":
    main()
