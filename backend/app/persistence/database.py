"""Async SQLite connection management and schema initialization."""

from pathlib import Path

import aiosqlite

SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    owner_user_id TEXT NOT NULL,
    permission_groups_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    status TEXT,
    citations_json TEXT NOT NULL DEFAULT '[]',
    trace_json TEXT NOT NULL DEFAULT '[]',
    pending_approval_id TEXT,
    metrics_json TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id, created_at);

CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    thread_id TEXT NOT NULL,
    requested_by_user_id TEXT NOT NULL,
    requested_by_groups_json TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    tool_args_json TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL,
    decision_by TEXT,
    decision_note TEXT,
    execution_result_json TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_approvals_status ON approvals(status, created_at);

CREATE TABLE IF NOT EXISTS tickets (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    priority TEXT NOT NULL,
    status TEXT NOT NULL,
    created_by TEXT NOT NULL,
    idempotency_key TEXT UNIQUE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS internal_messages (
    id TEXT PRIMARY KEY,
    recipient TEXT NOT NULL,
    channel TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    sent_by TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);
"""

SEED_TICKETS = [
    (
        "TKT-1001",
        "VPN certificate renewal on Linux laptop",
        "User needs assistance renewing corporate VPN client certificate.",
        "medium",
        "open",
        "user_general_01",
        "seed-tkt-1001",
        "2026-12-10T09:15:00+00:00",
    ),
    (
        "TKT-1002",
        "Staging database refresh failed overnight",
        "Nightly staging anonymization job timed out during table backfill.",
        "high",
        "in_progress",
        "user_engineering_01",
        "seed-tkt-1002",
        "2026-12-12T06:42:00+00:00",
    ),
    (
        "TKT-1003",
        "Direct deposit bank update verification",
        "Employee requested portal verification for semi-monthly payroll change.",
        "medium",
        "resolved",
        "user_hr_finance_01",
        "seed-tkt-1003",
        "2026-12-14T14:20:00+00:00",
    ),
    (
        "TKT-1004",
        "Monitor arm replacement request",
        "Requesting ergonomic dual monitor arm for Austin hub desk.",
        "low",
        "open",
        "user_general_01",
        "seed-tkt-1004",
        "2026-12-16T11:05:00+00:00",
    ),
]


class Database:
    """Thin async SQLite wrapper managing schema setup and connections."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        """Open SQLite connection, initialize schema, and seed synthetic tickets."""
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self.db_path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.executescript(SCHEMA_SQL)
        await self._conn.executemany(
            """
            INSERT OR IGNORE INTO tickets
            (id, title, description, priority, status, created_by, idempotency_key, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            SEED_TICKETS,
        )
        await self._conn.commit()

    @property
    def conn(self) -> aiosqlite.Connection:
        """Return active connection or raise if not initialized."""
        if self._conn is None:
            raise RuntimeError("Database is not connected.")
        return self._conn

    async def ping(self) -> bool:
        """Return True if database accepts a simple query."""
        try:
            async with self.conn.execute("SELECT 1") as cur:
                row = await cur.fetchone()
                return row is not None and row[0] == 1
        except Exception:
            return False

    async def close(self) -> None:
        """Close the underlying SQLite connection."""
        if self._conn is not None:
            await self._conn.close()
            self._conn = None
