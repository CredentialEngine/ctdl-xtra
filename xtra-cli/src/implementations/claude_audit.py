"""Claude token metrics and standard synchronous API cost estimates."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from decimal import Decimal
from threading import Lock
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)

PRICING_SOURCE = "https://platform.claude.com/docs/en/about-claude/pricing"
# USD per million tokens: input, output, cache read, 5-minute and 1-hour writes.
PRICES = {
    "claude-haiku-4-5-20251001": (1, 5, 0.1, 1.25, 2),
    "claude-haiku-4-5": (1, 5, 0.1, 1.25, 2),
    "claude-sonnet-4-6": (3, 15, 0.3, 3.75, 6),
    "claude-sonnet-4-5-20250929": (3, 15, 0.3, 3.75, 6),
    "claude-opus-4-5-20251101": (5, 25, 0.5, 6.25, 10),
}


def valid_tokens(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def token_metrics(response: dict) -> dict:
    usage = response.get("usage")
    usage = usage if isinstance(usage, dict) else {}
    fresh = usage.get("input_tokens")
    output = usage.get("output_tokens")
    cached = usage.get("cache_read_input_tokens", 0)
    written = usage.get("cache_creation_input_tokens", 0)
    total_input = (
        fresh + cached + written
        if all(valid_tokens(n) for n in (fresh, cached, written))
        else None
    )
    return {
        "input_tokens": total_input,
        "cached_input_tokens": cached if total_input is not None else None,
        "output_tokens": output,
        "reasoning_tokens": None,
        "total_tokens": total_input + output
        if total_input is not None and valid_tokens(output)
        else None,
        "cache_write_tokens": written,
        "cache_write_details": usage.get("cache_creation"),
    }


def estimate_cost(model, metrics, service_tier=None):
    result = {"estimated_cost_usd": None}
    if service_tier not in (None, "standard"):
        return {**result, "cost_status": "unsupported_service_tier"}
    if model not in PRICES:
        return {**result, "cost_status": "unknown_model_price"}
    rates = dict(
        zip(
            (
                "input",
                "output",
                "cached_input",
                "cache_write_5m",
                "cache_write_1h",
            ),
            PRICES[model],
            strict=True,
        )
    )
    result.update(rates_usd_per_million=rates, pricing_source=PRICING_SOURCE)
    i, c, o, w = (
        metrics[k]
        for k in (
            "input_tokens",
            "cached_input_tokens",
            "output_tokens",
            "cache_write_tokens",
        )
    )
    if not all(valid_tokens(n) for n in (i, c, o, w)) or c + w > i:
        return {**result, "cost_status": "missing_usage"}
    parts = {"input": i - c - w, "cached_input": c, "output": o}
    if w:
        details = metrics["cache_write_details"]
        if not isinstance(details, dict):
            return {**result, "cost_status": "unknown_cache_write_ttl"}
        short = details.get("ephemeral_5m_input_tokens", 0)
        long = details.get("ephemeral_1h_input_tokens", 0)
        if not all(valid_tokens(n) for n in (short, long)) or short + long != w:
            return {**result, "cost_status": "unknown_cache_write_ttl"}
        parts.update(cache_write_5m=short, cache_write_1h=long)
    cost = sum(
        Decimal(n) * Decimal(str(rates[k])) for k, n in parts.items()
    ) / Decimal(1000000)
    return {
        **result,
        "cost_status": "estimated",
        "estimated_cost_usd": float(cost),
    }


@dataclass
class ClaudeAudit:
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
        usage = response.get("usage")
        service_tier = (
            usage.get("service_tier") if isinstance(usage, dict) else None
        )
        cost = estimate_cost(model, metrics, service_tier)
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
            "service_tier": service_tier,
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
                logger.exception("Could not save Claude call audit %s", key)
        logger.info(
            "CLAUDE %s attempt=%s input=%s cached=%s output=%s cost_usd=%s latency_ms=%s",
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
            logger.exception("Could not save Claude summary %s", key)
            return {
                **summary,
                "summary_key": None,
                "audit_write_errors": self.write_errors + 1,
            }
        return {**summary, "summary_key": key}
