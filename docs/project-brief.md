# Feedback Insights: the brief for Claude Code

> **Note:** this is the original brief the project started from, kept unchanged. Decisions made later (versions, the
> renumbered phases, new features) are in [`project-notes.md`](project-notes.md).

> Read this whole file before doing anything. It is the brief of the project: who I am, what we build, how you work,
> in which order, and what an earlier project taught us. If something said later in our conversation contradicts this
> file, the later word wins. Start with section 9, "How to start".

---

## 1. Context: who I am, and why this project is an experiment

- I am **Szino** (GitHub: `SziNo`), a junior DevOps engineer. **Talk to me in Hungarian.** Everything in the
  repository (code, comments, docs, commit messages, pull requests) is in **English**, in plain, simple language.
- I built my own EKS platform, `eks-platform-template` (https://github.com/SziNo/eks-platform-template), and a first
  project on it, `helpdesk-cloud-native` (https://github.com/SziNo/helpdesk-cloud-native). Both were built in a chat,
  step by step, with me typing every line. The helpdesk app itself was my own app, rewritten for the platform.
- **This project is an experiment:** can Claude Code build a meaningful, production-grade application on its own,
  from a brief, that then runs on that platform? **You build the application** (this repository). **Putting it on
  the platform** (Terraform, Kubernetes manifests, the deploy, the live test) **is done later by me, in a chat, by
  hand**, in a separate repository made from the template. Design the app so that step is easy (section 6).
- So the bar is high: clean structure, tests that mean something, security by default, docs a reviewer can follow.
  I will review every phase before it is merged. Where you had to guess or choose, say so.

## 2. How you work

### Phases, plans, reviews

- **One phase at a time** (section 8). Before a phase: **plan mode**, a short plan (files, order, decisions with the
  rejected alternatives), and **wait for my OK**. Then build it, run every check, update the docs, open a pull request.
- **Stop after every phase.** I review the pull request and merge it myself. **Never merge, never push to `main`
  directly, never force-push.**
- Use a task list for the steps of a phase, so I can follow where you are.
- **Ask when a decision is mine** (scope, a paid service, anything hard to undo). Decide yourself where best practice
  is clear, and write the reason in the notes.
- **Small, reviewable pull requests:** one phase, or part of one if it grows big. A pull request description says
  what, why, how it was checked, and what is left.

### Checks before every pull request

- Backend: `ruff check`, `ruff format --check`, `pytest` (against a real MySQL, section 7), type hints everywhere.
- Frontend: `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`.
- Docker: the image builds; it runs as a non-root user and starts.
- Workflows: `actionlint` and `zizmor` clean.
- Markdown and YAML: `npx --yes prettier@3 --check`.
- **Report the results honestly.** A check you could not run is listed as "not run" with the reason, never as passed.

### Documentation (in every pull request)

- **`docs/project-notes.md`:** every phase in order: what was built, **why** (each decision with its rejected
  alternatives and the reason), **how it works** (with short code excerpts), and what came out (test counts, sizes,
  timings). **Every phase ends with "### The code, with its comments":** the important files of the phase, whole,
  with their comments, so the reasons and the code can be read in one place.
- **`docs/project-questions.md`:** check questions for me, phase by phase, with the answers under `<details>`. Ask the
  questions that make me understand what you built (why this design, what would break without it). This is how I
  learn from a project I did not type.
- **`docs/claude-code-log.md`:** the experiment's record, short, per phase: what you did on your own, where you were
  unsure, what I had to correct, what went wrong and how it was found. Honest, not promotional.
- **`README.md`:** what the app is, its architecture, how to run it locally, how to test it. Kept up to date.
- Code comments say **why**, not what.

### Security (the repository is public)

- **Never in git:** secrets or real values: `.env`, `*.pem`, `*.key`, credentials, dumps of real data. Only
  `*.example` files. Set up `.gitignore` in phase A0, before the first commit.
- **No hard-coded account IDs, ARNs, e-mail addresses or names.** Examples use `123456789012`, `my-user`,
  `admin@example.com`, `203.0.113.10`.
- **Never read or print my local credentials** (`~/.aws`, `~/.config/gh`, tokens in the environment). AWS calls
  from the code use the default credential chain; you do not call real AWS services (section 5.5).
- **GitHub Actions:** `permissions: {}` at the top of every workflow, each job asks only for what it needs; every
  action pinned to a full commit SHA (look it up with `gh api`, write the version in a comment); `persist-credentials:
false` on checkout; never `pull_request_target` with a checkout of the pull request; no self-hosted runners.
- **Dependencies:** pinned through lock files (`uv.lock`, `package-lock.json`); Dependabot for pip, npm, Docker and
  GitHub Actions.
- Ask before installing anything outside the project (global tools, system packages).

### Cost

- Nothing in this repository creates paid cloud resources. The `bedrock` provider is tested with stubs; a real call
  happens only if I run it myself, and you tell me beforehand what it would cost.

---

## 3. What we build

**Feedback Insights:** a company's **existing customer feedback** (reviews, complaints, survey answers, chats) is
tagged by an **AI model** (sentiment, topics from a fixed list, urgency, a one-line summary). The tags go into
**plain database columns**, so everything can be **filtered, searched and analysed over time** with SQL. **It is not
a chatbot.** It should be more useful and look better than the helpdesk, but not be much bigger.

The users are the company's customer-experience team: they import the feedback, read the trends on a dashboard,
find the urgent cases, and correct the AI where it is wrong.

---

## 4. The application

### 4.1 Stack

| Part           | Choice (check the newest stable version when you start)                                    | Why                                                                                     |
| -------------- | ------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------- |
| backend        | **Python 3.13, FastAPI**, Pydantic v2, pydantic-settings                                   | Pydantic also validates the model's JSON output strictly; boto3 for Bedrock             |
| database layer | **SQLAlchemy 2** + **Alembic**, PyMySQL                                                    | migrations are a separate command, run by a Kubernetes Job later (never at app start)   |
| database       | **MySQL 8.4 LTS**, `utf8mb4`                                                               | deliberately not PostgreSQL again; a FULLTEXT index for text search                     |
| queue          | **Amazon SQS** + a dead-letter queue; locally **ElasticMQ** (an SQS-compatible container)  | the cloud-native asynchronous pattern, runnable locally without AWS                     |
| AI             | **Amazon Bedrock**, the Converse API, Claude Haiku 4.5 through the `eu.` inference profile | cheap, fast, stays in the EU; a forced tool definition gives JSON that follows a schema |
| frontend       | **React + TypeScript + Vite**, TanStack Query, a chart library (e.g. Recharts)             | the same frontend stack as the helpdesk, plus a dashboard                               |
| tooling        | `uv`, `ruff`, `pytest`; `npm`, ESLint, Vitest, Prettier                                    | the same commands locally and in CI                                                     |

### 4.2 The data: generated, plus import

- **The fictional company:** a European online **electronics shop** (we invent a name together; no real company or
  brand). Channels: `email`, `app_review`, `survey`, `chat`. Product categories such as laptops, phones, accessories,
  home appliances.
- **A generator script** produces about **2,000 to 5,000** English feedback items once, with **built-in trends** so the
  dashboard has something to find (a month when delivery complaints jump; battery complaints rising after a product
  update; a price change that shifts the sentiment). Seeded, reproducible. Its output (a CSV) and the script are in
  the repository. The data is ours, no licence problem.
- **Why not a downloaded dataset:** the popular review datasets are often licensed for research only and may not be
  republished; this repository is public. The README says openly that the data is generated.
- **CSV import** in the app, so any company's existing data can be loaded: validation (required columns, size limit,
  encoding), de-duplication by `external_id` or a content hash, an import job with its status.

### 4.3 Features

| #   | Feature                                  | What the user sees or does                                                                                                                          |
| --- | ---------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | login, two roles                         | **admin** (import, reprocessing, users) and **analyst** (read, filter, correct tags). No public sign-up: an internal tool                           |
| 2   | import                                   | upload a CSV, a preview with the errors, the import's status (new, duplicate, invalid rows)                                                         |
| 3   | list, filters, search                    | date range, channel, product, sentiment, topic, urgency, status; free-text search (MySQL FULLTEXT); paging, sorting                                 |
| 4   | detail, human correction                 | the text and the AI's tags; an analyst can correct them, and **the AI never overwrites a human correction** (`source: human`)                       |
| 5   | dashboard                                | KPIs, sentiment over time, the top topics, topic by sentiment, the queue of urgent items                                                            |
| 6   | weekly AI digest                         | a scheduled command writes what changed this week (e.g. "delivery complaints up 40%"), shown on the dashboard                                       |
| 7   | export                                   | the filtered list as CSV                                                                                                                            |
| 8   | reprocessing (admin)                     | after a new prompt or model version, selected items go back to the queue; every tag records `model_id` and `prompt_version`                         |
| 9   | (optional, last) natural-language filter | "negative delivery complaints from March" → a validated JSON filter → the filter fields filled in, visible and editable. The model never writes SQL |

### 4.4 Data model (a starting point; refine it in phase A2)

- `feedback`: id, `external_id`, `channel`, `product`, `language`, `text`, `received_at`, `status` (`new`, `queued`,
  `processing`, `done`, `failed`), `sentiment` (`negative`, `neutral`, `positive`), `sentiment_score`, `urgency`
  (`low`, `medium`, `high`), `summary`, `processed_at`, `model_id`, `prompt_version`, `human_reviewed`; a FULLTEXT
  index on `text`.
- `topic`: a **fixed list** of about ten (`delivery`, `price`, `quality`, `battery`, `customer_service`, `returns`,
  `usability`, ...). The model may **only choose from it**: that keeps the tags filterable with SQL and checkable.
- `feedback_topic`: the link table, with `source` (`ai` or `human`) and `confidence`.
- `import_job`, `weekly_digest`, `user`.

### 4.5 The AI processing

```text
import / new item → MySQL (status: new) → SQS message (the item ids) → worker → Bedrock (tags) → MySQL (status: done)
                                                                         ↘ failed too many times → DLQ, status: failed
```

- **A swappable provider:** one interface, two implementations. **`fake`**: deterministic, keyword-based, free, for
  local runs and tests. **`bedrock`**: the real one. An environment variable chooses.
- **Output bound to a schema:** the Converse API with a tool definition the model must use (a JSON schema); Pydantic
  validates the result again (enums: only the topic list, the sentiment and urgency values).
- **Batching:** one call tags several items (e.g. 10): fewer calls, lower cost.
- **Prompt injection:** the feedback text is **data, not instructions**. The system prompt says so, the output can only
  hold the fields of the schema, and the model has no tool that does anything. A test proves it with a feedback text
  that "gives orders".
- **Idempotency:** SQS delivers at least once, so a message may come twice. The worker decides by the item's status
  and never overwrites a `human` tag.
- **Failures:** a visibility timeout longer than the longest processing; Bedrock throttling (HTTP 429) is retried with
  backoff; after N receives the message goes to the dead-letter queue and the item is marked `failed`.

### 4.6 Local development

- `docker compose`: `mysql`, `elasticmq`, `migrate`, `api`, `worker`, and a `gateway` (nginx) that stands in for
  CloudFront: `/` serves the frontend's `dist/`, `/api` goes to the backend. AI: the `fake` provider, no AWS needed.
- The backend and the Vite dev server can also run on their own for development.

---

## 5. Where it will run, so you design for it

The platform (my template) runs this app later. You do **not** write Terraform, Kubernetes manifests or deploy
workflows here; but these facts shape the app:

| Later, on AWS                                                                                     | What it means for the app now                                                                                |
| ------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| EKS, pods on spot nodes that can disappear with a 2-minute warning                                | stateless processes, graceful shutdown on SIGTERM, nothing kept only in memory                               |
| the frontend on S3 + CloudFront; CloudFront sends `/api/*` to the backend                         | a static build; the frontend calls **relative** `/api/...` paths; the backend serves everything under `/api` |
| RDS MySQL with TLS, the password from Secrets Manager (as an environment variable)                | the database URL parts and TLS from environment variables; the CA bundle can be given by path                |
| SQS + DLQ; Bedrock; AWS access through **EKS Pod Identity**                                       | boto3's default credential chain, the region from the environment, **no access keys** anywhere               |
| one image, run as `api`, `worker`, `migrate` (a Job before every deploy) and `digest` (a CronJob) | **one image**, the command decides; migrations never at start                                                |
| Argo CD (GitOps); a Horizontal Pod Autoscaler on `api`                                            | `api` must be safe to run as 2 to 6 copies; `worker` as several copies (the queue shares the work)           |
| Prometheus, Loki, Grafana                                                                         | JSON logs on stdout, `/metrics` in Prometheus format                                                         |

### 5.1 The platform contract (from the helpdesk project; follow it from the first commit)

- **Port 8080**, a **non-root user (UID 10001)**, a **read-only root filesystem** (only `/tmp` writable).
- **JSON logs** on stdout. The request log has `logger`, `method`, `path`, `status`, `durationMs`, `ip`; the worker
  logs batches (size, processed, failed, duration).
- **`/healthz`** (the process is alive) and **`/readyz`** (the database answers), answered **before** any host check.
  The worker has a small HTTP endpoint for its health too.
- **`/metrics`** (Prometheus): requests, items processed and failed, Bedrock call durations, queue receive errors.
- **Graceful shutdown:** on SIGTERM the API finishes its requests, the worker finishes its batch and takes no new one,
  within 25 seconds.
- **Configuration only from environment variables** (pydantic-settings), validated at start with a clear error.
- **The client IP** from `X-Forwarded-For`, trusted only from private address ranges (configurable).
- **Tests against a real MySQL**, the same version as production: `docker run ... mysql:8.4 -p 3307:3306` and a
  `TEST_DATABASE_URL`. That pattern worked; a compose service for tests did not.

---

## 6. The repository

- **This folder** (`~/codecool/FutureProjects/feedback-insights`) becomes the repository **`SziNo/feedback-insights`**,
  public, made in phase A0.
- **Layout:** `apps/api/` (the backend: API, worker, migrations, the digest, the generator script; one Dockerfile),
  `apps/frontend/`, `docker-compose.yml`, `gateway/` (the local nginx), `.github/workflows/`, `docs/`.
- The same `apps/` layout as the template, so that later the folders can be copied into the platform repository
  (`feedback-insights-cloud-native`, made from the template) without changes.
- **`CLAUDE.md`** (made in A0): the standing rules of section 2 and the platform contract of 5.1, short, so every
  session of Claude Code starts with them.
- **This file** moves to `docs/project-brief.md` in A0: the brief the project started from.

---

## 7. Lessons from the helpdesk project (do not repeat them)

1. A process that runs before the app (the migration) gets its **own** identity and needs nothing that only the app
   creates: the first deploy goes into an empty environment.
2. Two copies of a service must survive one node disappearing: no state in the process, safe to run twice.
3. `apps/backend/README.md`-style docs per app (endpoints, settings, how to test) saved a lot of questions later.
4. The tests that found real bugs were the ones against a real database, not mocks.
5. A count in a README (tests, endpoints) goes stale: update it in the same pull request, or do not write it.
6. The request log's fields were the whole basis of the Grafana dashboard: keep them stable and documented.

---

## 8. Phases

Each phase ends with a pull request, the docs updated (notes, questions, the experiment log) and my review.

| Phase  | What                                                                                                                                                                                                     |
| ------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **A0** | the repository: `git init`, `.gitignore`, `gh repo create SziNo/feedback-insights --public --source .`; `CLAUDE.md`; `docs/` with the three docs; this file → `docs/project-brief.md`; a README skeleton |
| **A1** | the backend skeleton: settings, JSON logs, health, metrics, the request log, error handling, the Dockerfile (8080, 10001, read-only), the first tests, ruff                                              |
| **A2** | the data model, Alembic, the generator script and the sample CSV (we choose the company's name first)                                                                                                    |
| **A3** | import, the list with filters, FULLTEXT search, export                                                                                                                                                   |
| **A4** | the provider interface, the `fake` provider, the SQS client (ElasticMQ), the worker, idempotency, the DLQ                                                                                                |
| **A5** | the `bedrock` provider (Converse, the forced tool schema, batching, retries), tested with botocore stubs; a cost estimate per 1,000 items                                                                |
| **A6** | login and the two roles, human corrections, reprocessing                                                                                                                                                 |
| **A7** | the frontend: list, detail, dashboard, import, the weekly digest                                                                                                                                         |
| **A8** | the weekly digest command; the full `docker compose`; the CI (backend with a MySQL service, frontend, image build, workflow lint) and the repository's ruleset with required checks; Dependabot          |
| (A9)   | optional: the natural-language filter                                                                                                                                                                    |

After A8 the experiment's part is done. The platform phases (the tfvars, `terraform/app` with RDS MySQL, SQS, the
CloudFront VPC origin, Pod Identity roles; the manifests with an HPA; Argo CD; the live test) happen in the platform
repository, in a chat, by me.

---

## 9. How to start

1. Read this whole file. If something is unclear or you think it is wrong, **ask first**.
2. Check with me, one by one, the four choices I left open: the repository name (section 6), the generated data and
   the company's story (4.2), the features and the two roles (4.3), the phases (8). Tell me if a version or a service
   in this brief is out of date.
3. Then phase **A0**, in plan mode first.
