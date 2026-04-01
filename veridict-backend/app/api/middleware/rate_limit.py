import time
from collections import defaultdict
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class RateLimitMiddleware(BaseHTTPMiddleware):
    """60 requests per minute per API key (in-memory, resets on restart)."""

    def __init__(self, app, requests_per_minute: int = 60):
        super().__init__(app)
        self._rpm = requests_per_minute
        self._windows: dict[str, list[float]] = defaultdict(list)

    async def dispatch(self, request: Request, call_next):
        api_key = request.headers.get("x-api-key", "anonymous")
        now = time.time()

        # Nuclear cleanup if too many keys accumulate
        if len(self._windows) > 1000:
            self._windows.clear()

        window = self._windows[api_key]

        # Drop timestamps older than 60s
        self._windows[api_key] = [t for t in window if now - t < 60]

        if not self._windows[api_key]:
            del self._windows[api_key]
            self._windows[api_key] = [now]
            return await call_next(request)

        if len(self._windows[api_key]) >= self._rpm:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Max 60 requests/minute."},
            )

        self._windows[api_key].append(now)
        return await call_next(request)
