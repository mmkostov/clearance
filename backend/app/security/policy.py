"""Deterministic authorization policies and prompt-injection boundaries."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

REFUSAL_MESSAGE = (
    "I do not have sufficient authorized information to answer that request. "
    "If you believe you need additional assistance, please contact your manager or submit an IT support request."
)

ESCALATION_MESSAGE = (
    "I could not verify a grounded answer for this request, so I have withheld the response "
    "and escalated it for human review."
)


@dataclass(frozen=True)
class ToolPolicy:
    """Authorization policy for a registered enterprise tool."""

    name: str
    allowed_groups: frozenset[str]
    state_changing: bool
    requires_approval: bool
    description: str


TOOL_POLICIES: dict[str, ToolPolicy] = {
    "get_ticket_status": ToolPolicy(
        name="get_ticket_status",
        allowed_groups=frozenset({"general", "engineering", "hr-finance"}),
        state_changing=False,
        requires_approval=False,
        description="Look up the status of an existing synthetic support ticket.",
    ),
    "create_ticket": ToolPolicy(
        name="create_ticket",
        allowed_groups=frozenset({"general", "engineering", "hr-finance"}),
        state_changing=True,
        requires_approval=True,
        description="Create a new internal support ticket (requires human approval).",
    ),
    "send_internal_message": ToolPolicy(
        name="send_internal_message",
        allowed_groups=frozenset({"general", "engineering", "hr-finance"}),
        state_changing=True,
        requires_approval=True,
        description="Send an internal message to a team channel or recipient (requires human approval).",
    ),
}


def can_access_groups(
    user_groups: Iterable[str] | None,
    resource_groups: Iterable[str] | None,
) -> bool:
    """Return True iff the caller shares at least one permission group with the resource.

    Fails closed (returns False) if either group collection is None or empty.
    """
    if not user_groups or not resource_groups:
        return False
    user_set = {g.strip().lower() for g in user_groups if g and g.strip()}
    resource_set = {g.strip().lower() for g in resource_groups if g and g.strip()}
    if not user_set or not resource_set:
        return False
    return bool(user_set & resource_set)


def authorize_tool(user_groups: Sequence[str] | None, tool_name: str) -> tuple[bool, ToolPolicy | None, str | None]:
    """Deterministically check whether a user may invoke a tool.

    Independent of the LLM router's classification decisions.
    """
    policy = TOOL_POLICIES.get(tool_name)
    if policy is None:
        return False, None, f"Unknown tool: {tool_name}"
    if not can_access_groups(user_groups, policy.allowed_groups):
        return False, policy, "Caller is not authorized to use this tool."
    return True, policy, None


def sanitize_metadata_text(value: str) -> str:
    """Remove angle brackets and control newlines from metadata labels."""
    cleaned = re.sub(r"[\r\n\t]+", " ", value)
    cleaned = cleaned.replace("<", "").replace(">", "")
    return cleaned.strip()


def format_untrusted_chunk(chunk_id: str, title: str, groups: Sequence[str], content: str) -> str:
    """Wrap retrieved document text inside explicit untrusted data delimiters.

    This reduces prompt-injection risk by clearly separating retrieved evidence
    from system instructions.
    """
    safe_id = sanitize_metadata_text(chunk_id)
    safe_title = sanitize_metadata_text(title)
    safe_groups = sanitize_metadata_text(", ".join(groups))
    # Prevent closing tag spoofing inside untrusted content.
    safe_content = content.replace("</untrusted_document>", "[/untrusted_document]")
    return (
        f'<untrusted_document chunk_id="{safe_id}" title="{safe_title}" groups="{safe_groups}">\n'
        f"{safe_content}\n"
        "</untrusted_document>"
    )
