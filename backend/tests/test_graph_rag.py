"""RAG workflow, query rewriting, and bounded retry tests."""

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver

from app.graph.builder import build_graph
from app.graph.deps import GraphDependencies
from app.schemas.llm import GradeDecision
from app.security.policy import REFUSAL_MESSAGE


async def test_rag_happy_path_returns_verified_citations(
    sample_retriever, fake_llm, repos
) -> None:
    _, approval_repo, tool_repo = repos
    deps = GraphDependencies(
        llm=fake_llm,
        retriever=sample_retriever,
        approval_repo=approval_repo,
        tool_repo=tool_repo,
        max_retrieval_attempts=2,
    )
    graph = build_graph(deps, checkpointer=MemorySaver())

    result = await graph.ainvoke(
        {
            "conversation_id": "conv-rag-ok",
            "request_id": "req-1",
            "user_id": "user_engineering_01",
            "user_groups": ["general", "engineering"],
            "messages": [HumanMessage(content="How does production deployment work?")],
            "original_query": "How does production deployment work?",
            "retrieval_attempts": 0,
            "trace": [],
        },
        config={"configurable": {"thread_id": "conv-rag-ok"}},
    )

    assert result["final_status"] == "answered"
    assert len(result["citations"]) == 1
    assert result["citations"][0]["doc_id"].startswith(("ENG-", "GEN-"))
    assert fake_llm.rewrite_calls == 0


async def test_insufficient_evidence_rewrites_once_then_refuses(
    sample_retriever, fake_llm, repos
) -> None:
    _, approval_repo, tool_repo = repos
    fake_llm.grade_sequence = [
        GradeDecision(sufficient=False, reason="First attempt lacked facts."),
        GradeDecision(sufficient=False, reason="Second attempt still lacked facts."),
    ]
    deps = GraphDependencies(
        llm=fake_llm,
        retriever=sample_retriever,
        approval_repo=approval_repo,
        tool_repo=tool_repo,
        max_retrieval_attempts=2,
    )
    graph = build_graph(deps, checkpointer=MemorySaver())

    result = await graph.ainvoke(
        {
            "conversation_id": "conv-rag-miss",
            "request_id": "req-2",
            "user_id": "user_general_01",
            "user_groups": ["general"],
            "messages": [HumanMessage(content="How does production deployment work?")],
            "original_query": "How does production deployment work?",
            "retrieval_attempts": 0,
            "trace": [],
        },
        config={"configurable": {"thread_id": "conv-rag-miss"}},
    )

    assert result["final_status"] == "refused"
    assert result["final_answer"] == REFUSAL_MESSAGE
    assert result["citations"] == []
    assert result["retrieval_attempts"] == 2
    assert fake_llm.rewrite_calls == 1
    assert fake_llm.answer_calls == 0
