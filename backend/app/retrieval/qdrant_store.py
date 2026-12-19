"""Permission-filtered Qdrant vector retriever."""

import asyncio
import contextlib
from collections.abc import Sequence
from typing import Any, Protocol

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchAny,
    PayloadSchemaType,
    VectorParams,
)

from app.security.policy import can_access_groups


class EmbeddingProvider(Protocol):
    """Protocol for async/sync query embedding providers."""

    def embed_query(self, text: str) -> list[float]:
        """Embed a single query string."""
        ...


class OpenAIEmbeddingAdapter:
    """Thin adapter around LangChain OpenAIEmbeddings."""

    def __init__(self, api_key: str, model: str = "text-embedding-3-small") -> None:
        from langchain_openai import OpenAIEmbeddings
        from pydantic import SecretStr

        self._embeddings = OpenAIEmbeddings(api_key=SecretStr(api_key), model=model)

    def embed_query(self, text: str) -> list[float]:
        return self._embeddings.embed_query(text)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embeddings.embed_documents(texts)


class RetrievedChunkDict(dict[str, Any]):
    """Typed dictionary shape for retrieved chunks stored in LangGraph state."""


class PermissionFilteredRetriever:
    """Wraps Qdrant search with mandatory pre-retrieval permission filtering.

    Security invariants:
    - Fails closed (returns []) if user_groups is empty.
    - Always attaches a Qdrant MatchAny filter on authorized_groups.
    - Performs a secondary Python-side permission check on returned payloads.
    """

    def __init__(
        self,
        client: QdrantClient,
        collection_name: str,
        embedder: EmbeddingProvider,
        default_top_k: int = 5,
    ) -> None:
        self.client = client
        self.collection_name = collection_name
        self.embedder = embedder
        self.default_top_k = default_top_k

    def ping(self) -> bool:
        """Check whether Qdrant responds to a lightweight metadata call."""
        try:
            self.client.get_collections()
            return True
        except Exception:
            return False

    def ensure_collection(self, vector_size: int = 1536, recreate: bool = False) -> None:
        """Create the knowledge collection and authorized_groups keyword index."""
        exists = self.client.collection_exists(self.collection_name)
        if exists and recreate:
            self.client.delete_collection(self.collection_name)
            exists = False
        if not exists:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )
            with contextlib.suppress(Exception):
                self.client.create_payload_index(
                    collection_name=self.collection_name,
                    field_name="authorized_groups",
                    field_schema=PayloadSchemaType.KEYWORD,
                )

    def _build_permission_filter(self, user_groups: Sequence[str]) -> Filter:
        normalized = sorted({g.strip().lower() for g in user_groups if g and g.strip()})
        return Filter(
            must=[
                FieldCondition(
                    key="authorized_groups",
                    match=MatchAny(any=normalized),
                )
            ]
        )

    def search_sync(
        self,
        query: str,
        user_groups: Sequence[str],
        top_k: int | None = None,
    ) -> list[dict[str, Any]]:
        """Execute permission-filtered vector search synchronously."""
        if not user_groups:
            return []
        normalized_groups = sorted({g.strip().lower() for g in user_groups if g and g.strip()})
        if not normalized_groups:
            return []

        query_vector = self.embedder.embed_query(query)
        perm_filter = self._build_permission_filter(normalized_groups)
        limit = top_k or self.default_top_k

        if hasattr(self.client, "query_points"):
            response = self.client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                query_filter=perm_filter,
                limit=limit,
                with_payload=True,
            )
            points = response.points
        else:
            points = self.client.search(  # type: ignore[attr-defined]
                collection_name=self.collection_name,
                query_vector=query_vector,
                query_filter=perm_filter,
                limit=limit,
                with_payload=True,
            )

        results: list[dict[str, Any]] = []
        for point in points:
            payload = point.payload or {}
            doc_groups = payload.get("authorized_groups") or []
            # Secondary defense-in-depth authorization check.
            if not can_access_groups(normalized_groups, doc_groups):
                continue
            results.append(
                {
                    "doc_id": str(payload.get("doc_id", "")),
                    "chunk_id": str(payload.get("chunk_id", "")),
                    "title": str(payload.get("title", "")),
                    "authorized_groups": [str(g) for g in doc_groups],
                    "version": str(payload.get("version", "1.0")),
                    "last_updated": str(payload.get("last_updated", "")),
                    "content": str(payload.get("content", "")),
                    "score": float(getattr(point, "score", 0.0) or 0.0),
                }
            )
        return results

    async def search(
        self,
        query: str,
        user_groups: Sequence[str],
        top_k: int | None = None,
    ) -> list[dict[str, Any]]:
        """Execute permission-filtered vector search without blocking the event loop."""
        return await asyncio.to_thread(self.search_sync, query, user_groups, top_k)
