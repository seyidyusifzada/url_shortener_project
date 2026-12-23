"""One error format for every failure."""

from contextvars import ContextVar

from fastapi.responses import JSONResponse

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

CODES = {
    400: "bad_request",
    401: "unauthorized",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    410: "gone",
    413: "payload_too_large",
    422: "validation_error",
    429: "rate_limited",
    500: "internal_error",
    503: "unavailable",
}


def error_response(
    status: int,
    message: str,
    details: list[dict[str, str]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = {
        "code": CODES.get(status, "error"),
        "message": message,
        "details": details or [],
        "request_id": request_id_var.get(),
    }
    return JSONResponse({"error": body}, status_code=status, headers=headers)
