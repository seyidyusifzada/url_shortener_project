"""Request logging, crash protection, rate limiting and body size limit."""

import math
import time
import uuid
from collections import deque
from collections.abc import Callable

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .errors import error_response, request_id_var
from .logs import logger

MAX_BODY_BYTES = 10_000
HEALTH_PATH = "/v1/health"


class RateLimiter:
    """Sliding window per client, held in memory (single process)."""

    def __init__(self, limit: int, window: int, clock: Callable[[], float] = time.monotonic):
        self.limit, self.window, self.clock = limit, window, clock
        self.hits: dict[str, deque[float]] = {}
        self.next_cleanup = 0.0

    def retry_after(self, client: str) -> int:
        """Record a request. Return 0 if allowed, else seconds to wait."""
        now = self.clock()
        if now >= self.next_cleanup:  # stop idle clients from using memory forever
            self.hits = {k: v for k, v in self.hits.items() if v and v[-1] > now - self.window}
            self.next_cleanup = now + self.window
        hits = self.hits.setdefault(client, deque())
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        if len(hits) >= self.limit:
            return max(1, math.ceil(hits[0] + self.window - now))
        hits.append(now)
        return 0


class GuardMiddleware:
    def __init__(self, app: ASGIApp, limiter: RateLimiter):
        self.app = app
        self.limiter = limiter

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex
        token = request_id_var.set(request_id)
        start = time.perf_counter()
        status = 500
        started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal status, started
            if message["type"] == "http.response.start":
                status, started = message["status"], True
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Cache-Control"] = "no-store"
            await send(message)

        try:
            client = scope["client"][0] if scope.get("client") else "unknown"
            wait = 0 if scope["path"] == HEALTH_PATH else self.limiter.retry_after(client)
            if wait:
                retry = {"Retry-After": str(wait)}
                response = error_response(429, "Too many requests", headers=retry)
                await response(scope, receive, send_wrapper)
                return

            # Read the body up front so oversized (also chunked) bodies are rejected.
            body, more = b"", True
            while more:
                message = await receive()
                if message["type"] == "http.disconnect":
                    status = 400
                    return
                body += message.get("body", b"")
                more = message.get("more_body", False)
                if len(body) > MAX_BODY_BYTES:
                    response = error_response(413, "Request body is too large")
                    await response(scope, receive, send_wrapper)
                    return

            replayed = False

            async def replay() -> Message:
                nonlocal replayed
                if replayed:
                    return await receive()
                replayed = True
                return {"type": "http.request", "body": body, "more_body": False}

            await self.app(scope, replay, send_wrapper)
        except Exception:
            logger.exception("unhandled error")
            status = 500
            if not started:
                await error_response(500, "Internal server error")(scope, receive, send_wrapper)
        finally:
            route = scope.get("route")
            logger.info(
                "request",
                extra={
                    "method": scope["method"],
                    "route": getattr(route, "path", "unmatched"),
                    "status": status,
                    "duration_ms": round((time.perf_counter() - start) * 1000, 2),
                },
            )
            request_id_var.reset(token)
