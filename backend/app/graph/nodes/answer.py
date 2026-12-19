"""Grounded answer generator node producing structured claims and citations."""

import time
from typing import Any

from app.graph.deps import GraphDependencies
from app.graph.state import AgentState
from app.security.policy import format_untrusted_chunk


def make_answer_node(deps: GraphDependencies) -> Any:
    """Create the answer generator node bound to runtime dependencies."""

    async def answer_node(state: AgentState) -> dict[str, Any]:
        started = time.perf_counter()
        chunks = state.get("retrieved_chunks") or []
        formatted = "\n\n".join(
            format_untrusted_chunk(
                chunk_id=c["chunk_id"],
                title=c["title"],
                groups=c["authorized_groups"],
                content=c["content"],
            )
            for c in chunks
        )
        result = await deps.llm.generate_answer(state.get("original_query", ""), formatted)
        claims = [claim.model_dump() for claim in result.data.claims]
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return {
            "generated_answer": result.data.answer,
            "claims": claims,
            "token_usage": result.to_usage_dict(),
            "trace": [
                {
                    "node": "Generator",
                    "summary": f"draft answer produced ({len(claims)} claims)",
                    "duration_ms": elapsed_ms,
                }
            ],
        }

    return answer_node
