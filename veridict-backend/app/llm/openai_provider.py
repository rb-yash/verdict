import json
from typing import TypeVar, Type, Any

from openai import AsyncOpenAI

from app.llm.exceptions import LLMResponseParseError

T = TypeVar("T")


class OpenAIProvider:
    def __init__(self, api_key: str, default_model: str = "gpt-4o-mini"):
        self._client = AsyncOpenAI(api_key=api_key)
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
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        kwargs: dict[str, Any] = {
            "model": model or self._default_model,
            "messages": messages,
        }
        if temperature is not None:
            kwargs["temperature"] = temperature
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens
        if response_format is not None:
            kwargs["response_format"] = response_format

        response = await self._client.chat.completions.create(**kwargs)
        content = response.choices[0].message.content
        return content if content is not None else ""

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
                response_format={"type": "json_object"},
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
