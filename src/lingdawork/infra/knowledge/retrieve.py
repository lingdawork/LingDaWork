"""Retrieve readable knowledge-base chunks for one chat turn."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Sequence
from typing import Any

from lingdawork.i18n import tr
from lingdawork.infra.knowledge.citations import append_citations_marker, citations_from_ranked
from lingdawork.infra.knowledge.embed import embed_knowledge_texts
from lingdawork.infra.knowledge.gate import assert_knowledge_usable
from lingdawork.infra.knowledge.graph import (
    MAX_FACTS,
    GraphExpansion,
    expand_query,
    graph_enabled,
    open_knowledge_graph,
)
from lingdawork.infra.knowledge.index import Hit
from lingdawork.infra.knowledge.params import get_advanced_settings
from lingdawork.infra.knowledge.plane import open_knowledge_index
from lingdawork.infra.knowledge.rerank import candidate_count, get_rerank_capability, rerank_scores

# Share of the returned passages, and of the character budget, the graph may claim.
_GRAPH_PASSAGE_DIVISOR = 4
_GRAPH_FACT_BUDGET_DIVISOR = 5

logger = logging.getLogger(__name__)


async def retrieve_context(
    services: Any,
    *,
    user_id: int,
    is_admin: bool,
    query: str | None,
    knowledge_base_ids: Sequence[str],
    k: int | None = None,
    char_budget: int | None = None,
    locale: str = "en",
    visible_bases: Sequence[Any] | None = None,
) -> str:
    """Return formatted readable context, skipping unavailable or failed retrieval."""
    if not (query or "").strip() or not knowledge_base_ids:
        return ""
    if (k is not None and k <= 0) or (char_budget is not None and char_budget <= 0):
        return ""
    loop = asyncio.get_running_loop()
    try:
        return await loop.run_in_executor(
            None,
            lambda: _retrieve_context_sync(
                services,
                user_id=user_id,
                is_admin=is_admin,
                query=query,
                knowledge_base_ids=knowledge_base_ids,
                k=k,
                char_budget=char_budget,
                locale=locale,
                visible_bases=visible_bases,
            ),
        )
    except Exception:
        logger.warning("knowledge retrieval skipped for user=%s", user_id, exc_info=True)
        return ""


def preview_retrieval(
    services: Any,
    *,
    base: Any,
    query: str,
    k: int = 5,
    include_graph: bool = True,
) -> dict[str, Any]:
    """Return the passages a chat turn would retrieve, with scores and timing.

    This is the read-only diagnostic behind the knowledge-base retrieval console.
    It deliberately uses the same ranking, graph expansion and rerank path as
    ``retrieve_context`` so tuning here reflects what the model will actually see.
    """
    started = time.perf_counter()
    cleaned = (query or "").strip()
    if not cleaned:
        raise ValueError("retrieval preview requires a non-empty query")
    limit = max(1, min(int(k), 20))
    assert_knowledge_usable(services.settings_repo.get, getattr(services, "provider_repo", None))
    query_vectors = embed_knowledge_texts(services, [cleaned])
    if not query_vectors:
        raise RuntimeError("embedding model returned no query vector")

    ready_documents = {
        document.id: document
        for document in services.knowledge_repo.list_documents(base.id)
        if document.status == "ready" and not document.is_dir
    }
    rerank = get_rerank_capability(
        services.settings_repo.get, getattr(services, "provider_repo", None)
    )
    fetch_k = candidate_count(limit) if rerank["usable"] else limit
    ranked: list[tuple[Any, Hit, Any]] = []
    if ready_documents:
        hits = open_knowledge_index(services, base.id).search(
            query_vectors[0], k=fetch_k, doc_ids=ready_documents.keys()
        )
        ranked = [(base, hit, ready_documents[hit.doc_id]) for hit in hits]
    ranked.sort(key=lambda item: item[1].score, reverse=True)

    rerank_by_chunk: dict[str, float] = {}
    if rerank["usable"] and ranked:
        try:
            scores = rerank_scores(services, cleaned, [hit.text for _, hit, _ in ranked])
        except Exception:
            logger.warning("knowledge preview rerank failed; using vector order", exc_info=True)
            scores = None
        if scores is not None:
            scored = list(zip(ranked, scores, strict=True))
            scored.sort(key=lambda item: item[1], reverse=True)
            ranked = [item[0] for item in scored]
            rerank_by_chunk = {item[0][1].chunk_id: float(item[1]) for item in scored}

    facts: list[str] = []
    related: list[tuple[Any, Any, int]] = []
    graph_used = False
    if include_graph and graph_enabled(services):
        graph_used = True
        try:
            expansion = _expand(services, base.id, cleaned)
            facts = list(dict.fromkeys(expansion.facts))[:MAX_FACTS]
            related = [
                (base, ready_documents[doc_id], ordinal)
                for doc_id, ordinal in expansion.chunks
                if doc_id in ready_documents
            ]
        except Exception:
            logger.warning("knowledge preview graph lookup skipped", exc_info=True)

    vector_ids = {hit.chunk_id for _, hit, _ in ranked[:limit]}
    effective = _with_graph_passages(services, ranked[:limit], related, k=limit)
    passages: list[dict[str, Any]] = []
    for index, (_base, hit, document) in enumerate(effective, start=1):
        score = rerank_by_chunk.get(hit.chunk_id)
        passages.append(
            {
                "rank": index,
                "chunk_id": hit.chunk_id,
                "doc_id": hit.doc_id,
                "filename": str(getattr(document, "filename", "") or hit.doc_id),
                "path": str(getattr(document, "path", "") or ""),
                "ordinal": hit.ordinal,
                "text": hit.text,
                "vector_score": round(float(hit.score), 6),
                "rerank_score": None if score is None else round(score, 6),
                "source": "graph" if hit.chunk_id not in vector_ids else "vector",
            }
        )

    return {
        "query": cleaned,
        "k": limit,
        "candidate_count": fetch_k,
        "documents_searched": len(ready_documents),
        "passages": passages,
        "graph": {"enabled": graph_used, "facts": facts},
        "rerank": {
            "enabled": bool(rerank["enabled"]),
            "usable": bool(rerank["usable"]),
            "model": str(rerank.get("model") or ""),
        },
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
    }


def evaluate_retrieval_cases(services: Any, *, base: Any, cases: list[Any]) -> dict[str, Any]:
    """Run saved questions through the chat retrieval path and score hit@k / MRR.

    A case hits when any expected chunk appears in the returned top-k. The
    reciprocal rank uses the first matching passage, so a correct answer at
    rank 3 still contributes 1/3.
    """
    started = time.perf_counter()
    results: list[dict[str, Any]] = []
    hits = 0
    reciprocal_sum = 0.0
    total_ms = 0.0
    for case in cases:
        expected = set(getattr(case, "expected_chunk_ids", ()) or ())
        row: dict[str, Any] = {
            "case_id": case.id,
            "query": case.query,
            "note": case.note,
            "k": case.k,
            "expected_count": len(expected),
            "rank": None,
            "hit": False,
            "reciprocal_rank": 0.0,
            "elapsed_ms": 0.0,
            "matched_chunk_id": None,
            "matched_filename": None,
            "top_passages": [],
            "error": None,
        }
        try:
            preview = preview_retrieval(
                services,
                base=base,
                query=case.query,
                k=case.k,
                include_graph=bool(case.include_graph),
            )
            row["elapsed_ms"] = preview["elapsed_ms"]
            total_ms += float(preview["elapsed_ms"])
            ranked = preview["passages"]
            row["top_passages"] = [
                {
                    "rank": passage["rank"],
                    "chunk_id": passage["chunk_id"],
                    "filename": passage["filename"],
                    "source": passage["source"],
                }
                for passage in ranked[:3]
            ]
            match = next((passage for passage in ranked if passage["chunk_id"] in expected), None)
            if match is not None:
                rank = int(match["rank"])
                row["rank"] = rank
                row["hit"] = True
                row["reciprocal_rank"] = round(1.0 / rank, 6)
                row["matched_chunk_id"] = match["chunk_id"]
                row["matched_filename"] = match["filename"]
                hits += 1
                reciprocal_sum += 1.0 / rank
        except Exception as exc:  # one bad case must not abort the whole run
            logger.warning("knowledge eval case %s failed", case.id, exc_info=True)
            row["error"] = str(exc) or exc.__class__.__name__
        results.append(row)

    total = len(results)
    return {
        "summary": {
            "total": total,
            "hits": hits,
            "hit_rate": round(hits / total, 4) if total else 0.0,
            "mrr": round(reciprocal_sum / total, 4) if total else 0.0,
            "avg_elapsed_ms": round(total_ms / total, 1) if total else 0.0,
            "errors": sum(1 for row in results if row["error"]),
        },
        "cases": results,
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
    }


def _retrieve_context_sync(
    services: Any,
    *,
    user_id: int,
    is_admin: bool,
    query: str | None,
    knowledge_base_ids: Sequence[str],
    k: int | None,
    char_budget: int | None,
    locale: str,
    visible_bases: Sequence[Any] | None,
) -> str:
    if k is None or char_budget is None:
        settings = get_advanced_settings(services.settings_repo.get)
        k = settings["retrieval_k"] if k is None else k
        char_budget = settings["context_char_budget"] if char_budget is None else char_budget
    assert_knowledge_usable(services.settings_repo.get, getattr(services, "provider_repo", None))
    query_vectors = embed_knowledge_texts(services, [(query or "").strip()])
    if not query_vectors:
        return ""

    visible = visible_bases
    if visible is None:
        visible = (
            services.knowledge_repo.list_all()
            if is_admin
            else services.knowledge_repo.list_visible(user_id)
        )
    visible_by_id = {base.id: base for base in visible}
    selected_ids = _unique_ids(knowledge_base_ids)
    rerank = get_rerank_capability(
        services.settings_repo.get, getattr(services, "provider_repo", None)
    )["usable"]
    # A reranker needs more than ``k`` candidates to be worth asking.
    fetch_k = candidate_count(k) if rerank else k

    use_graph = graph_enabled(services)
    ranked: list[tuple[Any, Hit, Any]] = []
    facts: list[str] = []
    related: list[tuple[Any, Any, int]] = []
    for kb_id in selected_ids:
        base = visible_by_id.get(kb_id)
        if base is None:
            continue
        ready_documents = {
            document.id: document
            for document in services.knowledge_repo.list_documents(kb_id)
            if document.status == "ready" and not document.is_dir
        }
        if ready_documents:
            # Filter before the top-k cut so stale chunks of non-ready documents
            # cannot take every candidate slot.
            hits = open_knowledge_index(services, kb_id).search(
                query_vectors[0], k=fetch_k, doc_ids=ready_documents.keys()
            )
            ranked.extend((base, hit, ready_documents[hit.doc_id]) for hit in hits)
        if use_graph:
            expansion = _expand(services, kb_id, query or "")
            facts.extend(expansion.facts)
            related.extend(
                (base, ready_documents[doc_id], ordinal)
                for doc_id, ordinal in expansion.chunks
                if doc_id in ready_documents
            )

    ranked.sort(key=lambda item: item[1].score, reverse=True)
    if rerank:
        ranked = _rerank(services, (query or "").strip(), ranked[:fetch_k])
    top = _with_graph_passages(services, ranked[:k], related, k=k)
    return _format_context(top, char_budget=char_budget, locale=locale, facts=facts[:MAX_FACTS])


def _expand(services: Any, kb_id: str, query: str) -> GraphExpansion:
    """Graph lookups are an addition; a failure leaves plain vector retrieval."""
    try:
        return expand_query(open_knowledge_graph(services, kb_id), query)
    except Exception:
        logger.warning("knowledge graph lookup skipped for %s", kb_id, exc_info=True)
        return GraphExpansion()


def _with_graph_passages(
    services: Any,
    top: list[tuple[Any, Hit, Any]],
    related: Sequence[tuple[Any, Any, int]],
    *,
    k: int,
) -> list[tuple[Any, Hit, Any]]:
    """Give the last few slots to graph-linked passages the vector search missed.

    These passages are connected to the question through an entity rather
    than by wording, so they would never win on similarity; they take at
    most a quarter of the result instead of competing on score.
    """
    slots = k // _GRAPH_PASSAGE_DIVISOR
    if slots <= 0 or not related:
        return top
    present = {hit.chunk_id for _, hit, _ in top}
    texts: dict[str, dict[int, str]] = {}
    extra: list[tuple[Any, Hit, Any]] = []
    for base, document, ordinal in related:
        chunk_id = f"{document.id}:{ordinal}"
        if chunk_id in present:
            continue
        if document.id not in texts:
            texts[document.id] = dict(
                open_knowledge_index(services, base.id).list_doc_chunks(document.id)
            )
        text = texts[document.id].get(ordinal)
        if text is None:
            continue
        present.add(chunk_id)
        extra.append((base, Hit(chunk_id, document.id, ordinal, text, 0.0, {}), document))
        if len(extra) == slots:
            break
    return top[: max(k - len(extra), 0)] + extra


def _rerank(
    services: Any, query: str, ranked: list[tuple[Any, Hit, Any]]
) -> list[tuple[Any, Hit, Any]]:
    """Reorder candidates by reranker relevance; keep the vector order if it fails."""
    try:
        scores = rerank_scores(services, query, [hit.text for _, hit, _ in ranked])
    except Exception:
        logger.warning("knowledge rerank failed; using vector order", exc_info=True)
        return ranked
    if scores is None:
        return ranked
    order = sorted(range(len(ranked)), key=lambda index: scores[index], reverse=True)
    return [ranked[index] for index in order]


def _unique_ids(ids: Sequence[str]) -> list[str]:
    return list(dict.fromkeys(str(kb_id).strip() for kb_id in ids if str(kb_id).strip()))


def _format_context(
    ranked: Sequence[tuple[Any, Hit, Any]],
    *,
    char_budget: int,
    locale: str,
    facts: Sequence[str] = (),
) -> str:
    sections: list[str] = []
    included: list[tuple[Any, Hit, Any]] = []
    fact_block = _format_facts(
        facts, limit=char_budget // _GRAPH_FACT_BUDGET_DIVISOR, locale=locale
    )
    remaining = char_budget - len(fact_block)
    for base, hit, document in ranked:
        citation = tr(
            "knowledge.retrieval.citation",
            locale,
            name=base.name,
            filename=document.filename,
            ordinal=hit.ordinal + 1,
        )
        if remaining <= len(citation):
            break
        text = hit.text.strip()[: remaining - len(citation)]
        if not text:
            continue
        section = f"{citation}{text}"
        sections.append(section)
        included.append((base, hit, document))
        remaining -= len(section)
    if not sections:
        return ""
    body = tr("knowledge.retrieval.preamble", locale) + "\n\n" + "\n\n".join(sections)
    return append_citations_marker(body + fact_block, citations_from_ranked(included))


def _format_facts(facts: Sequence[str], *, limit: int, locale: str) -> str:
    """Relations from the knowledge graph as a short list after the passages."""
    lines: list[str] = []
    used = 0
    for fact in dict.fromkeys(facts):
        line = f"- {fact}"
        if used + len(line) > limit:
            break
        lines.append(line)
        used += len(line) + 1
    if not lines:
        return ""
    return "\n\n" + tr("knowledge.retrieval.graph_preamble", locale) + "\n" + "\n".join(lines)
