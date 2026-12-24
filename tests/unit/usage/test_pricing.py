"""Model price book parsing and estimated-cost math."""

from __future__ import annotations

from types import SimpleNamespace

from lingdawork.infra.usage.pricing import (
    ModelPrice,
    PriceBook,
    parse_price_book,
    price_rows,
)


def _row(model: str, *, uncached: int, cache_read: int, cache_write: int, output: int):
    total = uncached + cache_read + cache_write + output
    return SimpleNamespace(
        model=model,
        uncached_input_tokens=uncached,
        cache_read_tokens=cache_read,
        cache_write_tokens=cache_write,
        output_tokens=output,
        total_tokens=total,
    )


def test_parse_price_book_matches_exact_case_insensitive_and_wildcard() -> None:
    book = parse_price_book(
        '{"currency":"cny","models":{'
        '"openai:gpt-4o":{"input":2,"output":10,"cache_read":0.5},'
        '"anthropic:*":{"input":3,"output":15},"bad":7}}'
    )

    assert book.currency == "CNY"
    assert set(book.models) == {"openai:gpt-4o", "anthropic:*"}
    assert book.price_for("OPENAI:GPT-4O") == ModelPrice(2.0, 10.0, 0.5, None)
    assert book.price_for("anthropic:claude-x") == ModelPrice(3.0, 15.0)
    assert book.price_for("unknown") is None


def test_price_rows_charges_uncached_cache_and_output_separately() -> None:
    book = PriceBook(
        currency="USD",
        models={"gpt": ModelPrice(input=2.0, output=10.0, cache_read=0.5, cache_write=2.5)},
    )
    rows = [_row("gpt", uncached=500_000, cache_read=200_000, cache_write=100_000, output=200_000)]

    cost = price_rows(rows, book)

    assert cost["estimated_cost"] == 3.35
    assert cost["priced_percent"] == 100.0
    assert cost["cost_by_model"] == {"gpt": 3.35}


def test_price_rows_reports_unpriced_models_instead_of_guessing() -> None:
    book = PriceBook(currency="USD", models={"priced": ModelPrice(1.0, 2.0)})
    rows = [
        _row("priced", uncached=1_000_000, cache_read=0, cache_write=0, output=0),
        _row("mystery", uncached=1_000_000, cache_read=0, cache_write=0, output=0),
    ]

    cost = price_rows(rows, book)

    assert cost["estimated_cost"] == 1.0
    assert cost["priced_percent"] == 50.0
    assert cost["unpriced_models"] == ["mystery"]


def test_price_rows_without_a_price_book_returns_none() -> None:
    rows = [_row("anything", uncached=10, cache_read=0, cache_write=0, output=1)]

    assert price_rows(rows, PriceBook())["estimated_cost"] is None


def test_xlsx_detail_includes_estimated_cost_column() -> None:
    from io import BytesIO

    from openpyxl import load_workbook

    from lingdawork.api.common.usage_xlsx import build_usage_xlsx
    from lingdawork.infra.db.repos.usage import UsageRow

    row = UsageRow(
        id=1,
        ts=1_700_000_000,
        agent_id="agt1",
        user_id=1,
        thread_id="t1",
        model="openai:gpt-4o-mini",
        input_tokens=100,
        uncached_input_tokens=30,
        cache_read_tokens=70,
        cache_write_tokens=0,
        output_tokens=50,
        reasoning_tokens=0,
        total_tokens=150,
        model_calls=1,
        source="chat",
    )
    book = PriceBook(
        currency="USD",
        models={"openai:gpt-4o-mini": ModelPrice(2.0, 10.0, 0.5, None)},
    )

    payload = build_usage_xlsx(
        rows=[row],
        by_day=[],
        by_agent=[],
        by_model=[],
        agent_names={"agt1": "Ops"},
        usernames={1: "alice"},
        timezone="UTC",
        locale="en",
        price_book=book,
    )
    detail = load_workbook(BytesIO(payload)).worksheets[0]

    assert detail.cell(1, 17).value == "Estimated cost (USD)"
    assert detail.cell(2, 17).value == 0.000595
