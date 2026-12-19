"""Relevance grading node checking evidence sufficiency."""

import time
from typing import Any

from app.graph.deps import GraphDependencies
from app.graph.state import AgentState
from app.security.policy import format_untrusted_chunk


def make_grade_node(deps: GraphDependencies) -> Any:
    """Create the relevance grader node bound to runtime dependencies."""

    async def grade_node(state: AgentState) -> dict[str, Any]:
        started = time.perf_counter()
        chunks = state.get("retrieved_chunks") or []
        if not chunks:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return {
                "relevance_grade": "insufficient",
                "relevance_reason": "No authorized chunks matched the query.",
                "trace": [
                    {
                        "node": "Grader",
                        "summary": "insufficient evidence (0 authorized chunks)",
                        "duration_ms": elapsed_ms,
                    }
                ],
            }

        formatted = "\n\n".join(
            format_untrusted_chunk(
                chunk_id=c["chunk_id"],
                title=c["title"],
                groups=c["authorized_groups"],
                content=c["content"],
            )
            for c in chunks
        )
        result = await deps.llm.grade(state.get("original_query", ""), formatted)
        grade = "sufficient" if result.data.sufficient else "insufficient"
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)

        return {
            "relevance_grade": grade,
            "relevance_reason": result.data.reason,
            "token_usage": result.to_usage_dict(),
            "trace": [
                {
                    "node": "Grader",
                    "summary": f"{grade} evidence",
                    "duration_ms": elapsed_ms,
                }
            ],
        }

    return grade_node
