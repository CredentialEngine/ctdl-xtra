from __future__ import annotations

import httpx2
import pytest

from implementations.openai_llm import OpenAIError, OpenAIReader, object_schema

SCHEMA = object_schema({"name": {"type": "string"}})


def test_structured_request_and_secret_is_not_repr(monkeypatch):
    def respond(url, *, json, headers, timeout, follow_redirects):
        assert url == "https://api.openai.com/v1/chat/completions"
        assert headers["Authorization"] == "Bearer test-secret"
        assert timeout == 12
        assert follow_redirects is False
        body = json
        assert body["model"] == "test-model"
        assert body["response_format"]["json_schema"]["strict"] is True
        return httpx2.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": '{"name":"Math"}'},
                    }
                ]
            },
        )

    monkeypatch.setattr(httpx2, "post", respond)
    reader = OpenAIReader("test-secret", "test-model", 12)
    assert "test-secret" not in repr(reader)
    assert reader.complete("read name", {"content": "Math"}, SCHEMA) == {
        "name": "Math"
    }


def test_invalid_response_is_an_error(monkeypatch):
    monkeypatch.setattr(
        httpx2,
        "post",
        lambda *a, **k: httpx2.Response(
            200,
            content=b'{"choices":[{"finish_reason":"stop","message":{"content":"{}"}}]}',
        ),
    )
    with pytest.raises(OpenAIError, match="invalid structured data"):
        OpenAIReader("secret").complete("task", {}, SCHEMA)


def test_authentication_failure_never_exposes_key(monkeypatch):
    def fail(*args, **kwargs):
        return httpx2.Response(401, text="secret")

    monkeypatch.setattr(httpx2, "post", fail)
    with pytest.raises(OpenAIError, match="^OpenAI HTTP 401$"):
        OpenAIReader("secret").complete("task", {}, SCHEMA)


def test_retries_rate_limit(monkeypatch):
    calls = []

    def respond(*args, **kwargs):
        calls.append(1)
        if len(calls) < 3:
            return httpx2.Response(429)
        return httpx2.Response(
            200,
            content=b'{"choices":[{"finish_reason":"stop","message":{"content":"{\\"name\\":\\"Math\\"}"}}]}',
        )

    monkeypatch.setattr(httpx2, "post", respond)
    monkeypatch.setattr("implementations.openai_llm.time.sleep", lambda _: None)
    assert OpenAIReader("secret").complete("task", {}, SCHEMA)["name"] == "Math"
    assert len(calls) == 3


def test_image_request_uses_data_url_and_structured_response(monkeypatch):
    import base64

    image = b"\x89PNG\r\n\x1a\nexample"

    def respond(url, *, json, headers, timeout, follow_redirects):
        user = json["messages"][1]["content"]
        assert user[0]["type"] == "text"
        assert (
            user[1]["image_url"]["url"]
            == "data:image/png;base64," + base64.b64encode(image).decode()
        )
        return httpx2.Response(
            200,
            content=b'{"choices":[{"finish_reason":"stop","message":{"content":"{\\"name\\":\\"Math\\"}"}}]}',
        )

    monkeypatch.setattr(httpx2, "post", respond)
    assert OpenAIReader("secret").complete("task", {}, SCHEMA, image=image) == {
        "name": "Math"
    }
    with pytest.raises(OpenAIError, match="PNG"):
        OpenAIReader("secret").complete("task", {}, SCHEMA, image=b"not a PNG")


def test_timeout_is_retried_without_exposing_the_error(monkeypatch):
    calls = []

    def fail(*args, **kwargs):
        calls.append(1)
        raise httpx2.ReadTimeout("secret")

    monkeypatch.setattr(httpx2, "post", fail)
    monkeypatch.setattr("implementations.openai_llm.time.sleep", lambda _: None)
    with pytest.raises(
        OpenAIError, match="^OpenAI connection or timeout failure$"
    ):
        OpenAIReader("secret").complete("task", {}, SCHEMA)
    assert len(calls) == 3


def test_api_redirect_is_not_followed(monkeypatch):
    calls = []

    def redirect(transport, request):
        calls.append(str(request.url))
        assert request.method == "POST"
        return httpx2.Response(
            307, headers={"Location": "https://example.invalid/redirect"}
        )

    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", redirect)
    with pytest.raises(OpenAIError, match="^OpenAI HTTP 307$"):
        OpenAIReader("secret").complete("task", {}, SCHEMA)
    assert calls == ["https://api.openai.com/v1/chat/completions"]


def test_unreadable_json_is_an_error(monkeypatch):
    monkeypatch.setattr(
        httpx2,
        "post",
        lambda *a, **k: httpx2.Response(200, content=b"not JSON"),
    )
    with pytest.raises(OpenAIError, match="unreadable response"):
        OpenAIReader("secret").complete("task", {}, SCHEMA)


def test_audit_write_failure_does_not_discard_model_response(
    monkeypatch, caplog
):
    class FailingStore:
        def put_json(self, key, payload):
            raise OSError("audit storage unavailable")

    monkeypatch.setattr(
        httpx2,
        "post",
        lambda *a, **k: httpx2.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": '{"name":"Math"}'},
                    }
                ]
            },
        ),
    )
    reader = OpenAIReader("test-secret")
    reader.audit.bind(FailingStore(), "run/openai")
    assert reader.complete("Copy", {}, SCHEMA) == {"name": "Math"}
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
        lambda *a, **k: httpx2.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": '{"name":"Math"}'},
                    }
                ]
            },
        ),
    )
    reader = OpenAIReader("test-secret")
    monkeypatch.setattr(reader.audit, "record", fail)
    assert reader.complete("Copy", {}, SCHEMA) == {"name": "Math"}
    assert reader.audit.write_errors == 1
    assert any(record.exc_info for record in caplog.records)
