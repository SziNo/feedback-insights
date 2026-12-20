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

`CLAUDE.md`:

```markdown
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

| Area              | Checks                                                                             |
| ----------------- | ---------------------------------------------------------------------------------- |
| backend           | `ruff check`, `ruff format --check`, `pytest` against a real MySQL 9.7, type hints |
| frontend          | `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`                   |
| Docker            | the image builds, runs as a non-root user and starts                               |
| workflows         | `actionlint`, `uvx zizmor` clean                                                   |
| Markdown and YAML | `npx --yes prettier@3 --check`                                                     |

Report results honestly: a check that could not run is "not run" with the reason, never "passed".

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
- AI: Amazon Bedrock Converse, **Claude Haiku 4.5** through the `eu.` inference profile by default; the model ID comes
  from an environment variable.
- Queue: SQS + DLQ; locally ElasticMQ.

## Phases

A0 repository · A1 backend skeleton, minimal CI, ruleset · A2 data model, generator · A3 login and roles · A4 import,
list, search, export · A5 fake provider, masking, queue, worker, eval · A6 Bedrock provider · A7 corrections,
reprocessing, digest · A8 frontend · A9 full compose, Dependabot · (A10) natural-language filter.
```
