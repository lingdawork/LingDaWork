"""Knowledge base metadata — bases and document rows."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass

from lingdawork.infra.db.pool import DatabasePool
from lingdawork.infra.db.repos._base import (
    DbRow,
    bool_int,
    map_rows,
    now_ts,
    partial_updates,
    tenant_arg,
    tenant_clause,
)
from lingdawork.infra.knowledge.relpath import (
    ancestor_dirs,
    normalize_kb_path,
    path_basename,
    path_is_direct_child,
    path_parent,
)
from lingdawork.infra.users.groups import RESOURCE_KNOWLEDGE_BASE, group_visibility_sql
from lingdawork.infra.utils.ulid import new_short_id, new_ulid

_DIR_CONTENT_TYPE = "application/x-directory"


@dataclass(frozen=True)
class KnowledgeBaseRow:
    id: str
    pk: int
    owner_user_id: int
    name: str
    description: str
    default_open: bool
    shared: bool
    icon_name: str
    icon_url: str
    embedding_model: str
    embedding_dim: int
    doc_count: int
    max_documents: int
    created_at: int
    updated_at: int

    @classmethod
    def from_row(cls, r: DbRow) -> KnowledgeBaseRow:
        # Schema v10 adds max_documents. Fall back to 100 for pre-v10 DBs.
        # sqlite3.Row has no __contains__; use keys() (like users.py).
        keys = frozenset(r.keys()) if hasattr(r, "keys") else frozenset()
        max_doc = int(r["max_documents"]) if "max_documents" in keys else 100
        icon_url = str(r["icon_url"] or "") if "icon_url" in keys else ""
        return cls(
            id=str(r["knowledge_base_id"]),
            pk=int(r["id"]),
            owner_user_id=r["owner_user_id"],
            name=r["name"],
            description=r["description"],
            default_open=bool(r["default_open"]),
            shared=bool(r["shared"]),
            icon_name=str(r["icon_name"] or ""),
            icon_url=icon_url,
            embedding_model=r["embedding_model"],
            embedding_dim=r["embedding_dim"],
            doc_count=r["doc_count"],
            max_documents=max_doc,
            created_at=r["created_at"],
            updated_at=r["updated_at"],
        )


@dataclass(frozen=True)
class KnowledgeDocumentRow:
    id: str
    pk: int
    kb_id: str
    path: str
    filename: str
    is_dir: bool
    content_type: str
    byte_size: int
    content_hash: str
    status: str
    error_message: str
    chunk_count: int
    created_at: int
    updated_at: int

    @classmethod
    def from_row(cls, r: DbRow) -> KnowledgeDocumentRow:
        return cls(
            id=str(r["document_id"]),
            pk=int(r["id"]),
            kb_id=r["kb_id"],
            path=str(r["path"]),
            filename=str(r["filename"] or path_basename(str(r["path"]))),
            is_dir=bool(int(r["is_dir"])),
            content_type=r["content_type"],
            byte_size=r["byte_size"],
            content_hash=r["content_hash"],
            status=r["status"],
            error_message=r["error_message"],
            chunk_count=r["chunk_count"],
            created_at=r["created_at"],
            updated_at=r["updated_at"],
        )


@dataclass(frozen=True)
class KnowledgeEvalCaseRow:
    id: str
    kb_id: str
    query: str
    expected_chunk_ids: tuple[str, ...]
    note: str
    k: int
    include_graph: bool
    created_by: int | None
    created_at: int
    updated_at: int

    @classmethod
    def from_row(cls, r: DbRow) -> KnowledgeEvalCaseRow:
        try:
            raw = json.loads(r["expected_chunk_ids"] or "[]")
        except (TypeError, ValueError):
            raw = []
        expected = tuple(str(item) for item in raw if str(item).strip())
        return cls(
            id=str(r["eval_case_id"]),
            kb_id=str(r["kb_id"]),
            query=str(r["query"]),
            expected_chunk_ids=expected,
            note=str(r["note"] or ""),
            k=int(r["k"]),
            include_graph=bool(int(r["include_graph"])),
            created_by=int(r["created_by"]) if r["created_by"] is not None else None,
            created_at=int(r["created_at"]),
            updated_at=int(r["updated_at"]),
        )


class KnowledgeRepo:
    def __init__(self, db: DatabasePool) -> None:
        self._db = db

    def _allocate_base_id(self) -> str:
        for _ in range(16):
            kb_id = new_short_id()
            if self.get_base(kb_id) is None:
                return kb_id
        raise RuntimeError("failed to allocate unique knowledge base id")

    def create_base(
        self,
        *,
        owner_user_id: int,
        name: str,
        description: str = "",
        default_open: bool = False,
        shared: bool = False,
        icon_name: str = "",
        icon_url: str = "",
        embedding_model: str = "",
        embedding_dim: int = 0,
        max_documents: int | None = None,
    ) -> KnowledgeBaseRow:
        kb_id = self._allocate_base_id()
        ts = now_ts()
        with self._db.transaction() as conn:
            if max_documents is None:
                # Rely on the column DEFAULT (100) for max_documents.
                conn.execute(
                    "INSERT INTO knowledge_bases("
                    "knowledge_base_id, owner_user_id, name, description, default_open, shared, "
                    "icon_name, icon_url, embedding_model, embedding_dim, doc_count, "
                    "tenant_id, created_at, updated_at"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)",
                    (
                        kb_id,
                        owner_user_id,
                        name,
                        description,
                        bool_int(default_open),
                        bool_int(shared),
                        icon_name,
                        icon_url,
                        embedding_model,
                        embedding_dim,
                        tenant_arg(),
                        ts,
                        ts,
                    ),
                )
            else:
                conn.execute(
                    "INSERT INTO knowledge_bases("
                    "knowledge_base_id, owner_user_id, name, description, default_open, shared, "
                    "icon_name, icon_url, embedding_model, embedding_dim, doc_count, max_documents, "
                    "tenant_id, created_at, updated_at"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?)",
                    (
                        kb_id,
                        owner_user_id,
                        name,
                        description,
                        bool_int(default_open),
                        bool_int(shared),
                        icon_name,
                        icon_url,
                        embedding_model,
                        embedding_dim,
                        max_documents,
                        tenant_arg(),
                        ts,
                        ts,
                    ),
                )
        row = self.get_base(kb_id)
        if row is None:
            raise RuntimeError(f"knowledge base insert failed: {kb_id}")
        return row

    def list_visible(self, user_id: int) -> list[KnowledgeBaseRow]:
        with self._db.connect() as conn:
            clause = group_visibility_sql(RESOURCE_KNOWLEDGE_BASE, "kb.knowledge_base_id")
            rows = conn.execute(
                "SELECT kb.* FROM knowledge_bases kb "
                f"WHERE kb.tenant_id = ? AND (kb.owner_user_id = ? OR kb.shared = 1) "
                f"AND (kb.owner_user_id = ? OR {clause}) "
                "ORDER BY kb.name",
                (tenant_arg(), user_id, user_id, user_id),
            ).fetchall()
        return map_rows(rows, KnowledgeBaseRow)

    def list_all(self) -> list[KnowledgeBaseRow]:
        with self._db.connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM knowledge_bases WHERE {tenant_clause()} ORDER BY name",
                (tenant_arg(),),
            ).fetchall()
        return map_rows(rows, KnowledgeBaseRow)

    def count_bases_for_owner(self, owner_user_id: int) -> int:
        with self._db.connect() as conn:
            row = conn.execute(
                f"SELECT COUNT(*) AS c FROM knowledge_bases "
                f"WHERE owner_user_id = ? AND {tenant_clause()}",
                (owner_user_id, tenant_arg()),
            ).fetchone()
        return int(row["c"]) if row else 0

    def get_base(self, kb_id: str) -> KnowledgeBaseRow | None:
        with self._db.connect() as conn:
            r = conn.execute(
                f"SELECT * FROM knowledge_bases WHERE knowledge_base_id = ? AND {tenant_clause()}",
                (kb_id, tenant_arg()),
            ).fetchone()
        return KnowledgeBaseRow.from_row(r) if r else None

    def update_base(
        self,
        kb_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        default_open: bool | None = None,
        shared: bool | None = None,
        icon_name: str | None = None,
        icon_url: str | None = None,
        embedding_model: str | None = None,
        embedding_dim: int | None = None,
        doc_count: int | None = None,
        max_documents: int | None = None,
    ) -> None:
        fields, params = partial_updates(
            [
                ("name", name),
                ("description", description),
                ("default_open", bool_int(default_open) if default_open is not None else None),
                ("shared", bool_int(shared) if shared is not None else None),
                ("icon_name", icon_name),
                ("icon_url", icon_url),
                ("embedding_model", embedding_model),
                ("embedding_dim", embedding_dim),
                ("doc_count", doc_count),
                ("max_documents", max_documents),
            ]
        )
        if not fields:
            return
        fields.append("updated_at = ?")
        params.append(now_ts())
        params.append(kb_id)
        params.append(tenant_arg())
        with self._db.transaction() as conn:
            conn.execute(
                f"UPDATE knowledge_bases SET {', '.join(fields)} "
                f"WHERE knowledge_base_id = ? AND {tenant_clause()}",
                params,
            )

    def delete_base(self, kb_id: str) -> None:
        with self._db.transaction() as conn:
            conn.execute(
                f"DELETE FROM knowledge_bases WHERE knowledge_base_id = ? AND {tenant_clause()}",
                (kb_id, tenant_arg()),
            )

    def _get_document_by_path(
        self, conn: object, kb_id: str, path: str
    ) -> KnowledgeDocumentRow | None:
        r = conn.execute(  # type: ignore[attr-defined]
            f"SELECT * FROM knowledge_documents WHERE kb_id = ? AND path = ? AND {tenant_clause()}",
            (kb_id, path, tenant_arg()),
        ).fetchone()
        return KnowledgeDocumentRow.from_row(r) if r else None

    def ensure_folder(self, kb_id: str, path: str) -> KnowledgeDocumentRow:
        rel = normalize_kb_path(path)
        if not rel:
            raise ValueError("invalid knowledge folder path")
        ts = now_ts()
        with self._db.transaction() as conn:
            for folder in ancestor_dirs(rel) + [rel]:
                existing = self._get_document_by_path(conn, kb_id, folder)
                if existing is not None:
                    if not existing.is_dir:
                        raise ValueError(f"path exists and is not a folder: {folder}")
                    continue
                conn.execute(
                    "INSERT INTO knowledge_documents("
                    "document_id, kb_id, path, filename, is_dir, content_type, byte_size, "
                    "content_hash, status, error_message, chunk_count, tenant_id, "
                    "created_at, updated_at"
                    ") VALUES (?, ?, ?, ?, 1, ?, 0, '', 'ready', '', 0, ?, ?, ?)",
                    (
                        new_ulid(),
                        kb_id,
                        folder,
                        path_basename(folder),
                        _DIR_CONTENT_TYPE,
                        tenant_arg(),
                        ts,
                        ts,
                    ),
                )
        row = self.get_document_by_path(kb_id, rel)
        if row is None:
            raise RuntimeError(f"knowledge folder insert failed: {rel}")
        return row

    def create_document(
        self,
        *,
        kb_id: str,
        filename: str,
        content_type: str,
        byte_size: int,
        content_hash: str = "",
        status: str = "pending",
        max_documents: int | None = None,
        path: str | None = None,
    ) -> KnowledgeDocumentRow:
        rel = normalize_kb_path(path or filename)
        if not rel:
            raise ValueError("invalid knowledge document path")
        name = path_basename(rel)
        for folder in ancestor_dirs(rel):
            self.ensure_folder(kb_id, folder)
        doc_id = new_ulid()
        ts = now_ts()
        # Treat both None (caller did not specify) and 0 (per-base "unlimited"
        # sentinel) as unbounded. Otherwise 0 would be enforced literally as
        # "at most 0 documents" and reject every create.
        enforce_limit = max_documents is not None and max_documents > 0
        with self._db.transaction() as conn:
            if enforce_limit:
                cursor = conn.execute(
                    "UPDATE knowledge_bases SET doc_count = doc_count + 1, updated_at = ? "
                    f"WHERE knowledge_base_id = ? AND doc_count < ? AND {tenant_clause()}",
                    (ts, kb_id, max_documents, tenant_arg()),
                )
                if cursor.rowcount != 1:
                    raise ValueError(f"knowledge bases support at most {max_documents} documents")
            conn.execute(
                "INSERT INTO knowledge_documents("
                "document_id, kb_id, path, filename, is_dir, content_type, byte_size, "
                "content_hash, status, error_message, chunk_count, tenant_id, "
                "created_at, updated_at"
                ") VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, '', 0, ?, ?, ?)",
                (
                    doc_id,
                    kb_id,
                    rel,
                    name,
                    content_type,
                    byte_size,
                    content_hash,
                    status,
                    tenant_arg(),
                    ts,
                    ts,
                ),
            )
            if not enforce_limit:
                conn.execute(
                    "UPDATE knowledge_bases SET doc_count = doc_count + 1, updated_at = ? "
                    f"WHERE knowledge_base_id = ? AND {tenant_clause()}",
                    (ts, kb_id, tenant_arg()),
                )
        row = self.get_document(doc_id)
        if row is None:
            raise RuntimeError(f"knowledge document insert failed: {doc_id}")
        return row

    def list_documents(self, kb_id: str) -> list[KnowledgeDocumentRow]:
        with self._db.connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM knowledge_documents "
                f"WHERE kb_id = ? AND {tenant_clause()} ORDER BY is_dir DESC, path",
                (kb_id, tenant_arg()),
            ).fetchall()
        return map_rows(rows, KnowledgeDocumentRow)

    def list_children(self, kb_id: str, prefix: str = "") -> list[KnowledgeDocumentRow]:
        parent = normalize_kb_path(prefix)
        return [row for row in self.list_documents(kb_id) if path_is_direct_child(row.path, parent)]

    def get_document(self, doc_id: str) -> KnowledgeDocumentRow | None:
        with self._db.connect() as conn:
            r = conn.execute(
                f"SELECT * FROM knowledge_documents WHERE document_id = ? AND {tenant_clause()}",
                (doc_id, tenant_arg()),
            ).fetchone()
        return KnowledgeDocumentRow.from_row(r) if r else None

    def get_document_by_path(self, kb_id: str, path: str) -> KnowledgeDocumentRow | None:
        rel = normalize_kb_path(path)
        with self._db.connect() as conn:
            r = conn.execute(
                f"SELECT * FROM knowledge_documents "
                f"WHERE kb_id = ? AND path = ? AND {tenant_clause()}",
                (kb_id, rel, tenant_arg()),
            ).fetchone()
        return KnowledgeDocumentRow.from_row(r) if r else None

    def update_document(
        self,
        doc_id: str,
        *,
        filename: str | None = None,
        content_type: str | None = None,
        byte_size: int | None = None,
        content_hash: str | None = None,
        status: str | None = None,
        error_message: str | None = None,
        chunk_count: int | None = None,
        path: str | None = None,
    ) -> None:
        fields, params = partial_updates(
            [
                ("filename", filename),
                ("path", normalize_kb_path(path) if path is not None else None),
                ("content_type", content_type),
                ("byte_size", byte_size),
                ("content_hash", content_hash),
                ("status", status),
                ("error_message", error_message),
                ("chunk_count", chunk_count),
            ]
        )
        if not fields:
            return
        fields.append("updated_at = ?")
        params.append(now_ts())
        params.append(doc_id)
        params.append(tenant_arg())
        with self._db.transaction() as conn:
            conn.execute(
                f"UPDATE knowledge_documents SET {', '.join(fields)} "
                f"WHERE document_id = ? AND {tenant_clause()}",
                params,
            )

    def delete_document(self, doc_id: str) -> list[KnowledgeDocumentRow]:
        """Delete a file or a folder (and its descendants). Return removed rows."""
        ts = now_ts()
        document = self.get_document(doc_id)
        if document is None:
            return []
        with self._db.transaction() as conn:
            if document.is_dir:
                # Match descendants by a case-sensitive prefix, not ``path LIKE '<dir>/%'``:
                # ``_`` and ``%`` in a folder name are LIKE wildcards (deleting ``a_b`` also
                # matched ``axb/...``), and SQLite's LIKE is case-insensitive while PostgreSQL's
                # is not (deleting ``Docs`` also matched ``docs/...``). ``substr`` has the same
                # meaning on both backends.
                prefix = f"{document.path}/"
                rows = conn.execute(
                    f"SELECT * FROM knowledge_documents WHERE kb_id = ? AND "
                    f"(path = ? OR substr(path, 1, ?) = ?) AND {tenant_clause()}",
                    (
                        document.kb_id,
                        document.path,
                        len(prefix),
                        prefix,
                        tenant_arg(),
                    ),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"SELECT * FROM knowledge_documents "
                    f"WHERE document_id = ? AND {tenant_clause()}",
                    (doc_id, tenant_arg()),
                ).fetchall()
            removed = map_rows(rows, KnowledgeDocumentRow)
            file_count = sum(1 for row in removed if not row.is_dir)
            ids = [row.id for row in removed]
            if ids:
                placeholders = ", ".join("?" * len(ids))
                conn.execute(
                    f"DELETE FROM knowledge_documents "
                    f"WHERE document_id IN ({placeholders}) AND {tenant_clause()}",
                    [*ids, tenant_arg()],
                )
            if file_count:
                conn.execute(
                    "UPDATE knowledge_bases SET doc_count = CASE "
                    "WHEN doc_count > ? THEN doc_count - ? ELSE 0 END, "
                    f"updated_at = ? WHERE knowledge_base_id = ? AND {tenant_clause()}",
                    (file_count, file_count, ts, document.kb_id, tenant_arg()),
                )
        return removed

    def count_documents(self, kb_id: str) -> int:
        with self._db.connect() as conn:
            row = conn.execute(
                f"SELECT COUNT(*) AS n FROM knowledge_documents "
                f"WHERE kb_id = ? AND is_dir = 0 AND {tenant_clause()}",
                (kb_id, tenant_arg()),
            ).fetchone()
        return int(row["n"]) if row else 0

    def reindex_all_documents(self, embedding_model: str) -> list[KnowledgeDocumentRow]:
        """Reset all document work after changing the shared embedding model."""
        ts = now_ts()
        with self._db.transaction() as conn:
            conn.execute(
                "UPDATE knowledge_bases SET embedding_model = ?, embedding_dim = 0, "
                f"updated_at = ? WHERE {tenant_clause()}",
                (embedding_model, ts, tenant_arg()),
            )
            conn.execute(
                "UPDATE knowledge_documents "
                "SET status = 'pending', error_message = '', chunk_count = 0, updated_at = ? "
                f"WHERE is_dir = 0 AND {tenant_clause()}",
                (ts, tenant_arg()),
            )
            rows = conn.execute(
                "SELECT * FROM knowledge_documents "
                f"WHERE status = 'pending' AND is_dir = 0 AND {tenant_clause()} "
                "ORDER BY kb_id, document_id",
                (tenant_arg(),),
            ).fetchall()
        return map_rows(rows, KnowledgeDocumentRow)

    def rename_document(
        self, kb_id: str, doc_id: str, new_name: str
    ) -> KnowledgeDocumentRow | None:
        """Rename a document (file or folder), rewriting descendant paths for folders."""
        document = self.get_document(doc_id)
        if document is None or document.kb_id != kb_id:
            return None
        parent = path_parent(document.path)
        return self._relocate_document(document, normalize_kb_path(f"{parent}/{new_name}"))

    def move_document(
        self, kb_id: str, doc_id: str, target_folder: str
    ) -> KnowledgeDocumentRow | None:
        """Move a document (file or folder) under ``target_folder`` (``""`` = root).

        Chunks and original files are keyed by document id, so only paths change.
        """
        document = self.get_document(doc_id)
        if document is None or document.kb_id != kb_id:
            return None
        return self._relocate_document(
            document, normalize_kb_path(f"{target_folder}/{path_basename(document.path)}")
        )

    def list_subtree(self, document: KnowledgeDocumentRow) -> list[KnowledgeDocumentRow]:
        """The document itself plus, for a folder, everything below it."""
        if not document.is_dir:
            return [document]
        prefix = f"{document.path}/"
        with self._db.connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM knowledge_documents WHERE kb_id = ? AND "
                f"(path = ? OR substr(path, 1, ?) = ?) AND {tenant_clause()} "
                "ORDER BY is_dir DESC, path",
                (document.kb_id, document.path, len(prefix), prefix, tenant_arg()),
            ).fetchall()
        return map_rows(rows, KnowledgeDocumentRow)

    def move_to_base(
        self,
        document: KnowledgeDocumentRow,
        *,
        target_kb_id: str,
        target_folder: str,
        max_documents: int,
        reindex_ids: Sequence[str] = (),
    ) -> KnowledgeDocumentRow | None:
        """Move a document (and a folder's subtree) into ``target_folder`` of another base.

        Document counts move with the files. ``max_documents`` > 0 caps the target;
        exceeding it raises ``ValueError`` and changes nothing. Files in
        ``reindex_ids`` go back to ``pending`` for the target to index again.
        """
        subtree = self.list_subtree(document)
        file_count = sum(1 for row in subtree if not row.is_dir)
        new_path = normalize_kb_path(f"{target_folder}/{path_basename(document.path)}")
        ts = now_ts()
        with self._db.transaction() as conn:
            if file_count:
                if max_documents > 0:
                    cursor = conn.execute(
                        "UPDATE knowledge_bases SET doc_count = doc_count + ?, updated_at = ? "
                        f"WHERE knowledge_base_id = ? AND doc_count + ? <= ? AND {tenant_clause()}",
                        (file_count, ts, target_kb_id, file_count, max_documents, tenant_arg()),
                    )
                    if cursor.rowcount != 1:
                        raise ValueError(
                            f"knowledge bases support at most {max_documents} documents"
                        )
                else:
                    conn.execute(
                        "UPDATE knowledge_bases SET doc_count = doc_count + ?, updated_at = ? "
                        f"WHERE knowledge_base_id = ? AND {tenant_clause()}",
                        (file_count, ts, target_kb_id, tenant_arg()),
                    )
                conn.execute(
                    "UPDATE knowledge_bases SET doc_count = CASE "
                    "WHEN doc_count > ? THEN doc_count - ? ELSE 0 END, "
                    f"updated_at = ? WHERE knowledge_base_id = ? AND {tenant_clause()}",
                    (file_count, file_count, ts, document.kb_id, tenant_arg()),
                )
            if document.is_dir:
                prefix = f"{document.path}/"
                conn.execute(
                    "UPDATE knowledge_documents SET "
                    "kb_id = ?, path = ? || substr(path, ?), updated_at = ? "
                    f"WHERE kb_id = ? AND substr(path, 1, ?) = ? AND {tenant_clause()}",
                    (
                        target_kb_id,
                        new_path,
                        len(document.path) + 1,
                        ts,
                        document.kb_id,
                        len(prefix),
                        prefix,
                        tenant_arg(),
                    ),
                )
            conn.execute(
                "UPDATE knowledge_documents SET "
                "kb_id = ?, filename = ?, path = ?, updated_at = ? "
                f"WHERE document_id = ? AND {tenant_clause()}",
                (
                    target_kb_id,
                    path_basename(new_path),
                    new_path,
                    ts,
                    document.id,
                    tenant_arg(),
                ),
            )
            for doc_id in reindex_ids:
                conn.execute(
                    "UPDATE knowledge_documents SET "
                    "status = 'pending', error_message = '', chunk_count = 0, updated_at = ? "
                    f"WHERE document_id = ? AND {tenant_clause()}",
                    (ts, doc_id, tenant_arg()),
                )
        return self.get_document(document.id)

    def _relocate_document(
        self, document: KnowledgeDocumentRow, new_path: str
    ) -> KnowledgeDocumentRow | None:
        """Give a document a new path, carrying a folder's descendants along."""
        ts = now_ts()
        with self._db.transaction() as conn:
            if document.is_dir:
                # Rewrite the folder's own prefix once across all descendants.
                prefix = f"{document.path}/"
                conn.execute(
                    "UPDATE knowledge_documents SET "
                    "path = ? || substr(path, ?), updated_at = ? "
                    f"WHERE kb_id = ? AND substr(path, 1, ?) = ? AND {tenant_clause()}",
                    (
                        new_path,
                        len(document.path) + 1,
                        ts,
                        document.kb_id,
                        len(prefix),
                        prefix,
                        tenant_arg(),
                    ),
                )
            conn.execute(
                "UPDATE knowledge_documents SET "
                "filename = ?, path = ?, updated_at = ? "
                f"WHERE document_id = ? AND {tenant_clause()}",
                (path_basename(new_path), new_path, ts, document.id, tenant_arg()),
            )
        return self.get_document(document.id)

    def create_eval_case(
        self,
        *,
        kb_id: str,
        query: str,
        expected_chunk_ids: Sequence[str],
        note: str = "",
        k: int = 5,
        include_graph: bool = True,
        created_by: int | None = None,
    ) -> KnowledgeEvalCaseRow:
        case_id = new_ulid()
        ts = now_ts()
        payload = json.dumps(list(dict.fromkeys(expected_chunk_ids)), ensure_ascii=False)
        with self._db.transaction() as conn:
            conn.execute(
                "INSERT INTO knowledge_eval_cases("
                "eval_case_id, tenant_id, kb_id, query, expected_chunk_ids, note, k, "
                "include_graph, created_by, created_at, updated_at"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    case_id,
                    tenant_arg(),
                    kb_id,
                    query,
                    payload,
                    note,
                    k,
                    bool_int(include_graph),
                    created_by,
                    ts,
                    ts,
                ),
            )
        row = self.get_eval_case(case_id)
        if row is None:
            raise RuntimeError(f"knowledge eval case insert failed: {case_id}")
        return row

    def list_eval_cases(self, kb_id: str) -> list[KnowledgeEvalCaseRow]:
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM knowledge_eval_cases "
                f"WHERE kb_id = ? AND {tenant_clause()} ORDER BY created_at, id",
                (kb_id, tenant_arg()),
            ).fetchall()
        return map_rows(rows, KnowledgeEvalCaseRow)

    def count_eval_cases(self, kb_id: str) -> int:
        with self._db.connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS c FROM knowledge_eval_cases "
                f"WHERE kb_id = ? AND {tenant_clause()}",
                (kb_id, tenant_arg()),
            ).fetchone()
        return int(row["c"]) if row else 0

    def get_eval_case(self, case_id: str) -> KnowledgeEvalCaseRow | None:
        with self._db.connect() as conn:
            row = conn.execute(
                f"SELECT * FROM knowledge_eval_cases WHERE eval_case_id = ? AND {tenant_clause()}",
                (case_id, tenant_arg()),
            ).fetchone()
        return KnowledgeEvalCaseRow.from_row(row) if row else None

    def delete_eval_case(self, case_id: str) -> bool:
        with self._db.transaction() as conn:
            cur = conn.execute(
                f"DELETE FROM knowledge_eval_cases WHERE eval_case_id = ? AND {tenant_clause()}",
                (case_id, tenant_arg()),
            )
            return bool(cur.rowcount)

    def resume_pending_documents(self) -> list[KnowledgeDocumentRow]:
        """Return pending work after resetting jobs interrupted while processing."""
        ts = now_ts()
        with self._db.transaction() as conn:
            conn.execute(
                "UPDATE knowledge_documents "
                "SET status = 'pending', error_message = '', updated_at = ? "
                f"WHERE status = 'processing' AND is_dir = 0 AND {tenant_clause()}",
                (ts, tenant_arg()),
            )
            rows = conn.execute(
                "SELECT * FROM knowledge_documents "
                f"WHERE status = 'pending' AND is_dir = 0 AND {tenant_clause()} "
                "ORDER BY kb_id, document_id",
                (tenant_arg(),),
            ).fetchall()
        return map_rows(rows, KnowledgeDocumentRow)
