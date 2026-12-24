"""Group chat rooms: people talk, an expert joins when addressed.

A room owns one shared thread. Members are users, not agents, so this is the
opposite of a team (a host agent that dispatches member experts). Both end up
as a ``thread_messages`` wall, which is why the chat page can render either.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from lingdawork.infra.db.pool import DatabasePool
from lingdawork.infra.db.repos._base import (
    DbRow,
    insert_returning_id,
    now_ts,
    tenant_arg,
    tenant_clause,
)

ROLE_OWNER = "owner"
ROLE_MEMBER = "member"


@dataclass(frozen=True)
class ChatGroupRow:
    id: int
    group_id: str
    name: str
    description: str | None
    owner_id: int
    thread_id: str | None
    agent_id: str | None
    color: str | None
    icon_name: str | None
    icon_url: str | None
    created_at: int
    updated_at: int

    @classmethod
    def from_row(cls, row: DbRow) -> ChatGroupRow:
        return cls(
            id=int(row["id"]),
            group_id=str(row["group_id"]),
            name=str(row["name"]),
            description=row["description"],
            owner_id=int(row["owner_id"]),
            thread_id=row["thread_id"],
            agent_id=row["agent_id"],
            color=row["color"],
            icon_name=row["icon_name"],
            icon_url=row["icon_url"],
            created_at=int(row["created_at"]),
            updated_at=int(row["updated_at"]),
        )


@dataclass(frozen=True)
class ChatGroupMemberRow:
    group_id: str
    user_id: int
    role: str
    last_read_seq: int
    joined_at: int
    # Joined from ``users`` when the caller asked for a roster.
    username: str | None = None
    display_name: str | None = None
    avatar_seed: str | None = None

    @classmethod
    def from_row(cls, row: DbRow) -> ChatGroupMemberRow:
        keys = set(row.keys())
        return cls(
            group_id=str(row["group_id"]),
            user_id=int(row["user_id"]),
            role=str(row["role"]),
            last_read_seq=int(row["last_read_seq"]),
            joined_at=int(row["joined_at"]),
            username=row["username"] if "username" in keys else None,
            display_name=row["display_name"] if "display_name" in keys else None,
            avatar_seed=row["avatar_seed"] if "avatar_seed" in keys else None,
        )

    @property
    def is_owner(self) -> bool:
        return self.role == ROLE_OWNER


class ChatGroupRepo:
    """Rooms plus their membership; no message content lives here."""

    def __init__(self, db: DatabasePool) -> None:
        self._db = db

    # ── rooms ────────────────────────────────────────────────────────────

    def create(
        self,
        *,
        group_id: str,
        name: str,
        owner_id: int,
        description: str | None = None,
        agent_id: str | None = None,
        color: str | None = None,
        icon_name: str | None = None,
        icon_url: str | None = None,
        thread_id: str | None = None,
    ) -> ChatGroupRow:
        ts = now_ts()
        with self._db.connect() as conn:
            insert_returning_id(
                conn,
                """
                INSERT INTO chat_groups(
                  group_id, name, description, owner_id, thread_id, agent_id,
                  color, icon_name, icon_url, created_at, updated_at, tenant_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    group_id,
                    name,
                    description,
                    owner_id,
                    thread_id,
                    agent_id,
                    color,
                    icon_name,
                    icon_url,
                    ts,
                    ts,
                    tenant_arg(),
                ),
            )
        row = self.get(group_id)
        assert row is not None
        return row

    def get(self, group_id: str) -> ChatGroupRow | None:
        with self._db.connect() as conn:
            row = conn.execute(
                f"SELECT * FROM chat_groups WHERE group_id = ? AND {tenant_clause()}",
                (group_id, tenant_arg()),
            ).fetchone()
        return ChatGroupRow.from_row(row) if row is not None else None

    def list_for_user(self, user_id: int) -> list[ChatGroupRow]:
        """Rooms the caller belongs to, most recently active first."""
        with self._db.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT g.* FROM chat_groups g
                JOIN chat_group_members m ON m.group_id = g.group_id
                WHERE m.user_id = ? AND {tenant_clause("g")}
                ORDER BY g.updated_at DESC, g.name ASC
                """,
                (user_id, tenant_arg()),
            ).fetchall()
        return [ChatGroupRow.from_row(r) for r in rows]

    def update(
        self,
        group_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        agent_id: str | None = None,
        color: str | None = None,
        icon_name: str | None = None,
        icon_url: str | None = None,
        thread_id: str | None = None,
    ) -> ChatGroupRow | None:
        clauses: list[str] = []
        params: list[object] = []
        for col, val in (
            ("name", name),
            ("description", description),
            ("agent_id", agent_id),
            ("color", color),
            ("icon_name", icon_name),
            ("icon_url", icon_url),
            ("thread_id", thread_id),
        ):
            if val is None:
                continue
            clauses.append(f"{col} = ?")
            params.append(val)
        if clauses:
            clauses.append("updated_at = ?")
            params.append(now_ts())
            params.extend([group_id, tenant_arg()])
            with self._db.connect() as conn:
                conn.execute(
                    f"UPDATE chat_groups SET {', '.join(clauses)} "
                    f"WHERE group_id = ? AND {tenant_clause()}",
                    tuple(params),
                )
        return self.get(group_id)

    def touch(self, group_id: str) -> None:
        with self._db.connect() as conn:
            conn.execute(
                f"UPDATE chat_groups SET updated_at = ? WHERE group_id = ? AND {tenant_clause()}",
                (now_ts(), group_id, tenant_arg()),
            )

    def delete(self, group_id: str) -> None:
        with self._db.connect() as conn:
            conn.execute(
                f"DELETE FROM chat_groups WHERE group_id = ? AND {tenant_clause()}",
                (group_id, tenant_arg()),
            )

    # ── membership ───────────────────────────────────────────────────────

    def add_member(
        self,
        group_id: str,
        user_id: int,
        *,
        role: str = ROLE_MEMBER,
    ) -> ChatGroupMemberRow:
        existing = self.member(group_id, user_id)
        if existing is not None:
            return existing
        with self._db.connect() as conn:
            insert_returning_id(
                conn,
                """
                INSERT INTO chat_group_members(
                  group_id, user_id, role, last_read_seq, joined_at
                ) VALUES (?, ?, ?, 0, ?)
                """,
                (group_id, user_id, role, now_ts()),
            )
        row = self.member(group_id, user_id)
        assert row is not None
        return row

    def remove_member(self, group_id: str, user_id: int) -> None:
        with self._db.connect() as conn:
            conn.execute(
                "DELETE FROM chat_group_members WHERE group_id = ? AND user_id = ?",
                (group_id, user_id),
            )

    def member(self, group_id: str, user_id: int) -> ChatGroupMemberRow | None:
        with self._db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM chat_group_members WHERE group_id = ? AND user_id = ?",
                (group_id, user_id),
            ).fetchone()
        return ChatGroupMemberRow.from_row(row) if row is not None else None

    def members(self, group_id: str, *, with_profile: bool = True) -> list[ChatGroupMemberRow]:
        """Owner first, then join order. Profile columns feed the avatar row."""
        if with_profile:
            sql = """
                SELECT m.*, u.username AS username,
                       u.display_name AS display_name
                FROM chat_group_members m
                LEFT JOIN users u ON u.id = m.user_id
                WHERE m.group_id = ?
                ORDER BY CASE m.role WHEN 'owner' THEN 0 ELSE 1 END, m.joined_at ASC
            """
        else:
            sql = """
                SELECT * FROM chat_group_members
                WHERE group_id = ?
                ORDER BY CASE role WHEN 'owner' THEN 0 ELSE 1 END, joined_at ASC
            """
        with self._db.connect() as conn:
            rows = conn.execute(sql, (group_id,)).fetchall()
        return [ChatGroupMemberRow.from_row(r) for r in rows]

    def is_member(self, group_id: str, user_id: int) -> bool:
        return self.member(group_id, user_id) is not None

    def set_last_read(self, group_id: str, user_id: int, seq: int) -> None:
        with self._db.connect() as conn:
            conn.execute(
                "UPDATE chat_group_members SET last_read_seq = ? "
                "WHERE group_id = ? AND user_id = ? AND last_read_seq < ?",
                (seq, group_id, user_id, seq),
            )

    def replace_members(self, group_id: str, user_ids: list[int], *, owner_id: int) -> None:
        """Keep the owner, then add the requested set (no removals)."""
        self.add_member(group_id, owner_id, role=ROLE_OWNER)
        for uid in user_ids:
            if uid == owner_id:
                continue
            self.add_member(group_id, uid)

    def with_thread(self, row: ChatGroupRow, thread_id: str) -> ChatGroupRow:
        return replace(row, thread_id=thread_id)