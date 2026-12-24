"""Monthly budget parsing and threshold status."""

from __future__ import annotations

from types import SimpleNamespace

from lingdawork.infra.usage.budget import (
    UsageBudget,
    build_budget_status,
    month_bounds,
    parse_budget,
)
from lingdawork.infra.usage.pricing import ModelPrice, PriceBook


def _row(tokens: int = 1_000_000, model: str = "m") -> SimpleNamespace:
    return SimpleNamespace(
        model=model,
        uncached_input_tokens=tokens,
        cache_read_tokens=0,
        cache_write_tokens=0,
        output_tokens=0,
        total_tokens=tokens,
    )


def test_parse_budget_clamps_and_defaults() -> None:
    assert parse_budget(None) == UsageBudget()
    budget = parse_budget('{"monthly_limit":"12.5","currency":"eur","warn_percent":0}')
    assert budget.monthly_limit == 12.5
    assert budget.currency == "EUR"
    assert budget.warn_percent == 1
    assert parse_budget('{"monthly_limit":-3}').monthly_limit == 0.0


def test_month_bounds_roll_over_december() -> None:
    start, end = month_bounds(1_704_067_200, "UTC")  # 2024-01-01T00:00:00Z
    assert start == 1_704_067_200
    assert end == 1_706_745_600  # 2024-02-01T00:00:00Z


def test_budget_status_thresholds_and_currency_mismatch() -> None:
    book = PriceBook(currency="USD", models={"m": ModelPrice(2.0, 10.0)})
    rows = [_row()]
    now = 1_704_067_200

    ok = build_budget_status(
        budget=UsageBudget(monthly_limit=10.0, currency="USD", warn_percent=80),
        price_book=book,
        rows=rows,
        now=now,
        timezone="UTC",
    )
    assert ok["status"] == "ok"
    assert ok["spent"] == 2.0
    assert ok["used_percent"] == 20.0

    warning = build_budget_status(
        budget=UsageBudget(monthly_limit=2.5, currency="USD", warn_percent=80),
        price_book=book,
        rows=rows,
        now=now,
        timezone="UTC",
    )
    assert warning["status"] == "warning"

    exceeded = build_budget_status(
        budget=UsageBudget(monthly_limit=1.0, currency="USD", warn_percent=80),
        price_book=book,
        rows=rows,
        now=now,
        timezone="UTC",
    )
    assert exceeded["status"] == "exceeded"
    assert exceeded["remaining"] == 0.0

    mismatch = build_budget_status(
        budget=UsageBudget(monthly_limit=10.0, currency="EUR", warn_percent=80),
        price_book=book,
        rows=rows,
        now=now,
        timezone="UTC",
    )
    assert mismatch["status"] == "currency_mismatch"
    assert mismatch["used_percent"] is None


def test_budget_status_without_price_book_or_budget() -> None:
    rows = [_row()]
    no_book = build_budget_status(
        budget=UsageBudget(monthly_limit=10.0),
        price_book=PriceBook(),
        rows=rows,
        now=1_704_067_200,
        timezone="UTC",
    )
    assert no_book["status"] == "no_price_book"
    assert no_book["spent"] is None

    disabled = build_budget_status(
        budget=UsageBudget(),
        price_book=PriceBook(),
        rows=rows,
        now=1_704_067_200,
        timezone="UTC",
    )
    assert disabled["status"] == "not_configured"
