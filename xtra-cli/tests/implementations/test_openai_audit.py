from __future__ import annotations

import json

import httpx2
import pytest

from common.object_store import open_store
from implementations.openai_audit import estimate_cost, token_metrics
from implementations.openai_llm import OpenAIError, OpenAIReader, object_schema


def test_pricing_cache_and_reasoning_not_double_counted(monkeypatch):
    monkeypatch.delenv("OPENAI_PRICES_JSON", raising=False)
    metrics = token_metrics(
        {
            "usage": {
                "prompt_tokens": 1000,
                "completion_tokens": 200,
                "total_tokens": 1200,
                "prompt_tokens_details": {"cached_tokens": 200},
                "completion_tokens_details": {"reasoning_tokens": 100},
            }
        }
    )
    assert (
        estimate_cost("gpt-6-luna", metrics)["estimated_cost_usd"] == 0.000182
    )
    assert estimate_cost("unknown", metrics)["estimated_cost_usd"] is None
    assert (
        estimate_cost("gpt-6-luna", token_metrics({}))["estimated_cost_usd"]
        is None
    )
    monkeypatch.setenv(
        "OPENAI_PRICES_JSON",
        '{"unknown":{"input":2,"cached_input":1,"output":4}}',
    )
    assert estimate_cost("unknown", metrics)["estimated_cost_usd"] == 0.0026


def test_logs_every_attempt_and_keeps_actual_body_and_response(
    tmp_path, monkeypatch
):
    monkeypatch.delenv("OPENAI_PRICES_JSON", raising=False)
    received = []
    response = {
        "id": "chatcmpl-1",
        "model": "gpt-6-luna",
        "usage": {
            "prompt_tokens": 1000,
            "completion_tokens": 200,
            "total_tokens": 1200,
            "prompt_tokens_details": {"cached_tokens": 200},
        },
        "choices": [
            {
                "finish_reason": "stop",
                "message": {"content": '{"value":"Wrong on purpose"}'},
            }
        ],
    }

    def send(url, *, json, **kwargs):
        received.append(json)
        if len(received) == 1:
            return httpx2.Response(429)
        return httpx2.Response(200, json=response)

    monkeypatch.setattr(httpx2, "post", send)
    monkeypatch.setattr("implementations.openai_llm.time.sleep", lambda _: None)
    reader = OpenAIReader("test-secret", "gpt-6-luna")
    store = open_store(str(tmp_path))
    reader.audit.bind(store, "run/openai", property="ceterms:description")
    data = {
        "url": "https://example.edu/course",
        "saved_markdown": "# Writing\nOriginal wording.",
    }
    assert reader.complete(
        "Read verbatim", data, object_schema({"value": {"type": "string"}})
    ) == {"value": "Wrong on purpose"}
    rows = [store.get_json(k) for k in store.list_keys("run/openai/calls")]
    assert len(rows) == 2
    assert [row["attempt"] for row in rows] == [1, 2]
    assert (
        rows[0]["http_status"] == 429 and rows[0]["estimated_cost_usd"] is None
    )
    assert rows[1]["request"] == received[1] and rows[1]["response"] == response
    assert rows[1]["source_url"] == data["url"]
    assert "test-secret" not in json.dumps(rows)
    summary = reader.audit.finish()
    assert summary["calls"] == 2 and summary["calls_with_usage"] == 1
    assert summary["known_cost_subtotal_usd"] == 0.000182
    assert summary["estimated_total_cost_usd"] is None
    assert store.exists(summary["summary_key"])


def test_invalid_response_still_logged(tmp_path, monkeypatch):
    monkeypatch.setattr(
        httpx2,
        "post",
        lambda *a, **k: httpx2.Response(
            200,
            content=b'{"usage":{"prompt_tokens":10,"completion_tokens":5},"choices":[]}',
        ),
    )
    reader = OpenAIReader("secret", "gpt-6-luna")
    store = open_store(str(tmp_path))
    reader.audit.bind(store, "run/openai")
    with pytest.raises(OpenAIError):
        reader.complete("task", {}, object_schema({}))
    summary = reader.audit.finish()
    assert summary["calls"] == 1 and summary["output_tokens"] == 5
