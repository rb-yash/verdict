from typing import Protocol, TypeVar, Type, Any
from dataclasses import dataclass

T = TypeVar("T")


@dataclass
class LLMResponse:
    model: str
    usage: dict[str, int]   # {"prompt_tokens": N, "completion_tokens": N, "total_tokens": N}
    content: str


@dataclass
class LLMConfig:
    model: str
    temperature: float = 0.0
    max_tokens: int = 2048
    response_format: dict[str, Any] | None = None


class LLMProvider(Protocol):
    async def complete(self, prompt: str, *, system_prompt: str | None = None,
                       model: str | None = None, temperature: float | None = None,
                       max_tokens: int | None = None,
                       response_format: dict[str, Any] | None = None) -> str: ...

    async def complete_json(self, prompt: str, response_type: Type[T], *,
                            system_prompt: str | None = None, model: str | None = None,
                            temperature: float | None = None,
                            max_tokens: int | None = None) -> T: ...

    def is_available(self) -> bool: ...
