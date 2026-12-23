"""URL Shortener REST API."""

import hmac
import secrets
import sqlite3
import string
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, FastAPI, Path, Request, Response, Security
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse
from fastapi.security import APIKeyHeader
from starlette.exceptions import HTTPException

from . import __version__
from .config import Settings, load_settings
from .errors import error_response
from .logs import configure_logging, logger
from .middleware import GuardMiddleware, RateLimiter
from .models import CODE_PATTERN, ErrorResponse, Health, LinkCreate, LinkOut
from .storage import Link, Storage

ALPHABET = string.ascii_letters + string.digits
CODE_LENGTH = 7
Code = Annotated[str, Path(pattern=CODE_PATTERN, description="Short code or alias")]
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def errors(*statuses: int) -> dict:
    """OpenAPI documentation for error responses."""
    return {s: {"model": ErrorResponse, "description": "Error"} for s in (*statuses, 429, 500)}


def _iso(timestamp: int | None) -> str | None:
    return None if timestamp is None else datetime.fromtimestamp(timestamp, UTC).isoformat()


def create_app(
    settings: Settings | None = None, clock: Callable[[], float] = time.time
) -> FastAPI:
    settings = settings or load_settings()
    configure_logging(settings.log_level)
    storage = Storage(settings.database_path, settings.db_timeout_seconds)

    app = FastAPI(
        title="URL Shortener API",
        version=__version__,
        description="Create short links and redirect visitors.",
        docs_url="/v1/docs",
        openapi_url="/v1/openapi.json",
        redoc_url=None,
        redirect_slashes=False,
    )
    app.add_middleware(
        GuardMiddleware,
        limiter=RateLimiter(settings.rate_limit_requests, settings.rate_limit_window_seconds),
    )

    @app.exception_handler(RequestValidationError)
    async def invalid_input(_: Request, error: RequestValidationError):
        details = [
            {"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]}
            for e in error.errors()
        ]
        return error_response(422, "Invalid input", details)

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, error: HTTPException):
        return error_response(error.status_code, str(error.detail), headers=error.headers)

    @app.exception_handler(sqlite3.OperationalError)
    async def database_error(_: Request, error: sqlite3.OperationalError):
        logger.error("database unavailable", exc_info=error)
        return error_response(503, "Database unavailable", headers={"Retry-After": "5"})

    def current_user(key: Annotated[str | None, Security(api_key_header)]) -> str:
        user = None
        for name, expected in settings.api_keys.items():
            if hmac.compare_digest((key or "").encode(), expected.encode()):
                user = name
        if user is None:
            raise HTTPException(401, "Missing or invalid API key", {"WWW-Authenticate": "ApiKey"})
        return user

    User = Annotated[str, Depends(current_user)]

    def expired(link: Link) -> bool:
        return link.expires_at is not None and clock() >= link.expires_at

    def owned(code: str, user: str) -> Link:
        link = storage.get(code)
        # Same answer for "missing" and "not yours", so ownership is not revealed.
        if link is None or link.owner != user:
            raise HTTPException(404, "Link not found")
        return link

    def present(link: Link) -> LinkOut:
        return LinkOut(
            code=link.code,
            url=link.url,
            short_url=f"{settings.base_url}/v1/r/{link.code}",
            created_at=_iso(link.created_at),
            expires_at=_iso(link.expires_at),
            clicks=link.clicks,
        )

    @app.post(
        "/v1/links",
        status_code=201,
        response_model=LinkOut,
        responses={
            200: {"model": LinkOut, "description": "Existing link returned (duplicate)"},
            **errors(401, 409, 413, 422, 503),
        },
        summary="Create a short link",
    )
    def create_link(body: LinkCreate, user: User, response: Response):
        now = int(clock())
        plain = body.custom_alias is None and body.expires_in_seconds is None
        if plain and (existing := storage.find_permanent(user, body.url)):
            response.status_code = 200
            return present(existing)

        expires = None if body.expires_in_seconds is None else now + body.expires_in_seconds
        for _ in range(5):
            code = body.custom_alias or "".join(
                secrets.choice(ALPHABET) for _ in range(CODE_LENGTH)
            )
            link = Link(code, body.url, user, body.custom_alias is not None, now, expires)
            if storage.insert(link):
                return present(link)
            if body.custom_alias:
                raise HTTPException(409, "Alias is already taken")
        raise HTTPException(503, "Could not generate a unique code")

    @app.get(
        "/v1/links/{code}",
        response_model=LinkOut,
        responses=errors(401, 404, 422, 503),
        summary="Get details of your link",
    )
    def get_link(code: Code, user: User):
        return present(owned(code, user))

    @app.delete(
        "/v1/links/{code}",
        status_code=204,
        responses=errors(401, 404, 422, 503),
        summary="Delete your link",
    )
    def delete_link(code: Code, user: User):
        owned(code, user)
        storage.delete(code)
        return Response(status_code=204)

    @app.get(
        "/v1/r/{code}",
        status_code=302,
        response_class=RedirectResponse,
        responses=errors(404, 410, 422, 503),
        summary="Redirect to the original URL",
    )
    def redirect(code: Code):
        link = storage.get(code)
        if link is None:
            raise HTTPException(404, "Link not found")
        if expired(link):
            raise HTTPException(410, "Link has expired")
        storage.add_click(code)
        return RedirectResponse(link.url, status_code=302)

    @app.get(
        "/v1/health",
        response_model=Health,
        responses={503: {"model": ErrorResponse, "description": "Error"}},
        summary="Health check",
    )
    def health():
        storage.ping()
        return Health(status="ok", version=__version__)

    return app
