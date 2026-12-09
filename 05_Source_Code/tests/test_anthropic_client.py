"""Anthropic client tests with an injected fake SDK (no network, no install)."""

from __future__ import annotations

from types import SimpleNamespace as NS

from acdss.llm.anthropic_client import AnthropicClient, strict_schema
from acdss.llm.base import LLMMessage

MSG = [LLMMessage(role="user", content="hi")]


def _client(text: str, stop: str = "end_turn", effort: str = "") -> tuple[AnthropicClient, list]:
    seen: list[dict] = []

    def create(**kw):
        seen.append(kw)
        return NS(content=[NS(type="thinking", thinking=""), NS(type="text", text=text)],
                  model="claude-test", stop_reason=stop,
                  usage=NS(input_tokens=12, output_tokens=34))

    c = AnthropicClient(model="claude-test", api_key="k", reasoning_effort=effort)
    c._client = NS(messages=NS(create=create))
    return c, seen


def test_complete_shapes_request_and_meters_usage() -> None:
    c, seen = _client("hello", effort="low")
    r = c.complete(MSG, system="sys", max_tokens=300)
    assert r.text == "hello" and (r.input_tokens, r.output_tokens) == (12, 34)
    sent = seen[0]
    assert sent["system"] == "sys" and sent["max_tokens"] == 300
    assert sent["output_config"] == {"effort": "low"}
    assert "temperature" not in sent and "thinking" not in sent
    assert c.last_usage == {"input_tokens": 12, "output_tokens": 34}


def test_complete_json_sends_strict_schema_and_parses() -> None:
    c, seen = _client('{"p": 0.4}')
    schema = {"type": "object", "properties": {
        "p": {"type": "number", "minimum": 0, "maximum": 1},
        "items": {"type": "array", "items": {"type": "object", "properties": {
            "x": {"type": "string", "maxLength": 9}}}}}}
    assert c.complete_json(MSG, schema=schema) == {"p": 0.4}
    fmt = seen[0]["output_config"]["format"]
    assert fmt["type"] == "json_schema"
    sent = fmt["schema"]
    assert sent["additionalProperties"] is False
    assert "minimum" not in sent["properties"]["p"]
    inner = sent["properties"]["items"]["items"]
    assert inner["additionalProperties"] is False and "maxLength" not in inner["properties"]["x"]
    assert "effort" not in seen[0]["output_config"]  # no effort unless configured


def test_refusal_and_truncation_surface_as_unparsed() -> None:
    for stop in ("refusal", "max_tokens"):
        c, _ = _client('{"p": 0.4}', stop=stop)
        out = c.complete_json(MSG, schema={"type": "object"})
        assert "_unparsed" in out and out["_stop_reason"] == stop


def test_strict_schema_leaves_input_untouched() -> None:
    schema = {"type": "object", "properties": {"p": {"type": "number", "minimum": 0}}}
    strict_schema(schema)
    assert schema["properties"]["p"]["minimum"] == 0 and "additionalProperties" not in schema
