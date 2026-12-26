"""Projection rows used by the dashboard history API."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from lingdawork.infra.db.pool import DatabasePool
from lingdawork.infra.db.repos._base import (
    DbRow,
    now_ts,
    tenant_arg,
    tenant_clause,
)


@dataclass(frozen=True)
class ThreadMessageInput:
    message_id: str | None
    role: str
    message_json: str
    created_at: int


@dataclass(frozen=True)
class ThreadMessageRow:
    seq: int
    message_id: str | None
    role: str
    message_json: str
    created_at: int

    @classmethod
    def from_row(cls, row: DbRow) -> ThreadMessageRow:
        return cls(
            seq=int(row["seq"]),
            message_id=str(row["message_id"]) if row["message_id"] else None,
            role=str(row["role"]),
            message_json=str(row["message_json"]),
            created_at=int(row["created_at"]),
        )


@dataclass(frozen=True)
class ThreadProjectionCandidate:
    thread_id: str
    status: str


@dataclass(frozen=True)
class ThreadProjectionSummary:
    pending: int = 0
    queued: int = 0
    running: int = 0
    failed: int = 0

    @property
    def remaining(self) -> int:
        return self.pending + self.queued + self.running + self.failed


class ThreadMessageRepo:
    """Keep checkpoint-sized data out of normal dashboard history reads."""

    def __init__(self, db: DatabasePool) -> None:
        self._db = db

    def head(self, thread_id: str) -> int:
        with self._db.connect() as conn:
            row = conn.execute(
                f"SELECT COALESCE(MAX(seq),0) FROM thread_messages "
                f"WHERE thread_id = ? AND {tenant_clause()}",
                (thread_id, tenant_arg()),
            ).fetchone()
        return int(row[0])

    def latest_human_activity(self, agent_id: str) -> int | None:
        """Latest real human message timestamp (unix seconds) for *agent_id*.

        Excludes synthetic cron prompts (``cron:%``) so scheduled runs and
        proactive care messages do not distort the user-idle clock.
        """
        with self._db.connect() as conn:
            row = conn.execute(
                "SELECT MAX(tm.created_at) "
                "FROM thread_messages tm "
                "JOIN threads t ON t.thread_id = tm.thread_id "
                "WHERE t.agent_id = ? AND t.tenant_id = ? AND tm.tenant_id = ? "
                "AND tm.role IN ('human', 'user') "
                "AND (tm.message_id IS NULL OR tm.message_id NOT LIKE 'cron:%')",
                (agent_id, tenant_arg(), tenant_arg()),
            ).fetchone()
        if row is None or row[0] is None:
            return None
        ts = int(row[0])
        return ts if ts > 0 else None

    def threads_with_messages(self, thread_ids: Sequence[str]) -> set[str]:
        """Which of *thread_ids* actually have projected messages.

        The dashboard used to infer this from ``title`` / ``last_active``,
        which marks threads that were created and named but never received a
        turn as "has messages" — clicking them opened an empty conversation.
        """
        ids = [tid for tid in thread_ids if tid]
        if not ids:
            return set()
        placeholders = ",".join("?" for _ in ids)
        with self._db.connect() as conn:
            rows = conn.execute(
                f"SELECT DISTINCT thread_id FROM thread_messages "  # noqa: S608 - placeholders only
                f"WHERE thread_id IN ({placeholders}) AND {tenant_clause()}",
                (*ids, tenant_arg()),
            ).fetchall()
        return {str(row[0]) for row in rows}

    def range_rows(self, thread_id: str, start: int, end: int) -> list[ThreadMessageRow]:
        """Read an immutable legacy interval without triggering projection backfill."""
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT seq,message_id,role,message_json,created_at FROM thread_messages "
                f"WHERE thread_id = ? AND seq > ? AND seq <= ? AND {tenant_clause()} "
                "ORDER BY seq",
                (thread_id, start, end, tenant_arg()),
            ).fetchall()
        return [ThreadMessageRow.from_row(row) for row in rows]

    def projection_status(self, thread_id: str) -> str:
        with self._db.connect() as conn:
            row = conn.execute(
                f"SELECT status FROM thread_history_projection "
                f"WHERE thread_id = ? AND {tenant_clause()}",
                (thread_id, tenant_arg()),
            ).fetchone()
        return str(row["status"]) if row else "pending"

    def mark_projection(
        self,
        thread_id: str,
        status: str,
        *,
        error: str | None = None,
    ) -> None:
        with self._db.transaction() as conn:
            conn.execute(
                "INSERT INTO thread_history_projection("
                "thread_id, status, updated_at, error, tenant_id"
                ") VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(thread_id) DO UPDATE SET "
                "status = excluded.status, updated_at = excluded.updated_at, error = excluded.error",
                (thread_id, status, now_ts(), error, tenant_arg()),
            )

    def migration_summary(self, *, agent_id: str, user_id: int) -> ThreadProjectionSummary:
        """Count legacy threads that still need a history projection."""
        counts = {"pending": 0, "queued": 0, "running": 0, "failed": 0}
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT COALESCE(p.status, 'pending') AS status, COUNT(*) AS total "
                "FROM threads t LEFT JOIN thread_history_projection p "
                "ON p.thread_id = t.thread_id "
                "WHERE t.agent_id = ? AND t.user_id = ? AND t.tenant_id = ? "
                "AND COALESCE(p.status, 'pending') != 'ready' "
                "GROUP BY COALESCE(p.status, 'pending')",
                (agent_id, user_id, tenant_arg()),
            ).fetchall()
        for row in rows:
            status = str(row["status"])
            if status in counts:
                counts[status] = int(row["total"])
            else:
                counts["pending"] += int(row["total"])
        return ThreadProjectionSummary(**counts)

    def migration_candidates(
        self,
        *,
        agent_id: str,
        user_id: int,
        limit: int,
    ) -> list[ThreadProjectionCandidate]:
        """Return recent legacy threads first without reading checkpoint blobs."""
        if limit <= 0:
            return []
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT t.thread_id, COALESCE(p.status, 'pending') AS status "
                "FROM threads t LEFT JOIN thread_history_projection p "
                "ON p.thread_id = t.thread_id "
                "WHERE t.agent_id = ? AND t.user_id = ? AND t.tenant_id = ? "
                "AND COALESCE(p.status, 'pending') != 'ready' "
                "ORDER BY t.last_active DESC, t.thread_id DESC LIMIT ?",
                (agent_id, user_id, tenant_arg(), limit),
            ).fetchall()
        return [
            ThreadProjectionCandidate(thread_id=str(row["thread_id"]), status=str(row["status"]))
            for row in rows
        ]

    def migration_active_thread_ids(self, *, agent_id: str, user_id: int) -> list[str]:
        """Persisted queued/running IDs, used to distinguish live work from restart residue."""
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT t.thread_id FROM threads t "
                "JOIN thread_history_projection p ON p.thread_id = t.thread_id "
                "WHERE t.agent_id = ? AND t.user_id = ? AND t.tenant_id = ? "
                "AND p.status IN ('queued', 'running')",
                (agent_id, user_id, tenant_arg()),
            ).fetchall()
        return [str(row["thread_id"]) for row in rows]

    def recent_json(
        self,
        thread_id: str,
        *,
        roles: Sequence[str],
        limit: int = 8,
    ) -> list[str]:
        """Return the newest projected messages for *roles*, newest first."""
        wanted = [role for role in roles if role]
        if not thread_id or not wanted or limit <= 0:
            return []
        placeholders = ",".join("?" for _ in wanted)
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT message_json FROM thread_messages "  # noqa: S608 - placeholders only
                f"WHERE thread_id = ? AND role IN ({placeholders}) AND {tenant_clause()} "
                "ORDER BY seq DESC LIMIT ?",
                (thread_id, *wanted, tenant_arg(), limit),
            ).fetchall()
        return [str(row["message_json"]) for row in rows]

    def page(
        self,
        thread_id: str,
        *,
        limit: int,
        offset: int = 0,
    ) -> tuple[list[ThreadMessageRow], bool]:
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT seq, message_id, role, message_json, created_at "
                f"FROM thread_messages WHERE thread_id = ? AND {tenant_clause()} "
                "ORDER BY seq DESC LIMIT ? OFFSET ?",
                (thread_id, tenant_arg(), limit + 1, max(0, offset)),
            ).fetchall()
        has_more = len(rows) > limit
        page = [ThreadMessageRow.from_row(row) for row in rows[:limit]]
        page.reverse()
        return page, has_more

    def search(
        self,
        thread_id: str,
        query: str,
        *,
        limit: int = 30,
    ) -> list[ThreadMessageRow]:
        """Newest messages whose text contains *query* (case-insensitive).

        The SQL narrows on the raw JSON, which also holds speaker names and ids;
        the caller re-checks the extracted text so a hit on metadata does not
        surface as a false match.
        """
        pattern = f"%{query}%"
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT seq, message_id, role, message_json, created_at "
                f"FROM thread_messages WHERE thread_id = ? AND {tenant_clause()} "
                "AND message_json LIKE ? ORDER BY seq DESC LIMIT ?",
                (thread_id, tenant_arg(), pattern, max(1, limit)),
            ).fetchall()
        return [ThreadMessageRow.from_row(row) for row in rows]

    def append_if_ready(
        self,
        thread_id: str,
        messages: Sequence[ThreadMessageInput],
    ) -> int:
        """Append one completed turn. Pending legacy threads wait for backfill."""
        if not messages:
            return 0
        inserted = 0
        with self._db.transaction() as conn:
            state = conn.execute(
                f"SELECT status FROM thread_history_projection "
                f"WHERE thread_id = ? AND {tenant_clause()}",
                (thread_id, tenant_arg()),
            ).fetchone()
            if state is None or str(state["status"]) != "ready":
                return 0
            if self._db.dialect == "postgresql":
                conn.execute(
                    f"SELECT thread_id FROM threads "
                    f"WHERE thread_id = ? AND {tenant_clause()} FOR UPDATE",
                    (thread_id, tenant_arg()),
                ).fetchone()
            row = conn.execute(
                f"SELECT COALESCE(MAX(seq), 0) AS max_seq FROM thread_messages "
                f"WHERE thread_id = ? AND {tenant_clause()}",
                (thread_id, tenant_arg()),
            ).fetchone()
            seq = int(row["max_seq"]) if row else 0
            for message in messages:
                if message.message_id:
                    duplicate = conn.execute(
                        f"SELECT 1 FROM thread_messages "
                        f"WHERE thread_id = ? AND message_id = ? AND {tenant_clause()}",
                        (thread_id, message.message_id, tenant_arg()),
                    ).fetchone()
                    if duplicate is not None:
                        continue
                seq += 1
                conn.execute(
                    "INSERT INTO thread_messages("
                    "thread_id, seq, message_id, role, message_json, created_at, tenant_id"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        thread_id,
                        seq,
                        message.message_id,
                        message.role,
                        message.message_json,
                        message.created_at,
                        tenant_arg(),
                    ),
                )
                inserted += 1
        return inserted

    def update_message_json(
        self,
        thread_id: str,
        seq: int,
        message_json: str,
    ) -> bool:
        """Rewrite one stored line in place.

        Room edits and recalls land here instead of appending a copy, so the
        wall keeps exactly one line per turn while the payload carries the
        change markers.
        """
        with self._db.transaction() as conn:
            cur = conn.execute(
                f"UPDATE thread_messages SET message_json = ? "
                f"WHERE thread_id = ? AND seq = ? AND {tenant_clause()}",
                (message_json, thread_id, seq, tenant_arg()),
            )
            return bool(cur.rowcount)

    def replace_all(
        self,
        thread_id: str,
        messages: Sequence[ThreadMessageInput],
    ) -> int:
        """Publish a decoded legacy checkpoint using short write batches.

        Readers are gated by ``status != ready``, so the batches stay invisible
        without holding SQLite's writer lock for the entire transcript.
        """
        with self._db.transaction() as conn:
            if self._db.dialect == "postgresql":
                conn.execute(
                    f"SELECT thread_id FROM threads "
                    f"WHERE thread_id = ? AND {tenant_clause()} FOR UPDATE",
                    (thread_id, tenant_arg()),
                ).fetchone()
            conn.execute(
                f"DELETE FROM thread_messages WHERE thread_id = ? AND {tenant_clause()}",
                (thread_id, tenant_arg()),
            )
        batch_size = 200
        for start in range(0, len(messages), batch_size):
            with self._db.transaction() as conn:
                for index, message in enumerate(messages[start : start + batch_size], start=start):
                    conn.execute(
                        "INSERT INTO thread_messages("
                        "thread_id, seq, message_id, role, message_json, created_at, tenant_id"
                        ") VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (
                            thread_id,
                            index + 1,
                            message.message_id,
                            message.role,
                            message.message_json,
                            message.created_at,
                            tenant_arg(),
                        ),
                    )
        self.mark_projection(thread_id, "ready")
        return len(messages)
