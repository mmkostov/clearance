"""Human-in-the-loop approval interrupt, resume, and idempotency tests."""

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from app.graph.builder import build_graph
from app.graph.deps import GraphDependencies
from app.schemas.llm import RouterDecision
from app.tools.registry import execute_registered_tool


async def test_read_only_tool_executes_without_interrupt(
    sample_retriever, fake_llm, repos
) -> None:
    _, approval_repo, tool_repo = repos
    fake_llm.router_decision = RouterDecision(
        intent="tool_request",
        reason="Check ticket status.",
        tool_name="get_ticket_status",
        ticket_id="TKT-1002",
    )
    graph = build_graph(
        GraphDependencies(
            llm=fake_llm,
            retriever=sample_retriever,
            approval_repo=approval_repo,
            tool_repo=tool_repo,
        ),
        checkpointer=MemorySaver(),
    )

    result = await graph.ainvoke(
        {
            "conversation_id": "conv-tool-ro",
            "request_id": "req-ro",
            "user_id": "user_engineering_01",
            "user_groups": ["general", "engineering"],
            "messages": [HumanMessage(content="Check TKT-1002")],
            "original_query": "Check TKT-1002",
            "trace": [],
        },
        config={"configurable": {"thread_id": "conv-tool-ro"}},
    )

    assert "__interrupt__" not in result
    assert result["final_status"] == "executed"
    assert "TKT-1002" in result["final_answer"]


async def test_write_tool_interrupts_then_executes_on_approve(
    sample_retriever, fake_llm, repos
) -> None:
    _, approval_repo, tool_repo = repos
    fake_llm.router_decision = RouterDecision(
        intent="tool_request",
        reason="Create ticket.",
        tool_name="create_ticket",
        title="Database connectivity issue",
        description="API cannot connect to primary DB.",
        priority="high",
    )
    graph = build_graph(
        GraphDependencies(
            llm=fake_llm,
            retriever=sample_retriever,
            approval_repo=approval_repo,
            tool_repo=tool_repo,
        ),
        checkpointer=MemorySaver(),
    )
    config = {"configurable": {"thread_id": "conv-tool-approve"}}

    paused = await graph.ainvoke(
        {
            "conversation_id": "conv-tool-approve",
            "request_id": "req-approve",
            "user_id": "user_engineering_01",
            "user_groups": ["general", "engineering"],
            "messages": [HumanMessage(content="Create a ticket for DB connectivity")],
            "original_query": "Create a ticket for DB connectivity",
            "trace": [],
        },
        config=config,
    )

    assert "__interrupt__" in paused
    pending = await approval_repo.list_approvals(status="pending")
    assert len(pending) == 1

    resumed = await graph.ainvoke(Command(resume={"decision": "approved"}), config=config)
    assert resumed["final_status"] == "executed"
    assert "Created support ticket" in resumed["final_answer"]
    ticket_id = resumed["execution_result"]["ticket"]["id"]
    assert await tool_repo.get_ticket_by_id(ticket_id) is not None


async def test_write_tool_cancels_on_reject(sample_retriever, fake_llm, repos) -> None:
    _, approval_repo, tool_repo = repos
    fake_llm.router_decision = RouterDecision(
        intent="tool_request",
        reason="Send internal message.",
        tool_name="send_internal_message",
        recipient="eng-team",
        channel="#eng-platform",
        subject="Test alert",
        body="Testing rejection path.",
    )
    graph = build_graph(
        GraphDependencies(
            llm=fake_llm,
            retriever=sample_retriever,
            approval_repo=approval_repo,
            tool_repo=tool_repo,
        ),
        checkpointer=MemorySaver(),
    )
    config = {"configurable": {"thread_id": "conv-tool-reject"}}

    paused = await graph.ainvoke(
        {
            "conversation_id": "conv-tool-reject",
            "request_id": "req-reject",
            "user_id": "user_engineering_01",
            "user_groups": ["general", "engineering"],
            "messages": [HumanMessage(content="Send message to #eng-platform")],
            "original_query": "Send message to #eng-platform",
            "trace": [],
        },
        config=config,
    )
    assert "__interrupt__" in paused

    resumed = await graph.ainvoke(Command(resume={"decision": "rejected"}), config=config)
    assert resumed["final_status"] == "cancelled"
    assert resumed.get("execution_result") is None


async def test_idempotency_key_prevents_duplicate_ticket(repos) -> None:
    _, _, tool_repo = repos
    first = await execute_registered_tool(
        tool_repo,
        tool_name="create_ticket",
        args={"title": "Dup test", "description": "Check idempotency.", "priority": "low"},
        caller_user_id="user_general_01",
        idempotency_key="fixed-key-123",
    )
    second = await execute_registered_tool(
        tool_repo,
        tool_name="create_ticket",
        args={"title": "Dup test", "description": "Check idempotency.", "priority": "low"},
        caller_user_id="user_general_01",
        idempotency_key="fixed-key-123",
    )
    assert first["created"] is True
    assert second["duplicate_prevented"] is True
    assert first["ticket"]["id"] == second["ticket"]["id"]
