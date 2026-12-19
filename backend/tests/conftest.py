"""Shared pytest fixtures for Clearance backend tests."""

import hashlib
import uuid
from typing import Any

import pytest
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct

from app.graph.llm import LLMResult
from app.persistence.database import Database
from app.persistence.repositories import (
    ApprovalRepository,
    ConversationRepository,
    ToolDataRepository,
)
from app.retrieval.qdrant_store import PermissionFilteredRetriever
from app.schemas.llm import (
    ClaimItem,
    GradeDecision,
    GroundedAnswer,
    RewrittenQuery,
    RouterDecision,
    VerificationDecision,
)


class FakeEmbedder:
    """Deterministic bag-of-words hashed embedder for in-memory Qdrant tests."""

    def __init__(self, dim: int = 64) -> None:
        self.dim = dim

    def _vec(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for raw in text.lower().split():
            tok = raw.strip(".,?!:;()[]\"'")
            if len(tok) < 2:
                continue
            digest = hashlib.sha256(tok.encode("utf-8")).digest()
            idx = digest[0] % self.dim
            vec[idx] += 1.0
        norm = sum(x * x for x in vec) ** 0.5
        return [x / norm for x in vec] if norm > 0 else vec

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]


class ConfigurableFakeLLM:
    """Mock LLM service allowing tests to override any node response cleanly."""

    def __init__(self) -> None:
        self.router_decision = RouterDecision(
            intent="knowledge_question",
            reason="Default knowledge route.",
        )
        self.grade_sequence: list[GradeDecision] = [
            GradeDecision(sufficient=True, reason="Evidence found.")
        ]
        self.rewrite_query = "production deployment pipeline canary"
        self.answer_factory: Any = None
        self.verification_decision = VerificationDecision(
            all_supported=True,
            reason="All claims supported.",
        )
        self.route_calls = 0
        self.grade_calls = 0
        self.rewrite_calls = 0
        self.answer_calls = 0
        self.verify_calls = 0

    async def route(self, query: str) -> LLMResult[RouterDecision]:
        self.route_calls += 1
        return LLMResult(data=self.router_decision, input_tokens=10, output_tokens=5, total_tokens=15)

    async def grade(self, query: str, formatted_chunks: str) -> LLMResult[GradeDecision]:
        idx = min(self.grade_calls, len(self.grade_sequence) - 1)
        self.grade_calls += 1
        return LLMResult(data=self.grade_sequence[idx], input_tokens=20, output_tokens=5, total_tokens=25)

    async def rewrite(self, original_query: str, reason: str) -> LLMResult[RewrittenQuery]:
        self.rewrite_calls += 1
        return LLMResult(
            data=RewrittenQuery(query=self.rewrite_query),
            input_tokens=15,
            output_tokens=5,
            total_tokens=20,
        )

    async def generate_answer(
        self, query: str, formatted_chunks: str
    ) -> LLMResult[GroundedAnswer]:
        self.answer_calls += 1
        if self.answer_factory is not None:
            return LLMResult(data=self.answer_factory(query, formatted_chunks))
        marker = 'chunk_id="'
        chunk_id = "UNKNOWN"
        pos = formatted_chunks.find(marker)
        if pos != -1:
            start = pos + len(marker)
            end = formatted_chunks.find('"', start)
            chunk_id = formatted_chunks[start:end]
        return LLMResult(
            data=GroundedAnswer(
                answer="Grounded answer based on authorized documentation.",
                claims=[
                    ClaimItem(
                        statement="Grounded answer based on authorized documentation.",
                        chunk_ids=[chunk_id],
                    )
                ],
            ),
            input_tokens=40,
            output_tokens=20,
            total_tokens=60,
        )

    async def verify_claims(
        self,
        query: str,
        answer: str,
        claims_with_evidence: list[dict[str, Any]],
    ) -> LLMResult[VerificationDecision]:
        self.verify_calls += 1
        return LLMResult(
            data=self.verification_decision,
            input_tokens=30,
            output_tokens=10,
            total_tokens=40,
        )


@pytest.fixture
def sample_retriever() -> PermissionFilteredRetriever:
    """In-memory Qdrant retriever seeded with overlapping General, Engineering, and HR docs."""
    embedder = FakeEmbedder(dim=64)
    client = QdrantClient(":memory:")
    retriever = PermissionFilteredRetriever(
        client=client,
        collection_name="test_clearance",
        embedder=embedder,
        default_top_k=5,
    )
    retriever.ensure_collection(vector_size=64, recreate=True)

    docs = [
        {
            "doc_id": "GEN-004",
            "chunk_id": "GEN-004#chunk-01",
            "title": "Company Holidays and PTO Overview",
            "authorized_groups": ["general"],
            "version": "1.3",
            "last_updated": "2026-11-18",
            "content": "Employees accrue 20 days of standard paid vacation per calendar year.",
        },
        {
            "doc_id": "ENG-001",
            "chunk_id": "ENG-001#chunk-01",
            "title": "Production Deployment Pipeline",
            "authorized_groups": ["engineering"],
            "version": "2.1",
            "last_updated": "2026-11-20",
            "content": "Production deployment uses automated GitOps CI/CD with canary ramp from 5% to 100%.",
        },
        {
            "doc_id": "HRF-001",
            "chunk_id": "HRF-001#chunk-01",
            "title": "Company Salary Bands and Compensation Ranges",
            "authorized_groups": ["hr-finance"],
            "version": "3.0",
            "last_updated": "2026-11-22",
            "content": "L4 Senior Software Engineer salary band is $145,000 to $178,000 USD.",
        },
    ]

    vectors = embedder.embed_documents([f"{d['title']} {d['content']}" for d in docs])
    points = [
        PointStruct(
            id=str(uuid.uuid5(uuid.NAMESPACE_URL, d["chunk_id"])),
            vector=vec,
            payload=d,
        )
        for d, vec in zip(docs, vectors, strict=True)
    ]
    client.upsert(collection_name="test_clearance", points=points)
    return retriever


@pytest.fixture
def fake_llm() -> ConfigurableFakeLLM:
    return ConfigurableFakeLLM()


@pytest.fixture
async def memory_db() -> Database:
    db = Database(":memory:")
    await db.connect()
    yield db
    await db.close()


@pytest.fixture
def repos(memory_db: Database) -> tuple[ConversationRepository, ApprovalRepository, ToolDataRepository]:
    return (
        ConversationRepository(memory_db),
        ApprovalRepository(memory_db),
        ToolDataRepository(memory_db),
    )
