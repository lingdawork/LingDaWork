"""HTTP ACL for knowledge-base instance settings vs page CRUD."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from tests.support.auth import create_user


async def test_feature_toggle_requires_knowledge_settings(env: Any) -> None:
    client, _server, admin_auth = env
    page_auth = await create_user(client, admin_auth, username="kb_page_user")
    denied = await client.put(
        "/api/knowledge-bases/feature",
        headers=page_auth,
        json={"enabled": False},
    )
    assert denied.status_code == 403, denied.text
    assert denied.json()["error"]["code"] == "FORBIDDEN"

    settings_auth = await create_user(
        client,
        admin_auth,
        username="kb_settings_user",
        permissions=["knowledge_bases", "knowledge_settings"],
    )
    allowed = await client.put(
        "/api/knowledge-bases/feature",
        headers=settings_auth,
        json={"enabled": False},
    )
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["feature_enabled"] is False


async def test_advanced_settings_permission_round_trip_and_validation(env: Any) -> None:
    client, _server, admin_auth = env
    base = "/api/knowledge-bases"
    payload = {
        "chunk_size": 1000,
        "chunk_overlap": 0,
        "retrieval_k": 5,
        "context_char_budget": 4000,
    }
    page_auth = await create_user(client, admin_auth, username="kb_advanced_reader")
    settings_auth = await create_user(
        client, admin_auth, username="kb_advanced_editor", permissions=["knowledge_settings"]
    )
    denied = await client.put(f"{base}/advanced-settings", headers=page_auth, json=payload)
    assert denied.status_code == 403, denied.text
    saved = await client.put(f"{base}/advanced-settings", headers=settings_auth, json=payload)
    assert saved.status_code == 200, saved.text
    assert saved.json() == payload

    for invalid in ({"chunk_overlap": 1200}, {"retrieval_k": 21}, {"chunk_size": 800.5}):
        rejected = await client.put(
            f"{base}/advanced-settings",
            headers=settings_auth,
            json={**payload, "chunk_size": 1200, **invalid},
        )
        assert rejected.status_code == 422, rejected.text

    capability = await client.get(f"{base}/capability", headers=settings_auth)
    assert capability.status_code == 200, capability.text
    data = capability.json()
    assert not data["feature_enabled"]
    assert {key: data[key] for key in payload} == payload


async def test_retrieval_preview_runs_through_the_route(
    env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from lingdawork.api.routers import knowledge_bases as router

    client, _server, admin_auth = env
    seen: dict[str, Any] = {}

    class FakeKnowledgeService:
        def get_readable_base(self, kb_id: str, **_kwargs: Any) -> dict[str, Any]:
            return {"id": kb_id, "name": "售后知识库"}

    def fake_preview(services: Any, **kwargs: Any) -> dict[str, Any]:
        seen["services"] = services
        seen.update(kwargs)
        return {
            "query": kwargs["query"],
            "k": kwargs["k"],
            "candidate_count": kwargs["k"],
            "documents_searched": 0,
            "passages": [],
            "graph": {"enabled": False, "facts": []},
            "rerank": {"enabled": False, "usable": False, "model": ""},
            "elapsed_ms": 1.2,
        }

    monkeypatch.setattr(router, "_knowledge_service", lambda _server: FakeKnowledgeService())
    monkeypatch.setattr(router, "preview_retrieval", fake_preview)
    response = await client.post(
        "/api/knowledge-bases/kb-1/retrieval-preview",
        headers=admin_auth,
        json={"query": "退款多久到账", "k": 3, "include_graph": False},
    )

    assert response.status_code == 200, response.text
    assert response.json()["query"] == "退款多久到账"
    assert seen["base"] == {"id": "kb-1", "name": "售后知识库"}
    assert seen["query"] == "退款多久到账"
    assert seen["k"] == 3
    assert seen["include_graph"] is False
    assert seen["services"] is not None


async def test_retrieval_preview_rejects_an_empty_query(env: Any) -> None:
    client, _server, admin_auth = env

    response = await client.post(
        "/api/knowledge-bases/kb-1/retrieval-preview",
        headers=admin_auth,
        json={"query": ""},
    )

    assert response.status_code == 422, response.text


async def test_embedding_options_require_knowledge_settings(env: Any) -> None:
    client, _server, admin_auth = env
    page_auth = await create_user(client, admin_auth, username="kb_options_user")
    denied = await client.get("/api/knowledge-bases/embedding-options", headers=page_auth)
    assert denied.status_code == 403, denied.text

    settings_auth = await create_user(
        client,
        admin_auth,
        username="kb_options_admin",
        permissions=["knowledge_settings"],
    )
    allowed = await client.get("/api/knowledge-bases/embedding-options", headers=settings_auth)
    assert allowed.status_code == 200, allowed.text
    assert "onnx" in allowed.json()


async def _wait_for_status(client: Any, auth: Any, kb_id: str, doc_id: str, want: str) -> None:
    for _ in range(100):
        rows = (await client.get(f"/api/knowledge-bases/{kb_id}/documents", headers=auth)).json()
        if any(row["document_id"] == doc_id and row["status"] == want for row in rows):
            return
        await asyncio.sleep(0.05)
    raise AssertionError(f"{doc_id} never reached {want}: {rows}")


async def test_move_document_into_another_knowledge_base(
    env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from lingdawork.api.routers import knowledge_bases as router
    from lingdawork.infra.knowledge import jobs, service

    for module in (router, service, jobs):
        monkeypatch.setattr(module, "assert_knowledge_usable", lambda *_args: None)
    monkeypatch.setattr(
        jobs, "embed_knowledge_texts", lambda _services, texts: [[1.0, 0.0] for _ in texts]
    )
    client, _server, admin_auth = env
    source = (
        await client.post("/api/knowledge-bases", headers=admin_auth, json={"name": "产品资料库"})
    ).json()
    target = (
        await client.post("/api/knowledge-bases", headers=admin_auth, json={"name": "客服话术"})
    ).json()
    folder = await client.post(
        f"/api/knowledge-bases/{target['id']}/folders", headers=admin_auth, json={"path": "售后"}
    )
    assert folder.status_code in (200, 201), folder.text
    created = await client.post(
        f"/api/knowledge-bases/{source['id']}/documents/text",
        headers=admin_auth,
        json={"name": "退款流程", "format": "md", "content": "七天内可以无理由退款。"},
    )
    assert created.status_code == 201, created.text
    doc_id = created.json()["document_id"]
    await _wait_for_status(client, admin_auth, source["id"], doc_id, "ready")

    moved = await client.post(
        f"/api/knowledge-bases/{source['id']}/documents/{doc_id}/move",
        headers=admin_auth,
        json={"target_folder": "售后", "target_kb_id": target["id"]},
    )

    assert moved.status_code == 200, moved.text
    assert (moved.json()["kb_id"], moved.json()["path"]) == (target["id"], "售后/退款流程.md")
    assert moved.json()["status"] == "ready"
    left = await client.get(f"/api/knowledge-bases/{source['id']}/documents", headers=admin_auth)
    assert left.json() == []
    chunks = await client.get(
        f"/api/knowledge-bases/{target['id']}/documents/{doc_id}/chunks", headers=admin_auth
    )
    assert chunks.status_code == 200, chunks.text
    assert "七天内可以无理由退款" in str(chunks.json())
    original = await client.get(
        f"/api/knowledge-bases/{target['id']}/documents/{doc_id}/file", headers=admin_auth
    )
    assert original.status_code == 200, original.text
    assert "七天内可以无理由退款" in original.content.decode("utf-8")
    bases = {
        row["id"]: row["doc_count"]
        for row in (await client.get("/api/knowledge-bases", headers=admin_auth)).json()
    }
    assert (bases[source["id"]], bases[target["id"]]) == (0, 1)


async def test_eval_case_crud_and_run_round_trip(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from lingdawork.infra.knowledge import retrieve

    client, _server, admin_auth = env
    assert _server.services is not None
    admin = _server.services.user_repo.list()[0]
    base = _server.services.knowledge_repo.create_base(owner_user_id=admin.id, name="评测知识库")

    created = await client.post(
        f"/api/knowledge-bases/{base.id}/eval-cases",
        headers=admin_auth,
        json={
            "query": "退款多久到账",
            "expected_chunk_ids": ["chunk-refund"],
            "note": "来自线上 Bad Case",
            "k": 5,
            "include_graph": False,
        },
    )
    assert created.status_code == 201, created.text
    case = created.json()
    assert case["query"] == "退款多久到账"
    assert case["expected_chunk_ids"] == ["chunk-refund"]

    listed = await client.get(f"/api/knowledge-bases/{base.id}/eval-cases", headers=admin_auth)
    assert listed.status_code == 200, listed.text
    assert [row["case_id"] for row in listed.json()["cases"]] == [case["case_id"]]

    def fake_preview(_services, *, base, query, k, include_graph):  # type: ignore[no-untyped-def]
        return {
            "query": query,
            "k": k,
            "candidate_count": 1,
            "documents_searched": 1,
            "passages": [
                {
                    "rank": 1,
                    "chunk_id": "chunk-refund",
                    "doc_id": "doc-1",
                    "filename": "refund.md",
                    "path": "refund.md",
                    "ordinal": 0,
                    "text": "1-3 个工作日到账",
                    "vector_score": 0.9,
                    "rerank_score": None,
                    "source": "vector",
                }
            ],
            "graph": {"enabled": include_graph, "facts": []},
            "rerank": {"enabled": False, "usable": False, "model": ""},
            "elapsed_ms": 5.0,
        }

    monkeypatch.setattr(retrieve, "preview_retrieval", fake_preview)
    run = await client.post(f"/api/knowledge-bases/{base.id}/eval-runs", headers=admin_auth)
    assert run.status_code == 200, run.text
    payload = run.json()
    assert payload["summary"]["hits"] == 1
    assert payload["summary"]["hit_rate"] == 1.0
    assert payload["cases"][0]["matched_filename"] == "refund.md"

    deleted = await client.delete(
        f"/api/knowledge-bases/{base.id}/eval-cases/{case['case_id']}",
        headers=admin_auth,
    )
    assert deleted.status_code == 204, deleted.text
    empty = await client.get(f"/api/knowledge-bases/{base.id}/eval-cases", headers=admin_auth)
    assert empty.json()["cases"] == []
