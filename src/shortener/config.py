"""Configuration read only from environment variables."""

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass

MIN_KEY_LENGTH = 16


class ConfigError(ValueError):
    """Raised at startup when the configuration is invalid."""


@dataclass(frozen=True)
class Settings:
    api_keys: dict[str, str]  # user name -> API key
    database_path: str = "data/links.db"
    base_url: str = "http://localhost:8000"
    rate_limit_requests: int = 60
    rate_limit_window_seconds: int = 60
    db_timeout_seconds: float = 5.0
    log_level: str = "INFO"


def parse_api_keys(raw: str) -> dict[str, str]:
    """Parse ``"alice:key1,bob:key2"``. Error messages never contain keys."""
    keys: dict[str, str] = {}
    for entry in filter(None, (part.strip() for part in raw.split(","))):
        user, separator, key = entry.partition(":")
        if not separator or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", user):
            raise ConfigError("API_KEYS entries must look like user:key")
        if len(key) < MIN_KEY_LENGTH or not key.isascii():
            raise ConfigError(f"API key for '{user}' must be {MIN_KEY_LENGTH}+ ASCII characters")
        if user in keys or key in keys.values():
            raise ConfigError("API_KEYS users and keys must be unique")
        keys[user] = key
    if not keys:
        raise ConfigError("API_KEYS is required")
    return keys


def _positive(env: Mapping[str, str], name: str, default: str, cast=int):
    try:
        value = cast(env.get(name, default))
    except ValueError as error:
        raise ConfigError(f"{name} must be a number") from error
    if not value > 0:
        raise ConfigError(f"{name} must be positive")
    return value


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    env = os.environ if env is None else env
    return Settings(
        api_keys=parse_api_keys(env.get("API_KEYS", "")),
        database_path=env.get("DATABASE_PATH", "data/links.db"),
        base_url=env.get("BASE_URL", "http://localhost:8000").rstrip("/"),
        rate_limit_requests=_positive(env, "RATE_LIMIT_REQUESTS", "60"),
        rate_limit_window_seconds=_positive(env, "RATE_LIMIT_WINDOW_SECONDS", "60"),
        db_timeout_seconds=_positive(env, "DB_TIMEOUT_SECONDS", "5", float),
        log_level=env.get("LOG_LEVEL", "INFO").upper(),
    )
