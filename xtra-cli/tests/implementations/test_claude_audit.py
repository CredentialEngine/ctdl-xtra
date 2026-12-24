from implementations.claude_audit import estimate_cost, token_metrics
from implementations.claude_llm import DEFAULT_MODEL


def test_cache_inputs_and_cost_are_counted_once():
    metrics = token_metrics(
        {
            "usage": {
                "input_tokens": 100,
                "cache_read_input_tokens": 200,
                "cache_creation_input_tokens": 300,
                "cache_creation": {
                    "ephemeral_5m_input_tokens": 100,
                    "ephemeral_1h_input_tokens": 200,
                },
                "output_tokens": 40,
            }
        }
    )
    assert metrics["input_tokens"] == 600
    assert metrics["cached_input_tokens"] == 200
    assert metrics["total_tokens"] == 640
    assert metrics["reasoning_tokens"] is None
    assert (
        estimate_cost(DEFAULT_MODEL, metrics)["estimated_cost_usd"] == 0.000845
    )


def test_unknown_or_incomplete_pricing_is_not_free():
    metrics = token_metrics(
        {"usage": {"input_tokens": 100, "output_tokens": 20}}
    )
    assert estimate_cost("unknown", metrics)["estimated_cost_usd"] is None
    assert (
        estimate_cost(DEFAULT_MODEL, token_metrics({}))["estimated_cost_usd"]
        is None
    )
    assert (
        estimate_cost(DEFAULT_MODEL, metrics, "priority")["estimated_cost_usd"]
        is None
    )
    metrics = token_metrics(
        {
            "usage": {
                "input_tokens": 100,
                "output_tokens": 20,
                "cache_creation_input_tokens": 20,
            }
        }
    )
    assert (
        estimate_cost(DEFAULT_MODEL, metrics)["cost_status"]
        == "unknown_cache_write_ttl"
    )
