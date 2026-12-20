# Feedback Insights API

The backend: one Python package and one container image. The command decides what runs.

| Command                      | What it runs                                         | Phase |
| ---------------------------- | ---------------------------------------------------- | ----- |
| `feedback-insights api`      | the HTTP API on port 8080                            | A1    |
| `feedback-insights migrate`  | the database migrations (Alembic), then exits        | A2    |
| `feedback-insights generate` | writes the sample CSV files (no database, local use) | A2    |
| `worker`                     | the queue worker                                     | A5    |
| `digest`                     | the weekly digest                                    | A7    |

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

## Database

Three tables so far; the others (users, imports, corrections, digests) come with the phase whose feature uses them.

| Table            | What                                                                                                                            |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| `feedback`       | one item: channel, product, text, `received_at` (UTC), `rating`; its status; the AI's tags with `model_id` and `prompt_version` |
| `topic`          | the fixed topic list (10 rows, written by the migration)                                                                        |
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

| Metric                          | Labels                      |
| ------------------------------- | --------------------------- |
| `http_requests_total`           | `method`, `route`, `status` |
| `http_request_duration_seconds` | `method`, `route`           |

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
