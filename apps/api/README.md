# Feedback Insights API

The backend: one Python package and one container image. The command decides what runs.

| Command                 | What it runs                      | Phase |
| ----------------------- | --------------------------------- | ----- |
| `feedback-insights api` | the HTTP API on port 8080         | A1    |
| `worker`                | the queue worker                  | A5    |
| `migrate`               | the database migrations (Alembic) | A2    |
| `digest`                | the weekly digest                 | A7    |

## Endpoints

| Path            | What                                                                         |
| --------------- | ---------------------------------------------------------------------------- |
| `GET /healthz`  | the process is alive; never checks the database                              |
| `GET /readyz`   | the database answers (`SELECT 1`); `503 {"status": "unavailable"}` otherwise |
| `GET /metrics`  | Prometheus metrics                                                           |
| `GET /api/docs` | the OpenAPI documentation                                                    |
| `/api/...`      | the application's endpoints (from A3 on)                                     |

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

| Variable              | Required | Default                     | Meaning                                                   |
| --------------------- | -------- | --------------------------- | --------------------------------------------------------- |
| `DB_HOST`             | yes      |                             | MySQL host                                                |
| `DB_PORT`             | no       | `3306`                      | MySQL port                                                |
| `DB_NAME`             | yes      |                             | database name                                             |
| `DB_USER`             | yes      |                             | database user                                             |
| `DB_PASSWORD`         | yes      |                             | database password (from Secrets Manager on AWS)           |
| `DB_TLS`              | no       | `false`                     | connect with TLS, verifying the certificate (RDS)         |
| `DB_TLS_CA_PATH`      | no       | the system CA store         | path to a CA bundle, e.g. the RDS bundle                  |
| `TRUSTED_PROXY_CIDRS` | no       | private and loopback ranges | comma list; `X-Forwarded-For` is believed only from these |
| `LOG_LEVEL`           | no       | `INFO`                      | `DEBUG`, `INFO`, `WARNING`, `ERROR`                       |
| `PORT`                | no       | `8080`                      | the HTTP port                                             |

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

| Metric                          | Labels                      |
| ------------------------------- | --------------------------- |
| `http_requests_total`           | `method`, `route`, `status` |
| `http_request_duration_seconds` | `method`, `route`           |

`route` is the route template (`/api/items/{item_id}`), or `unmatched`, never the raw path.

## Run it

With Docker, from the repository root (MySQL and the API):

```bash
cp .env.example .env        # then change the passwords
docker compose up --build
curl localhost:8080/readyz
```

Without Docker for the API (needs [uv](https://docs.astral.sh/uv/) and a MySQL, e.g. the compose one):

```bash
cd apps/api
cp .env.example .env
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
