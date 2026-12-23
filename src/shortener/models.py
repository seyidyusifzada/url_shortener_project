"""Request and response models (input validation)."""

from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

MAX_URL_LENGTH = 2048
MAX_EXPIRY_SECONDS = 365 * 24 * 60 * 60
CODE_PATTERN = r"^[A-Za-z0-9_-]{3,32}$"


class LinkCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=1, max_length=MAX_URL_LENGTH, examples=["https://example.com/a"])
    custom_alias: str | None = Field(default=None, pattern=CODE_PATTERN, examples=["my-link"])
    expires_in_seconds: StrictInt | None = Field(default=None, ge=1, le=MAX_EXPIRY_SECONDS)

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str) -> str:
        if any(char.isspace() or not char.isprintable() for char in value) or "\\" in value:
            raise ValueError("URL must not contain spaces, control characters or backslashes")
        parts = urlsplit(value)
        if parts.scheme.lower() not in {"http", "https"}:
            raise ValueError("URL must start with http:// or https://")
        if not parts.hostname:
            raise ValueError("URL must include a host")
        if parts.username is not None or parts.password is not None:
            raise ValueError("URL must not contain a user name or password")
        _ = parts.port  # raises ValueError for an invalid port
        return value


class LinkOut(BaseModel):
    code: str
    url: str
    short_url: str
    created_at: str
    expires_at: str | None
    clicks: int


class Health(BaseModel):
    status: str
    version: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[dict[str, str]]
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorBody
