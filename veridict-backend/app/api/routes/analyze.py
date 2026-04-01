import asyncio
import json
import time
import uuid
from dataclasses import dataclass
from typing import Any

from fastapi import APIRouter, HTTPException, Header, Depends
from fastapi.responses import StreamingResponse

from app.schemas.api import AnalysisRequest
from app.config import settings
from app.pipeline.runner import run_analysis

router = APIRouter()

# In-memory event store for replay (keyed by analysis_id → list of SSEEvent dicts)
# Phase 7 uses in-memory; Phase 8 would wire to real Redis
MAX_STORE_ENTRIES = 100
STORE_TTL_SECONDS = 600  # 10 minutes
_TTL_SECONDS = STORE_TTL_SECONDS  # alias kept for existing test imports

_event_store: dict[str, tuple[list[dict], float]] = {}
_analysis_results: dict[str, tuple[dict, float]] = {}


def _cleanup_stale_entries() -> None:
    now = time.time()
    stale_ids = [k for k, (_, ts) in _event_store.items() if now - ts > STORE_TTL_SECONDS]
    for k in stale_ids:
        _event_store.pop(k, None)
        _analysis_results.pop(k, None)
    # Cap total entries
    if len(_event_store) > MAX_STORE_ENTRIES:
        sorted_entries = sorted(_event_store.items(), key=lambda x: x[1][1])
        for k, _ in sorted_entries[:len(_event_store) - MAX_STORE_ENTRIES]:
            _event_store.pop(k, None)
            _analysis_results.pop(k, None)


@dataclass
class _SSEEvent:
    id: int
    event: str
    data: dict[str, Any]


def _require_api_key(x_api_key: str = Header(None)) -> str:
    if x_api_key != settings.api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")
    return x_api_key


def _format_sse(event: _SSEEvent) -> str:
    lines = [f"id: {event.id}", f"event: {event.event}", f"data: {json.dumps(event.data)}"]
    return "\n".join(lines) + "\n\n"


def _resolve_openai_key(x_openai_key: str = Header(None)) -> str:
    """User's OpenAI key from header, falling back to server .env."""
    key = x_openai_key or settings.openai_api_key
    if not key:
        raise HTTPException(status_code=400, detail="No OpenAI API key provided. Set it in the extension settings.")
    return key


@router.post("/api/v1/analyze")
async def analyze(
    request: AnalysisRequest,
    api_key: str = Depends(_require_api_key),
    openai_key: str = Depends(_resolve_openai_key),
):
    from app.llm.openai_provider import OpenAIProvider
    from app.llm.router import LLMRouter
    from openai import AsyncOpenAI

    _cleanup_stale_entries()

    analysis_id = str(uuid.uuid4())
    event_list: list[dict] = []
    now = time.time()
    _event_store[analysis_id] = (event_list, now)
    _analysis_results[analysis_id] = ({"status": "running"}, now)

    llm_provider = OpenAIProvider(api_key=openai_key)
    llm_router = LLMRouter(primary=llm_provider)
    openai_client = AsyncOpenAI(api_key=openai_key)

    async def stream():
        try:
            async for event in run_analysis(
                request, llm_router, openai_client, search_provider=None
            ):
                event_dict = {"id": event.id, "event": event.event, "data": event.data}
                event_list.append(event_dict)
                sse_event = _SSEEvent(id=event.id, event=event.event, data=event.data)
                yield _format_sse(sse_event)
                if event.event == "analysis.completed":
                    _analysis_results[analysis_id] = ({"status": "completed", "data": event.data}, time.time())
                elif event.event == "analysis.failed":
                    _analysis_results[analysis_id] = ({"status": "failed", "data": event.data}, time.time())
        except Exception as e:
            event_id = len(event_list) + 1
            err_data = {"code": "INTERNAL_ERROR", "message": str(e), "retryable": True}
            err_event = _SSEEvent(
                id=event_id,
                event="analysis.failed",
                data=err_data,
            )
            event_list.append({"id": err_event.id, "event": err_event.event, "data": err_event.data})
            _analysis_results[analysis_id] = ({"status": "failed", "data": err_data}, time.time())
            yield _format_sse(err_event)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.get("/api/v1/analysis/{analysis_id}/stream")
async def replay_stream(
    analysis_id: str,
    last_event_id: int = 0,
    api_key: str = Depends(_require_api_key),
):
    entry = _event_store.get(analysis_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    events, _ = entry

    # Replay events with id > last_event_id
    to_replay = [e for e in events if e["id"] > last_event_id]

    async def replay():
        for e in to_replay:
            evt = _SSEEvent(id=e["id"], event=e["event"], data=e["data"])
            yield _format_sse(evt)

    return StreamingResponse(
        replay(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )


@router.get("/api/v1/analysis/{analysis_id}")
async def get_analysis(
    analysis_id: str,
    api_key: str = Depends(_require_api_key),
):
    entry = _analysis_results.get(analysis_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    result, _ = entry
    return result
