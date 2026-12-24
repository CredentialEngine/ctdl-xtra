"""Per-attempt OpenAI request audit; independent of extraction and scoring."""

from __future__ import annotations

import json
import logging
import math
import os
import re
from dataclasses import dataclass, field
from decimal import Decimal
from threading import Lock
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)
# Standard synchronous USD per million tokens. Explicit snapshots only inherit
# rates for their own model. Unknown models must never appear to be free.
PRICES = {
    "gpt-6-luna": {
        "input": 0.10,
        "cached_input": 0.01,
        "output": 0.50,
        "cache_write_30m": 0.125,
        "cache_write_12h": 0.25,
    },
    "gpt-5-mini": {"input": 0.25, "cached_input": 0.025, "output": 2.00},
}
PRICING_SOURCE = (
    "https://developers.openai.com/api/docs/pricing (2026-12-15, Standard)"
)


def token_metrics(response: dict) -> dict:
    usage = response.get("usage")
    usage = usage if isinstance(usage, dict) else {}
    details = usage.get("prompt_tokens_details")
    details = details if isinstance(details, dict) else {}
    completion = usage.get("completion_tokens_details")
    completion = completion if isinstance(completion, dict) else {}
    return {
        "input_tokens": usage.get("prompt_tokens"),
        "cached_input_tokens": details.get("cached_tokens", 0)
        if usage.get("prompt_tokens") is not None
        else None,
        "output_tokens": usage.get("completion_tokens"),
        "reasoning_tokens": completion.get("reasoning_tokens"),
        "total_tokens": usage.get("total_tokens"),
        "cache_write_tokens": details.get("cache_write_tokens", 0),
        "cache_write_details": details.get("cache_write_tokens_details"),
    }


def estimate_cost(
    model: str, metrics: dict, service_tier: str | None = None
) -> dict:
    override = os.environ.get("OPENAI_PRICES_JSON")
    source = PRICING_SOURCE
    rates = None
    if override:
        try:
            rates = json.loads(override)[model]
            if not isinstance(rates, dict) or not all(
                isinstance(v, (int, float))
                and not isinstance(v, bool)
                and math.isfinite(v)
                and v >= 0
                for v in rates.values()
            ):
                raise ValueError("invalid rates")
            source = "OPENAI_PRICES_JSON"
        except (ValueError, TypeError, KeyError):
            rates = None
    base = re.sub(r"-\d{4}-\d{2}-\d{2}$", "", model)
    if rates is None:
        if service_tier not in (None, "default", "standard", "auto"):
            return {
                "estimated_cost_usd": None,
                "cost_status": "unsupported_service_tier",
            }
        rates = PRICES.get(base)
    if rates is None:
        return {
            "estimated_cost_usd": None,
            "cost_status": "unknown_model_price",
        }
    rates = dict(rates)
    i, c, o, w = (
        metrics[k]
        for k in (
            "input_tokens",
            "cached_input_tokens",
            "output_tokens",
            "cache_write_tokens",
        )
    )
    if (
        source == PRICING_SOURCE
        and base == "gpt-6-luna"
        and isinstance(i, int)
        and i > 272000
    ):
        rates = {k: v * (1.5 if k == "output" else 2) for k, v in rates.items()}
    result = {
        "estimated_cost_usd": None,
        "cost_status": "missing_usage",
        "rates_usd_per_million": rates,
        "pricing_source": source,
    }
    if (
        not all(
            isinstance(n, int) and not isinstance(n, bool) and n >= 0
            for n in (i, c, o, w)
        )
        or c + w > i
    ):
        return result
    parts = {"input": i - c - w, "cached_input": c, "output": o}
    if w:
        d = metrics["cache_write_details"] or {}
        if not isinstance(d, dict):
            return {**result, "cost_status": "unknown_cache_write_ttl"}
        short, long = d.get("ttl_30m_tokens", 0), d.get("ttl_12h_tokens", 0)
        if (
            not all(isinstance(n, int) and n >= 0 for n in (short, long))
            or short + long != w
        ):
            return {**result, "cost_status": "unknown_cache_write_ttl"}
        parts.update(cache_write_30m=short, cache_write_12h=long)
    if any(k not in rates for k, n in parts.items() if n):
        return {**result, "cost_status": "incomplete_price"}
    cost = sum(
        Decimal(n) * Decimal(str(rates.get(k, 0))) for k, n in parts.items()
    ) / Decimal(1000000)
    return {
        **result,
        "estimated_cost_usd": float(cost),
        "cost_status": "estimated",
    }


@dataclass
class OpenAIAudit:
    """Store each attempt immediately; logs live outside the scorer's folders."""

    target: Any = field(default=None, repr=False)
    prefix: str = ""
    invocation_id: str = field(default_factory=lambda: uuid4().hex)
    context: dict = field(default_factory=dict)
    rows: list[dict] = field(default_factory=list, repr=False)
    write_errors: int = 0
    lock: Any = field(default_factory=Lock, repr=False)

    def bind(self, target, prefix: str, **context) -> None:
        self.target, self.prefix, self.context = target, prefix, context

    def record(
        self,
        *,
        body,
        data,
        attempt,
        request_id,
        started_at,
        elapsed_ms,
        status,
        response=None,
        http_status=None,
    ):
        if self.target is None:
            return
        response = response if isinstance(response, dict) else {}
        metrics = token_metrics(response)
        model = response.get("model")
        model = model if isinstance(model, str) and model else body["model"]
        cost = estimate_cost(model, metrics, response.get("service_tier"))
        row = {
            **self.context,
            "invocation_id": self.invocation_id,
            "request_id": request_id,
            "attempt": attempt,
            "started_at": started_at,
            "elapsed_ms": elapsed_ms,
            "status": status,
            "http_status": http_status,
            "requested_model": body["model"],
            "response_model": response.get("model"),
            "response_id": response.get("id"),
            "service_tier": response.get("service_tier"),
            "source_url": data.get("url"),
            "property": data.get("property", self.context.get("property")),
            "usage": response.get("usage"),
            **metrics,
            **cost,
        }
        key = f"{self.prefix}/calls/{request_id}-{attempt}.json"
        with self.lock:
            self.rows.append(row)
            try:
                self.target.put_json(
                    key, {**row, "request": body, "response": response or None}
                )
            except Exception:
                self.write_errors += 1
                logger.exception("Could not save OpenAI call audit %s", key)
        logger.info(
            "OPENAI %s attempt=%s input=%s cached=%s output=%s cost_usd=%s latency_ms=%s",
            status,
            attempt,
            metrics["input_tokens"],
            metrics["cached_input_tokens"],
            metrics["output_tokens"],
            cost["estimated_cost_usd"],
            elapsed_ms,
        )

    def finish(self) -> dict:
        if self.target is None:
            return {}
        rows = self.rows
        known = [r for r in rows if r["estimated_cost_usd"] is not None]
        subtotal = float(
            sum(
                (Decimal(str(r["estimated_cost_usd"])) for r in known),
                Decimal(0),
            )
        )
        summary = {
            **self.context,
            "invocation_id": self.invocation_id,
            "calls": len(rows),
            "responses_received": sum(
                r["status"] == "response_received" for r in rows
            ),
            "calls_with_usage": sum(
                r["input_tokens"] is not None for r in rows
            ),
            "calls_with_estimated_cost": len(known),
            "calls_without_estimated_cost": len(rows) - len(known),
            "known_cost_subtotal_usd": subtotal,
            "estimated_total_cost_usd": subtotal
            if len(known) == len(rows)
            else None,
            "audit_write_errors": self.write_errors,
            "calls_without_usage": sum(r["input_tokens"] is None for r in rows),
            **{
                k: sum(r[k] for r in rows if isinstance(r[k], int))
                for k in (
                    "input_tokens",
                    "cached_input_tokens",
                    "output_tokens",
                    "reasoning_tokens",
                    "total_tokens",
                )
            },
        }
        key = f"{self.prefix}/summary-{self.invocation_id}.json"
        try:
            self.target.put_json(key, summary)
        except Exception:
            logger.exception("Could not save OpenAI summary %s", key)
            return {
                **summary,
                "summary_key": None,
                "audit_write_errors": self.write_errors + 1,
            }
        return {**summary, "summary_key": key}
