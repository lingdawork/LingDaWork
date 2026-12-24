"""Monthly budget threshold for token usage cost.

The budget is a visibility tool, not an enforcement gate: it never blocks a
model call or deducts a quota. Spend is estimated from the admin price book, so
an incomplete price book can understate it; the payload says so explicitly.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from lingdawork.infra.usage.pricing import PriceBook, price_rows

BUDGET_SETTING_KEY = "usage_budget"
DEFAULT_WARN_PERCENT = 80


@dataclass(frozen=True)
class UsageBudget:
    monthly_limit: float = 0.0
    currency: str = "USD"
    warn_percent: int = DEFAULT_WARN_PERCENT

    @property
    def configured(self) -> bool:
        return self.monthly_limit > 0


def parse_budget(raw: str | None) -> UsageBudget:
    if not raw:
        return UsageBudget()
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        return UsageBudget()
    if not isinstance(payload, dict):
        return UsageBudget()

    def number(value: Any, fallback: float) -> float:
        try:
            parsed = float(value)
        except (TypeError, ValueError):
            return fallback
        return parsed if math.isfinite(parsed) else fallback

    try:
        warn = int(number(payload.get("warn_percent"), DEFAULT_WARN_PERCENT))
    except (TypeError, ValueError):
        warn = DEFAULT_WARN_PERCENT
    return UsageBudget(
        monthly_limit=max(0.0, number(payload.get("monthly_limit"), 0.0)),
        currency=str(payload.get("currency") or "USD").strip().upper() or "USD",
        warn_percent=min(100, max(1, warn)),
    )


def load_budget(settings_repo: Any) -> UsageBudget:
    getter = getattr(settings_repo, "get", None)
    if not callable(getter):
        return UsageBudget()
    try:
        return parse_budget(getter(BUDGET_SETTING_KEY))
    except Exception:
        return UsageBudget()


def save_budget(settings_repo: Any, budget: UsageBudget) -> None:
    settings_repo.set(
        BUDGET_SETTING_KEY,
        json.dumps(
            {
                "monthly_limit": budget.monthly_limit,
                "currency": budget.currency,
                "warn_percent": budget.warn_percent,
            },
            ensure_ascii=False,
            sort_keys=True,
        ),
    )


def _zone(timezone: str) -> Any:
    # Some hosts ship a tzdata where the UTC key resolves to a local zone;
    # use the built-in object for the two unambiguous UTC spellings.
    if timezone in ("UTC", "Etc/UTC"):
        return UTC
    try:
        return ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError):
        return UTC


def month_bounds(now: int, timezone: str) -> tuple[int, int]:
    """Return [start, end) epoch seconds for the current calendar month."""
    tz = _zone(timezone)
    local = datetime.fromtimestamp(now, tz)
    start = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1)
    else:
        end = start.replace(month=start.month + 1)
    # DST-safe: adding a timedelta and re-normalizing would drift; replace is exact.
    return int(start.timestamp()), int(end.timestamp())


def build_budget_status(
    *,
    budget: UsageBudget,
    price_book: PriceBook,
    rows: list[Any],
    now: int,
    timezone: str,
) -> dict[str, Any]:
    start, end = month_bounds(now, timezone)
    cost = price_rows(rows, price_book)
    spent = cost["estimated_cost"]
    payload: dict[str, Any] = {
        "configured": budget.configured,
        "monthly_limit": round(budget.monthly_limit, 2),
        "currency": budget.currency,
        "warn_percent": budget.warn_percent,
        "spent": spent,
        "remaining": None,
        "used_percent": None,
        "status": "not_configured",
        "priced_percent": cost["priced_percent"],
        "unpriced_models": cost["unpriced_models"],
        "spend_currency": cost["currency"],
        "month_start": datetime.fromtimestamp(start, _zone(timezone)).isoformat(),
        "month_end": datetime.fromtimestamp(end, _zone(timezone)).isoformat(),
    }
    if not budget.configured:
        return payload
    if not price_book.configured:
        payload["status"] = "no_price_book"
        return payload
    if budget.currency != price_book.currency:
        payload["status"] = "currency_mismatch"
        return payload
    if spent is None:
        payload["status"] = "no_price_book"
        return payload

    used_percent = round(spent / budget.monthly_limit * 100.0, 1)
    payload["spent"] = spent
    payload["remaining"] = round(max(0.0, budget.monthly_limit - spent), 6)
    payload["used_percent"] = used_percent
    if used_percent >= 100.0:
        payload["status"] = "exceeded"
    elif used_percent >= budget.warn_percent:
        payload["status"] = "warning"
    else:
        payload["status"] = "ok"
    return payload
