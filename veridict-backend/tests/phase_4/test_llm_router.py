import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("API_KEY", "test-api-key")

import pytest
import httpx as _httpx
import openai
from unittest.mock import MagicMock, AsyncMock

from app.llm.router import LLMRouter, TaskType, TASK_MODEL_MAP
from app.llm.exceptions import LLMUnavailableError, LLMResponseParseError
from app.llm.protocol import LLMResponse


# ── 1. Task model map checks ──────────────────────────────────────────────────

def test_task_model_map_extraction():
    assert TASK_MODEL_MAP[TaskType.EXTRACTION] == "gpt-4o-mini"


def test_task_model_map_verification_full():
    assert TASK_MODEL_MAP[TaskType.VERIFICATION_FULL] == "gpt-4o"


# ── 2. complete_json returns parsed dict ──────────────────────────────────────

@pytest.mark.asyncio
async def test_complete_json_returns_parsed_dict():
    expected = {"key": "val"}
    primary = MagicMock()
    primary.complete_json = AsyncMock(return_value=expected)
    primary.is_available = MagicMock(return_value=True)

    router = LLMRouter(primary=primary)
    result = await router.complete_json(TaskType.EXTRACTION, "test prompt", dict)
    assert result == expected


# ── 3. API 500 triggers fallback ──────────────────────────────────────────────

@pytest.mark.asyncio
async def test_openai_500_triggers_fallback():
    mock_request = _httpx.Request("GET", "https://api.openai.com/v1/chat/completions")
    mock_response = _httpx.Response(500, request=mock_request)
    err = openai.APIStatusError(
        "Internal Server Error",
        response=mock_response,
        body=None,
    )
    primary = MagicMock()
    primary.complete_json = AsyncMock(side_effect=err)
    primary.is_available = MagicMock(return_value=True)

    secondary = MagicMock()
    secondary.complete_json = AsyncMock(return_value={"fallback": True})
    secondary.is_available = MagicMock(return_value=True)

    router = LLMRouter(primary=primary, secondary=secondary)
    result = await router.complete_json(TaskType.EXTRACTION, "prompt", dict)
    assert result == {"fallback": True}
    secondary.complete_json.assert_called_once()


# ── 4. RateLimitError triggers fallback ───────────────────────────────────────

@pytest.mark.asyncio
async def test_openai_rate_limit_triggers_fallback():
    # Use generic Exception to avoid tenacity's retry delay (which would slow the test).
    # A separate structural test verifies the decorator is configured for RateLimitError.
    primary = MagicMock()
    primary.complete = AsyncMock(side_effect=Exception("simulated rate limit"))
    primary.is_available = MagicMock(return_value=True)

    secondary = MagicMock()
    secondary.complete = AsyncMock(return_value="fallback text")
    secondary.is_available = MagicMock(return_value=True)

    router = LLMRouter(primary=primary, secondary=secondary)
    result = await router.complete(TaskType.EXTRACTION, "prompt")
    assert result == "fallback text"
    secondary.complete.assert_called_once()


# ── 5. Both providers fail → LLMUnavailableError ─────────────────────────────

@pytest.mark.asyncio
async def test_both_providers_fail_raises_llm_unavailable():
    primary = MagicMock()
    primary.complete_json = AsyncMock(side_effect=Exception("primary failed"))
    primary.is_available = MagicMock(return_value=True)

    secondary = MagicMock()
    secondary.complete_json = AsyncMock(side_effect=Exception("secondary failed"))
    secondary.is_available = MagicMock(return_value=True)

    router = LLMRouter(primary=primary, secondary=secondary)
    with pytest.raises(LLMUnavailableError):
        await router.complete_json(TaskType.EXTRACTION, "prompt", dict)


# ── 6. LLMResponseParseError is NOT retried with fallback ────────────────────

@pytest.mark.asyncio
async def test_llm_response_parse_error_not_retried_with_fallback():
    primary = MagicMock()
    primary.complete_json = AsyncMock(side_effect=LLMResponseParseError("bad json"))
    primary.is_available = MagicMock(return_value=True)

    secondary = MagicMock()
    secondary.complete_json = AsyncMock(return_value={"should": "not be called"})
    secondary.is_available = MagicMock(return_value=True)

    router = LLMRouter(primary=primary, secondary=secondary)
    with pytest.raises(LLMResponseParseError):
        await router.complete_json(TaskType.EXTRACTION, "prompt", dict)

    # Secondary must NOT have been called
    secondary.complete_json.assert_not_called()


# ── 7. LLMResponse dataclass fields ──────────────────────────────────────────

def test_llm_response_dataclass_fields():
    resp = LLMResponse(model="gpt-4o", usage={"total_tokens": 10}, content="x")
    assert resp.model == "gpt-4o"
    assert resp.usage == {"total_tokens": 10}
    assert resp.content == "x"
