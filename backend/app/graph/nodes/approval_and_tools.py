"""Tool validation, human approval interrupt, execution, and terminal nodes."""

import time
from typing import Any

from langchain_core.messages import AIMessage
from langgraph.types import interrupt

from app.graph.deps import GraphDependencies
from app.graph.state import AgentState
from app.security.policy import ESCALATION_MESSAGE, REFUSAL_MESSAGE, authorize_tool
from app.tools.registry import (
    compute_idempotency_key,
    execute_registered_tool,
    validate_tool_request,
)


def make_tool_validate_node() -> Any:
    """Create the deterministic tool validator node."""

    async def tool_validate_node(state: AgentState) -> dict[str, Any]:
        started = time.perf_counter()
        proposed = state.get("proposed_tool") or {}
        tool_name = proposed.get("name")
        raw_args = proposed.get("args") or {}
        user_groups = state.get("user_groups") or []

        authorized, is_state_changing, validated_args, error_msg, is_valid_schema = (
            validate_tool_request(user_groups, tool_name, raw_args)
        )

        idempotency_key = ""
        if authorized and is_valid_schema and tool_name and validated_args is not None:
            idempotency_key = compute_idempotency_key(
                conversation_id=state.get("conversation_id", ""),
                request_id=state.get("request_id", ""),
                tool_name=tool_name,
                args=validated_args,
            )

        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        if not authorized:
            summary = f"denied tool authorization ({tool_name or 'none'})"
        elif not is_valid_schema:
            summary = f"invalid arguments for {tool_name}"
        elif is_state_changing:
            summary = f"validated write tool {tool_name} (requires approval)"
        else:
            summary = f"validated read-only tool {tool_name}"

        return {
            "proposed_tool": {
                "name": tool_name,
                "args": validated_args if validated_args is not None else raw_args,
                "idempotency_key": idempotency_key,
                "is_state_changing": is_state_changing,
                "authorized": authorized,
                "is_valid_schema": is_valid_schema,
                "validation_error": error_msg,
            },
            "approval_status": "pending" if (authorized and is_valid_schema and is_state_changing) else "not_required",
            "trace": [{"node": "Tool validator", "summary": summary, "duration_ms": elapsed_ms}],
        }

    return tool_validate_node


def make_approval_node(deps: GraphDependencies) -> Any:
    """Create the human-in-the-loop approval node using native LangGraph interrupt()."""

    async def approval_node(state: AgentState) -> dict[str, Any]:
        started = time.perf_counter()
        proposed = state.get("proposed_tool") or {}
        tool_name = str(proposed.get("name") or "")
        tool_args = dict(proposed.get("args") or {})
        idempotency_key = str(proposed.get("idempotency_key") or "")

        approval = await deps.approval_repo.create_or_get_pending(
            conversation_id=state.get("conversation_id", ""),
            thread_id=state.get("conversation_id", ""),
            requested_by_user_id=state.get("user_id", ""),
            requested_by_groups=list(state.get("user_groups") or []),
            tool_name=tool_name,
            tool_args=tool_args,
            idempotency_key=idempotency_key,
        )

        # Pause graph execution until resumed with Command(resume={...}).
        resume_payload = interrupt(
            {
                "approval_id": approval.id,
                "tool_name": tool_name,
                "tool_args": tool_args,
                "requested_by_user_id": state.get("user_id", ""),
                "requested_by_groups": list(state.get("user_groups") or []),
            }
        )

        decision = "rejected"
        if isinstance(resume_payload, dict):
            raw_decision = str(resume_payload.get("decision", "rejected")).lower()
            if raw_decision in {"approved", "rejected"}:
                decision = raw_decision

        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return {
            "approval_id": approval.id,
            "approval_status": decision,
            "trace": [
                {
                    "node": "Approval",
                    "summary": f"human decision: {decision} ({approval.id})",
                    "duration_ms": elapsed_ms,
                }
            ],
        }

    return approval_node


def make_execute_node(deps: GraphDependencies) -> Any:
    """Create the tool execution node that revalidates authorization before running."""

    async def execute_node(state: AgentState) -> dict[str, Any]:
        started = time.perf_counter()
        proposed = state.get("proposed_tool") or {}
        tool_name = str(proposed.get("name") or "")
        tool_args = dict(proposed.get("args") or {})
        idempotency_key = str(proposed.get("idempotency_key") or "")
        user_groups = state.get("user_groups") or []
        user_id = state.get("user_id", "")

        # Revalidate authorization before execution (defense in depth after resume).
        authorized, policy, _ = authorize_tool(user_groups, tool_name)
        if not authorized or policy is None:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return {
                "final_answer": REFUSAL_MESSAGE,
                "final_status": "refused",
                "citations": [],
                "messages": [AIMessage(content=REFUSAL_MESSAGE)],
                "trace": [
                    {
                        "node": "Executor",
                        "summary": "blocked (re-authorization failed)",
                        "duration_ms": elapsed_ms,
                    }
                ],
            }

        # Enforce approval invariant for state-changing tools.
        if policy.state_changing and state.get("approval_status") != "approved":
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return {
                "final_answer": REFUSAL_MESSAGE,
                "final_status": "cancelled",
                "citations": [],
                "messages": [AIMessage(content=REFUSAL_MESSAGE)],
                "trace": [
                    {
                        "node": "Executor",
                        "summary": "blocked (approval not granted)",
                        "duration_ms": elapsed_ms,
                    }
                ],
            }

        result = await execute_registered_tool(
            deps.tool_repo,
            tool_name=tool_name,
            args=tool_args,
            caller_user_id=user_id,
            idempotency_key=idempotency_key,
        )
        answer = str(result.get("summary", "Action executed."))
        approval_id = state.get("approval_id")
        if approval_id:
            await deps.approval_repo.update_status(
                approval_id,
                "executed",
                execution_result=result,
            )

        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return {
            "execution_result": result,
            "final_answer": answer,
            "final_status": "executed",
            "citations": [],
            "messages": [AIMessage(content=answer)],
            "trace": [
                {
                    "node": "Executor",
                    "summary": f"executed {tool_name}",
                    "duration_ms": elapsed_ms,
                }
            ],
        }

    return execute_node


def make_cancel_node(deps: GraphDependencies) -> Any:
    """Create the action cancellation node for rejected approvals."""

    async def cancel_node(state: AgentState) -> dict[str, Any]:
        started = time.perf_counter()
        proposed = state.get("proposed_tool") or {}
        tool_name = str(proposed.get("name") or "action")
        approval_id = state.get("approval_id")
        if approval_id:
            await deps.approval_repo.update_status(approval_id, "rejected")
        answer = f"The requested action ({tool_name}) was rejected during human review and was not executed."
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return {
            "final_answer": answer,
            "final_status": "cancelled",
            "citations": [],
            "messages": [AIMessage(content=answer)],
            "trace": [
                {
                    "node": "Cancel action",
                    "summary": f"cancelled {tool_name}",
                    "duration_ms": elapsed_ms,
                }
            ],
        }

    return cancel_node


async def refusal_node(state: AgentState) -> dict[str, Any]:
    """Return a standardized, non-disclosing refusal message."""
    return {
        "final_answer": REFUSAL_MESSAGE,
        "final_status": "refused",
        "citations": [],
        "messages": [AIMessage(content=REFUSAL_MESSAGE)],
        "trace": [
            {
                "node": "Refusal",
                "summary": "returned non-disclosing refusal",
                "duration_ms": 0.1,
            }
        ],
    }


async def escalate_node(state: AgentState) -> dict[str, Any]:
    """Withhold unverified output and escalate for human review."""
    reason = state.get("verification_reason") or (
        (state.get("proposed_tool") or {}).get("validation_error")
    )
    summary = "escalated for human review"
    if reason:
        summary = f"escalated ({reason[:80]})"
    return {
        "final_answer": ESCALATION_MESSAGE,
        "final_status": "escalated",
        "citations": [],
        "messages": [AIMessage(content=ESCALATION_MESSAGE)],
        "trace": [
            {
                "node": "Escalation",
                "summary": summary,
                "duration_ms": 0.1,
            }
        ],
    }
