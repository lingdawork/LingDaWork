"""Model price book and estimated cost for the token usage ledger.

Prices are administrator-supplied because vendors change them and deployments
often buy through resellers. Nothing here hardcodes a list price: when a model
has no entry, its tokens are reported as unpriced instead of being guessed.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Any

PRICING_SETTING_KEY = "usage_model_pricing"
PRICE_UNIT = 1_000_000
DEFAULT_CURRENCY = "USD"


@dataclass(frozen=True)
class ModelPrice:
    """Price per one million tokens in ``currency``."""

    input: float
    output: float
    cache_read: float | None = None
    cache_write: float | None = None

    def normalized(self) -> ModelPrice:
        return ModelPrice(
            input=max(0.0, float(self.input)),
            output=max(0.0, float(self.output)),
            cache_read=None if self.cache_read is None else max(0.0, float(self.cache_read)),
            cache_write=None if self.cache_write is None else max(0.0, float(self.cache_write)),
        )


@dataclass(frozen=True)
class PriceBook:
    currency: str = DEFAULT_CURRENCY
    models: dict[str, ModelPrice] = field(default_factory=dict)

    @property
    def configured(self) -> bool:
        return bool(self.models)

    def price_for(self, model: str) -> ModelPrice | None:
        name = (model or "").strip().lower()
        if not name:
            return None
        lowered = {key.lower(): value for key, value in self.models.items()}
        exact = lowered.get(name)
        if exact is not None:
            return exact
        wildcard_matches = [
            (pattern[:-1], price)
            for pattern, price in lowered.items()
            if pattern.endswith("*") and name.startswith(pattern[:-1])
        ]
        if not wildcard_matches:
            return None
        wildcard_matches.sort(key=lambda item: len(item[0]), reverse=True)
        return wildcard_matches[0][1]


def _price_from_mapping(raw: Any) -> ModelPrice | None:
    if not isinstance(raw, dict):
        return None
    try:
        input_price = float(raw.get("input", 0))
        output_price = float(raw.get("output", 0))
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(input_price) and math.isfinite(output_price)):
        return None

    def optional(name: str) -> float | None:
        value = raw.get(name)
        if value is None or value == "":
            return None
        try:
            parsed = float(value)
        except (TypeError, ValueError):
            return None
        return parsed if math.isfinite(parsed) else None

    return ModelPrice(
        input=input_price,
        output=output_price,
        cache_read=optional("cache_read"),
        cache_write=optional("cache_write"),
    ).normalized()


def parse_price_book(raw: str | None) -> PriceBook:
    if not raw:
        return PriceBook()
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        return PriceBook()
    if not isinstance(payload, dict):
        return PriceBook()
    currency = str(payload.get("currency") or DEFAULT_CURRENCY).strip().upper()
    models_raw = payload.get("models")
    models: dict[str, ModelPrice] = {}
    if isinstance(models_raw, dict):
        for model, entry in models_raw.items():
            name = str(model).strip()
            price = _price_from_mapping(entry)
            if name and price is not None:
                models[name] = price
    return PriceBook(currency=currency or DEFAULT_CURRENCY, models=models)


def load_price_book(settings_repo: Any) -> PriceBook:
    getter = getattr(settings_repo, "get", None)
    if not callable(getter):
        return PriceBook()
    try:
        return parse_price_book(getter(PRICING_SETTING_KEY))
    except Exception:
        return PriceBook()


def dump_price_book(book: PriceBook) -> str:
    payload = {
        "currency": book.currency,
        "models": {
            name: {
                "input": price.input,
                "output": price.output,
                "cache_read": price.cache_read,
                "cache_write": price.cache_write,
            }
            for name, price in book.models.items()
        },
    }
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def save_price_book(settings_repo: Any, book: PriceBook) -> None:
    settings_repo.set(PRICING_SETTING_KEY, dump_price_book(book))


def usage_cost(price: ModelPrice, row: Any) -> float:
    """Estimate one ledger row. ``output_tokens`` already includes reasoning."""
    cache_read = int(getattr(row, "cache_read_tokens", 0) or 0)
    cache_write = int(getattr(row, "cache_write_tokens", 0) or 0)
    uncached = int(getattr(row, "uncached_input_tokens", 0) or 0)
    output = int(getattr(row, "output_tokens", 0) or 0)
    read_price = price.input if price.cache_read is None else price.cache_read
    write_price = price.input if price.cache_write is None else price.cache_write
    total = (
        uncached * price.input
        + cache_read * read_price
        + cache_write * write_price
        + output * price.output
    )
    return total / PRICE_UNIT


def price_rows(rows: list[Any], book: PriceBook) -> dict[str, Any]:
    """Return estimated cost, priced token coverage and per-model costs."""
    total_cost = 0.0
    priced_tokens = 0
    total_tokens = 0
    unpriced_models: set[str] = set()
    by_model: dict[str, float] = {}
    for row in rows:
        tokens = int(getattr(row, "total_tokens", 0) or 0)
        total_tokens += tokens
        model = str(getattr(row, "model", "") or "")
        price = book.price_for(model)
        if price is None:
            unpriced_models.add(model or "(unknown)")
            continue
        priced_tokens += tokens
        cost = usage_cost(price, row)
        total_cost += cost
        by_model[model] = by_model.get(model, 0.0) + cost
    return {
        "estimated_cost": round(total_cost, 6) if book.configured else None,
        "currency": book.currency,
        "priced_tokens": priced_tokens,
        "priced_percent": round(priced_tokens / total_tokens * 100, 1) if total_tokens else 0.0,
        "unpriced_models": sorted(unpriced_models),
        "cost_by_model": {name: round(value, 6) for name, value in by_model.items()},
    }
