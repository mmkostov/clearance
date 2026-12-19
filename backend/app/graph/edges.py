"""Pure conditional edge routing functions for the Clearance LangGraph workflow."""

from collections.abc import Callable

from app.graph.state import AgentState


def route_after_router(state: AgentState) -> str:
    """Select the next branch after intent classification."""
    intent = state.get("intent", "knowledge_question")
    if intent == "tool_request":
        return "tool_validate"
    if intent == "requires_human":
        return "escalate"
    return "retrieve"


def make_route_after_grade(max_attempts: int = 2) -> Callable[[AgentState], str]:
    """Return a grader routing function bounded by max_attempts."""

    def route_after_grade(state: AgentState) -> str:
        if state.get("relevance_grade") == "sufficient":
            return "answer"
        attempts = int(state.get("retrieval_attempts", 0))
        if attempts < max_attempts:
            return "rewrite"
        return "refusal"

    return route_after_grade


def route_after_verify(state: AgentState) -> str:
    """Route verified answers to END and failed verifications to escalation."""
    if state.get("verification_passed"):
        return "end"
    return "escalate"


def route_after_tool_validate(state: AgentState) -> str:
    """Select path after deterministic tool authorization and argument validation."""
    proposed = state.get("proposed_tool") or {}
    if not proposed.get("authorized"):
        return "refusal"
    if not proposed.get("is_valid_schema"):
        return "escalate"
    if proposed.get("is_state_changing"):
        return "approval"
    return "execute"


def route_after_approval(state: AgentState) -> str:
    """Resume execution only when explicitly approved."""
    if state.get("approval_status") == "approved":
        return "execute"
    return "cancel"
