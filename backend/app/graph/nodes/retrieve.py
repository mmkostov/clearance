"""Permission-filtered retrieval node."""

import time
from typing import Any

from app.graph.deps import GraphDependencies
from app.graph.state import AgentState


def make_retrieve_node(deps: GraphDependencies) -> Any:
    """Create the retriever node bound to runtime dependencies."""

    async def retrieve_node(state: AgentState) -> dict[str, Any]:
        started = time.perf_counter()
        query = state.get("rewritten_query") or state.get("original_query", "")
        user_groups = state.get("user_groups") or []
        attempts = int(state.get("retrieval_attempts", 0)) + 1

        chunks = await deps.retriever.search(query=query, user_groups=user_groups)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)

        plural = "chunk" if len(chunks) == 1 else "chunks"
        summary = f"{len(chunks)} authorized {plural} retrieved (attempt {attempts})"
        return {
            "retrieved_chunks": chunks,
            "retrieval_attempts": attempts,
            "trace": [{"node": "Retriever", "summary": summary, "duration_ms": elapsed_ms}],
        }

    return retrieve_node
