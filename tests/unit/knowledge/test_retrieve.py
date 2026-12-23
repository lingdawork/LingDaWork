"""Unit tests for knowledge retrieval during a chat turn."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from lingdawork.infra.db.migrate import run_migrations
from lingdawork.infra.db.pool import SqlitePool
from lingdawork.infra.db.repos.knowledge import KnowledgeRepo
from lingdawork.infra.db.repos.settings import SettingsRepo
from lingdawork.infra.db.repos.users import UserRepo
from lingdawork.infra.knowledge import retrieve as retrieve_module
from lingdawork.infra.knowledge.citations import CITATIONS_MARKER_PREFIX
from lingdawork.infra.knowledge.graph_store import (
    ChunkEntity,
    ChunkGraph,
    ChunkRelation,
    SqliteKnowledgeGraphStore,
)
from lingdawork.infra.knowledge.index import KnowledgeIndex


def test_retrieve_context_filters_unreadable_knowledge_base(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("LINGDAWORK_HOME", str(tmp_path / "home"))
    pool = SqlitePool(tmp_path / "lingdawork.db")
    run_migrations(pool)
    services = SimpleNamespace(
        knowledge_repo=KnowledgeRepo(pool),
        settings_repo=SettingsRepo(pool),
        user_repo=UserRepo(pool),
    )
    reader = services.user_repo.create(username="reader", password_hash="h", role="user")
    owner = services.user_repo.create(username="owner", password_hash="h", role="user")
    allowed = services.knowledge_repo.create_base(owner_user_id=reader, name="Allowed")
    hidden = services.knowledge_repo.create_base(owner_user_id=owner, name="Hidden")
    allowed_doc = services.knowledge_repo.create_document(
        kb_id=allowed.id,
        filename="allowed.md",
        content_type="text/markdown",
        byte_size=1,
        status="ready",
    )
    hidden_doc = services.knowledge_repo.create_document(
        kb_id=hidden.id,
        filename="hidden.md",
        content_type="text/markdown",
        byte_size=1,
        status="ready",
    )
    KnowledgeIndex(allowed.id).replace_doc_chunks(allowed_doc.id, ["allowed fact"], [[1.0, 0.0]])
    KnowledgeIndex(hidden.id).replace_doc_chunks(hidden_doc.id, ["secret fact"], [[1.0, 0.0]])
    services.settings_repo.set("knowledge_embedding_model", "test-model")
    monkeypatch.setattr(retrieve_module, "assert_knowledge_usable", lambda *_args: None)
    monkeypatch.setattr(
        retrieve_module, "embed_knowledge_texts", lambda _services, _texts: [[1.0, 0.0]]
    )

    context = asyncio.run(
        retrieve_module.retrieve_context(
            services,
            user_id=reader,
            is_admin=False,
            query="What facts are available?",
            knowledge_base_ids=[allowed.id, hidden.id],
        )
    )

    assert "allowed fact" in context
    assert "allowed.md" in context
    assert CITATIONS_MARKER_PREFIX in context
    assert "secret fact" not in context
    assert "hidden.md" not in context


def test_retrieve_context_skips_empty_non_text_turn() -> None:
    context = asyncio.run(
        retrieve_module.retrieve_context(
            SimpleNamespace(),
            user_id=1,
            is_admin=False,
            query=None,  # type: ignore[arg-type]
            knowledge_base_ids=["kb-1"],
        )
    )

    assert context == ""


def test_format_context_cites_only_documents_inside_the_budget() -> None:
    base = SimpleNamespace(id="kb", name="KB")
    doc_a = SimpleNamespace(id="a", filename="a.md", path="a.md")
    doc_b = SimpleNamespace(id="b", filename="b.md", path="b.md")
    hit_a = SimpleNamespace(text="alpha " * 40, ordinal=0)
    hit_b = SimpleNamespace(text="beta " * 40, ordinal=0)

    text = retrieve_module._format_context(
        [(base, hit_a, doc_a), (base, hit_b, doc_b)],
        char_budget=80,
        locale="en",
    )

    marker = text.split(CITATIONS_MARKER_PREFIX, 1)[1]
    assert "a.md" in marker
    assert "b.md" not in marker


def _graph_services(tmp_path, monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("LINGDAWORK_HOME", str(tmp_path / "home"))
    pool = SqlitePool(tmp_path / "lingdawork.db")
    run_migrations(pool)
    services = SimpleNamespace(
        knowledge_repo=KnowledgeRepo(pool),
        settings_repo=SettingsRepo(pool),
        user_repo=UserRepo(pool),
    )
    owner = services.user_repo.create(username="owner", password_hash="h", role="user")
    base = services.knowledge_repo.create_base(owner_user_id=owner, name="Docs")
    document = services.knowledge_repo.create_document(
        kb_id=base.id,
        filename="plan.md",
        content_type="text/markdown",
        byte_size=1,
        status="ready",
    )
    # Four passages rank by similarity; the fifth is unrelated by wording.
    texts = ["Apollo overview", "Apollo timeline", "Apollo risks", "Apollo team", "Budget rules"]
    vectors = [[1.0, 0.0], [0.9, 0.1], [0.8, 0.2], [0.7, 0.3], [0.0, 1.0]]
    KnowledgeIndex(base.id).replace_doc_chunks(document.id, texts, vectors)
    SqliteKnowledgeGraphStore(base.id).replace_document(
        document.id,
        [
            ChunkGraph(
                ordinal=4,
                entities=(ChunkEntity("Apollo"), ChunkEntity("Finance Board")),
                relations=(
                    ChunkRelation(
                        "Apollo", "Finance Board", "is funded by", "The board signs off.", 9
                    ),
                ),
            )
        ],
    )
    monkeypatch.setattr(retrieve_module, "assert_knowledge_usable", lambda *_args: None)
    monkeypatch.setattr(
        retrieve_module, "embed_knowledge_texts", lambda _services, _texts: [[1.0, 0.0]]
    )
    return services, owner, base


def _retrieve(services, owner, base, **kwargs):  # type: ignore[no-untyped-def]
    return asyncio.run(
        retrieve_module.retrieve_context(
            services,
            user_id=owner,
            is_admin=False,
            query="Who funds Apollo?",
            knowledge_base_ids=[base.id],
            **kwargs,
        )
    )


def test_retrieve_context_uses_saved_defaults(tmp_path, monkeypatch) -> None:
    services, owner, base = _graph_services(tmp_path, monkeypatch)
    repository = services.knowledge_repo
    document = repository.list_documents(base.id)[0]
    text = "Apollo " * 100
    KnowledgeIndex(base.id).replace_doc_chunks(
        document.id, [text, "Apollo timeline"], [[1.0, 0.0], [0.9, 0.1]]
    )
    services.settings_repo.set_many(
        {"knowledge_retrieval_k": "1", "knowledge_context_char_budget": "500"}
    )

    assert text.strip() not in _retrieve(services, owner, base)
    assert "Apollo timeline" not in _retrieve(services, owner, base, char_budget=1000)
    assert "Apollo timeline" in _retrieve(services, owner, base, k=2, char_budget=1000)


def test_preview_retrieval_returns_scores_and_graph_source(tmp_path, monkeypatch) -> None:
    services, _owner, base = _graph_services(tmp_path, monkeypatch)
    services.settings_repo.set("knowledge_graph_enabled", "true")

    result = retrieve_module.preview_retrieval(services, base=base, query="Who funds Apollo?", k=4)

    assert result["query"] == "Who funds Apollo?"
    assert result["k"] == 4
    assert result["documents_searched"] == 1
    assert result["elapsed_ms"] >= 0
    assert result["rerank"]["enabled"] is False
    assert result["graph"]["enabled"] is True
    assert result["graph"]["facts"] == [
        "Apollo -> is funded by -> Finance Board: The board signs off."
    ]
    assert len(result["passages"]) == 4
    assert result["passages"][0]["source"] == "vector"
    assert result["passages"][0]["vector_score"] > 0.9
    assert result["passages"][-1]["source"] == "graph"
    assert result["passages"][-1]["filename"] == "plan.md"


def test_preview_retrieval_without_graph_keeps_vector_order(tmp_path, monkeypatch) -> None:
    services, _owner, base = _graph_services(tmp_path, monkeypatch)

    result = retrieve_module.preview_retrieval(
        services, base=base, query="Who funds Apollo?", k=2, include_graph=False
    )

    assert result["graph"] == {"enabled": False, "facts": []}
    assert [item["source"] for item in result["passages"]] == ["vector", "vector"]
    assert [item["filename"] for item in result["passages"]] == ["plan.md", "plan.md"]


def test_preview_retrieval_requires_a_query(tmp_path, monkeypatch) -> None:
    services, _owner, base = _graph_services(tmp_path, monkeypatch)

    try:
        retrieve_module.preview_retrieval(services, base=base, query="  ")
    except ValueError as exc:
        assert "non-empty query" in str(exc)
    else:
        raise AssertionError("empty query should be rejected")


def test_retrieve_context_adds_graph_passage_and_relations(tmp_path, monkeypatch) -> None:
    services, owner, base = _graph_services(tmp_path, monkeypatch)
    services.settings_repo.set("knowledge_graph_enabled", "true")

    context = _retrieve(services, owner, base, k=4)

    # The linked passage takes the last of four slots; the weakest vector hit gives way.
    assert "Budget rules" in context
    assert "Apollo team" not in context
    assert context.index("Apollo overview") < context.index("Budget rules")
    assert "- Apollo -> is funded by -> Finance Board: The board signs off." in context
    assert context.index("Budget rules") < context.index("- Apollo -> is funded by")
    assert context.rstrip().endswith("-->")


def test_retrieve_context_ignores_the_graph_when_the_feature_is_off(tmp_path, monkeypatch) -> None:
    services, owner, base = _graph_services(tmp_path, monkeypatch)

    context = _retrieve(services, owner, base, k=4)

    assert "Apollo team" in context
    assert "Budget rules" not in context
    assert "is funded by" not in context


def test_retrieve_context_small_k_keeps_vector_passages(tmp_path, monkeypatch) -> None:
    services, owner, base = _graph_services(tmp_path, monkeypatch)
    services.settings_repo.set("knowledge_graph_enabled", "true")

    context = _retrieve(services, owner, base, k=2)

    assert "Apollo overview" in context and "Apollo timeline" in context
    assert "Budget rules" not in context
    assert "is funded by" in context


def test_retrieve_context_survives_a_broken_graph(tmp_path, monkeypatch) -> None:
    services, owner, base = _graph_services(tmp_path, monkeypatch)
    services.settings_repo.set("knowledge_graph_enabled", "true")

    def boom(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("graph storage is unavailable")

    monkeypatch.setattr(retrieve_module, "expand_query", boom)

    context = _retrieve(services, owner, base, k=4)

    assert "Apollo team" in context
    assert "is funded by" not in context


def test_retrieve_context_ignores_higher_scoring_chunks_of_non_ready_documents(
    tmp_path, monkeypatch
) -> None:
    services, owner, base = _graph_services(tmp_path, monkeypatch)
    ready = services.knowledge_repo.list_documents(base.id)[0]
    index = KnowledgeIndex(base.id)
    index.replace_doc_chunks(ready.id, ["ready fact"], [[0.6, 0.4]])
    for status in ("pending", "processing", "failed"):
        stale = services.knowledge_repo.create_document(
            kb_id=base.id,
            filename=f"{status}.md",
            content_type="text/markdown",
            byte_size=1,
            status=status,
        )
        index.replace_doc_chunks(stale.id, [f"{status} chunk"], [[1.0, 0.0]])
    # Residual chunks whose control-plane row is already gone.
    index.replace_doc_chunks("deleted-doc", ["deleted chunk"], [[1.0, 0.0]])

    context = _retrieve(services, owner, base, k=1)

    assert "ready fact" in context
    assert "chunk" not in context


def test_evaluate_retrieval_cases_scores_hits_and_survives_errors(monkeypatch) -> None:
    def fake_preview(_services, *, base, query, k, include_graph):  # type: ignore[no-untyped-def]
        if query == "boom":
            raise RuntimeError("embedding unavailable")
        if query == "refund":
            return {
                "query": query,
                "k": k,
                "candidate_count": k,
                "documents_searched": 1,
                "passages": [
                    {
                        "rank": 1,
                        "chunk_id": "unrelated",
                        "filename": "other.md",
                        "source": "vector",
                    },
                    {
                        "rank": 2,
                        "chunk_id": "chunk-refund",
                        "filename": "refund.md",
                        "source": "vector",
                    },
                ],
                "graph": {"enabled": include_graph, "facts": []},
                "rerank": {"enabled": False, "usable": False, "model": ""},
                "elapsed_ms": 12.0,
            }
        return {
            "query": query,
            "k": k,
            "candidate_count": k,
            "documents_searched": 1,
            "passages": [{"rank": 1, "chunk_id": "wrong", "filename": "x.md", "source": "vector"}],
            "graph": {"enabled": include_graph, "facts": []},
            "rerank": {"enabled": False, "usable": False, "model": ""},
            "elapsed_ms": 8.0,
        }

    monkeypatch.setattr(retrieve_module, "preview_retrieval", fake_preview)
    cases = [
        SimpleNamespace(
            id="c1",
            query="refund",
            note="",
            k=3,
            include_graph=True,
            expected_chunk_ids=("chunk-refund",),
        ),
        SimpleNamespace(
            id="c2",
            query="invoice",
            note="",
            k=3,
            include_graph=True,
            expected_chunk_ids=("missing",),
        ),
        SimpleNamespace(
            id="c3", query="boom", note="", k=3, include_graph=True, expected_chunk_ids=("x",)
        ),
    ]

    result = retrieve_module.evaluate_retrieval_cases(
        SimpleNamespace(), base=SimpleNamespace(id="kb-1"), cases=cases
    )

    assert result["summary"]["total"] == 3
    assert result["summary"]["hits"] == 1
    assert result["summary"]["hit_rate"] == 0.3333
    assert result["summary"]["mrr"] == 0.1667
    assert result["summary"]["errors"] == 1
    assert result["cases"][0]["rank"] == 2
    assert result["cases"][0]["reciprocal_rank"] == 0.5
    assert result["cases"][1]["hit"] is False
    assert "embedding unavailable" in result["cases"][2]["error"]
