"""Group chat rooms: people-first channels with one expert on call.

A room is stored as ``chat_groups`` plus a shared ``thread_messages`` wall.
Members are users, so the wall is readable by everyone in the room even though
the thread itself belongs to the creator. Chat turns still go through the
normal agent path; this router only owns the people side.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
import logging
import time
from typing import Any, cast

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from lingdawork.api.common.agent import require_agent_row
from lingdawork.api.deps import current_user, get_server
from lingdawork.api.routers.chat.models import ChatTurnBody
from lingdawork.api.routers.chat.turn import build_dashboard_inbound, prepare_dashboard_turn
from lingdawork.infra.db.repos._base import now_ts
from lingdawork.infra.db.repos.chat_groups import (
    ROLE_MEMBER,
    ROLE_OWNER,
    ChatGroupMemberRow,
    ChatGroupRow,
)
from lingdawork.infra.db.repos.thread_messages import ThreadMessageInput
from lingdawork.infra.errors import ErrorCode, LingDaWorkError
from lingdawork.infra.gateway.ws import WS_CHANNEL_ID
from lingdawork.infra.utils.ulid import new_ulid

router = APIRouter()

logger = logging.getLogger(__name__)

GROUP_CHANNEL = "group"
_HISTORY_LIMIT_DEFAULT = 50
_HISTORY_LIMIT_MAX = 200


class GroupCreateBody(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)
    agent_id: str = Field(description="The expert on call in this room")
    member_ids: list[int] = Field(default_factory=list)
    color: str | None = None
    icon_name: str | None = None
    icon_url: str | None = None


class GroupPatchBody(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)
    color: str | None = None
    icon_name: str | None = None
    icon_url: str | None = None
    agent_id: str | None = None


class MemberAddBody(BaseModel):
    user_ids: list[int] = Field(min_length=1)


class MessageBody(BaseModel):
    text: str = Field(default="", max_length=8000)
    client_message_id: str | None = Field(default=None, max_length=128)
    address_expert: bool = Field(
        default=False,
        description="Mark the message as addressed to the room expert",
    )
    attachments: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Files already uploaded to the room expert's workspace",
    )
    reply_to_seq: int | None = Field(
        default=None,
        description="Sequence of the line this message answers",
    )


def _repos(server: Any) -> Any:
    return server.services.repos


def _groups(server: Any) -> Any:
    return server.services.repos.chat_group_repo


def _thread_registry(server: Any) -> Any:
    from lingdawork.infra.gateway.threads import ThreadRegistry  # noqa: PLC0415

    assert ThreadRegistry is not None
    return server.app_runtime.gateway.thread_registry


def _user_label(user: Any) -> str:
    for attr in ("display_name", "username", "email"):
        value = getattr(user, attr, None)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return f"用户{getattr(user, 'id', '')}"


def _ensure_member(server: Any, group: ChatGroupRow, user_id: int) -> ChatGroupMemberRow:
    member = _groups(server).member(group.group_id, user_id)
    if member is None:
        raise LingDaWorkError(ErrorCode.FORBIDDEN, "not a member of this group")
    return member


def _ensure_owner(server: Any, group: ChatGroupRow, user_id: int) -> None:
    if group.owner_id != user_id:
        raise LingDaWorkError(ErrorCode.FORBIDDEN, "only the owner may change this group")


def _load_group(server: Any, group_id: str) -> ChatGroupRow:
    group = _groups(server).get(group_id)
    if group is None:
        raise LingDaWorkError(ErrorCode.NOT_FOUND, f"group {group_id!r} not found")
    return group


def _member_payload(
    member: ChatGroupMemberRow,
    *,
    viewer_id: int,
    head: int = 0,
) -> dict[str, Any]:
    name = (member.display_name or member.username or "").strip() or f"用户{member.user_id}"
    return {
        "user_id": member.user_id,
        "name": name,
        "username": member.username,
        "role": member.role,
        "is_owner": member.role == ROLE_OWNER,
        "is_me": member.user_id == viewer_id,
        "last_read_seq": member.last_read_seq,
        "unread": max(0, head - member.last_read_seq),
        "joined_at": member.joined_at,
    }


def _group_payload(
    server: Any,
    group: ChatGroupRow,
    *,
    viewer_id: int,
) -> dict[str, Any]:
    members = _groups(server).members(group.group_id)
    head = 0
    mine = next((m for m in members if m.user_id == viewer_id), None)
    if group.thread_id:
        try:
            head = _repos(server).thread_message_repo.head(group.thread_id)
        except Exception:  # pragma: no cover - a fresh room has no projection yet
            head = 0
    last_read = mine.last_read_seq if mine else 0
    unread = max(0, head - last_read)
    return {
        "group_id": group.group_id,
        "name": group.name,
        "description": group.description,
        "owner_id": group.owner_id,
        "agent_id": group.agent_id,
        "thread_id": group.thread_id,
        "color": group.color,
        "icon_name": group.icon_name,
        "icon_url": group.icon_url,
        "created_at": group.created_at,
        "updated_at": group.updated_at,
        "member_count": len(members),
        "members": [
            _member_payload(m, viewer_id=viewer_id, head=head) for m in members
        ],
        "last_seq": head,
        "unread_count": unread,
        "mention_unread": _mention_unread(server, group, viewer_id, last_read),
        "is_owner": group.owner_id == viewer_id,
    }


EVERYONE_TOKENS = ("@所有人", "@全体成员", "@全体", "@all", "@All")


def _mentions_everyone(text: str) -> bool:
    return any(token in text for token in EVERYONE_TOKENS)


def _resolve_mentions(
    text: str,
    members: list[ChatGroupMemberRow],
    sender_id: int,
) -> list[int]:
    """People addressed as ``@名字`` in this message, longest name first.

    Longest-first matters for Chinese names: with 张 and 张工 both in the room,
    ``@张工`` must credit only 张工, not both.
    """
    names: list[tuple[str, int]] = []
    for member in members:
        if member.user_id == sender_id:
            continue
        name = (member.display_name or member.username or "").strip()
        if name and name != "通用专家":
            names.append((name, member.user_id))
    names.sort(key=lambda item: len(item[0]), reverse=True)
    mentioned: list[int] = []
    remaining = text
    for name, user_id in names:
        token = f"@{name}"
        if token in remaining:
            mentioned.append(user_id)
            remaining = remaining.replace(token, " ")
    return mentioned


def _mention_unread(
    server: Any,
    group: ChatGroupRow,
    viewer_id: int,
    last_read_seq: int,
) -> int:
    """How many unread lines in this room address the viewer by name."""
    if not group.thread_id:
        return 0
    try:
        rows, _ = _repos(server).thread_message_repo.page(group.thread_id, limit=50)
    except Exception:  # noqa: BLE001 - a badge is not worth failing the list
        logger.debug("group mention probe failed group=%s", group.group_id, exc_info=True)
        return 0
    count = 0
    for row in rows:
        if row.seq <= last_read_seq:
            continue
        meta = _message_meta(row.message_json)
        ids = meta.get("mentioned_user_ids")
        if isinstance(ids, list) and viewer_id in ids:
            count += 1
            continue
        if meta.get("mention_all") and int(meta.get("speaker_user_id") or 0) != int(
            viewer_id
        ):
            count += 1
    return count


def _message_text(raw: str) -> str:
    try:
        wire = json.loads(raw)
    except json.JSONDecodeError:
        return ""
    data = wire.get("data") if isinstance(wire, dict) else None
    if not isinstance(data, dict):
        return ""
    content = data.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict) and str(block.get("type") or "") == "text":
                parts.append(str(block.get("text") or ""))
        return "".join(parts)
    return ""


def _message_meta(raw: str) -> dict[str, Any]:
    try:
        wire = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    data = wire.get("data") if isinstance(wire, dict) else None
    if not isinstance(data, dict):
        return {}
    meta = data.get("additional_kwargs")
    return meta if isinstance(meta, dict) else {}


def _expert_model_ref(server: Any, agent_row: Any) -> str | None:
    """Pinned expert model when it is usable, else the first enabled chat model."""
    providers = server.app_runtime.agent_registry.providers
    pinned = (getattr(agent_row, "default_model", "") or "").strip() or None
    if pinned and providers.is_model_ref_usable(pinned):
        return pinned
    return providers.resolve_first_model_ref()


async def _dispatch_expert_turn(
    server: Any,
    group: ChatGroupRow,
    user: Any,
    text: str,
) -> str:
    """Hand one room message to the expert on call.

    The turn reuses the dashboard chat pipeline, so the reply lands on the same
    ``thread_messages`` wall this room already reads. Returns a short state the
    composer can report: dispatched / no_model / no_agent / failed.
    """
    agent_id = (group.agent_id or "").strip()
    if not agent_id or not group.thread_id:
        return "no_agent"
    channel_manager = getattr(server.app_runtime.gateway, "channel_manager", None)
    if channel_manager is None:
        return "failed"
    row = require_agent_row(agent_id, user=user, as_user=None, server=server)
    model_ref = _expert_model_ref(server, row)
    if not model_ref:
        return "no_model"
    turn = ChatTurnBody(
        messages=[{"role": "user", "content": text}],
        thread_id=group.thread_id,
        default_model=model_ref,
    )
    prepared = await prepare_dashboard_turn(server, agent_id=agent_id, user=user, turn=turn)
    inbound = build_dashboard_inbound(
        agent_id=agent_id,
        user_id=user.id,
        prepared=prepared,
        turn=turn,
        # The dashboard channel drops any inbound without a connection id. A room
        # has no browser socket of its own: the reply is persisted to the thread
        # and picked up by the room's poller, so a room-scoped pseudo id is enough
        # to carry the turn through the pipeline.
        ws_connection_id=f"room:{group.group_id}",
        user_is_admin=bool(getattr(user, "is_admin", False)),
    )
    channel_manager.enqueue(WS_CHANNEL_ID, inbound)
    return "dispatched"


def _thread_head(server: Any, group: ChatGroupRow) -> int:
    if not group.thread_id:
        return 0
    try:
        return int(_repos(server).thread_message_repo.head(group.thread_id) or 0)
    except Exception:  # noqa: BLE001 - a head read is only used for ordering
        logger.debug("group head read failed group=%s", group.group_id, exc_info=True)
        return 0


def _expert_spoke_after(server: Any, group: ChatGroupRow, head: int) -> bool:
    """True once the wall carries an expert line past ``head``."""
    if not group.thread_id:
        return False
    try:
        rows, _ = _repos(server).thread_message_repo.page(group.thread_id, limit=10)
    except Exception:  # noqa: BLE001 - treated as "not yet"
        logger.debug("group reply probe failed group=%s", group.group_id, exc_info=True)
        return False
    for row in rows:
        if row.seq > head and row.role in {"ai", "assistant"}:
            return True
    return False


class _RoomExpertQueue:
    """One expert turn at a time per room.

    The dashboard channel happily accepts several inbound turns, but two turns
    on the same thread interleave their answers and the second one reads a
    history that already contains the first. A room therefore runs one turn at
    a time: the first message is dispatched, the rest report ``queued`` so the
    composer can say "waiting behind the previous question", and each of them
    starts as soon as the wall shows the previous answer.
    """

    REPLY_TIMEOUT = 120.0
    POLL_INTERVAL = 2.0

    def __init__(self, group_id: str) -> None:
        self.group_id = group_id
        self._pending: list[tuple[int, str]] = []
        self._worker: asyncio.Task[None] | None = None

    @property
    def busy(self) -> bool:
        return bool(self._pending) or (self._worker is not None and not self._worker.done())

    async def submit(
        self,
        server: Any,
        group: ChatGroupRow,
        user: Any,
        text: str,
    ) -> str:
        queued = self.busy
        self._pending.append((user.id, text))
        self._spawn(server, group)
        return "queued" if queued else "dispatched"

    def _spawn(self, server: Any, group: ChatGroupRow) -> None:
        if self._worker is not None and not self._worker.done():
            return
        self._worker = asyncio.create_task(self._drain(server, group))

    async def _drain(self, server: Any, group: ChatGroupRow) -> None:
        try:
            while True:
                if not self._pending:
                    # A submit can land between the emptiness check and the
                    # loop exit; pause once so that race resolves either way.
                    await asyncio.sleep(0.05)
                    if not self._pending:
                        return
                user_id, text = self._pending.pop(0)
                try:
                    await self._run_one(server, group, user_id, text)
                except Exception:  # noqa: BLE001 - one bad turn must not wedge the room
                    logger.exception("group expert turn crashed group=%s", self.group_id)
        finally:
            self._worker = None
            if self._pending:
                self._spawn(server, group)

    async def _run_one(
        self,
        server: Any,
        group: ChatGroupRow,
        user_id: int,
        text: str,
    ) -> None:
        # Reload the speaker: this runs after the request that queued it ended,
        # so the request-scoped user object may already be detached.
        user = server.user_manager.get_by_id(user_id)
        if user is None:
            logger.warning("queued group turn lost its speaker user=%s group=%s", user_id, self.group_id)
            return
        head = _thread_head(server, group)
        state = await _dispatch_expert_turn(server, group, user, text)
        if state != "dispatched":
            logger.info("queued group turn not dispatched group=%s state=%s", self.group_id, state)
            return
        deadline = time.monotonic() + self.REPLY_TIMEOUT
        while time.monotonic() < deadline:
            await asyncio.sleep(self.POLL_INTERVAL)
            if _expert_spoke_after(server, group, head):
                return
        logger.warning("group expert reply timed out group=%s head=%s", self.group_id, head)


_ROOM_QUEUES: dict[str, _RoomExpertQueue] = {}


def _room_queue(group_id: str) -> _RoomExpertQueue:
    queue = _ROOM_QUEUES.get(group_id)
    if queue is None:
        queue = _RoomExpertQueue(group_id)
        _ROOM_QUEUES[group_id] = queue
    return queue


# A room line is editable while the conversation around it is still fresh.
EDIT_WINDOW_SECONDS = 15 * 60
# Recalls stay possible all day: a wrong attachment may surface hours later.
RECALL_WINDOW_SECONDS = 24 * 60 * 60


def _member_names(server: Any, group_id: str) -> dict[int, str]:
    members = _groups(server).members(group_id)
    return {
        m.user_id: (m.display_name or m.username or f"用户{m.user_id}")
        for m in members
    }


def _own_line(
    server: Any,
    group: ChatGroupRow,
    user: Any,
    seq: int,
) -> tuple[Any, dict[str, Any]]:
    """The stored line at ``seq``, proven to belong to this sender."""
    if not group.thread_id:
        raise LingDaWorkError(ErrorCode.NOT_FOUND, "group has no conversation thread")
    # range_rows reads (start, end], so one line sits at (seq-1, seq].
    rows = _repos(server).thread_message_repo.range_rows(
        group.thread_id, seq - 1, seq
    )
    if not rows:
        raise LingDaWorkError(ErrorCode.NOT_FOUND, f"line {seq} not found")
    row = rows[0]
    meta = _message_meta(row.message_json)
    if int(meta.get("speaker_user_id") or 0) != int(user.id):
        raise LingDaWorkError(ErrorCode.FORBIDDEN, "only the sender may change a line")
    return row, meta


def _rewrite_line(
    server: Any,
    group: ChatGroupRow,
    row: Any,
    meta: dict[str, Any],
) -> Any:
    """Persist the edited payload and hand back the updated row.

    The caller serialises this return value: the stored row it read is a frozen
    snapshot, so answering from it would show the pre-edit text.
    """
    wire = json.loads(row.message_json)
    data = wire.setdefault("data", {})
    data["additional_kwargs"] = meta
    payload = json.dumps(wire, ensure_ascii=False)
    _repos(server).thread_message_repo.update_message_json(
        group.thread_id, row.seq, payload
    )
    return replace(row, message_json=payload)


def _quoted_line(
    server: Any,
    group: ChatGroupRow,
    seq: int | None,
) -> dict[str, Any] | None:
    """The quoted line, rebuilt from storage so a client cannot fake it."""
    if seq is None or not group.thread_id:
        return None
    # range_rows reads the interval (seq, end], so a single line sits at (seq-1, seq].
    rows = _repos(server).thread_message_repo.range_rows(group.thread_id, seq - 1, seq)
    if not rows:
        return None
    row = rows[0]
    meta = _message_meta(row.message_json)
    text = _message_text(row.message_json).strip()
    name = str(meta.get("speaker_name") or "").strip()
    if not name:
        name = "通用专家" if row.role == "ai" else "成员"
    return {
        "seq": seq,
        "sender_name": name,
        "text": text[:160],
        "attachments": len(_attachments(meta)),
    }


def _attachments(meta: dict[str, Any]) -> list[dict[str, Any]]:
    """Files carried by a room line, trimmed to what the wall needs to render."""
    raw = meta.get("attachments")
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        url = str(item.get("access_url") or item.get("url") or "")
        if not url:
            continue
        out.append(
            {
                "filename": str(item.get("filename") or "附件"),
                "media_type": str(item.get("media_type") or ""),
                "url": url,
                "path": str(item.get("path") or ""),
            }
        )
    return out


def _serialize_message(
    row: Any,
    *,
    viewer_id: int,
    names: dict[int, str],
) -> dict[str, Any] | None:
    meta = _message_meta(row.message_json)
    sender_id = meta.get("speaker_user_id")
    sender_uid = int(sender_id) if isinstance(sender_id, int) else None
    role = "assistant" if row.role in {"ai", "assistant"} else "user"
    if role == "user" and sender_uid is None:
        # The chat pipeline projects the user turn it ran into the same thread.
        # The room already carries that line with its speaker, so the projector
        # copy is a duplicate: skip it instead of showing the message twice.
        return None
    sender_name = ""
    if sender_uid is not None:
        sender_name = names.get(sender_uid) or str(meta.get("speaker_name") or "")
    elif role == "assistant":
        sender_name = str(meta.get("speaker_name") or "")
    raw_mentions = meta.get("mentioned_user_ids")
    mentioned = [int(v) for v in raw_mentions if isinstance(v, int)] if isinstance(raw_mentions, list) else []
    mention_all = bool(meta.get("mention_all"))
    revoked = bool(meta.get("revoked"))
    edited_text = meta.get("edited_text")
    text = "" if revoked else str(edited_text or _message_text(row.message_json))
    return {
        "seq": row.seq,
        "message_id": row.message_id,
        "role": role,
        "text": text,
        "revoked": revoked,
        "edited": bool(edited_text) and not revoked,
        "sender_user_id": sender_uid,
        "sender_name": sender_name,
        "is_me": sender_uid is not None and sender_uid == viewer_id,
        "addressed_expert": bool(meta.get("address_expert")),
        "mentioned_user_ids": mentioned,
        "mention_all": mention_all,
        "mentions_me": viewer_id in mentioned
        or (mention_all and sender_uid is not None and sender_uid != viewer_id),
        "attachments": _attachments(meta),
        "reply_to": meta.get("reply_to") if isinstance(meta.get("reply_to"), dict) else None,
        "created_at": row.created_at,
    }


def _room_session_key(group_id: str, agent_id: str) -> str:
    return f"{agent_id}:{GROUP_CHANNEL}:{group_id}:room"


@router.get("/groups", summary="List group chats I belong to")
async def list_groups(
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> list[dict[str, Any]]:
    rows = _groups(server).list_for_user(user.id)
    return [_group_payload(server, row, viewer_id=user.id) for row in rows]


@router.post("/groups", summary="Create a group chat")
async def create_group(
    body: GroupCreateBody,
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> dict[str, Any]:
    require_agent_row(body.agent_id, user=user, as_user=None, server=server)
    group_id = f"grp_{new_ulid()}"
    thread_id = f"thr_{new_ulid()}"
    theme = str(body.color or "blue").strip()[:32]
    _thread_registry(server).create_thread(
        agent_id=body.agent_id,
        user_id=user.id,
        channel_type=GROUP_CHANNEL,
        session_key=_room_session_key(group_id, body.agent_id),
        title=f"{body.name.strip()}",
        last_active=now_ts(),
        thread_id=thread_id,
    )
    group = _groups(server).create(
        group_id=group_id,
        name=body.name.strip(),
        owner_id=user.id,
        description=(body.description or "").strip() or None,
        agent_id=body.agent_id,
        color=theme,
        icon_name=body.icon_name or "messages-square",
        icon_url=body.icon_url,
        thread_id=thread_id,
    )
    _groups(server).add_member(group_id, user.id, role=ROLE_OWNER)
    for uid in dict.fromkeys(int(x) for x in body.member_ids):
        if uid == user.id:
            continue
        if _repos(server).user_repo.get(uid) is None:
            continue
        _groups(server).add_member(group_id, uid, role=ROLE_MEMBER)
    return _group_payload(server, group, viewer_id=user.id)


@router.get("/groups/{group_id}", summary="One group chat")
async def get_group(
    group_id: str,
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> dict[str, Any]:
    group = _load_group(server, group_id)
    _ensure_member(server, group, user.id)
    return _group_payload(server, group, viewer_id=user.id)


@router.patch("/groups/{group_id}", summary="Rename or retheme a group chat")
async def patch_group(
    group_id: str,
    body: GroupPatchBody,
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> dict[str, Any]:
    group = _load_group(server, group_id)
    _ensure_owner(server, group, user.id)
    if body.agent_id is not None and body.agent_id != group.agent_id:
        require_agent_row(body.agent_id, user=user, as_user=None, server=server)
    updated = _groups(server).update(
        group_id,
        name=body.name.strip() if body.name else None,
        description=body.description,
        agent_id=body.agent_id,
        color=body.color,
        icon_name=body.icon_name,
        icon_url=body.icon_url,
    )
    assert updated is not None
    return _group_payload(server, updated, viewer_id=user.id)


@router.delete("/groups/{group_id}", status_code=204, summary="Delete a group chat")
async def delete_group(
    group_id: str,
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> None:
    group = _load_group(server, group_id)
    _ensure_owner(server, group, user.id)
    _groups(server).delete(group_id)
    if group.thread_id:
        try:
            _thread_registry(server).delete_thread(group.thread_id)
        except Exception:  # pragma: no cover - orphan threads are harmless
            pass


@router.post("/groups/{group_id}/members", summary="Add people to a group chat")
async def add_members(
    group_id: str,
    body: MemberAddBody,
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> dict[str, Any]:
    group = _load_group(server, group_id)
    _ensure_member(server, group, user.id)
    for uid in dict.fromkeys(int(x) for x in body.user_ids):
        if _repos(server).user_repo.get(uid) is None:
            continue
        _groups(server).add_member(group_id, uid)
    return _group_payload(server, group, viewer_id=user.id)


@router.delete("/groups/{group_id}/members/{member_user_id}", summary="Remove a person")
async def remove_member(
    group_id: str,
    member_user_id: int,
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> dict[str, Any]:
    group = _load_group(server, group_id)
    _ensure_member(server, group, user.id)
    leaving_self = member_user_id == user.id
    if not leaving_self:
        _ensure_owner(server, group, user.id)
    if member_user_id == group.owner_id:
        raise LingDaWorkError(ErrorCode.FORBIDDEN, "the owner cannot leave the group")
    _groups(server).remove_member(group_id, member_user_id)
    return _group_payload(server, group, viewer_id=user.id)


@router.get("/groups/{group_id}/messages", summary="Group chat history")
async def list_messages(
    group_id: str,
    limit: int = _HISTORY_LIMIT_DEFAULT,
    before_seq: int | None = None,
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> dict[str, Any]:
    group = _load_group(server, group_id)
    _ensure_member(server, group, user.id)
    if not group.thread_id:
        return {"items": [], "has_more": False, "last_seq": 0}
    capped = max(1, min(int(limit), _HISTORY_LIMIT_MAX))
    rows, has_more = _repos(server).thread_message_repo.page(
        group.thread_id,
        limit=capped,
    )
    if before_seq is not None:
        rows = [r for r in rows if r.seq < int(before_seq)]
    names = _member_names(server, group.group_id)
    items = [
        item
        for item in (_serialize_message(r, viewer_id=user.id, names=names) for r in rows)
        if item is not None
    ]
    # Report the real head of the thread, hidden projector lines included, so the
    # room's read cursor stays in step with the thread and does not fall behind.
    last_seq = rows[-1].seq if rows else 0
    return {"items": items, "has_more": has_more, "last_seq": last_seq}


@router.post("/groups/{group_id}/messages", summary="Send a group message")
async def send_message(
    group_id: str,
    body: MessageBody,
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> dict[str, Any]:
    group = _load_group(server, group_id)
    _ensure_member(server, group, user.id)
    if not group.thread_id:
        raise LingDaWorkError(ErrorCode.NOT_FOUND, "group has no conversation thread")
    text = body.text.strip()
    files = [item for item in body.attachments if isinstance(item, dict)][:10]
    if not text and not files:
        raise LingDaWorkError(ErrorCode.FORBIDDEN, "empty message")
    room_members = _groups(server).members(group_id)
    mentioned = _resolve_mentions(text, room_members, user.id)
    everyone = _mentions_everyone(text)
    quoted = _quoted_line(server, group, body.reply_to_seq)
    payload = {
        "type": "human",
        "data": {
            "content": text,
            "additional_kwargs": {
                "speaker_user_id": user.id,
                "speaker_name": _user_label(user),
                "address_expert": bool(body.address_expert),
                "mentioned_user_ids": mentioned,
                "mention_all": everyone,
                "attachments": files,
                "reply_to": quoted,
            },
            "response_metadata": {},
            "type": "human",
            "name": None,
            "id": body.client_message_id,
        },
    }
    message_id = body.client_message_id or f"msg_{new_ulid()}"
    _repos(server).thread_message_repo.append_if_ready(
        group.thread_id,
        [
            ThreadMessageInput(
                message_id=message_id,
                role="human",
                message_json=json.dumps(payload, ensure_ascii=False),
                created_at=now_ts(),
            )
        ],
    )
    _groups(server).touch(group_id)
    head = _repos(server).thread_message_repo.head(group.thread_id)
    _groups(server).set_last_read(group_id, user.id, head)

    # A message that addresses the expert starts a normal chat turn on this
    # thread; the answer arrives on the same wall, so the room keeps one history.
    expert_state = "idle"
    if body.address_expert:
        # An attachment-only message still needs words for the turn to carry.
        prompt = text or (
            "成员发来 "
            + "、".join(str(item.get("filename") or "附件") for item in files)
            + "，请先看内容再回答。"
        )
        if files:
            # Hand the expert the workspace paths so it can open what was sent.
            listing = "\n".join(
                f"- {item.get('filename') or '附件'}：{item.get('path')}"
                for item in files
            )
            prompt = f"{prompt}\n\n随这条消息附上了文件（工作区相对路径）：\n{listing}"
        try:
            expert_state = await _room_queue(group_id).submit(server, group, user, prompt)
        except LingDaWorkError as exc:
            logger.warning("group expert turn rejected group=%s: %s", group_id, exc)
            expert_state = "failed"
        except Exception:  # noqa: BLE001 - the room message itself already landed
            logger.exception("group expert turn crashed group=%s", group_id)
            expert_state = "failed"
    return {
        "seq": head,
        "message_id": message_id,
        "role": "user",
        "text": text,
        "sender_user_id": user.id,
        "sender_name": _user_label(user),
        "is_me": True,
        "addressed_expert": bool(body.address_expert),
        "mentioned_user_ids": mentioned,
        "mention_all": everyone,
        "mentions_me": False,
        "attachments": files,
        "reply_to": quoted,
        "expert_state": expert_state,
        "created_at": now_ts(),
    }


@router.get("/groups/{group_id}/search", summary="Search this room's messages")
async def search_messages(
    group_id: str,
    q: str = "",
    limit: int = 30,
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> dict[str, Any]:
    group = _load_group(server, group_id)
    _ensure_member(server, group, user.id)
    needle = (q or "").strip()
    if not needle or not group.thread_id:
        return {"items": [], "query": needle}
    capped = max(1, min(int(limit), _HISTORY_LIMIT_MAX))
    # SQL narrows on the raw JSON; the text check below drops hits that only
    # matched a speaker name or an id inside the envelope.
    rows = _repos(server).thread_message_repo.search(
        group.thread_id, needle, limit=capped * 3
    )
    names = _member_names(server, group.group_id)
    lowered = needle.lower()
    items: list[dict[str, Any]] = []
    for row in rows:
        if lowered not in _message_text(row.message_json).lower():
            continue
        item = _serialize_message(row, viewer_id=user.id, names=names)
        if item is None:
            continue
        items.append(item)
        if len(items) >= capped:
            break
    return {"items": items, "query": needle}


@router.get("/groups/{group_id}/files", summary="Files shared in this room")
async def list_files(
    group_id: str,
    limit: int = 60,
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> dict[str, Any]:
    """One line per distinct file, newest first, pointing back at its message."""
    group = _load_group(server, group_id)
    _ensure_member(server, group, user.id)
    if not group.thread_id:
        return {"items": []}
    capped = max(1, min(int(limit), 200))
    rows, _ = _repos(server).thread_message_repo.page(group.thread_id, limit=300)
    names = _member_names(server, group.group_id)
    seen: set[str] = set()
    items: list[dict[str, Any]] = []
    for row in reversed(rows):
        meta = _message_meta(row.message_json)
        if meta.get("revoked"):
            continue
        for file in _attachments(meta):
            if file["url"] in seen:
                continue
            seen.add(file["url"])
            sender_id = meta.get("speaker_user_id")
            items.append(
                {
                    **file,
                    "seq": row.seq,
                    "sender_name": names.get(int(sender_id), "")
                    if isinstance(sender_id, int)
                    else "通用专家",
                    "created_at": row.created_at,
                }
            )
            if len(items) >= capped:
                return {"items": items}
    return {"items": items}


@router.post("/groups/{group_id}/read", summary="Mark the room as read")
async def mark_read(
    group_id: str,
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> dict[str, Any]:
    group = _load_group(server, group_id)
    _ensure_member(server, group, user.id)
    if group.thread_id:
        head = _repos(server).thread_message_repo.head(group.thread_id)
        _groups(server).set_last_read(group_id, user.id, head)
    return {"ok": True}


class EditBody(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


@router.patch("/groups/{group_id}/messages/{seq}", summary="Edit a line I sent")
async def edit_message(
    group_id: str,
    seq: int,
    body: EditBody,
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> dict[str, Any]:
    group = _load_group(server, group_id)
    _ensure_member(server, group, user.id)
    row, meta = _own_line(server, group, user, seq)
    if meta.get("revoked"):
        raise LingDaWorkError(ErrorCode.FORBIDDEN, "a recalled line cannot be edited")
    if now_ts() - int(row.created_at) > EDIT_WINDOW_SECONDS:
        raise LingDaWorkError(
            ErrorCode.FORBIDDEN, "this line is past the edit window"
        )
    text = body.text.strip()
    if not text:
        raise LingDaWorkError(ErrorCode.FORBIDDEN, "empty message")
    meta["edited_text"] = text
    meta["edited_at"] = now_ts()
    row = _rewrite_line(server, group, row, meta)
    names = _member_names(server, group.group_id)
    return _serialize_message(row, viewer_id=user.id, names=names) or {}


@router.post("/groups/{group_id}/messages/{seq}/revoke", summary="Recall a line I sent")
async def revoke_message(
    group_id: str,
    seq: int,
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> dict[str, Any]:
    group = _load_group(server, group_id)
    _ensure_member(server, group, user.id)
    row, meta = _own_line(server, group, user, seq)
    if meta.get("revoked"):
        names = _member_names(server, group.group_id)
        return _serialize_message(row, viewer_id=user.id, names=names) or {}
    if now_ts() - int(row.created_at) > RECALL_WINDOW_SECONDS:
        raise LingDaWorkError(
            ErrorCode.FORBIDDEN, "this line is past the recall window"
        )
    meta["revoked"] = True
    meta["revoked_at"] = now_ts()
    row = _rewrite_line(server, group, row, meta)
    names = _member_names(server, group.group_id)
    return _serialize_message(row, viewer_id=user.id, names=names) or {}


@router.get("/groups/people/candidates", summary="People I can add to a group chat")
async def candidates(
    user: Any = Depends(current_user),
    server: Any = Depends(get_server),
) -> list[dict[str, Any]]:
    """Room-gettable users: everyone the caller may see, minus disabled accounts."""
    repo = _repos(server).user_repo
    rows = repo.list()
    people: list[dict[str, Any]] = []
    for row in rows:
        uid = int(getattr(row, "id", 0) or 0)
        if not uid:
            continue
        if bool(getattr(row, "disabled", False)):
            continue
        people.append(
            {
                "user_id": uid,
                "name": _user_label(row),
                "username": getattr(row, "username", None),
                "role": getattr(row, "role", None),
                "is_me": uid == user.id,
            }
        )
    return people