"""Tool validation, idempotency key generation, and SQLite execution."""

import hashlib
import json
from typing import Any

from pydantic import BaseModel, ValidationError

from app.persistence.repositories import ToolDataRepository
from app.security.policy import authorize_tool
from app.tools.schemas import CreateTicketArgs, GetTicketStatusArgs, SendInternalMessageArgs

TOOL_ARG_SCHEMAS: dict[str, type[BaseModel]] = {
    "get_ticket_status": GetTicketStatusArgs,
    "create_ticket": CreateTicketArgs,
    "send_internal_message": SendInternalMessageArgs,
}


def compute_idempotency_key(
    conversation_id: str,
    request_id: str,
    tool_name: str,
    args: dict[str, Any],
) -> str:
    """Create a deterministic SHA-256 idempotency key for a tool action."""
    canonical = json.dumps(
        {
            "conversation_id": conversation_id,
            "request_id": request_id,
            "tool_name": tool_name,
            "args": args,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_tool_request(
    user_groups: list[str],
    tool_name: str | None,
    raw_args: dict[str, Any],
) -> tuple[bool, bool, dict[str, Any] | None, str | None, bool]:
    """Validate authorization and arguments independently of the router.

    Returns (authorized, is_state_changing, validated_args, error_message, is_valid_schema).
    """
    if not tool_name:
        return False, False, None, "No tool name was provided.", False

    authorized, policy, auth_error = authorize_tool(user_groups, tool_name)
    if not authorized or policy is None:
        return False, False, None, auth_error or "Unauthorized tool request.", False

    schema = TOOL_ARG_SCHEMAS.get(tool_name)
    if schema is None:
        return False, policy.state_changing, None, f"Unsupported tool: {tool_name}", False

    try:
        parsed = schema.model_validate(raw_args)
    except ValidationError as exc:
        return True, policy.state_changing, None, f"Invalid tool arguments: {exc.errors()}", False

    return True, policy.state_changing, parsed.model_dump(), None, True


async def execute_registered_tool(
    tool_repo: ToolDataRepository,
    *,
    tool_name: str,
    args: dict[str, Any],
    caller_user_id: str,
    idempotency_key: str,
) -> dict[str, Any]:
    """Execute a validated and authorized tool against SQLite with idempotency."""
    if tool_name == "get_ticket_status":
        ticket = await tool_repo.get_ticket_by_id(args["ticket_id"])
        if ticket is None:
            return {
                "found": False,
                "ticket_id": args["ticket_id"].upper(),
                "summary": f"Ticket {args['ticket_id'].upper()} was not found.",
            }
        return {
            "found": True,
            "ticket": {
                "id": ticket["id"],
                "title": ticket["title"],
                "priority": ticket["priority"],
                "status": ticket["status"],
                "description": ticket["description"],
                "created_at": ticket["created_at"],
            },
            "summary": f"Ticket {ticket['id']} ({ticket['title']}) is currently {ticket['status']} with {ticket['priority']} priority.",
        }

    if tool_name == "create_ticket":
        ticket, duplicate = await tool_repo.create_ticket_idempotent(
            title=args["title"],
            description=args["description"],
            priority=args["priority"],
            created_by=caller_user_id,
            idempotency_key=idempotency_key,
        )
        return {
            "created": not duplicate,
            "duplicate_prevented": duplicate,
            "ticket": {
                "id": ticket["id"],
                "title": ticket["title"],
                "priority": ticket["priority"],
                "status": ticket["status"],
                "description": ticket["description"],
                "created_at": ticket["created_at"],
            },
            "summary": (
                f"Created support ticket {ticket['id']} ({ticket['priority']} priority): {ticket['title']}."
                if not duplicate
                else f"Returned existing ticket {ticket['id']} (duplicate execution prevented by idempotency key)."
            ),
        }

    if tool_name == "send_internal_message":
        message, duplicate = await tool_repo.send_message_idempotent(
            recipient=args["recipient"],
            channel=args["channel"],
            subject=args["subject"],
            body=args["body"],
            sent_by=caller_user_id,
            idempotency_key=idempotency_key,
        )
        return {
            "sent": not duplicate,
            "duplicate_prevented": duplicate,
            "message": {
                "id": message["id"],
                "recipient": message["recipient"],
                "channel": message["channel"],
                "subject": message["subject"],
                "created_at": message["created_at"],
            },
            "summary": (
                f"Sent internal message {message['id']} to {message['recipient']} in {message['channel']}: {message['subject']}."
                if not duplicate
                else f"Returned existing message {message['id']} (duplicate send prevented by idempotency key)."
            ),
        }

    raise ValueError(f"Unsupported tool: {tool_name}")
