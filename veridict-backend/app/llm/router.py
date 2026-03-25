from enum import Enum
from typing import TypeVar, Type
import openai
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.llm.protocol import LLMProvider, T
from app.llm.exceptions import LLMUnavailableError, LLMResponseParseError


class TaskType(Enum):
    EXTRACTION = "extraction"
    VERIFICATION_TRIAGE = "verification_triage"
    VERIFICATION_FULL = "verification_full"
    SUMMARY = "summary"
    QUERY_GEN = "query_gen"


TASK_MODEL_MAP: dict[TaskType, str] = {
    TaskType.EXTRACTION: "gpt-4o-mini",
    TaskType.VERIFICATION_TRIAGE: "gpt-4o-mini",
    TaskType.VERIFICATION_FULL: "gpt-4o",
    TaskType.SUMMARY: "gpt-4o-mini",
    TaskType.QUERY_GEN: "gpt-4o-mini",
}


class LLMRouter:
    def __init__(self, primary: LLMProvider, secondary: LLMProvider | None = None):
        self._primary = primary
        self._secondary = secondary

    async def complete(self, task: TaskType, prompt: str, **kwargs) -> str:
        model = TASK_MODEL_MAP[task]
        try:
            return await self._call_with_retry(self._primary, "complete", prompt, model=model, **kwargs)
        except Exception:
            if self._secondary and self._secondary.is_available():
                return await self._secondary.complete(prompt, **kwargs)
            raise LLMUnavailableError(f"All LLM providers failed for task {task}")

    async def complete_json(self, task: TaskType, prompt: str, response_type: Type[T], **kwargs) -> T:
        model = TASK_MODEL_MAP[task]
        try:
            return await self._call_with_retry_json(self._primary, prompt, response_type, model=model, **kwargs)
        except LLMResponseParseError:
            raise   # Parse errors are not retried with fallback — bad output is bad output
        except Exception:
            if self._secondary and self._secondary.is_available():
                try:
                    return await self._secondary.complete_json(prompt, response_type, **kwargs)
                except Exception:
                    pass
            raise LLMUnavailableError(f"All LLM providers failed for task {task}")

    # ======================== Private helper methods ========================

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        retry=retry_if_exception_type((openai.RateLimitError, openai.APITimeoutError, openai.APIConnectionError)),
        reraise=True,
    )
    async def _call_with_retry(self, provider: LLMProvider, method: str, *args, **kwargs) -> str:
        return await getattr(provider, method)(*args, **kwargs)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        retry=retry_if_exception_type((openai.RateLimitError, openai.APITimeoutError, openai.APIConnectionError)),
        reraise=True,
    )
    async def _call_with_retry_json(self, provider: LLMProvider, prompt: str, response_type: Type[T], **kwargs) -> T:
        return await provider.complete_json(prompt, response_type, **kwargs)
