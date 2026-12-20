"""Citation verification failure and escalation tests."""

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver

from app.graph.builder import build_graph
from app.graph.deps import GraphDependencies
from app.schemas.llm import ClaimItem, GroundedAnswer, VerificationDecision
from app.security.policy import ESCALATION_MESSAGE


def _base_state(conv_id: str) -> dict:
    return {
        "conversation_id": conv_id,
        "request_id": f"req-{conv_id}",
        "user_id": "user_engineering_01",
        "user_groups": ["general", "engineering"],
        "messages": [HumanMessage(content="How does production deployment work?")],
        "original_query": "How does production deployment work?",
        "retrieval_attempts": 0,
        "trace": [],
    }


async def test_unknown_citation_chunk_escalates(sample_retriever, fake_llm, repos) -> None:
    _, approval_repo, tool_repo = repos
    fake_llm.answer_factory = lambda q, c: GroundedAnswer(
        answer="Draft answer that must be withheld.",
        claims=[ClaimItem(statement="Invented claim", chunk_ids=["FAKE-999#chunk-01"])],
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
        _base_state("conv-ver-unknown"),
        config={"configurable": {"thread_id": "conv-ver-unknown"}},
    )
    assert result["final_status"] == "escalated"
    assert result["final_answer"] == ESCALATION_MESSAGE
    assert result["citations"] == []
    assert fake_llm.verify_calls == 0


async def test_uncited_claim_escalates(sample_retriever, fake_llm, repos) -> None:
    _, approval_repo, tool_repo = repos
    fake_llm.answer_factory = lambda q, c: GroundedAnswer(
        answer="Draft answer with uncited claim.",
        claims=[ClaimItem(statement="Claim with no citations", chunk_ids=[])],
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
        _base_state("conv-ver-uncited"),
        config={"configurable": {"thread_id": "conv-ver-uncited"}},
    )
    assert result["final_status"] == "escalated"
    assert result["final_answer"] == ESCALATION_MESSAGE
    assert fake_llm.verify_calls == 0


async def test_semantic_verification_failure_withholds_answer(
    sample_retriever, fake_llm, repos
) -> None:
    _, approval_repo, tool_repo = repos
    fake_llm.verification_decision = VerificationDecision(
        all_supported=False,
        reason="Claim exaggerates source excerpt.",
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
        _base_state("conv-ver-semantic"),
        config={"configurable": {"thread_id": "conv-ver-semantic"}},
    )
    assert result["final_status"] == "escalated"
    assert result["final_answer"] == ESCALATION_MESSAGE
    assert result["citations"] == []
    assert fake_llm.verify_calls == 1
