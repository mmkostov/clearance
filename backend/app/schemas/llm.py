"""Structured output schemas for LangGraph LLM nodes."""

from typing import Literal

from pydantic import BaseModel, Field


class RouterDecision(BaseModel):
    """Output of the Router node classifying intent."""

    intent: Literal["knowledge_question", "tool_request", "requires_human"]
    reason: str = Field(..., description="Brief explanation of routing choice.")
    tool_name: Literal["get_ticket_status", "create_ticket", "send_internal_message"] | None = None
    ticket_id: str | None = None
    title: str | None = None
    description: str | None = None
    priority: Literal["low", "medium", "high"] | None = None
    recipient: str | None = None
    channel: str | None = None
    subject: str | None = None
    body: str | None = None


class GradeDecision(BaseModel):
    """Output of the Relevance Grader node."""

    sufficient: bool = Field(
        ...,
        description="True only if the authorized excerpts directly contain enough facts to answer the question.",
    )
    reason: str


class RewrittenQuery(BaseModel):
    """Output of the Query Rewriter node."""

    query: str = Field(..., min_length=2, max_length=500)


class ClaimItem(BaseModel):
    """A single factual claim paired with supporting chunk IDs."""

    statement: str = Field(..., min_length=1)
    chunk_ids: list[str] = Field(default_factory=list)


class GroundedAnswer(BaseModel):
    """Output of the Answer Generator node."""

    answer: str = Field(..., min_length=1)
    claims: list[ClaimItem] = Field(default_factory=list)


class ClaimSupportCheck(BaseModel):
    """Verification judgment for an individual claim."""

    statement: str
    supported: bool
    reason: str


class VerificationDecision(BaseModel):
    """Output of the semantic Citation Verifier LLM call."""

    all_supported: bool
    reason: str
    claim_checks: list[ClaimSupportCheck] = Field(default_factory=list)
