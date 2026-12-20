# Project notes

Every phase in order: what was built, why (each decision with its rejected alternatives), how it works, and what came
out. Each phase ends with its important files, whole, under "The code, with its comments".

---

## Phase A0: the repository

### What was built

- A git repository, published as the public GitHub repository `SziNo/feedback-insights`.
- `.gitignore` and `LICENSE` (MIT) as the first commit on `main`.
- `CLAUDE.md`: the standing rules for every Claude Code session.
- `docs/`: the original brief (`project-brief.md`), these notes, the check questions and the experiment log.
- A `README.md` skeleton.

No application code yet.

### Decisions before A0

Before A0, Claude Code and Szino went through the four open choices of the brief (section 9) and checked the versions.
Everything decided there is recorded here, because until now it existed only in the conversation.

#### Versions and services

| Brief            | Decided                                                                                  | Why                                                                                                                                                                                                                                                                                                                                                                                                                               |
| ---------------- | ---------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Python 3.13      | **Python 3.14**                                                                          | 3.15 is the newest (October 2026) but only two months old; 3.14 has a year of library support behind it and gets fixes until 2030. **Rejected:** 3.15 (too new for a project that should not fight its dependencies), 3.13 (older for no reason).                                                                                                                                                                                 |
| MySQL 8.4 LTS    | **MySQL 9.7 LTS**, locally too                                                           | 9.7 is the current LTS (April 2026); Amazon RDS offers it since November 2026, and it is supported longer than 8.4. **Rejected:** 8.4 (still supported until 2029, the safe choice, but the older line). Note: 9.x removed `mysql_native_password`, so PyMySQL connects with `caching_sha2_password`, which needs the `cryptography` package. Szino checks RDS 9.7 on `db.t4g.micro` in `eu-west-1` later, in the platform phase. |
| Claude Haiku 4.5 | **Claude Haiku 4.5**, `eu.` inference profile, the model ID from an environment variable | Claude Code suggested the newer Claude Haiku 5.5, but on Szino's AWS account Bedrock answered "not available for this account" for it; only 4.5 worked. Because the model ID is a setting, **Haiku 5.5 can be tried later** without a code change; the eval command (A5/A6) will show whether it tags better.                                                                                                                     |

#### Phase changes

- **Login moves forward to A3** (the brief had it in A6). Otherwise import, list and export would live for three phases
  without access control, and the export log needs to know the user. Now every endpoint is born with its role check.
- **The weekly digest command comes before the frontend** (in A7), because the frontend (A8) shows the digest.
- **A minimal CI and the branch ruleset come in A1** (the brief had both in A8). The rule "never push to `main`, never
  force-push" is then not only a sentence in the brief but enforced by GitHub: a pull request is required, force pushes
  and branch deletion are blocked, and the existing checks are required. The list of required checks grows with every
  new CI job. Claude Code shows the ruleset settings and asks before applying them.
- **Dependabot stays at the end** (A9): earlier, its update pull requests would arrive while the app is still being
  built, and each one needs Szino's review. The lock files pin the versions meanwhile.
- The compose file grows phase by phase (MySQL from A1, ElasticMQ from A5); A9 adds the gateway and the frontend.

The phases are therefore renumbered:

| Phase | What                                                                                                             |
| ----- | ---------------------------------------------------------------------------------------------------------------- |
| A0    | the repository                                                                                                   |
| A1    | backend skeleton (settings, logs, health, metrics, errors, Dockerfile), minimal CI, ruleset                      |
| A2    | data model, Alembic, the generator with the ground truth and the sample CSV                                      |
| A3    | login, the two roles, sessions, CSRF, `create-admin`, user management                                            |
| A4    | import, list with filters, FULLTEXT search, the mismatch filter, export                                          |
| A5    | provider interface, `fake` provider, masking, SQS (ElasticMQ), worker, idempotency, DLQ, `eval` (likely two PRs) |
| A6    | `bedrock` provider, botocore stubs, cost estimate per 1,000 items, `eval` with Bedrock (run by Szino)            |
| A7    | human corrections, reprocessing, the `digest` command                                                            |
| A8    | the frontend; a frontend CI job                                                                                  |
| A9    | the full `docker compose` with the gateway, Dependabot                                                           |
| (A10) | optional: the natural-language filter                                                                            |

#### The data and the company

- **The company is Ohmora**, a fictional European online electronics shop. Claude Code first proposed Voltaria and
  Nordel Electronics, but a web search found real companies with both names (a UK battery storage company and a
  Lithuanian maker of electrical components), so they were dropped. A search for "Ohmora" found no company or brand.
  This is not a trademark search, but it is enough for fictional demo data. The README and the generator say that the
  company and its products are fictional and any resemblance is coincidental.
- **18 months, about 4,000 items**, channels `email`, `app_review`, `survey`, `chat`.
- **`--end-date`**, default **2026-11-30**: a fixed date, not "today", so every run gives the same CSV; and no future
  dates. The trends are placed relative to the start of the window, so every end date still contains all of them.
- **Built-in trends:** a delivery jump after a carrier change in the Black Friday peak; battery complaints after a
  firmware update of the own-brand phone, falling after a fix; a price rise and a new shipping fee that move the
  sentiment; and one positive trend, a new chat service that improves `customer_service`.
- **Texts from templates with a fixed seed.** **Rejected:** writing them with an LLM (more natural, but it costs money,
  is not reproducible, and makes the `fake` provider harder to test).
- **`rating` (1–5)** for `app_review` and `survey`. It gives a new feature, the **mismatch list**: items where the stars
  and the AI's sentiment disagree (4–5 stars with negative sentiment, 1–2 stars with positive). Filter in A4, view in
  A8. The generator plants about 3% such cases (a wrong tap, irony, "love the product, hate the delivery").
- **Ground truth:** the generator writes the correct tags (topics, sentiment, urgency) into a separate file, linked by
  `external_id`, never part of the import CSV. An `eval` command measures a provider's precision, recall and F1 per
  topic and its accuracy on sentiment and urgency, and compares `fake` with `bedrock`.
  - **The `fake` provider's accuracy is not a benchmark:** it works from the same keywords the generator uses, so it
    is expected to score high. Only the `bedrock` numbers say something about a model.
  - The ground truth is the generator's intent, not absolute truth: for an ironic text a model's "mistake" may be a
    fair reading.
  - A Bedrock eval costs money: it runs on a sample, only by Szino, after a cost estimate.
- The generator also plants some texts that "give orders" (for the prompt-injection test), some with e-mail addresses
  and phone numbers (for the masking), and writes a small, deliberately broken CSV for the import tests.

#### Features and roles

| Feature                                                 | analyst | admin |
| ------------------------------------------------------- | :-----: | :---: |
| list, filters, free-text search, detail                 |   yes   |  yes  |
| dashboard, weekly digest, mismatch list                 |   yes   |  yes  |
| correct tags (`source: human`)                          |   yes   |  yes  |
| export to CSV (every export logged)                     |   yes   |  yes  |
| CSV import                                              |         |  yes  |
| reprocessing                                            |         |  yes  |
| user management (create, disable, role, reset password) |         |  yes  |

Command-line only: `create-admin` (the first admin, since there is no public sign-up), `digest`, `eval`, the generator.

- **Sessions:** a random, opaque token in an `HttpOnly`, `Secure`, `SameSite` cookie; the session itself in MySQL.
  Logout and disabling a user take effect at once, and any `api` copy can check it. **Rejected:** JWT (cannot be revoked
  before it expires; stored in the browser it is exposed to XSS; no benefit for an internal tool).
- **CSRF:** a token stored with the session, sent by the frontend in an `X-CSRF-Token` header on every non-GET request
  and compared by the backend. Stronger than a merely required header, and cheap with database sessions.
- **`COOKIE_SECURE`** defaults to `true`; only the local compose sets it to `false`, for plain http.
- **Passwords:** argon2id. **Rejected:** bcrypt (fine, but older). Failed logins are counted in the database, not in
  memory, because with several `api` copies an in-memory counter would protect nothing.
- **New users:** the admin sets a temporary password; changing it at the first login is required (there is no e-mail
  sending).
- **`tag_correction` table:** who changed what, when, from what to what. It makes corrections traceable and shows later
  where the AI is most often wrong.
- **Export and CSV injection:** a text cell starting with `=`, `+`, `-`, `@`, a tab or a carriage return gets a `'` in
  front, as OWASP recommends, so a spreadsheet does not run it as a formula. Only text cells, so a negative number such
  as `sentiment_score` is not damaged. With a test.
- **Masking personal data:** e-mail addresses and phone numbers become `[email]` and `[phone]` before the text goes to
  a provider. On by default, can be turned off with an environment variable, with tests (including that an order
  number or a date is not taken for a phone number). The database keeps the original text, because the team needs it.
- **Out of scope:** SSO, several companies in one installation, e-mail sending, real-time updates, a GDPR deletion
  workflow.

#### Other choices

- **`zizmor` runs with `uvx zizmor`**, so nothing is installed globally.
- **License: MIT.** Without a license a public repository is "all rights reserved", and nobody may reuse the code.
- **Commits use the GitHub noreply address**, set only for this repository (`git config --local`), so a private e-mail
  address does not appear in a public history.
- **The first commit is small** (`.gitignore` and `LICENSE` only, added by name, not with `git add .`). An empty
  repository's first commit must go to `main` directly; everything else of A0 comes through a pull request, like every
  later phase.

### How it works

- The `.gitignore` was committed before any other file, so that `.env` files, keys, credentials and dumps cannot be
  committed by accident. Only `*.example` files pass. `*.csv` is deliberately not ignored: the generated sample data
  belongs to the repository.
- `CLAUDE.md` is read by Claude Code at the start of every session. It holds the rules in short form; the reasons stay
  in these notes.

### Results

- Files: `.gitignore`, `LICENSE`, `CLAUDE.md`, `README.md`, and four files in `docs/`.
- Checks: Prettier on Markdown is clean; no workflows, Python or frontend code yet, so the other checks do not apply.

### The code, with its comments

`.gitignore`:

```gitignore
# Secrets and real values never go into git (the repository is public).
# Only *.example files are committed; they show the shape, never a real value.
.env
.env.*
!*.example
*.pem
*.key
*.p12
*.pfx
credentials*
*.tfvars

# Database dumps may hold real customer data.
*.sql.gz
*.dump

# Python
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
.ruff_cache/
.coverage
htmlcov/

# Node
node_modules/
dist/

# Editors and operating systems
.idea/
.vscode/
.DS_Store

# Claude Code: personal, local settings
.claude/settings.local.json

# Deliberately NOT ignored: *.csv. The generated sample data and its ground truth
# are part of the repository.
```

`CLAUDE.md` is not copied here: it is a living document that changes with the phases, and a copy would drift
from it. The file is [`CLAUDE.md`](../CLAUDE.md); its A0 state is in the git history. "The code, with its comments"
is meant for each phase's code.

---

## Phase A1: backend skeleton, minimal CI, ruleset

### What was built

- `apps/api/`: the backend package `feedback_insights`, managed with uv. It already follows the whole platform contract
  but has no features yet:
  - configuration from environment variables only, checked at start;
  - JSON logs and the request log;
  - a request id on every response;
  - one error format;
  - `/healthz`, `/readyz`, `/metrics`;
  - graceful shutdown.
- One CLI entry point, `feedback-insights api`; the image's `ENTRYPOINT`.
- A Dockerfile: multi-stage, base images pinned by digest, UID 10001, port 8080, works on a read-only root filesystem.
- `scripts/smoke-test.sh`: runs the image the way the platform will and checks it.
- Tests: unit tests and tests against a real MySQL 9.7.
- `docker-compose.yml` with `mysql` and `api`.
- `.github/workflows/ci.yml` with three jobs (`backend`, `image`, `lint`), and the `main` branch ruleset
  (`.github/rulesets/main.json`) that requires them.
- `apps/api/README.md`: endpoints, settings, logs, metrics, how to run and test.
- `.gitignore`: `.mypy_cache/` added (the A0 copy above shows the file as it was in A0).
- Docs fixes asked for after A0:
  - the A0 notes link to `CLAUDE.md` instead of copying it;
  - the README links the platform template and names the planned platform repository.

### Why: the decisions

**Entry point and server**

- **One entry point with `argparse`** (`feedback-insights <command>`). The platform runs one image as `api`,
  `worker`, `migrate` and `digest`, and the command decides. **Rejected:** typer (a dependency for four subcommands).
- **uvicorn started from code**, one process per pod; scaling is the HPA's job, not uvicorn workers. Its settings:
  - `proxy_headers=False`: we decide the client IP ourselves (below);
  - `access_log=False`: our request log replaces it;
  - `server_header=False`;
  - `timeout_graceful_shutdown=20`: within the brief's 25 seconds.

**Configuration**

- **Environment variables only, `.env` files never.** On AWS every value, the database password included, arrives as
  an environment variable. Locally `uv run --env-file .env` and compose's `env_file` fill the environment.
  **Rejected:** pydantic-settings' `env_file` (a second source that does not exist on the platform).
- **The database URL from parts** (`DB_HOST`, `DB_PORT`, ...), built with SQLAlchemy's `URL.create`, which escapes the
  password. A generated secret with `@` or `/` therefore cannot break the URL; a test proves it. **Rejected:** a single
  `DATABASE_URL` (the secret would have to be URL-encoded by whoever writes it).
- **A bad configuration stops the start** with one JSON line naming the variable and exit code 1. It never prints a
  value, because one of them is the password.

**Logs**

- **A small JSON formatter of our own** on the standard `logging` module. The request log's field names are a contract
  for the Grafana dashboards (lesson 6), so we want to choose them exactly (`durationMs`). **Rejected:**
  python-json-logger and structlog (each brings its own naming rules for a job of a few lines).
- uvicorn's loggers go through the same formatter. Its `color_message` field (the message with terminal colour codes)
  is dropped.

**Middleware and errors**

- **A plain ASGI middleware** for the request id, the request log, the metrics and the last-resort 500. **Rejected:**
  Starlette's `BaseHTTPMiddleware` (it runs the response in a second task, with known problems around streaming and
  cancelled requests: exactly what happens during a shutdown).
- **The request id:** an incoming `X-Request-ID` is kept only if it is at most 64 safe characters. Otherwise a client
  could write newlines or megabytes into our logs. It is returned in the response, written in the log and put into
  every error body.
- **The last-resort 500 is produced by the middleware itself.** An exception no handler caught is logged with its stack
  trace (`http.error`), and the client gets a plain JSON 500 with the request id and no details. The test raises an
  error whose message contains a "password" and checks that it does not appear in the response.
- **Validation errors (422) list where and what, never the rejected input.** It may be a password or a customer's
  text.

**Client IP**

- **`X-Forwarded-For` is believed only from trusted proxies** (`TRUSTED_PROXY_CIDRS`, by default the private and
  loopback ranges). The header is walked from the right and the first untrusted address is the client. If the direct
  peer is not trusted, the header is ignored, so a client cannot choose its own IP. **Rejected:** uvicorn's
  `--proxy-headers` with `forwarded_allow_ips` (it takes the right-most address only, which is wrong behind two
  proxies, the load balancer and the ingress).

**Health and metrics**

- **`/healthz`, `/readyz` and `/metrics` are at the root, outside `/api`.** CloudFront forwards only `/api/*`, so these
  stay inside the cluster, and `/metrics` is never public. **Rejected:** `/api/healthz` (it would be reachable from the
  internet).
- **`/healthz` never touches the database.** A database outage must make the pods "not ready", not make Kubernetes
  restart all of them.
- **`/readyz` runs `SELECT 1`** in a plain `def` route, so FastAPI runs the blocking call in a thread and the event loop
  stays free. On failure: 503 without details; the reason goes to the log.
- **Metrics use the route template as the label** (`/api/items/{item_id}`), or `unmatched`. A raw path as a label
  would create a time series per id.
- **`/healthz` and `/metrics` are not in the request log**: probes and scrapes every few seconds would bury the real
  traffic. They are still counted in the metrics. `/readyz` is logged, because its failures are worth seeing.

**Database connection**

- `pool_pre_ping` and `pool_recycle=1800`: RDS and NAT gateways drop idle connections silently.
- A 2-second connect timeout and a 10-second read timeout.
- TLS with certificate and host-name verification when `DB_TLS=true`; the CA bundle can be given by path
  (`DB_TLS_CA_PATH`, checked at start).
- **The `cryptography` package is a direct dependency.** MySQL 9.x only offers `caching_sha2_password`, and PyMySQL
  needs `cryptography` for it. The `/readyz` test against a real MySQL 9.7 proves the login works, and so does compose
  with a non-root database user.

**Type checking and tests**

- **mypy `--strict`** on the code and the tests. "Type hints everywhere" is only enforced by a checker. **Rejected:**
  pyright (it would bring Node.js into the backend job).
- **httpx2 instead of httpx** for Starlette's test client: Starlette 1.11 warns that httpx is deprecated there and
  names httpx2 (from the Pydantic team) as its successor.
- **The database tests skip locally without `TEST_DATABASE_URL`, but fail in CI** (`CI` is set there). They can never be
  skipped silently in the place that matters.

**Docker image and compose**

- **Multi-stage build:** uv only in the build stage, and the runtime stage holds only the virtual environment.
  - Dependencies are installed before the code is copied, so a code change reuses the cached dependency layer.
  - Bytecode is compiled at build time, because at run time the filesystem is read-only
    (`PYTHONDONTWRITEBYTECODE=1`).
- **Base images and the uv image are pinned by digest**, so a rebuild gets the same bytes. Dependabot (A9) will propose
  updates.
- **The smoke test** (`scripts/smoke-test.sh`, run by CI) starts the image with `--read-only --tmpfs /tmp --cap-drop ALL
--security-opt no-new-privileges` and checks:
  - `/healthz` answers;
  - the UID is 10001;
  - every log line is JSON;
  - a request in flight is finished after SIGTERM, and the process exits with code 0 within 25 seconds.

  To have a request in flight, it points the app at a fake "database" that accepts the TCP connection but never
  answers; a real MySQL would answer too fast. **Rejected:** a slow test endpoint inside the app (test code in
  production).

- **Compose** runs `api` with the same limits as the platform: read-only, tmpfs `/tmp`, no capabilities. Both services
  listen on `127.0.0.1` only. The passwords come from a git-ignored `.env`, made from `.env.example`.

**CI**

- **`permissions: {}` at the top**; each job asks only for `contents: read`.
- **Every action is pinned to a full commit SHA**, with the version in a comment, and checkout runs with
  `persist-credentials: false`.
- **No uv cache in CI:** a cache written by one pull request could be read by another (cache poisoning), and the install
  is fast without it.
- **`actionlint` is downloaded and checked against the release's SHA-256** before it runs. The tool versions are pinned
  too: `zizmor==1.33.1`, `prettier@3.10.3`.
- **The jobs have fixed names** (`backend`, `image`, `lint`), because the ruleset refers to them. A comment in the
  workflow says so.

**The ruleset**

- `main` (the default branch) is protected:
  - no deletion;
  - no force push (`non_fast_forward`);
  - a pull request is required, with 0 approvals, because nobody else reviews and GitHub does not let an author approve
    their own pull request, so requiring 1 would lock Szino out;
  - review threads must be resolved;
  - the three checks must pass, on a branch that is up to date with `main` (`strict`).
- **The required checks are bound to the GitHub Actions app** (`integration_id: 15368`), so nothing else can report a
  "green" status under the same name.
- **No bypass actors.** In an emergency the ruleset can be switched off in the settings.
- **It is kept in the repository as JSON** and applied with `gh api`, so its content is reviewable like code. It is
  applied only after the first CI run (a required check must exist) and after Szino's OK.
- **It is checked by reading it back from the API**, not by trying a direct push to `main`. If the ruleset were set up
  wrong, a test push would really land on `main` (Szino's correction).

### How it works

A request passes through `RequestMiddleware` (`middleware.py`). It gets a request id, and the response's status is
captured from the first `http.response.start` message. In `finally`, the request is logged and counted even if the
app raised:

```python
try:
    await self.app(scope, receive, send_with_id)
except Exception:
    error_logger.exception("unhandled error", extra={"requestId": request_id})
    if response_started:
        raise
    ...  # a plain JSON 500 with the request id
finally:
    route = _route_template(self.routes, scope)
    HTTP_REQUESTS.labels(method, route, str(status)).inc()
```

The client IP walks the `X-Forwarded-For` chain from the right (`client_ip.py`):

```python
if not forwarded_for or not _is_trusted(peer_addr, trusted):
    return str(peer_addr)  # an untrusted peer cannot choose its IP
for part in reversed(forwarded_for.split(",")):
    ...
    if not _is_trusted(hop, trusted):
        break  # the first untrusted address from the right is the client
```

### Results

- **Tests:** 36 (34 without a database, 2 against MySQL 9.7), about 0.2 seconds locally.
- **Checks:** ruff, ruff format, mypy (strict, 19 files), actionlint and zizmor are clean.
- **Image:** 272 MB (the Python 3.14 slim base is most of it).
- **Graceful shutdown:**
  - with a request in flight against a database that hangs, the request finished (503) and the process exited with
    code 0 after 10 seconds, within the limit;
  - against a database that is merely unreachable, the request finished after the 2-second connect timeout and
    the process exited right after.
  - The 10 seconds come from the driver's read timeout: PyMySQL waits for the MySQL handshake with it, not with the
    connect timeout. This is written down in `db.py`.
- **Compose:** `docker compose up` → `/readyz` 200 with a non-root database user (`caching_sha2_password`).

### The code, with its comments

The tests are not copied here; they are in `apps/api/tests/`, and each test's name says what it proves.

`apps/api/src/feedback_insights/settings.py`:

```python
"""Configuration, only from environment variables.

The platform injects every value (the database password from Secrets Manager) as an
environment variable, so the app reads nothing else: no .env file, no config file.
Locally, `uv run --env-file .env` or compose's `env_file` fill the environment.
"""

from ipaddress import IPv4Network, IPv6Network, ip_network
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy import URL

type Network = IPv4Network | IPv6Network

# Private and loopback ranges: in the cluster the load balancer and the ingress
# have such addresses; a public address never sits in front of the app.
DEFAULT_TRUSTED_PROXIES = "10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,127.0.0.0/8,fc00::/7,::1/128"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # Environment variables only; unknown variables are ignored because the
        # pod's environment also holds Kubernetes' own variables.
        env_file=None,
        extra="ignore",
        frozen=True,
    )

    db_host: str
    db_port: int = Field(default=3306, ge=1, le=65535)
    db_name: str
    db_user: str
    db_password: SecretStr
    # RDS requires TLS; the local MySQL container has no certificate set up.
    db_tls: bool = False
    # Path to the CA bundle (e.g. the RDS bundle mounted into the pod). Without
    # it, the system's CA store is used.
    db_tls_ca_path: Path | None = None

    # Comma-separated CIDRs whose X-Forwarded-For header is believed.
    # NoDecode: the value is a plain comma list, not JSON.
    trusted_proxy_cidrs: Annotated[tuple[Network, ...], NoDecode] = Field(
        default=tuple(ip_network(c) for c in DEFAULT_TRUSTED_PROXIES.split(","))
    )

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    port: int = Field(default=8080, ge=1, le=65535)

    @field_validator("trusted_proxy_cidrs", mode="before")
    @classmethod
    def _split_cidrs(cls, value: object) -> object:
        if isinstance(value, str):
            return tuple(ip_network(part.strip()) for part in value.split(",") if part.strip())
        return value

    @field_validator("db_tls_ca_path")
    @classmethod
    def _ca_must_exist(cls, value: Path | None) -> Path | None:
        # Fail at start, not at the first query, if the mounted bundle is missing.
        if value is not None and not value.is_file():
            raise ValueError(f"file not found: {value}")
        return value

    @property
    def database_url(self) -> URL:
        # URL.create escapes the password itself, so special characters from a
        # generated secret cannot break the URL.
        return URL.create(
            "mysql+pymysql",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
            query={"charset": "utf8mb4"},
        )
```

`apps/api/src/feedback_insights/logs.py`:

```python
"""JSON logs on stdout, one object per line.

Loki collects stdout and Grafana queries the fields, so the field names are a
contract: the request log's `logger`, `method`, `path`, `status`, `durationMs`, `ip`
must stay stable. A small formatter of our own keeps those names exact; a library
would add its own naming rules for a job of a few lines.
"""

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

# Attributes every LogRecord has; anything else was passed with `extra=` and is
# written as a field of its own.
# uvicorn adds `color_message`, the same text with terminal colour codes: noise in Loki.
_STANDARD_ATTRS = frozenset(vars(logging.makeLogRecord({}))) | {
    "message",
    "asctime",
    "color_message",
}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in vars(record).items():
            if key not in _STANDARD_ATTRS and not key.startswith("_"):
                entry[key] = value
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        # default=str: a value that is not JSON (a Path, a datetime) must never
        # make a log line disappear.
        return json.dumps(entry, default=str, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    # uvicorn's own loggers would print plain text; route them through ours.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers.clear()
        uvicorn_logger.propagate = True
```

`apps/api/src/feedback_insights/client_ip.py`:

```python
"""The real client IP behind proxies.

X-Forwarded-For is a header the client can write itself. Each proxy appends the
address it received the request from, so only the right end of the list was added
by our own infrastructure. We walk from the right and stop at the first address
that is not one of our trusted proxies: that is the client. If the direct peer is
not trusted, the header is ignored completely, so it cannot be forged.
"""

from collections.abc import Iterable
from ipaddress import IPv4Address, IPv6Address, ip_address

from feedback_insights.settings import Network

type Address = IPv4Address | IPv6Address


def _is_trusted(addr: Address, trusted: Iterable[Network]) -> bool:
    return any(addr.version == net.version and addr in net for net in trusted)


def _parse(value: str) -> Address | None:
    try:
        return ip_address(value.strip())
    except ValueError:
        return None


def client_ip(peer: str | None, forwarded_for: str | None, trusted: Iterable[Network]) -> str:
    """Return the client address as a string ("unknown" if there is none)."""
    trusted = tuple(trusted)
    peer_addr = _parse(peer) if peer else None
    if peer_addr is None:
        return peer or "unknown"
    if not forwarded_for or not _is_trusted(peer_addr, trusted):
        return str(peer_addr)

    current = peer_addr
    for part in reversed(forwarded_for.split(",")):
        hop = _parse(part)
        if hop is None:
            # A garbage entry: everything left of it is unreliable; the last
            # good address is the best we know.
            break
        current = hop
        if not _is_trusted(hop, trusted):
            break
    return str(current)
```

`apps/api/src/feedback_insights/middleware.py`:

```python
"""The request middleware: request id, request log, metrics, last-resort errors.

It is a plain ASGI middleware, not Starlette's BaseHTTPMiddleware: that one wraps
the response in a second task, which has known problems with streaming responses
and with cancelled requests (a client that disconnects during a graceful shutdown).
"""

import logging
import re
import time
import uuid
from collections.abc import Iterable

from starlette.routing import BaseRoute, Match
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from feedback_insights.client_ip import client_ip
from feedback_insights.errors import error_body
from feedback_insights.metrics import HTTP_REQUEST_DURATION, HTTP_REQUESTS
from feedback_insights.settings import Network

request_logger = logging.getLogger("http.request")
error_logger = logging.getLogger("http.error")

# Probes and scrapes arrive every few seconds; logging them would bury the real
# traffic in Loki. Their metrics are still counted.
_QUIET_PATHS = frozenset({"/healthz", "/metrics"})

# A request id from outside is accepted only if it is short and harmless, so a
# client cannot inject newlines or huge values into our logs.
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def _header(scope: Scope, name: bytes) -> str | None:
    for key, value in scope.get("headers", []):
        if key == name:
            return bytes(value).decode("latin-1")
    return None


def _route_template(routes: Iterable[BaseRoute], scope: Scope) -> str:
    for route in routes:
        match, _ = route.matches(scope)
        if match == Match.FULL:
            return str(getattr(route, "path", "unmatched"))
    return "unmatched"


class RequestMiddleware:
    def __init__(
        self, app: ASGIApp, *, routes: Iterable[BaseRoute], trusted_proxies: tuple[Network, ...]
    ) -> None:
        self.app = app
        self.routes = routes
        self.trusted_proxies = trusted_proxies

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming_id = _header(scope, b"x-request-id")
        request_id = (
            incoming_id
            if incoming_id and _VALID_REQUEST_ID.match(incoming_id)
            else uuid.uuid4().hex
        )
        # Shared with the route handlers and the exception handlers through
        # request.state, so error bodies can carry the same id.
        scope.setdefault("state", {})["request_id"] = request_id

        status = 500
        response_started = False
        start = time.perf_counter()

        async def send_with_id(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status = message["status"]
                headers = list(message.get("headers", []))
                headers.append((b"x-request-id", request_id.encode()))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            # Last resort: anything the exception handlers did not turn into a
            # response. The stack trace goes to the log, never to the client.
            error_logger.exception("unhandled error", extra={"requestId": request_id})
            if response_started:
                raise
            status = 500
            body = error_body("internal_error", "Internal server error.", request_id)
            await send(
                {
                    "type": "http.response.start",
                    "status": 500,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode()),
                        (b"x-request-id", request_id.encode()),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
        finally:
            duration = time.perf_counter() - start
            method = scope["method"]
            path = scope["path"]
            route = _route_template(self.routes, scope)
            HTTP_REQUESTS.labels(method, route, str(status)).inc()
            HTTP_REQUEST_DURATION.labels(method, route).observe(duration)
            if path not in _QUIET_PATHS:
                peer = scope.get("client")
                request_logger.info(
                    "request",
                    extra={
                        "method": method,
                        "path": path,
                        "status": status,
                        "durationMs": round(duration * 1000, 1),
                        "ip": client_ip(
                            peer[0] if peer else None,
                            _header(scope, b"x-forwarded-for"),
                            self.trusted_proxies,
                        ),
                        "requestId": request_id,
                    },
                )
```

`apps/api/src/feedback_insights/errors.py`:

```python
"""One error format for every error response.

    {"error": {"code": "not_found", "message": "...", "requestId": "..."}}

The frontend can show `message` and handle `code` the same way for every endpoint,
and the `requestId` lets a user's screenshot be matched with the log line.
"""

import json
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


def error_payload(code: str, message: str, request_id: str | None, **extra: Any) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message, "requestId": request_id}
    error.update(extra)
    return {"error": error}


def error_body(code: str, message: str, request_id: str | None) -> bytes:
    """The same payload as raw bytes, for the middleware's last-resort 500."""
    return json.dumps(error_payload(code, message, request_id)).encode()


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _code_for(status: int) -> str:
    try:
        # 404 -> "not_found", 405 -> "method_not_allowed"
        return HTTPStatus(status).phrase.lower().replace(" ", "_").replace("-", "_")
    except ValueError:
        return "error"


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else HTTPStatus(exc.status_code).phrase
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(_code_for(exc.status_code), message, _request_id(request)),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Only where and what, never the rejected input itself: it may be a
        # password or a customer's text.
        details = [
            {
                "loc": list(err.get("loc", ())),
                "msg": err.get("msg", ""),
                "type": err.get("type", ""),
            }
            for err in exc.errors()
        ]
        payload = error_payload(
            "validation_error", "The request is not valid.", _request_id(request), details=details
        )
        return JSONResponse(status_code=422, content=payload)
```

`apps/api/src/feedback_insights/metrics.py`:

```python
"""Prometheus metrics.

The `route` label is the route template (`/api/items/{item_id}`), never the raw
path: raw paths would create a new time series for every id and overload
Prometheus. Requests that match no route share the label "unmatched".
"""

from prometheus_client import Counter, Histogram

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "HTTP requests handled, by method, route template and status code.",
    ["method", "route", "status"],
)

HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "Time to handle an HTTP request, by method and route template.",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)
```

`apps/api/src/feedback_insights/db.py`:

```python
"""The database engine.

Each process opens its own small pool. Connections are checked before use
(pool_pre_ping), because RDS and NAT gateways silently drop idle connections, and
recycled after 30 minutes for the same reason.
"""

import ssl
from typing import Any

from sqlalchemy import Engine, create_engine, text

from feedback_insights.settings import Settings

# An unreachable host (no TCP connection) counts as down after this many seconds.
# A server that accepts the connection but then hangs is caught later, by the read
# timeout (PyMySQL reads the MySQL handshake with it), after 10 seconds: still
# within the 20-second shutdown window, so a hanging probe never blocks a shutdown.
CONNECT_TIMEOUT_SECONDS = 2


def _ssl_context(settings: Settings) -> ssl.SSLContext:
    context = ssl.create_default_context(
        cafile=str(settings.db_tls_ca_path) if settings.db_tls_ca_path else None
    )
    # Verify the certificate and the host name: TLS without verification would
    # not stop a man in the middle.
    context.check_hostname = True
    context.verify_mode = ssl.CERT_REQUIRED
    return context


def create_db_engine(settings: Settings) -> Engine:
    connect_args: dict[str, Any] = {
        "connect_timeout": CONNECT_TIMEOUT_SECONDS,
        "read_timeout": CONNECT_TIMEOUT_SECONDS * 5,
        "write_timeout": CONNECT_TIMEOUT_SECONDS * 5,
    }
    if settings.db_tls:
        connect_args["ssl"] = _ssl_context(settings)
    return create_engine(
        settings.database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_recycle=1800,
        pool_size=5,
        max_overflow=5,
    )


def ping(engine: Engine) -> None:
    """Raise if the database does not answer."""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
```

`apps/api/src/feedback_insights/routes/health.py`:

```python
"""Health, readiness and metrics endpoints.

They live at the root, not under /api: CloudFront forwards only /api/* to the
backend, so these stay inside the cluster (probes and Prometheus reach the pod
directly) and /metrics is never public.
"""

import logging

from fastapi import APIRouter, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy.exc import SQLAlchemyError

from feedback_insights.db import ping

router = APIRouter(include_in_schema=False)
logger = logging.getLogger("health")


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    # Alive means the process answers. It deliberately does not check the
    # database: a database outage must not make Kubernetes restart every pod.
    return {"status": "ok"}


@router.get("/readyz")
def readyz(request: Request, response: Response) -> dict[str, str]:
    # A plain `def`: FastAPI runs it in a thread, so the blocking database call
    # does not stop the event loop.
    try:
        ping(request.app.state.engine)
    except SQLAlchemyError as exc:
        # The reason goes to the log, not to the response.
        logger.warning("database not ready", extra={"error": type(exc).__name__})
        response.status_code = 503
        return {"status": "unavailable"}
    return {"status": "ok"}


@router.get("/metrics")
async def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
```

`apps/api/src/feedback_insights/app.py`:

```python
"""The FastAPI application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from feedback_insights.db import create_db_engine
from feedback_insights.errors import install_error_handlers
from feedback_insights.middleware import RequestMiddleware
from feedback_insights.routes import health
from feedback_insights.settings import Settings

# Everything the frontend calls lives under /api: CloudFront sends /api/* to the
# backend and everything else to the static frontend.
api_router = APIRouter(prefix="/api")


def create_app(settings: Settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # The engine connects lazily: the app starts even while the database is
        # down, and /readyz reports it, instead of a crash loop.
        app.state.engine = create_db_engine(settings)
        try:
            yield
        finally:
            app.state.engine.dispose()

    app = FastAPI(
        title="Feedback Insights API",
        lifespan=lifespan,
        # The API docs stay under /api too, so they work through CloudFront.
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )
    app.state.settings = settings
    app.include_router(health.router)
    app.include_router(api_router)
    install_error_handlers(app)
    app.add_middleware(
        RequestMiddleware,
        routes=app.router.routes,
        trusted_proxies=settings.trusted_proxy_cidrs,
    )
    return app
```

`apps/api/src/feedback_insights/cli.py`:

```python
"""The single entry point of the image: `feedback-insights <command>`.

One image runs as several processes on the platform (api now; worker, migrate and
digest in later phases); the command decides which. argparse is enough for a few
subcommands and adds no dependency.
"""

import argparse
import json
import logging
import sys

import uvicorn
from pydantic import ValidationError

from feedback_insights.app import create_app
from feedback_insights.logs import configure_logging
from feedback_insights.settings import Settings

# The platform gives a pod 30 seconds after SIGTERM before it is killed; the
# brief's budget is 25. uvicorn stops taking connections at once and waits at
# most this long for running requests.
GRACEFUL_SHUTDOWN_SECONDS = 20


def load_settings() -> Settings:
    try:
        return Settings()  # type: ignore[call-arg]  # values come from the environment
    except ValidationError as exc:
        # One readable JSON line naming the bad variables, then exit 1. Only
        # field names and messages are printed, never the values: one of them
        # may be the database password.
        problems = [
            {"variable": "_".join(str(p) for p in err["loc"]).upper(), "problem": err["msg"]}
            for err in exc.errors()
        ]
        print(
            json.dumps({"level": "error", "message": "invalid configuration", "errors": problems}),
            file=sys.stderr,
        )
        raise SystemExit(1) from None


def run_api() -> None:
    settings = load_settings()
    configure_logging(settings.log_level)
    logging.getLogger("startup").info("starting api", extra={"port": settings.port})
    uvicorn.run(
        create_app(settings),
        host="0.0.0.0",  # noqa: S104  # inside a container: the pod network must reach it
        port=settings.port,
        # We read X-Forwarded-For ourselves, only from trusted proxies.
        proxy_headers=False,
        # Our own request log replaces uvicorn's plain-text access log.
        access_log=False,
        server_header=False,
        log_config=None,
        timeout_graceful_shutdown=GRACEFUL_SHUTDOWN_SECONDS,
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="feedback-insights")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("api", help="run the HTTP API on port 8080")
    args = parser.parse_args(argv)

    if args.command == "api":
        run_api()


if __name__ == "__main__":
    main()
```

`apps/api/Dockerfile`:

```dockerfile
# One image for every backend process: api, and later worker, migrate, digest.
# Base images are pinned by digest, so a rebuild gets the same bytes; Dependabot
# (phase A9) will propose updates.

# --- build: install the locked dependencies into a virtual environment --------
FROM python:3.14-slim-trixie@sha256:f184ac0582d6fbb935f7398493e0e2dc0a378afb0ee0ce9fe9cf42529e419f76 AS build

COPY --from=ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 /uv /usr/local/bin/uv

# Compile to bytecode at build time: at run time the filesystem is read-only.
# Copy files instead of hard-linking from uv's cache, which is not in the image.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Dependencies first, the code second: a code change then reuses the cached
# dependency layer.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

# --- runtime: only the virtual environment, no uv, no build tools -------------
FROM python:3.14-slim-trixie@sha256:f184ac0582d6fbb935f7398493e0e2dc0a378afb0ee0ce9fe9cf42529e419f76

# A fixed UID/GID (10001), as the platform's securityContext expects; no shell
# login and no home directory are needed.
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin app

COPY --from=build --chown=root:root /app/.venv /app/.venv

# PYTHONDONTWRITEBYTECODE: the root filesystem is read-only, .pyc files could not
# be written anyway. PYTHONUNBUFFERED: log lines reach stdout at once.
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["feedback-insights"]
CMD ["api"]
```

`apps/api/scripts/smoke-test.sh`:

```bash
#!/usr/bin/env bash
# Smoke test of the built image, the way the platform will run it:
# read-only root filesystem, a writable /tmp only, no capabilities.
#
# Checks: it starts and answers /healthz; it runs as UID 10001; its logs are JSON;
# on SIGTERM it finishes a request in flight and exits within 25 seconds.
#
# Usage: scripts/smoke-test.sh <image>   (needs docker, curl, python3)
set -euo pipefail

IMAGE="${1:?usage: $0 <image>}"
PREFIX="fi-smoke-$$"
NET="$PREFIX-net"
PORT="${SMOKE_PORT:-18080}"

cleanup() {
  docker rm -f "$PREFIX-app" "$PREFIX-db" >/dev/null 2>&1 || true
  docker network rm "$NET" >/dev/null 2>&1 || true
}
trap cleanup EXIT

fail() {
  echo "FAIL: $*" >&2
  docker logs "$PREFIX-app" >&2 || true
  exit 1
}

docker network create "$NET" >/dev/null

# A "database" that accepts the connection and never answers: /readyz then waits
# for the driver's read timeout (10 s), which gives us a request in flight when
# the SIGTERM arrives. A real MySQL would answer too fast to test the drain.
docker run -d --name "$PREFIX-db" --network "$NET" --entrypoint python "$IMAGE" -c '
import socket
s = socket.socket(); s.bind(("0.0.0.0", 3306)); s.listen()
conns = []
while True:
    conns.append(s.accept()[0])
' >/dev/null

docker run -d --name "$PREFIX-app" --network "$NET" \
  --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges \
  -p "127.0.0.1:$PORT:8080" \
  -e DB_HOST="$PREFIX-db" -e DB_NAME=smoke -e DB_USER=smoke -e DB_PASSWORD=smoke-only \
  "$IMAGE" >/dev/null

for _ in $(seq 1 40); do
  curl -fs "http://127.0.0.1:$PORT/healthz" >/dev/null && break
  sleep 0.5
done
curl -fs "http://127.0.0.1:$PORT/healthz" >/dev/null || fail "/healthz did not answer"
echo "ok: /healthz answers"

uid="$(docker exec "$PREFIX-app" id -u)"
[[ "$uid" == "10001" ]] || fail "runs as UID $uid, not 10001"
echo "ok: runs as UID 10001"

docker logs "$PREFIX-app" 2>&1 | while read -r line; do
  python3 -c 'import json, sys; json.loads(sys.argv[1])' "$line" || fail "not a JSON log line: $line"
done
echo "ok: log lines are JSON"

result_file="$(mktemp)"
curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/readyz" >"$result_file" &
curl_pid=$!
sleep 0.5

start=$(date +%s)
docker stop --time 30 "$PREFIX-app" >/dev/null # sends SIGTERM, then waits
elapsed=$(($(date +%s) - start))
wait "$curl_pid" || true

status="$(cat "$result_file")"
exit_code="$(docker inspect "$PREFIX-app" --format '{{.State.ExitCode}}')"
[[ "$status" == "503" ]] || fail "the request in flight got '$status', expected a finished 503"
[[ "$elapsed" -lt 25 ]] || fail "shutdown took ${elapsed}s (limit 25s)"
[[ "$exit_code" == "0" ]] || fail "exit code $exit_code after SIGTERM"
echo "ok: SIGTERM finished the request in flight and exited 0 after ${elapsed}s"
```

`docker-compose.yml`:

```yaml
# Local development. It grows phase by phase: ElasticMQ and the worker come in A5,
# the gateway and the frontend in A9.
#
#   cp .env.example .env    # then change the passwords
#   docker compose up --build
#   curl localhost:8080/readyz

services:
  mysql:
    image: mysql:9.7@sha256:2649e23cc0ddb47550b1d4159662390e43a2326a190ae40365479ef94bded9c0
    environment:
      MYSQL_ROOT_PASSWORD: ${MYSQL_ROOT_PASSWORD:?set it in .env}
      MYSQL_DATABASE: ${MYSQL_DATABASE:?set it in .env}
      MYSQL_USER: ${MYSQL_USER:?set it in .env}
      MYSQL_PASSWORD: ${MYSQL_PASSWORD:?set it in .env}
    command:
      [
        "--character-set-server=utf8mb4",
        "--collation-server=utf8mb4_0900_ai_ci",
      ]
    ports:
      # Only on this machine, not on the network.
      - "127.0.0.1:3306:3306"
    volumes:
      - mysql-data:/var/lib/mysql
    healthcheck:
      test:
        [
          "CMD-SHELL",
          "mysqladmin ping -h 127.0.0.1 -u root -p$$MYSQL_ROOT_PASSWORD --silent",
        ]
      interval: 5s
      timeout: 3s
      retries: 20

  api:
    build: ./apps/api
    command: ["api"]
    environment:
      DB_HOST: mysql
      DB_PORT: "3306"
      DB_NAME: ${DB_NAME:?set it in .env}
      DB_USER: ${DB_USER:?set it in .env}
      DB_PASSWORD: ${DB_PASSWORD:?set it in .env}
      LOG_LEVEL: ${LOG_LEVEL:-INFO}
    ports:
      - "127.0.0.1:8080:8080"
    # The same limits as on the platform: read-only root, only /tmp writable,
    # no Linux capabilities.
    read_only: true
    tmpfs:
      - /tmp
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    depends_on:
      mysql:
        condition: service_healthy

volumes:
  mysql-data:
```

`.github/workflows/ci.yml`:

```yaml
# The checks every pull request must pass. The job names (backend, image, lint)
# are the required status checks of the main branch ruleset: renaming a job means
# updating .github/rulesets/main.json too.
name: ci

on:
  pull_request:
  push:
    branches: [main]

# No permissions by default; each job asks only for what it needs.
permissions: {}

# A new push to the same pull request cancels the run that is now outdated.
concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true

jobs:
  backend:
    name: backend
    runs-on: ubuntu-24.04
    timeout-minutes: 15
    permissions:
      contents: read
    services:
      # The same MySQL as production, as the brief's lessons ask: the tests that
      # find real bugs run against a real database.
      mysql:
        image: mysql:9.7@sha256:2649e23cc0ddb47550b1d4159662390e43a2326a190ae40365479ef94bded9c0
        env:
          MYSQL_ROOT_PASSWORD: test-only-password
          MYSQL_DATABASE: feedback_test
        ports:
          - 3307:3306
        options: >-
          --health-cmd "mysqladmin ping -h 127.0.0.1 -u root -ptest-only-password --silent"
          --health-interval 5s --health-timeout 3s --health-retries 30
    defaults:
      run:
        working-directory: apps/api
    env:
      TEST_DATABASE_URL: mysql+pymysql://root:test-only-password@127.0.0.1:3307/feedback_test
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2
        with:
          version: "0.13.15"
          # No cache: a cache written by one pull request could be read by
          # another; the install is fast enough without it.
          enable-cache: false
      - name: Install (exactly the locked versions)
        run: uv sync --frozen
      - name: Ruff lint
        run: uv run ruff check .
      - name: Ruff format
        run: uv run ruff format --check .
      - name: Type check
        run: uv run mypy
      - name: Tests (against MySQL 9.7)
        run: uv run pytest

  image:
    name: image
    runs-on: ubuntu-24.04
    timeout-minutes: 15
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: Build
        run: docker build --tag feedback-insights-api:ci apps/api
      - name: Smoke test (read-only, UID 10001, JSON logs, graceful shutdown)
        run: apps/api/scripts/smoke-test.sh feedback-insights-api:ci

  lint:
    name: lint
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: actionlint
        env:
          ACTIONLINT_VERSION: 1.7.12
          # From the release's checksums file: the download is checked before it runs.
          ACTIONLINT_SHA256: 8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8
        run: |
          archive="actionlint_${ACTIONLINT_VERSION}_linux_amd64.tar.gz"
          curl -fsSLO "https://github.com/rhysd/actionlint/releases/download/v${ACTIONLINT_VERSION}/${archive}"
          echo "${ACTIONLINT_SHA256}  ${archive}" | sha256sum --check --strict
          tar -xzf "${archive}" actionlint
          ./actionlint -color
      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2
        with:
          version: "0.13.15"
          enable-cache: false
      - name: zizmor (workflow security)
        env:
          # Read-only token for zizmor's online checks (e.g. known-vulnerable actions).
          GH_TOKEN: ${{ github.token }}
        run: uvx zizmor==1.33.1 --format plain .github/workflows
      - uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7.2.0
        with:
          node-version: "24"
      - name: Prettier (Markdown and YAML)
        run: npx --yes prettier@3.10.3 --check "**/*.{md,yml,yaml}"
```

`.github/rulesets/main.json`:

```json
{
  "name": "main",
  "target": "branch",
  "enforcement": "active",
  "bypass_actors": [],
  "conditions": {
    "ref_name": {
      "include": ["~DEFAULT_BRANCH"],
      "exclude": []
    }
  },
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" },
    {
      "type": "pull_request",
      "parameters": {
        "required_approving_review_count": 0,
        "dismiss_stale_reviews_on_push": false,
        "require_code_owner_review": false,
        "require_last_push_approval": false,
        "required_review_thread_resolution": true
      }
    },
    {
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": true,
        "do_not_enforce_on_create": false,
        "required_status_checks": [
          { "context": "backend", "integration_id": 15368 },
          { "context": "image", "integration_id": 15368 },
          { "context": "lint", "integration_id": 15368 }
        ]
      }
    }
  ]
}
```
