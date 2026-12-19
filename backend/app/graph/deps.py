"""Dependency container injected into LangGraph nodes."""

from dataclasses import dataclass

from app.graph.llm import LLMService
from app.persistence.repositories import ApprovalRepository, ToolDataRepository
from app.retrieval.qdrant_store import PermissionFilteredRetriever


@dataclass
class GraphDependencies:
    """Runtime services needed by LangGraph nodes."""

    llm: LLMService
    retriever: PermissionFilteredRetriever
    approval_repo: ApprovalRepository
    tool_repo: ToolDataRepository
    max_retrieval_attempts: int = 2
