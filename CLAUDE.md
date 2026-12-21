# CLAUDE.md

Standing rules for every Claude Code session in this repository. The full brief is
[`docs/project-brief.md`](docs/project-brief.md); later decisions are in [`docs/project-notes.md`](docs/project-notes.md).
If the two disagree, the notes win (they are newer).

## Language

- Talk to Szino in **Hungarian**.
- Everything in the repository (code, comments, docs, commit messages, pull requests) is in **English**, plain and simple.
- Code comments say **why**, not what.

## How to work

- **One phase at a time.** Before a phase: plan mode, a short plan (files, order, decisions with rejected alternatives),
  then **wait for Szino's OK**.
- Use a task list for the steps of a phase.
- Each phase ends with a pull request from its own branch. **Then stop.**
- **Never merge. Never push to `main`. Never force-push.** Szino reviews and merges.
- Ask when a decision is Szino's (scope, a paid service, anything hard to undo). Decide yourself where best practice is
  clear, and write the reason in the notes.
- Ask before installing anything outside the project. Run `zizmor` with `uvx zizmor`.

## Checks before every pull request

| Area              | Checks                                                                                  |
| ----------------- | --------------------------------------------------------------------------------------- |
| backend           | `ruff check`, `ruff format --check`, `mypy` (strict), `pytest` against a real MySQL 9.7 |
| frontend          | `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`                        |
| Docker            | the image builds, runs as a non-root user and starts                                    |
| workflows         | `actionlint`, `uvx zizmor` clean                                                        |
| Markdown and YAML | `npx --yes prettier@3 --check`                                                          |

The same checks run in CI (`.github/workflows/ci.yml`); the `main` ruleset requires them.
Report results honestly: a check that could not run is "not run" with the reason, never "passed".

- **Never pipe a check's output without `set -o pipefail`** (or without saving `$?` / `${PIPESTATUS[0]}` first):
  `pytest | tail` exits 0 even when the tests fail. This hid a failing run twice in A6.
- **Commit only after an explicit "all green"**: every check above run, each exit code seen and stated as 0. A check
  that failed, flaked or was skipped means no commit until it is fixed or reported to Szino.

## Documentation, in every pull request

- `docs/project-notes.md`: what was built, why (decisions with rejected alternatives), how it works (short excerpts),
  results (test counts, sizes, timings). Every phase ends with `### The code, with its comments`.
- `docs/project-questions.md`: check questions for Szino, answers under `<details>`.
- `docs/claude-code-log.md`: short and honest: what Claude did alone, where it was unsure, what Szino corrected, what
  went wrong.
- `README.md` kept up to date. A count (tests, endpoints) is updated in the same pull request, or not written.

## Security (the repository is public)

- Never in git: `.env`, keys, credentials, real data. Only `*.example` files.
- No real account IDs, ARNs, e-mail addresses or names in code or docs. Use `123456789012`, `my-user`,
  `admin@example.com`, `203.0.113.10`.
- Never read or print local credentials (`~/.aws`, `~/.config/gh`, tokens in the environment). AWS through the default
  credential chain only. No calls to real AWS services; a paid call is run only by Szino, after a cost estimate.
- GitHub Actions: `permissions: {}` at the top, least privilege per job, actions pinned to a full commit SHA (version in
  a comment), `persist-credentials: false`, no `pull_request_target` with a checkout of the PR, no self-hosted runners.
- Dependencies pinned through `uv.lock` and `package-lock.json`.

## Platform contract (the app later runs on EKS)

- Port **8080**, non-root user **UID 10001**, read-only root filesystem (only `/tmp` writable).
- **One image**; the command decides: `api`, `worker`, `migrate`, `digest`. Migrations never run at app start.
- JSON logs on stdout. Request log fields: `logger`, `method`, `path`, `status`, `durationMs`, `ip` (keep them stable).
- `/healthz` (alive) and `/readyz` (database answers), before any host check. The worker has a small health endpoint.
- `/metrics` in Prometheus format.
- Graceful shutdown on SIGTERM within 25 seconds; nothing kept only in memory; safe to run several copies.
- Configuration only from environment variables (pydantic-settings), validated at start.
- Client IP from `X-Forwarded-For`, trusted only from private ranges (configurable).
- The frontend calls relative `/api/...` paths; the backend serves everything under `/api`.
- AWS: boto3 default credential chain (Pod Identity later), region from the environment, no access keys.

## Decided versions and services

- Python **3.14**, FastAPI, SQLAlchemy 2, Alembic, PyMySQL (+ `cryptography` for `caching_sha2_password`).
- MySQL **9.7 LTS**, locally and in tests (`docker run ... mysql:9.7 -p 3307:3306`, `TEST_DATABASE_URL`).
- AI: Amazon Bedrock Converse, **Amazon Nova Lite** through the EU inference profile by default
  (`eu.amazon.nova-lite-v1:0`, prompt `bedrock-3`); the model ID comes from an environment variable (`BEDROCK_MODEL_ID`).
  Claude Haiku 4.5 is the documented alternative; it needs Anthropic's use case form, submitted once by the account
  owner in the Bedrock console.
- Queue: SQS + DLQ; locally ElasticMQ.

## Phases

A0 repository · A1 backend skeleton, minimal CI, ruleset · A2 data model, generator · A3 login and roles · A4 import,
list, search, export · A5a provider interface, fake provider, masking, eval · A5b queue, worker, dead-letter queue ·
A6 Bedrock provider · A7 corrections, reprocessing, digest · A8a frontend frame, login, list, detail · A8b dashboard,
mismatch view, digests, admin pages · A9 wrap-up: docs, the platform hand-over list, the visible AI · (A10)
natural-language filter, AI digest paragraph.

The gateway, the CSP (a CloudFront response headers policy) and Dependabot are not in this repository: they belong to
the platform repository (see "Before the platform" in the notes).
