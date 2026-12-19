"""HTTP API routes for Clearance."""

import time
import uuid
from typing import Any, Literal, cast

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from langchain_core.messages import HumanMessage
from langgraph.types import Command

from app.persistence.repositories import (
    ApprovalRepository,
    ConversationPermissionError,
    ConversationRepository,
)
from app.schemas.api import (
    ApprovalDecisionRequest,
    ApprovalDecisionResponse,
    ApprovalRecord,
    ChatRequest,
    ChatResponse,
    Citation,
    ConversationResponse,
    HealthResponse,
    IdentityInfo,
    ResponseStatus,
    TraceStep,
    UsageMetrics,
)
from app.security.identities import Identity, list_identities, resolve_identity

router = APIRouter(prefix="/api")


def get_caller_identity(
    x_demo_identity: str | None = Header(default=None, alias="X-Demo-Identity"),
) -> Identity:
    """Resolve the demo identity header; fail closed with 401 when missing or invalid."""
    identity = resolve_identity(x_demo_identity)
    if identity is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid X-Demo-Identity header.",
        )
    return identity


def _extract_interrupt_payload(result: dict[str, Any]) -> dict[str, Any] | None:
    interrupts = result.get("__interrupt__")
    if not interrupts:
        return None
    first = interrupts[0]
    value = getattr(first, "value", None)
    if isinstance(value, dict):
        return value
    if isinstance(first, dict) and isinstance(first.get("value"), dict):
        return cast(dict[str, Any], first["value"])
    return {}


def _build_metrics(result: dict[str, Any], latency_ms: float) -> UsageMetrics:
    usage = result.get("token_usage") or {}
    return UsageMetrics(
        input_tokens=int(usage.get("input_tokens", 0)),
        output_tokens=int(usage.get("output_tokens", 0)),
        total_tokens=int(usage.get("total_tokens", 0)),
        estimated_cost_usd=float(usage.get("estimated_cost_usd", 0.0)),
        latency_ms=round(latency_ms, 2),
    )


def _extract_trace(result: dict[str, Any]) -> list[TraceStep]:
    raw_trace = result.get("trace") or []
    return [TraceStep.model_validate(step) for step in raw_trace]


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    """Return SQLite and Qdrant connectivity status."""
    container = request.app.state.container
    sqlite_ok = await container.db.ping()
    qdrant_ok = container.retriever.ping()
    overall: Literal["ok", "degraded"] = "ok" if (sqlite_ok and qdrant_ok) else "degraded"
    return HealthResponse(
        status=overall,
        sqlite="ok" if sqlite_ok else "unreachable",
        qdrant="ok" if qdrant_ok else "unreachable",
        collection=container.settings.qdrant_collection,
    )


@router.get("/identities", response_model=list[IdentityInfo])
async def get_identities() -> list[IdentityInfo]:
    """List predefined demo identities for the frontend permission switcher."""
    return [
        IdentityInfo(
            id=identity.id,
            user_id=identity.user_id,
            display_name=identity.display_name,
            role_label=identity.role_label,
            description=identity.description,
            permission_groups=list(identity.permission_groups),
        )
        for identity in list_identities()
    ]


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    request: Request,
    identity: Identity = Depends(get_caller_identity),
) -> ChatResponse:
    """Execute one turn of the Clearance LangGraph workflow."""
    container = request.app.state.container
    conv_repo: ConversationRepository = container.conv_repo

    if payload.conversation_id:
        try:
            existing = await conv_repo.ensure_owner(payload.conversation_id, identity.user_id)
        except ConversationPermissionError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied for this conversation.",
            ) from exc
        if existing is None:
            conversation_id = await conv_repo.create_conversation(
                owner_user_id=identity.user_id,
                permission_groups=list(identity.permission_groups),
                conversation_id=payload.conversation_id,
            )
        else:
            conversation_id = payload.conversation_id
    else:
        conversation_id = await conv_repo.create_conversation(
            owner_user_id=identity.user_id,
            permission_groups=list(identity.permission_groups),
        )

    request_id = f"req-{uuid.uuid4().hex[:10]}"
    await conv_repo.add_message(conversation_id, "user", payload.message)

    initial_state: dict[str, Any] = {
        "conversation_id": conversation_id,
        "request_id": request_id,
        "user_id": identity.user_id,
        "user_groups": list(identity.permission_groups),
        "messages": [HumanMessage(content=payload.message)],
        "original_query": payload.message,
        "rewritten_query": None,
        "retrieved_chunks": [],
        "relevance_grade": "insufficient",
        "relevance_reason": "",
        "retrieval_attempts": 0,
        "generated_answer": None,
        "claims": [],
        "citations": [],
        "verification_passed": False,
        "verification_reason": "",
        "proposed_tool": None,
        "approval_id": None,
        "approval_status": "not_required",
        "execution_result": None,
        "final_answer": "",
        "final_status": "refused",
        "trace": [],
        "token_usage": {
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "estimated_cost_usd": 0.0,
        },
    }

    config = {
        "configurable": {"thread_id": conversation_id},
        "recursion_limit": container.settings.graph_recursion_limit,
    }

    started = time.perf_counter()
    result = await container.graph.ainvoke(initial_state, config=config)
    latency_ms = (time.perf_counter() - started) * 1000

    trace = _extract_trace(result)
    metrics = _build_metrics(result, latency_ms)
    interrupt_payload = _extract_interrupt_payload(result)

    if interrupt_payload is not None:
        approval_id = str(interrupt_payload.get("approval_id", ""))
        tool_name = str(interrupt_payload.get("tool_name", "action"))
        answer = (
            f"Approval required before executing {tool_name}. "
            f"Please review request {approval_id} in the Approvals panel."
        )
        trace.append(
            TraceStep(
                node="Approval",
                summary=f"paused via interrupt() awaiting decision ({approval_id})",
                duration_ms=0.1,
            )
        )
        await conv_repo.add_message(
            conversation_id,
            "assistant",
            answer,
            status="pending_approval",
            citations=[],
            trace=[t.model_dump() for t in trace],
            pending_approval_id=approval_id,
            metrics=metrics.model_dump(),
        )
        return ChatResponse(
            conversation_id=conversation_id,
            request_id=request_id,
            answer=answer,
            status="pending_approval",
            citations=[],
            trace=trace,
            pending_approval_id=approval_id,
            metrics=metrics,
        )

    citations = [Citation.model_validate(c) for c in (result.get("citations") or [])]
    final_answer = str(result.get("final_answer") or "")
    final_status = cast(ResponseStatus, result.get("final_status") or "refused")
    execution_result = result.get("execution_result")

    await conv_repo.add_message(
        conversation_id,
        "assistant",
        final_answer,
        status=final_status,
        citations=[c.model_dump() for c in citations],
        trace=[t.model_dump() for t in trace],
        metrics=metrics.model_dump(),
    )

    return ChatResponse(
        conversation_id=conversation_id,
        request_id=request_id,
        answer=final_answer,
        status=final_status,
        citations=citations,
        trace=trace,
        execution_result=execution_result,
        metrics=metrics,
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: str,
    request: Request,
    identity: Identity = Depends(get_caller_identity),
) -> ConversationResponse:
    """Retrieve a conversation transcript after verifying caller ownership."""
    conv_repo: ConversationRepository = request.app.state.container.conv_repo
    try:
        conversation = await conv_repo.get_conversation(conversation_id, identity.user_id)
    except ConversationPermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied for this conversation.",
        ) from exc
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    return conversation


@router.get("/approvals", response_model=list[ApprovalRecord])
async def list_approvals(
    request: Request,
    approval_status: str | None = Query(default="pending", alias="status"),
) -> list[ApprovalRecord]:
    """List approval requests filtered by status (pass status=all for all records)."""
    approval_repo: ApprovalRepository = request.app.state.container.approval_repo
    filter_status = None if approval_status == "all" else approval_status
    return await approval_repo.list_approvals(status=filter_status)


async def _handle_approval_decision(
    approval_id: str,
    decision: str,
    note: str | None,
    request: Request,
    identity: Identity,
) -> ApprovalDecisionResponse:
    container = request.app.state.container
    approval_repo: ApprovalRepository = container.approval_repo
    conv_repo: ConversationRepository = container.conv_repo

    approval = await approval_repo.get_approval(approval_id)
    if approval is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found.",
        )
    if approval.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval request has already been processed (status: {approval.status}).",
        )

    thread_id = await approval_repo.get_thread_id(approval_id)
    if not thread_id:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Approval thread metadata missing.",
        )

    await approval_repo.update_status(
        approval_id,
        decision,
        decision_by=identity.user_id,
        decision_note=note,
    )

    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": container.settings.graph_recursion_limit,
    }
    result = await container.graph.ainvoke(
        Command(resume={"decision": decision, "reviewer": identity.user_id, "note": note}),
        config=config,
    )

    final_answer = str(result.get("final_answer") or "")
    final_status = cast(
        ResponseStatus,
        result.get("final_status") or ("executed" if decision == "approved" else "cancelled"),
    )
    execution_result = result.get("execution_result")
    trace = _extract_trace(result)

    updated = await approval_repo.get_approval(approval_id)
    assert updated is not None

    await conv_repo.add_message(
        approval.conversation_id,
        "assistant",
        final_answer,
        status=final_status,
        citations=[],
        trace=[t.model_dump() for t in trace[-3:]],
    )

    return ApprovalDecisionResponse(
        approval=updated,
        answer=final_answer,
        status=final_status,
        execution_result=execution_result,
        trace=trace[-3:],
    )


@router.post("/approvals/{approval_id}/approve", response_model=ApprovalDecisionResponse)
async def approve_action(
    approval_id: str,
    request: Request,
    payload: ApprovalDecisionRequest | None = None,
    identity: Identity = Depends(get_caller_identity),
) -> ApprovalDecisionResponse:
    """Approve a pending action and resume the interrupted LangGraph execution."""
    return await _handle_approval_decision(
        approval_id=approval_id,
        decision="approved",
        note=payload.note if payload else None,
        request=request,
        identity=identity,
    )


@router.post("/approvals/{approval_id}/reject", response_model=ApprovalDecisionResponse)
async def reject_action(
    approval_id: str,
    request: Request,
    payload: ApprovalDecisionRequest | None = None,
    identity: Identity = Depends(get_caller_identity),
) -> ApprovalDecisionResponse:
    """Reject a pending action and resume the interrupted LangGraph execution."""
    return await _handle_approval_decision(
        approval_id=approval_id,
        decision="rejected",
        note=payload.note if payload else None,
        request=request,
        identity=identity,
    )
