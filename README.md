# URL Shortener API

Modern Software Engineering project. Version 1.0.0.

**Group number:** M636i
**Author:** Seyid Yusifzada (individual project)

A small REST service that creates short links and redirects visitors.
Stack: Python 3.12, FastAPI, SQLite.

## Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | /v1/links | yes | Create a link (optional alias and expiry) |
| GET | /v1/links/{code} | yes | Details and click count of your link |
| DELETE | /v1/links/{code} | yes | Delete your link |
| GET | /v1/r/{code} | no | Redirect to the original URL |
| GET | /v1/health | no | Health check |

Full specification: [docs/openapi.yaml](docs/openapi.yaml). Interactive page: `/v1/docs`.

Rules:
- Only `http`/`https` URLs up to 2048 characters, without embedded credentials.
- Aliases: 3-32 letters, digits, `-` or `_`. A taken alias returns 409.
- Expiry: 1 second to 365 days. Expired links return 410.
- Duplicates: the same user shortening the same URL without alias or expiry gets the
  existing link back (200 instead of 201).
- Errors: `{"error": {"code", "message", "details", "request_id"}}`.

## Configuration (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| API_KEYS | required | `user:key,user:key`, each key 16+ characters |
| HOST | 127.0.0.1 (container: 0.0.0.0) | Listen address |
| PORT | 8000 | Listen port |
| DATABASE_PATH | data/links.db (container: /data/links.db) | SQLite file |
| BASE_URL | http://localhost:8000 | Prefix of returned short URLs |
| RATE_LIMIT_REQUESTS | 60 | Requests allowed per client IP per window |
| RATE_LIMIT_WINDOW_SECONDS | 60 | Window length |
| DB_TIMEOUT_SECONDS | 5 | Maximum wait for a database lock |
| LOG_LEVEL | INFO | Log level |

## Run with Docker (single command)

Copy `.env.example` to `.env`, set `API_KEYS`, then:

    docker compose up --build

If you change `PORT`, change `BASE_URL` too.

## Run locally

Linux / macOS:

    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    export API_KEYS="seyid:$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
    echo "$API_KEYS"
    PYTHONPATH=src python -m shortener

Windows PowerShell:

    python -m venv .venv; .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    $env:API_KEYS = "seyid:" + (python -c "import secrets; print(secrets.token_urlsafe(32))")
    $env:API_KEYS
    $env:PYTHONPATH = "src"; python -m shortener

## Authentication

The administrator issues a key: generate it with
`python -c "import secrets; print(secrets.token_urlsafe(32))"`, add `user:key` to
`API_KEYS`, restart the service and give the key to the user privately.
Send it in the `X-API-Key` header (the part after the colon):

    curl -X POST http://localhost:8000/v1/links \
      -H "X-API-Key: YOUR_KEY" -H "Content-Type: application/json" \
      -d '{"url": "https://example.com", "custom_alias": "example"}'

    curl -i http://localhost:8000/v1/r/example
    curl http://localhost:8000/v1/links/example -H "X-API-Key: YOUR_KEY"
    curl -X DELETE http://localhost:8000/v1/links/example -H "X-API-Key: YOUR_KEY"

In Windows PowerShell use `curl.exe`, or try the requests at `/v1/docs` (Authorize button).

## Test

    pip install -r requirements-dev.txt
    ruff check .
    pytest --cov --cov-report=term-missing
    pip-audit -r requirements-dev.txt

After changing the API, run `python scripts/export_openapi.py`. A test fails if the
specification and the application differ.

## Documents

[Security notes](docs/SECURITY.md) · [SLOs](docs/SLO.md) · [Changelog](docs/CHANGELOG.md)
