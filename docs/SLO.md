# Service level objectives

Both are measured over a rolling 30 days.

## 1. Availability: 99.5%
**Indicator:** share of successful `GET /v1/health` probes, one per minute.
**Why:** visitors depend on redirects, but this is a single instance with SQLite. 99.5%
allows about 3.6 hours of downtime in 30 days, enough for restarts and deployments
without promising redundancy that does not exist.

## 2. Redirect latency: 95% under 200 ms
**Indicator:** `duration_ms` in the JSON logs for route `/v1/r/{code}` (server side,
network time excluded).
**Why:** a redirect is an extra step before the real page, so it should not be noticeable.
It needs one indexed read and one small write, so 200 ms leaves room for slow disks and
lock waits.

**Error budget:** if an objective is missed, reliability fixes come before new features.
These are targets; no monitoring system is included in this project.

## Resilience measures
Rate limiting with `Retry-After`, database lock timeout (503 instead of hanging),
concurrent connection limit, container health check and automatic restart.
