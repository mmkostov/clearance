"""Typed LangGraph state schema for Clearance."""

import operator
from typing import Annotated, Any, Literal, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


def merge_token_usage(left: dict[str, Any] | None, right: dict[str, Any] | None) -> dict[str, Any]:
    """Accumulate token usage and cost across graph nodes."""
    base = left or {
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "estimated_cost_usd": 0.0,
    }
    if not right:
        return dict(base)
    return {
        "input_tokens": int(base.get("input_tokens", 0)) + int(right.get("input_tokens", 0)),
        "output_tokens": int(base.get("output_tokens", 0)) + int(right.get("output_tokens", 0)),
        "total_tokens": int(base.get("total_tokens", 0)) + int(right.get("total_tokens", 0)),
        "estimated_cost_usd": round(
            float(base.get("estimated_cost_usd", 0.0)) + float(right.get("estimated_cost_usd", 0.0)),
            6,
        ),
    }


class ProposedToolAction(TypedDict, total=False):
    """Structured tool invocation proposed by the router and validated independently."""

    name: str | None
    args: dict[str, Any]
    idempotency_key: str
    is_state_changing: bool
    authorized: bool
    is_valid_schema: bool
    validation_error: str | None


class AgentState(TypedDict, total=False):
    """Explicit graph state shared across Clearance workflow nodes."""

    # Request and identity context
    conversation_id: str
    request_id: str
    user_id: str
    user_groups: list[str]
    messages: Annotated[list[BaseMessage], add_messages]

    # Routing and query tracking
    intent: Literal["knowledge_question", "tool_request", "requires_human"]
    original_query: str
    rewritten_query: str | None

    # Retrieval and grading
    retrieved_chunks: list[dict[str, Any]]
    relevance_grade: Literal["sufficient", "insufficient"]
    relevance_reason: str
    retrieval_attempts: int

    # Generation and citation verification
    generated_answer: str | None
    claims: list[dict[str, Any]]
    citations: list[dict[str, Any]]
    verification_passed: bool
    verification_reason: str

    # Tools and human-in-the-loop approval
    proposed_tool: ProposedToolAction | None
    approval_id: str | None
    approval_status: Literal["pending", "approved", "rejected", "not_required"]
    execution_result: dict[str, Any] | None

    # Terminal outputs
    final_answer: str
    final_status: Literal[
        "answered",
        "refused",
        "escalated",
        "pending_approval",
        "executed",
        "cancelled",
    ]

    # Observability
    trace: Annotated[list[dict[str, Any]], operator.add]
    token_usage: Annotated[dict[str, Any], merge_token_usage]
