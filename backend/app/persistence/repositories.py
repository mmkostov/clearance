"""Repository classes enforcing ownership checks and idempotency in SQLite."""

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from app.persistence.database import Database
from app.schemas.api import (
    ApprovalRecord,
    Citation,
    ConversationResponse,
    MessageRecord,
    TraceStep,
    UsageMetrics,
)


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO 8601 format."""
    return datetime.now(tz=UTC).isoformat()


class ConversationPermissionError(PermissionError):
    """Raised when a user tries to access another user's conversation."""


class ConversationRepository:
    """Manages conversations and messages with strict owner isolation."""

    def __init__(self, db: Database) -> None:
        self.db = db

    async def create_conversation(
        self,
        owner_user_id: str,
        permission_groups: list[str],
        conversation_id: str | None = None,
    ) -> str:
        """Create a new conversation bound to a single owner user ID."""
        conv_id = conversation_id or f"conv-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        await self.db.conn.execute(
            """
            INSERT INTO conversations (id, owner_user_id, permission_groups_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (conv_id, owner_user_id, json.dumps(permission_groups), now, now),
        )
        await self.db.conn.commit()
        return conv_id

    async def ensure_owner(self, conversation_id: str, caller_user_id: str) -> dict[str, Any] | None:
        """Return conversation row if owned by caller; raise if owned by someone else."""
        async with self.db.conn.execute(
            "SELECT * FROM conversations WHERE id = ?",
            (conversation_id,),
        ) as cur:
            row = await cur.fetchone()
        if row is None:
            return None
        if row["owner_user_id"] != caller_user_id:
            raise ConversationPermissionError("Conversation belongs to a different user.")
        return dict(row)

    async def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        *,
        status: str | None = None,
        citations: list[dict[str, Any]] | None = None,
        trace: list[dict[str, Any]] | None = None,
        pending_approval_id: str | None = None,
        metrics: dict[str, Any] | None = None,
    ) -> str:
        """Append a message record to an existing conversation."""
        msg_id = f"msg-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        await self.db.conn.execute(
            """
            INSERT INTO messages
            (id, conversation_id, role, content, status, citations_json, trace_json, pending_approval_id, metrics_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                msg_id,
                conversation_id,
                role,
                content,
                status,
                json.dumps(citations or []),
                json.dumps(trace or []),
                pending_approval_id,
                json.dumps(metrics) if metrics is not None else None,
                now,
            ),
        )
        await self.db.conn.execute(
            "UPDATE conversations SET updated_at = ? WHERE id = ?",
            (now, conversation_id),
        )
        await self.db.conn.commit()
        return msg_id

    async def get_conversation(
        self,
        conversation_id: str,
        caller_user_id: str,
    ) -> ConversationResponse | None:
        """Load a conversation and its messages after verifying ownership."""
        conv = await self.ensure_owner(conversation_id, caller_user_id)
        if conv is None:
            return None
        async with self.db.conn.execute(
            "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
            (conversation_id,),
        ) as cur:
            rows = await cur.fetchall()
        messages: list[MessageRecord] = []
        for row in rows:
            citations = [Citation.model_validate(c) for c in json.loads(row["citations_json"])]
            trace = [TraceStep.model_validate(t) for t in json.loads(row["trace_json"])]
            metrics = (
                UsageMetrics.model_validate(json.loads(row["metrics_json"]))
                if row["metrics_json"]
                else None
            )
            messages.append(
                MessageRecord(
                    id=row["id"],
                    role=row["role"],
                    content=row["content"],
                    status=row["status"],
                    citations=citations,
                    trace=trace,
                    pending_approval_id=row["pending_approval_id"],
                    metrics=metrics,
                    created_at=row["created_at"],
                )
            )
        return ConversationResponse(
            id=conv["id"],
            owner_user_id=conv["owner_user_id"],
            permission_groups=json.loads(conv["permission_groups_json"]),
            messages=messages,
            created_at=conv["created_at"],
            updated_at=conv["updated_at"],
        )


class ApprovalRepository:
    """Manages human-in-the-loop approval records with idempotency keys."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def _row_to_model(self, row: Any) -> ApprovalRecord:
        return ApprovalRecord(
            id=row["id"],
            conversation_id=row["conversation_id"],
            requested_by_user_id=row["requested_by_user_id"],
            requested_by_groups=json.loads(row["requested_by_groups_json"]),
            tool_name=row["tool_name"],
            tool_args=json.loads(row["tool_args_json"]),
            status=row["status"],
            decision_by=row["decision_by"],
            decision_note=row["decision_note"],
            execution_result=(
                json.loads(row["execution_result_json"]) if row["execution_result_json"] else None
            ),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    async def create_or_get_pending(
        self,
        *,
        conversation_id: str,
        thread_id: str,
        requested_by_user_id: str,
        requested_by_groups: list[str],
        tool_name: str,
        tool_args: dict[str, Any],
        idempotency_key: str,
    ) -> ApprovalRecord:
        """Create a pending approval row, or return existing row for the same idempotency key."""
        async with self.db.conn.execute(
            "SELECT * FROM approvals WHERE idempotency_key = ?",
            (idempotency_key,),
        ) as cur:
            existing = await cur.fetchone()
        if existing is not None:
            return self._row_to_model(existing)

        approval_id = f"apr-{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        await self.db.conn.execute(
            """
            INSERT INTO approvals
            (id, conversation_id, thread_id, requested_by_user_id, requested_by_groups_json,
             tool_name, tool_args_json, idempotency_key, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)
            """,
            (
                approval_id,
                conversation_id,
                thread_id,
                requested_by_user_id,
                json.dumps(requested_by_groups),
                tool_name,
                json.dumps(tool_args),
                idempotency_key,
                now,
                now,
            ),
        )
        await self.db.conn.commit()
        fetched = await self.get_approval(approval_id)
        assert fetched is not None
        return fetched

    async def get_approval(self, approval_id: str) -> ApprovalRecord | None:
        """Fetch one approval record by ID."""
        async with self.db.conn.execute(
            "SELECT * FROM approvals WHERE id = ?",
            (approval_id,),
        ) as cur:
            row = await cur.fetchone()
        return self._row_to_model(row) if row is not None else None

    async def get_thread_id(self, approval_id: str) -> str | None:
        """Return the LangGraph thread_id associated with an approval."""
        async with self.db.conn.execute(
            "SELECT thread_id FROM approvals WHERE id = ?",
            (approval_id,),
        ) as cur:
            row = await cur.fetchone()
        return str(row["thread_id"]) if row is not None else None

    async def list_approvals(self, status: str | None = "pending") -> list[ApprovalRecord]:
        """List approvals filtered by status (or all when status is None)."""
        if status is None:
            query = "SELECT * FROM approvals ORDER BY created_at DESC"
            params: tuple[Any, ...] = ()
        else:
            query = "SELECT * FROM approvals WHERE status = ? ORDER BY created_at DESC"
            params = (status,)
        async with self.db.conn.execute(query, params) as cur:
            rows = await cur.fetchall()
        return [self._row_to_model(r) for r in rows]

    async def update_status(
        self,
        approval_id: str,
        status: str,
        *,
        decision_by: str | None = None,
        decision_note: str | None = None,
        execution_result: dict[str, Any] | None = None,
    ) -> ApprovalRecord | None:
        """Update status, decision metadata, and optional execution result."""
        now = utc_now_iso()
        await self.db.conn.execute(
            """
            UPDATE approvals
            SET status = ?,
                decision_by = COALESCE(?, decision_by),
                decision_note = COALESCE(?, decision_note),
                execution_result_json = COALESCE(?, execution_result_json),
                updated_at = ?
            WHERE id = ?
            """,
            (
                status,
                decision_by,
                decision_note,
                json.dumps(execution_result) if execution_result is not None else None,
                now,
                approval_id,
            ),
        )
        await self.db.conn.commit()
        return await self.get_approval(approval_id)


class ToolDataRepository:
    """Synthetic enterprise tables accessed by mock tools with idempotency."""

    def __init__(self, db: Database) -> None:
        self.db = db

    async def get_ticket_by_id(self, ticket_id: str) -> dict[str, Any] | None:
        """Fetch a synthetic ticket by ID."""
        async with self.db.conn.execute(
            "SELECT * FROM tickets WHERE id = ?",
            (ticket_id.strip().upper(),),
        ) as cur:
            row = await cur.fetchone()
        return dict(row) if row is not None else None

    async def create_ticket_idempotent(
        self,
        *,
        title: str,
        description: str,
        priority: str,
        created_by: str,
        idempotency_key: str,
    ) -> tuple[dict[str, Any], bool]:
        """Insert a ticket once per idempotency_key; return (record, was_duplicate)."""
        async with self.db.conn.execute(
            "SELECT * FROM tickets WHERE idempotency_key = ?",
            (idempotency_key,),
        ) as cur:
            existing = await cur.fetchone()
        if existing is not None:
            return dict(existing), True

        async with self.db.conn.execute("SELECT COUNT(*) FROM tickets") as cur:
            row = await cur.fetchone()
            count = int(row[0]) if row is not None else 0
        ticket_id = f"TKT-{1001 + count}"
        # Handle unlikely collisions cleanly.
        while await self.get_ticket_by_id(ticket_id) is not None:
            count += 1
            ticket_id = f"TKT-{1001 + count}"

        now = utc_now_iso()
        await self.db.conn.execute(
            """
            INSERT INTO tickets (id, title, description, priority, status, created_by, idempotency_key, created_at)
            VALUES (?, ?, ?, ?, 'open', ?, ?, ?)
            """,
            (ticket_id, title, description, priority, created_by, idempotency_key, now),
        )
        await self.db.conn.commit()
        created = await self.get_ticket_by_id(ticket_id)
        assert created is not None
        return created, False

    async def send_message_idempotent(
        self,
        *,
        recipient: str,
        channel: str,
        subject: str,
        body: str,
        sent_by: str,
        idempotency_key: str,
    ) -> tuple[dict[str, Any], bool]:
        """Record an internal message once per idempotency_key; return (record, was_duplicate)."""
        async with self.db.conn.execute(
            "SELECT * FROM internal_messages WHERE idempotency_key = ?",
            (idempotency_key,),
        ) as cur:
            existing = await cur.fetchone()
        if existing is not None:
            return dict(existing), True

        msg_id = f"MSG-{uuid.uuid4().hex[:8].upper()}"
        now = utc_now_iso()
        await self.db.conn.execute(
            """
            INSERT INTO internal_messages
            (id, recipient, channel, subject, body, sent_by, idempotency_key, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (msg_id, recipient, channel, subject, body, sent_by, idempotency_key, now),
        )
        await self.db.conn.commit()
        async with self.db.conn.execute(
            "SELECT * FROM internal_messages WHERE id = ?",
            (msg_id,),
        ) as cur:
            row = await cur.fetchone()
        assert row is not None
        return dict(row), False
