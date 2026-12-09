"""Anthropic (Claude) implementation of :class:`~acdss.llm.base.LLMClient`.

Uses the official ``anthropic`` SDK (imported lazily so the rest of the system
runs without it). PhysioNet lists Anthropic Claude among the routes acceptable
for credentialed MIMIC data (physionet.org/news/post/gpt-responsible-use).

Evaluation-specific choices:
  * no sampling parameters — current models reject ``temperature``; determinism
    rests on the pinned model id, as with the other reasoning backends;
  * thinking is left at the model default (some current models cannot disable
    it); depth is set through ``output_config.effort`` from ``reasoning_effort``;
  * no server-side refusal fallback — a silent switch to another model would
    corrupt an evaluation, so a refusal surfaces as an unparsed result instead.
"""

from __future__ import annotations

import json
from typing import Any

from acdss.config import settings
from acdss.llm.base import LLMClient, LLMMessage, LLMResponse

_UNSUPPORTED = {"minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum",
                "multipleOf", "minLength", "maxLength", "minItems", "maxItems"}


def strict_schema(node: Any) -> Any:
    """Adapt a JSON Schema to structured-output rules: drop unsupported numeric /
    length constraints (enforced in code instead) and close every object."""
    if isinstance(node, list):
        return [strict_schema(n) for n in node]
    if not isinstance(node, dict):
        return node
    out = {k: strict_schema(v) for k, v in node.items() if k not in _UNSUPPORTED}
    if out.get("type") == "object" or "properties" in out:
        out["additionalProperties"] = False
    return out


class AnthropicClient(LLMClient):
    """Claude-backed client; the model id and key come from :mod:`acdss.config`."""

    def __init__(self, model: str | None = None, api_key: str | None = None,
                 reasoning_effort: str = "") -> None:
        self.model = model or settings.model_name
        self._api_key = api_key or settings.llm_api_key
        self.reasoning_effort = reasoning_effort
        self.last_usage: dict[str, int] = {}
        self._client: Any | None = None

    def _sdk(self) -> Any:
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic(api_key=self._api_key)
        return self._client

    def _create(self, messages: list[LLMMessage], system: str | None,
                max_tokens: int, output_config: dict[str, Any]) -> Any:
        kwargs: dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": [{"role": m.role, "content": m.content}
                         for m in messages if m.role != "system"],
        }
        if system:
            kwargs["system"] = system
        if self.reasoning_effort:
            output_config = {**output_config, "effort": self.reasoning_effort}
        if output_config:
            kwargs["output_config"] = output_config
        resp = self._sdk().messages.create(**kwargs)
        self.last_usage = {"input_tokens": resp.usage.input_tokens,
                           "output_tokens": resp.usage.output_tokens}
        return resp

    @staticmethod
    def _text(resp: Any) -> str:
        return next((b.text for b in resp.content if b.type == "text"), "")

    def complete(
        self,
        messages: list[LLMMessage],
        *,
        system: str | None = None,
        max_tokens: int | None = None,
        thinking: bool = True,
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        """Plain completion. ``thinking``/``tools`` are accepted for interface parity."""
        resp = self._create(messages, system, max_tokens or settings.llm_max_tokens, {})
        return LLMResponse(text=self._text(resp), model=resp.model,
                           stop_reason=resp.stop_reason,
                           input_tokens=resp.usage.input_tokens,
                           output_tokens=resp.usage.output_tokens)

    def complete_json(
        self,
        messages: list[LLMMessage],
        *,
        schema: dict[str, Any],
        system: str | None = None,
    ) -> dict[str, Any]:
        """Structured output via ``output_config.format``; a refusal or a
        truncated reply returns ``{"_unparsed": ...}`` like the other backends."""
        resp = self._create(messages, system, 16000,
                            {"format": {"type": "json_schema", "schema": strict_schema(schema)}})
        text = self._text(resp)
        if resp.stop_reason in ("refusal", "max_tokens"):
            return {"_unparsed": text, "_stop_reason": resp.stop_reason}
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            return {"_unparsed": text}
        return parsed if isinstance(parsed, dict) else {"value": parsed}
