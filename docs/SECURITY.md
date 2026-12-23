# Security notes

## Main risks and measures

| Risk | Measure | Remaining risk |
|---|---|---|
| Unauthorised use | API key in `X-API-Key`, constant-time comparison, keys of 16+ characters | Keys do not expire; rotation needs a restart |
| Access to other users' links | Ownership checked on read and delete; 404 so existence is not revealed | A taken alias is visible through 409 and public redirects |
| Leaked secrets | Keys only from environment variables; `.env` is ignored by Git and Docker; keys are not logged | Anyone with host access can read the environment |
| SQL injection | Parameterised queries only | - |
| Malicious input | Strict validation, unknown fields rejected, 10 kB body limit | - |
| Phishing through redirects | Only http/https, no credentials in URL, only authenticated users create links | A trusted user can still shorten a harmful site; there is no blocklist |
| Guessing codes | Random 7-character codes from `secrets`, rate limiting | Short custom aliases are guessable; links are public by design |
| Abuse and denial of service | Rate limit per IP, body limit, connection limit, database timeout | Limit is in memory, per process; behind a proxy all clients share one IP |
| Information leaks | Generic 500 and 503 messages; details only in logs | `/v1/docs` is public |
| Eavesdropping | Deploy behind a TLS reverse proxy | The service itself speaks plain HTTP |
| Container compromise | Slim image, non-root user | Base image must be rebuilt for updates |

The service never requests the target URL itself, so it is not exposed to server-side
request forgery.

## Dependency scan

Tool: `pip-audit`, run in the pipeline on every push and pull request.

| Date | Scope | Findings | Action |
|---|---|---|---|
| 2026-12-23 | requirements-dev.txt (includes runtime) | No known vulnerabilities | None needed |

If a finding appears, the pipeline fails. Upgrade the pinned version, rerun the tests and
add a row here with the advisory ID and the action taken. The scan covers Python packages,
not the operating system packages of the base image.
