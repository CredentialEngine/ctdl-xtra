from __future__ import annotations

import base64
import json

import httpx2
import pytest

from implementations.claude_llm import (
    SYSTEM_PROMPT,
    ClaudeError,
    ClaudeReader,
    object_schema,
)

SCHEMA = object_schema({"value": {"type": ["string", "null"]}})


def response(value, *, reason="end_turn"):
    return httpx2.Response(
        200,
        json={
            "stop_reason": reason,
            "content": [{"type": "text", "text": json.dumps(value)}],
        },
    )


@pytest.mark.parametrize("value", ["three", None])
def test_structured_request_preserves_value(monkeypatch, value):
    def send(url, *, json, headers, timeout, follow_redirects):
        assert url == "https://api.anthropic.com/v1/messages"
        assert headers["x-api-key"] == "fake-key"
        assert headers["anthropic-version"] == "2023-06-01"
        assert timeout == 12
        assert not follow_redirects
        assert json["model"] == "test-model"
        assert json["system"] == SYSTEM_PROMPT + "Copy exactly."
        assert json["messages"] == [
            {"role": "user", "content": '{"content": "three"}'}
        ]
        assert json["output_config"]["format"]["schema"] == object_schema(
            {"value": {"anyOf": [{"type": "string"}, {"type": "null"}]}}
        )
        return response({"value": value})

    monkeypatch.setattr(httpx2, "post", send)
    reader = ClaudeReader("fake-key", "test-model", 12)
    assert "fake-key" not in repr(reader)
    assert reader.complete("Copy exactly.", {"content": "three"}, SCHEMA) == {
        "value": value
    }
    assert SCHEMA["properties"]["value"] == {"type": ["string", "null"]}


def test_png_request(monkeypatch):
    png = b"\x89PNG\r\n\x1a\nexample"

    def send(url, **kwargs):
        user = kwargs["json"]["messages"][0]["content"]
        assert user[0]["type"] == "text"
        assert user[1] == {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/png",
                "data": base64.b64encode(png).decode(),
            },
        }
        return response({"value": "three"})

    monkeypatch.setattr(httpx2, "post", send)
    reader = ClaudeReader("fake-key")
    assert reader.complete("Copy", {}, SCHEMA, image=png)["value"] == "three"
    with pytest.raises(ClaudeError, match="PNG"):
        reader.complete("Copy", {}, SCHEMA, image=b"invalid")


@pytest.mark.parametrize("reason", ["refusal", "max_tokens"])
def test_refused_or_unfinished_response_is_an_error(monkeypatch, reason):
    monkeypatch.setattr(
        httpx2,
        "post",
        lambda *a, **k: response({"value": "three"}, reason=reason),
    )
    with pytest.raises(ClaudeError, match="refused or did not finish"):
        ClaudeReader("fake-key").complete("Copy", {}, SCHEMA)


def test_invalid_shape_is_an_error(monkeypatch):
    monkeypatch.setattr(httpx2, "post", lambda *a, **k: response({"value": 3}))
    with pytest.raises(ClaudeError, match="invalid structured data"):
        ClaudeReader("fake-key").complete("Copy", {}, SCHEMA)


def test_retries_overload_and_records_attempts(monkeypatch, tmp_path):
    from common.object_store import open_store

    replies = iter([httpx2.Response(529), response({"value": "three"})])
    monkeypatch.setattr(httpx2, "post", lambda *a, **k: next(replies))
    monkeypatch.setattr("implementations.claude_llm.time.sleep", lambda _: None)
    reader = ClaudeReader("fake-key")
    store = open_store(str(tmp_path))
    reader.audit.bind(store, "run/claude")
    assert reader.complete("Copy", {}, SCHEMA)["value"] == "three"
    rows = [store.get_json(key) for key in store.list_keys("run/claude/calls")]
    assert {row["http_status"] for row in rows} == {529, 200}
    assert "fake-key" not in json.dumps(rows)
    assert reader.audit.finish()["calls"] == 2


def test_authentication_failure_does_not_expose_api_key(monkeypatch):
    monkeypatch.setattr(
        httpx2, "post", lambda *a, **k: httpx2.Response(401, text="fake-key")
    )
    with pytest.raises(ClaudeError, match="^Claude HTTP 401$"):
        ClaudeReader("fake-key").complete("Copy", {}, SCHEMA)


def test_audit_write_failure_does_not_discard_model_response(
    monkeypatch, caplog
):
    class FailingStore:
        def put_json(self, key, payload):
            raise OSError("audit storage unavailable")

    monkeypatch.setattr(
        httpx2,
        "post",
        lambda *a, **k: response({"value": "three"}),
    )
    reader = ClaudeReader("test-secret")
    reader.audit.bind(FailingStore(), "run/claude")
    assert reader.complete("Copy", {}, SCHEMA) == {"value": "three"}
    summary = reader.audit.finish()
    assert summary["calls"] == 1
    assert summary["audit_write_errors"] == 2
    assert summary["summary_key"] is None
    assert len([record for record in caplog.records if record.exc_info]) == 2


def test_audit_record_failure_does_not_discard_model_response(
    monkeypatch, caplog
):
    def fail(**kwargs):
        raise RuntimeError("audit calculation failed")

    monkeypatch.setattr(
        httpx2,
        "post",
        lambda *a, **k: response({"value": "three"}),
    )
    reader = ClaudeReader("test-secret")
    monkeypatch.setattr(reader.audit, "record", fail)
    assert reader.complete("Copy", {}, SCHEMA) == {"value": "three"}
    assert reader.audit.write_errors == 1
    assert any(record.exc_info for record in caplog.records)
