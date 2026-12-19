"""Query rewriter node used at most once on insufficient evidence."""

import time
from typing import Any

from app.graph.deps import GraphDependencies
from app.graph.state import AgentState


def make_rewrite_node(deps: GraphDependencies) -> Any:
    """Create the query rewriter node bound to runtime dependencies."""

    async def rewrite_node(state: AgentState) -> dict[str, Any]:
        started = time.perf_counter()
        original = state.get("original_query", "")
        reason = state.get("relevance_reason", "Initial retrieval lacked sufficient facts.")
        result = await deps.llm.rewrite(original, reason)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return {
            "rewritten_query": result.data.query,
            "token_usage": result.to_usage_dict(),
            "trace": [
                {
                    "node": "Query rewriter",
                    "summary": f"reformulated query: {result.data.query}",
                    "duration_ms": elapsed_ms,
                }
            ],
        }

    return rewrite_node
