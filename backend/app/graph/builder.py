"""LangGraph StateGraph builder for Clearance."""

from typing import Any

from langgraph.graph import END, START, StateGraph

from app.graph.deps import GraphDependencies
from app.graph.edges import (
    make_route_after_grade,
    route_after_approval,
    route_after_router,
    route_after_tool_validate,
    route_after_verify,
)
from app.graph.nodes.answer import make_answer_node
from app.graph.nodes.approval_and_tools import (
    escalate_node,
    make_approval_node,
    make_cancel_node,
    make_execute_node,
    make_tool_validate_node,
    refusal_node,
)
from app.graph.nodes.grade import make_grade_node
from app.graph.nodes.retrieve import make_retrieve_node
from app.graph.nodes.rewrite import make_rewrite_node
from app.graph.nodes.router import make_router_node
from app.graph.nodes.verify import make_verify_node
from app.graph.state import AgentState


def build_graph(deps: GraphDependencies, checkpointer: Any = None) -> Any:
    """Compile the Clearance LangGraph workflow with bounded retries and interrupts."""
    workflow = StateGraph(AgentState)

    workflow.add_node("router", make_router_node(deps))
    workflow.add_node("retrieve", make_retrieve_node(deps))
    workflow.add_node("grade", make_grade_node(deps))
    workflow.add_node("rewrite", make_rewrite_node(deps))
    workflow.add_node("answer", make_answer_node(deps))
    workflow.add_node("verify", make_verify_node(deps))
    workflow.add_node("tool_validate", make_tool_validate_node())
    workflow.add_node("approval", make_approval_node(deps))
    workflow.add_node("execute", make_execute_node(deps))
    workflow.add_node("cancel", make_cancel_node(deps))
    workflow.add_node("refusal", refusal_node)
    workflow.add_node("escalate", escalate_node)

    workflow.add_edge(START, "router")

    workflow.add_conditional_edges(
        "router",
        route_after_router,
        {
            "retrieve": "retrieve",
            "tool_validate": "tool_validate",
            "escalate": "escalate",
        },
    )

    workflow.add_edge("retrieve", "grade")
    workflow.add_conditional_edges(
        "grade",
        make_route_after_grade(max_attempts=deps.max_retrieval_attempts),
        {
            "answer": "answer",
            "rewrite": "rewrite",
            "refusal": "refusal",
        },
    )
    workflow.add_edge("rewrite", "retrieve")

    workflow.add_edge("answer", "verify")
    workflow.add_conditional_edges(
        "verify",
        route_after_verify,
        {
            "end": END,
            "escalate": "escalate",
        },
    )

    workflow.add_conditional_edges(
        "tool_validate",
        route_after_tool_validate,
        {
            "refusal": "refusal",
            "escalate": "escalate",
            "approval": "approval",
            "execute": "execute",
        },
    )

    workflow.add_conditional_edges(
        "approval",
        route_after_approval,
        {
            "execute": "execute",
            "cancel": "cancel",
        },
    )

    workflow.add_edge("execute", END)
    workflow.add_edge("cancel", END)
    workflow.add_edge("refusal", END)
    workflow.add_edge("escalate", END)

    return workflow.compile(checkpointer=checkpointer)
