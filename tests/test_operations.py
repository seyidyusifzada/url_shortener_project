import json
import logging
import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest
import yaml
from conftest import ALICE
from fastapi.testclient import TestClient

from shortener.app import create_app
from shortener.config import ConfigError, load_settings
from shortener.logs import JsonFormatter
from shortener.middleware import RateLimiter
from shortener.storage import Storage

ROOT = Path(__file__).resolve().parents[1]


def test_health(client):
    response = client.get("/v1/health")
    assert response.json() == {"status": "ok", "version": "1.0.0"}
    assert response.headers["x-request-id"]


@pytest.mark.parametrize(
    ("method", "path", "status"), [("get", "/nope", 404), ("put", "/v1/links", 405)]
)
def test_framework_errors_use_same_format(client, method, path, status):
    response = client.request(method, path)
    assert response.status_code == status
    assert set(response.json()["error"]) == {"code", "message", "details", "request_id"}


def test_large_body_rejected(client):
    response = client.post("/v1/links", content="a" * 20_000, headers=ALICE)
    assert response.status_code == 413


def test_rate_limit_but_health_is_exempt(settings):
    client = TestClient(create_app(replace(settings, rate_limit_requests=2)))
    statuses = [client.get("/v1/r/unknown").status_code for _ in range(3)]
    assert statuses == [404, 404, 429]
    assert int(client.get("/v1/r/unknown").headers["retry-after"]) > 0
    assert client.get("/v1/health").status_code == 200


def test_rate_limit_window_resets():
    now = [0.0]
    limiter = RateLimiter(1, 60, lambda: now[0])
    assert limiter.retry_after("a") == 0
    assert limiter.retry_after("a") == 60
    now[0] = 61
    assert limiter.retry_after("a") == 0


@pytest.mark.parametrize(
    ("error", "status"), [(sqlite3.OperationalError("locked"), 503), (RuntimeError("boom"), 500)]
)
def test_failures_do_not_crash_or_leak(client, monkeypatch, error, status):
    def fail(*_):
        raise error

    monkeypatch.setattr(Storage, "get", fail)
    response = client.get("/v1/r/abcdef")
    assert response.status_code == status
    assert str(error) not in response.text


def test_logs_are_json():
    record = logging.LogRecord("x", logging.INFO, "f", 1, "request", None, None)
    record.status = 200
    entry = json.loads(JsonFormatter().format(record))
    assert entry["status"] == 200 and entry["message"] == "request"


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"API_KEYS": "alice"},
        {"API_KEYS": "alice:short"},
        {"API_KEYS": "a:0123456789abcdef,b:0123456789abcdef"},
        {"API_KEYS": "a:0123456789abcdef", "RATE_LIMIT_REQUESTS": "0"},
        {"API_KEYS": "a:0123456789abcdef", "DB_TIMEOUT_SECONDS": "x"},
    ],
)
def test_bad_configuration_is_rejected(env):
    with pytest.raises(ConfigError):
        load_settings(env)


def test_good_configuration():
    settings = load_settings({"API_KEYS": "a:0123456789abcdef", "BASE_URL": "http://h/"})
    assert settings.base_url == "http://h"


def test_openapi_file_matches_application(client):
    spec = yaml.safe_load((ROOT / "docs" / "openapi.yaml").read_text(encoding="utf-8"))
    live = client.get("/v1/openapi.json").json()
    for name in ("HTTPValidationError", "ValidationError"):
        live["components"]["schemas"].pop(name, None)
    assert spec == live
