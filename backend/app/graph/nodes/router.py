"""Router node classifying incoming request intent."""

import time
from typing import Any

from app.graph.deps import GraphDependencies
from app.graph.state import AgentState


def make_router_node(deps: GraphDependencies) -> Any:
    """Create the router node bound to runtime dependencies."""

    async def router_node(state: AgentState) -> dict[str, Any]:
        started = time.perf_counter()
        query = state.get("original_query", "")
        result = await deps.llm.route(query)
        decision = result.data

        updates: dict[str, Any] = {
            "intent": decision.intent,
            "token_usage": result.to_usage_dict(),
        }

        if decision.intent == "tool_request":
            raw_args: dict[str, Any] = {}
            if decision.tool_name == "get_ticket_status":
                if decision.ticket_id:
                    raw_args["ticket_id"] = decision.ticket_id
            elif decision.tool_name == "create_ticket":
                if decision.title:
                    raw_args["title"] = decision.title
                if decision.description:
                    raw_args["description"] = decision.description
                raw_args["priority"] = decision.priority or "medium"
            elif decision.tool_name == "send_internal_message":
                if decision.recipient:
                    raw_args["recipient"] = decision.recipient
                if decision.channel:
                    raw_args["channel"] = decision.channel
                if decision.subject:
                    raw_args["subject"] = decision.subject
                if decision.body:
                    raw_args["body"] = decision.body

            updates["proposed_tool"] = {
                "name": decision.tool_name,
                "args": raw_args,
            }
            summary = f"tool request ({decision.tool_name or 'unspecified'})"
        elif decision.intent == "requires_human":
            summary = "requires human escalation"
        else:
            summary = "knowledge retrieval"

        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        updates["trace"] = [{"node": "Router", "summary": summary, "duration_ms": elapsed_ms}]
        return updates

    return router_node
