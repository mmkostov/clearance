"""Public API request and response models."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class IdentityInfo(BaseModel):
    """Demo identity exposed to the frontend switcher."""

    id: str
    user_id: str
    display_name: str
    role_label: str
    description: str
    permission_groups: list[str]


class Citation(BaseModel):
    """Verifiable source citation attached to an assistant response."""

    index: int
    doc_id: str
    chunk_id: str
    title: str
    authorized_groups: list[str]
    version: str
    last_updated: str
    excerpt: str


class TraceStep(BaseModel):
    """Single node step recorded for the collapsible execution trace."""

    node: str
    summary: str
    duration_ms: float = 0.0


class UsageMetrics(BaseModel):
    """Token, latency, and cost metrics for one request."""

    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0
    latency_ms: float = 0.0


ResponseStatus = Literal[
    "answered",
    "refused",
    "escalated",
    "pending_approval",
    "executed",
    "cancelled",
]


class ChatRequest(BaseModel):
    """Payload for POST /api/chat."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: str | None = Field(default=None, max_length=128)


class ChatResponse(BaseModel):
    """Response payload for POST /api/chat."""

    conversation_id: str
    request_id: str
    answer: str
    status: ResponseStatus
    citations: list[Citation] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)
    pending_approval_id: str | None = None
    execution_result: dict[str, Any] | None = None
    metrics: UsageMetrics = Field(default_factory=UsageMetrics)


class MessageRecord(BaseModel):
    """Persisted message returned inside a conversation transcript."""

    id: str
    role: Literal["user", "assistant"]
    content: str
    status: ResponseStatus | None = None
    citations: list[Citation] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)
    pending_approval_id: str | None = None
    metrics: UsageMetrics | None = None
    created_at: str


class ConversationResponse(BaseModel):
    """Authorized conversation history returned by GET /api/conversations/{id}."""

    id: str
    owner_user_id: str
    permission_groups: list[str]
    messages: list[MessageRecord]
    created_at: str
    updated_at: str


class ApprovalRecord(BaseModel):
    """Human-in-the-loop approval record."""

    id: str
    conversation_id: str
    requested_by_user_id: str
    requested_by_groups: list[str]
    tool_name: str
    tool_args: dict[str, Any]
    status: Literal["pending", "approved", "rejected", "executed", "cancelled", "failed"]
    decision_by: str | None = None
    decision_note: str | None = None
    execution_result: dict[str, Any] | None = None
    created_at: str
    updated_at: str


class ApprovalDecisionRequest(BaseModel):
    """Optional note when approving or rejecting a pending action."""

    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(default=None, max_length=500)


class ApprovalDecisionResponse(BaseModel):
    """Result returned after approving or rejecting an action."""

    approval: ApprovalRecord
    answer: str
    status: ResponseStatus
    execution_result: dict[str, Any] | None = None
    trace: list[TraceStep] = Field(default_factory=list)


class HealthResponse(BaseModel):
    """Health status for backend dependencies."""

    status: Literal["ok", "degraded"]
    sqlite: str
    qdrant: str
    collection: str
