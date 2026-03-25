import json
from typing import TypeVar, Type, Any

from anthropic import AsyncAnthropic

from app.llm.exceptions import LLMResponseParseError

T = TypeVar("T")


class AnthropicProvider:
    def __init__(self, api_key: str, default_model: str = "claude-opus-4-5"):
        self._client = AsyncAnthropic(api_key=api_key)
        self._default_model = default_model

    async def complete(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        kwargs: dict[str, Any] = {
            "model": model or self._default_model,
            "max_tokens": max_tokens or 2048,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system_prompt:
            kwargs["system"] = system_prompt
        if temperature is not None:
            kwargs["temperature"] = temperature

        response = await self._client.messages.create(**kwargs)
        return response.content[0].text

    async def complete_json(
        self,
        prompt: str,
        response_type: Type[T],
        *,
        system_prompt: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> T:
        try:
            raw = await self.complete(
                prompt,
                system_prompt=system_prompt,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            parsed = json.loads(raw)
            if hasattr(response_type, "model_validate"):
                return response_type.model_validate(parsed)
            return parsed
        except (json.JSONDecodeError, ValueError, Exception) as exc:
            if isinstance(exc, (json.JSONDecodeError, ValueError)):
                raise LLMResponseParseError(f"Failed to parse LLM response: {exc}") from exc
            raise

    def is_available(self) -> bool:
        return bool(self._client.api_key)
