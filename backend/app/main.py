"""FastAPI application entrypoint and dependency lifecycle management."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from qdrant_client import QdrantClient

from app.api.routes import router
from app.config import Settings, get_settings
from app.graph.builder import build_graph
from app.graph.deps import GraphDependencies
from app.graph.llm import LLMService, OpenAILLMService
from app.persistence.database import Database
from app.persistence.repositories import (
    ApprovalRepository,
    ConversationRepository,
    ToolDataRepository,
)
from app.retrieval.qdrant_store import OpenAIEmbeddingAdapter, PermissionFilteredRetriever


@dataclass
class AppContainer:
    """Holds initialized services attached to app.state."""

    settings: Settings
    db: Database
    conv_repo: ConversationRepository
    approval_repo: ApprovalRepository
    tool_repo: ToolDataRepository
    retriever: PermissionFilteredRetriever
    graph: Any


class _UnconfiguredEmbedder:
    """Fallback embedder when OPENAI_API_KEY is not set."""

    def embed_query(self, text: str) -> list[float]:
        raise RuntimeError("OPENAI_API_KEY is required for live vector search.")


class _UnconfiguredLLM:
    """Fallback LLM service when OPENAI_API_KEY is not set."""

    async def route(self, query: str) -> Any:
        raise RuntimeError("OPENAI_API_KEY is required for live chat.")

    async def grade(self, query: str, formatted_chunks: str) -> Any:
        raise RuntimeError("OPENAI_API_KEY is required for live chat.")

    async def rewrite(self, original_query: str, reason: str) -> Any:
        raise RuntimeError("OPENAI_API_KEY is required for live chat.")

    async def generate_answer(self, query: str, formatted_chunks: str) -> Any:
        raise RuntimeError("OPENAI_API_KEY is required for live chat.")

    async def verify_claims(
        self, query: str, answer: str, claims_with_evidence: list[dict[str, Any]]
    ) -> Any:
        raise RuntimeError("OPENAI_API_KEY is required for live chat.")


def create_app(
    *,
    settings: Settings | None = None,
    llm_override: LLMService | None = None,
    retriever_override: PermissionFilteredRetriever | None = None,
) -> FastAPI:
    """Create and configure the Clearance FastAPI application."""
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db = Database(cfg.sqlite_db_path)
        await db.connect()

        conv_repo = ConversationRepository(db)
        approval_repo = ApprovalRepository(db)
        tool_repo = ToolDataRepository(db)

        if retriever_override is not None:
            retriever = retriever_override
        else:
            qdrant_client = QdrantClient(
                url=cfg.qdrant_url,
                api_key=cfg.qdrant_api_key or None,
            )
            embedder: Any = (
                OpenAIEmbeddingAdapter(
                    api_key=cfg.openai_api_key,
                    model=cfg.openai_embedding_model,
                )
                if cfg.openai_api_key
                else _UnconfiguredEmbedder()
            )
            retriever = PermissionFilteredRetriever(
                client=qdrant_client,
                collection_name=cfg.qdrant_collection,
                embedder=embedder,
                default_top_k=cfg.retrieval_top_k,
            )

        llm: Any = (
            llm_override
            if llm_override is not None
            else (
                OpenAILLMService(
                    api_key=cfg.openai_api_key,
                    chat_model=cfg.openai_chat_model,
                    verifier_model=cfg.openai_verifier_model,
                )
                if cfg.openai_api_key
                else _UnconfiguredLLM()
            )
        )

        checkpoint_path = cfg.checkpoint_db_path
        if checkpoint_path != ":memory:":
            Path(checkpoint_path).parent.mkdir(parents=True, exist_ok=True)

        async with AsyncSqliteSaver.from_conn_string(checkpoint_path) as checkpointer:
            deps = GraphDependencies(
                llm=llm,
                retriever=retriever,
                approval_repo=approval_repo,
                tool_repo=tool_repo,
                max_retrieval_attempts=cfg.max_retrieval_attempts,
            )
            graph = build_graph(deps, checkpointer=checkpointer)
            app.state.container = AppContainer(
                settings=cfg,
                db=db,
                conv_repo=conv_repo,
                approval_repo=approval_repo,
                tool_repo=tool_repo,
                retriever=retriever,
                graph=graph,
            )
            yield

        await db.close()

    app = FastAPI(
        title="Clearance API",
        version="0.1.0",
        description="Permissions-aware AI support agent built with LangGraph and RAG.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Demo-Identity"],
    )

    app.include_router(router)
    return app


app = create_app()
