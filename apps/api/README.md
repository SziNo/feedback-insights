# Feedback Insights API

The backend: one Python package and one container image. The command decides what runs.

| Command                                          | What it runs                                                         | Phase |
| ------------------------------------------------ | -------------------------------------------------------------------- | ----- |
| `feedback-insights api`                          | the HTTP API on port 8080                                            | A1    |
| `feedback-insights migrate`                      | the database migrations (Alembic), then exits                        | A2    |
| `feedback-insights generate`                     | writes the sample CSV files (no database, local use)                 | A2    |
| `feedback-insights create-admin --username NAME` | creates an admin (password from a prompt or `--password-stdin`)      | A3    |
| `feedback-insights cleanup`                      | deletes expired sessions and old failed-login rows (later a CronJob) | A3    |
| `worker`                                         | the queue worker                                                     | A5    |
| `digest`                                         | the weekly digest                                                    | A7    |

## Endpoints

| Path                            | What                                                                             |
| ------------------------------- | -------------------------------------------------------------------------------- |
| `GET /healthz`                  | the process is alive; never checks the database                                  |
| `GET /readyz`                   | the database answers (`SELECT 1`); `503 {"status": "unavailable"}` otherwise     |
| `GET /metrics`                  | Prometheus metrics                                                               |
| `GET /api/docs`                 | the OpenAPI documentation                                                        |
| `POST /api/auth/login`          | log in (JSON only); sets the session cookie, returns the user and the CSRF token |
| `POST /api/auth/logout`         | end the session on the server                                                    |
| `GET /api/auth/me`              | the logged-in user and the CSRF token (after a page reload)                      |
| `POST /api/auth/password`       | change one's own password; ends every other session                              |
| `GET /api/users`                | admin: list users                                                                |
| `POST /api/users`               | admin: create a user with a temporary password                                   |
| `PATCH /api/users/{id}`         | admin: change the role or disable/enable                                         |
| `POST /api/users/{id}/password` | admin: set a new temporary password (also lifts a lock)                          |

`/healthz`, `/readyz` and `/metrics` are at the root on purpose: CloudFront forwards only `/api/*`, so they stay inside
the cluster.

Every error response has one shape:

```json
{
  "error": { "code": "not_found", "message": "Not Found", "requestId": "4f1c…" }
}
```

Every response carries an `X-Request-ID` header; the same id is in the request log line.

## Settings

Only environment variables; the app reads no file. A wrong value stops the start with one JSON line that names the
variable (never its value) and exit code 1.

| Variable               | Required | Default                     | Meaning                                                              |
| ---------------------- | -------- | --------------------------- | -------------------------------------------------------------------- |
| `DB_HOST`              | yes      |                             | MySQL host                                                           |
| `DB_PORT`              | no       | `3306`                      | MySQL port                                                           |
| `DB_NAME`              | yes      |                             | database name                                                        |
| `DB_USER`              | yes      |                             | database user                                                        |
| `DB_PASSWORD`          | yes      |                             | database password (from Secrets Manager on AWS)                      |
| `DB_TLS`               | no       | `false`                     | connect with TLS, verifying the certificate (RDS)                    |
| `DB_TLS_CA_PATH`       | no       | the system CA store         | path to a CA bundle, e.g. the RDS bundle                             |
| `TRUSTED_PROXY_CIDRS`  | no       | private and loopback ranges | comma list; `X-Forwarded-For` is believed only from these            |
| `COOKIE_SECURE`        | no       | `true`                      | send the session cookie over HTTPS only; `false` only for local http |
| `SESSION_IDLE_MINUTES` | no       | `120`                       | a session ends after this long without a request                     |
| `SESSION_MAX_HOURS`    | no       | `12`                        | a session ends this long after the login in any case                 |
| `LOG_LEVEL`            | no       | `INFO`                      | `DEBUG`, `INFO`, `WARNING`, `ERROR`                                  |
| `PORT`                 | no       | `8080`                      | the HTTP port                                                        |

## Login and roles

There is no public sign-up. The first admin is created on the command line; admins create every other user with a
temporary password, which the user must replace at the first login (until then every endpoint except `me`, `logout`
and `password` answers `403 password_change_required`).

| Role      | May                                                                     |
| --------- | ----------------------------------------------------------------------- |
| `analyst` | read, filter, search, correct tags, export (the endpoints come from A4) |
| `admin`   | everything an analyst may, plus import, reprocessing, user management   |

- **Session:** a random token in the `fi_session` cookie (`HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/api`). The
  database keeps only its SHA-256. Logout, a password change and disabling a user end sessions at once.
- **CSRF:** every request except GET/HEAD/OPTIONS must send the session's token in `X-CSRF-Token` (from the login
  response or `GET /api/auth/me`). Login accepts only `application/json`.
- **Passwords:** argon2id; 12–128 characters, not the username.
- **Failed logins:** 5 wrong passwords lock an account for 15 minutes; 20 failures from one client IP in 15 minutes
  give `429` with `Retry-After`. Every failure answers the same `401 invalid_credentials`.

> **Before going live on the platform:** the per-IP limit is only right if the app sees each client's real IP through
> CloudFront, the load balancer and the ingress (`X-Forwarded-For`, `TRUSTED_PROXY_CIDRS`). If every request seemed to
> come from the same proxy address, 20 failed logins by anyone would block everybody. Check it in the platform's live
> test: two different clients must appear with different `ip` values in the request log.

The first admin:

```bash
docker compose run --rm migrate create-admin --username admin           # asks for the password
printf '%s\n' "$PASSWORD" | feedback-insights create-admin --username admin --password-stdin
```

## Database

Six tables so far; the others (imports, corrections, digests) come with the phase whose feature uses them.

| Table            | What                                                                                                                            |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| `feedback`       | one item: channel, product, text, `received_at` (UTC), `rating`; its status; the AI's tags with `model_id` and `prompt_version` |
| `topic`          | the fixed topic list (10 rows, written by the migration)                                                                        |
| `app_user`       | a user: username, argon2id hash, role, active, must change password, failed-login counter and lock                              |
| `user_session`   | a logged-in browser: SHA-256 of the token, CSRF token, idle and absolute expiry, IP, user agent                                 |
| `login_failure`  | one failed login by client IP, for the per-IP limit                                                                             |
| `feedback_topic` | an item's topics, each with `source` (`ai` or `human`) and the AI's `confidence`                                                |

The fixed values (channels, statuses, sentiments, urgencies, topics) are in `vocabulary.py`; the columns are `VARCHAR`
with a `CHECK` constraint, so the database itself refuses anything else. All times are UTC: every connection sets its
session time zone to `+00:00`.

**Migrations** run only with `feedback-insights migrate` (a Kubernetes Job on the platform, a one-off service in
compose), never at app start. A MySQL lock (`GET_LOCK`) makes a second run wait for the first. A new migration:

```bash
cd apps/api
# change models.py, then, against a database at the current head:
uv run --env-file .env alembic revision --autogenerate --rev-id 0002 -m "what changed"
# read and tidy the generated file; the tests check that models and migrations agree
```

## Sample data

`feedback-insights generate` writes `sample-data/`: the import CSV, its ground truth and a deliberately broken CSV.
Seeded and reproducible; the files and their columns are described in [`sample-data/README.md`](sample-data/README.md).

```bash
uv run feedback-insights generate                      # seed 42, end date 2026-11-30, 4,000 items
uv run feedback-insights generate --seed 7 --count 500 --end-date 2026-05-31 --out-dir /tmp/other
```

## Logs

JSON, one object per line, on stdout. Every line has `time`, `level`, `logger`, `message`.

The request log (`"logger": "http.request"`) is the basis of the Grafana dashboards; its fields are a contract:

| Field        | Example         |
| ------------ | --------------- |
| `method`     | `GET`           |
| `path`       | `/api/feedback` |
| `status`     | `200`           |
| `durationMs` | `12.4`          |
| `ip`         | `203.0.113.10`  |
| `requestId`  | `4f1c…`         |

`/healthz` and `/metrics` are not logged (probes and scrapes would bury the real traffic); they are still counted in
the metrics.

## Metrics

| Metric                          | Labels                                           |
| ------------------------------- | ------------------------------------------------ |
| `http_requests_total`           | `method`, `route`, `status`                      |
| `http_request_duration_seconds` | `method`, `route`                                |
| `auth_logins_total`             | `result` (`ok`, `bad_credentials`, `ip_limited`) |

`route` is the route template (`/api/items/{item_id}`), or `unmatched`, never the raw path.

## Run it

With Docker, from the repository root (MySQL and the API):

```bash
cp .env.example .env        # then change the passwords
docker compose up --build   # migrate runs once, then the api starts
curl localhost:8080/readyz
```

Without Docker for the API (needs [uv](https://docs.astral.sh/uv/) and a MySQL, e.g. the compose one):

```bash
cd apps/api
cp .env.example .env
uv run --env-file .env feedback-insights migrate
uv run --env-file .env feedback-insights api
```

## Test it

The tests run against a real MySQL 9.7, the same version as production:

```bash
docker run -d --name feedback-insights-test-mysql -p 3307:3306 \
  -e MYSQL_ROOT_PASSWORD=test-only-password -e MYSQL_DATABASE=feedback_test mysql:9.7
export TEST_DATABASE_URL='mysql+pymysql://root:test-only-password@127.0.0.1:3307/feedback_test'

cd apps/api
uv sync
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
```

Without `TEST_DATABASE_URL` the database tests are skipped locally; in CI they fail instead, so they can never be
skipped silently.

The image's smoke test (read-only filesystem, UID 10001, JSON logs, graceful shutdown):

```bash
docker build -t feedback-insights-api:dev apps/api
apps/api/scripts/smoke-test.sh feedback-insights-api:dev
```
