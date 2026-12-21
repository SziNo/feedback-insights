# Feedback Insights

Feedback Insights helps a customer-experience team understand the feedback a company already has: reviews, complaints,
survey answers and chats. An AI model tags every item (sentiment, topics from a fixed list, urgency, a one-line
summary). The tags are stored in plain database columns, so the team can filter, search and follow trends over time
with SQL. It is not a chatbot.

> **Status:** under construction. The backend is done: login and the two roles, the CSV import, the filtered list with
> full-text search and the export, AI tagging through a queue and a worker (Amazon Bedrock), human corrections,
> reprocessing and the weekly digest (A1–A7). The frontend's first half is here (A8a): the login with the password
> change, the filtered and searchable list, the export, and an item's detail with the human correction. The dashboard
> and the admin pages come in A8b.

## The data is generated

The sample company, **Ohmora**, a European online electronics shop, and all of its products are **fictional**. Any
resemblance to a real company, brand or product is coincidental. The sample feedback is produced by a seeded generator
script in this repository, with built-in trends for the dashboard to find. No real customer data and no downloaded
dataset is used. The files, their columns and the trends: [`apps/api/sample-data/`](apps/api/sample-data/README.md).

## Architecture

```text
import → MySQL (status: new) → the worker's dispatcher → SQS (one message per item) → worker → AI provider (tags)
                                                                                     → MySQL (status: done)
                                     a message that fails every delivery → DLQ → the worker's drain → status: failed
```

The API never touches the queue: the worker's dispatcher sends a message for every new item (the `new` status is the
outbox). The `bedrock` provider tags with a model on Amazon Bedrock (Amazon Nova Lite by default, EU inference profile). The
frontend is a static React build that calls the API under relative `/api` paths, so one origin serves both (Vite's proxy
locally, the gateway in A9, CloudFront on AWS).

A person can correct an item's tags, and the AI never overwrites a correction. After a prompt or model change an admin
puts the old version's items back for tagging (a dry run with a cost estimate first). A weekly `digest` command writes
what changed against the four weeks before. Its sentences come from templates, not from a model: the brief planned an
AI-written digest, and that is deliberately postponed to the optional A10.

| Part     | Choice                                                                                        |
| -------- | --------------------------------------------------------------------------------------------- |
| backend  | Python 3.14, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic                                      |
| database | MySQL 9.7 LTS, FULLTEXT search                                                                |
| queue    | Amazon SQS with a dead-letter queue; locally ElasticMQ                                        |
| AI       | a swappable provider: `fake` (keyword-based, free, local) or `bedrock` (Amazon Nova Lite, EU) |
| frontend | React 19, TypeScript, Vite, TanStack Query, React Router, Tailwind CSS v4                     |

One container image runs as `api`, `worker`, `migrate` or `digest`. The app is built to run later on an EKS platform
made from [`SziNo/eks-platform-template`](https://github.com/SziNo/eks-platform-template); the cloud setup (Terraform,
Kubernetes manifests, deploy) will live in a separate repository made from that template, `feedback-insights-cloud-native`.

## Phases

| Phase | What                                                                      | Status          |
| ----- | ------------------------------------------------------------------------- | --------------- |
| A0    | the repository, rules and docs                                            | done            |
| A1    | backend skeleton, minimal CI, branch ruleset                              | done            |
| A2    | data model, migrations, the data generator                                | done            |
| A3    | login and the two roles (admin, analyst)                                  | done            |
| A4    | import, list with filters, full-text search, export                       | done            |
| A5    | the provider interface, the `fake` provider, masking, queue, worker, eval | done (A5a, A5b) |
| A6    | the `bedrock` provider                                                    | done            |
| A7    | human corrections, reprocessing, the weekly digest                        | done            |
| A8    | the frontend                                                              | done (A8a, A8b) |
| A9    | the full `docker compose`, Dependabot                                     |                 |
| (A10) | optional: natural-language filter, an AI-written digest paragraph         |                 |

## Run it locally

In this order, from the repository's root (tried step by step):

```bash
cp .env.example .env        # 1. then change the passwords in .env
docker compose up --build -d   # 2. MySQL 9.7, ElasticMQ, the migration, the API (:8080) and the worker (:8081)
curl localhost:8080/readyz     #    {"status":"ok"} once the API is up
docker compose run --rm api create-admin --username admin   # 3. the first admin; asks for a password
docker compose run --rm -v "$PWD/apps/api/sample-data:/data:ro" api import-csv /data/feedback.csv   # 4. 4,000 sample items
cd apps/frontend && npm ci && npm run dev   # 5. http://localhost:5173, log in with the admin
```

- **Without `.env`,** compose stops before starting anything, with
  `required variable ... is missing a value: no .env file? Run cp .env.example .env`. Copy the file (step 1) and run
  `docker compose up` again.
- **The commands:** the image's entrypoint is the `feedback-insights` command, so the subcommand (`create-admin`,
  `import-csv`, `digest`) comes straight after the service name: `docker compose run --rm api create-admin`, not
  `... api feedback-insights create-admin`.
- **The sample data is not in the image,** so step 4 mounts its folder at `/data`, read-only.
- Until the gateway arrives in A9, Vite's dev server (step 5) serves the frontend and proxies `/api` to the API.

Optional, after step 4:

```bash
curl -s localhost:8081/metrics | grep worker_items_total   # the worker tags the items, about a minute with the fake provider
docker compose run --rm api digest --week 2026-11-29 --weeks 78   # weekly digests for the sample's 18 months
```

How to run the API and the worker without Docker, the settings and the tests: [`apps/api/README.md`](apps/api/README.md).
The frontend's structure and checks: [`apps/frontend/README.md`](apps/frontend/README.md).

## CI

Every pull request runs four checks, which the `main` branch ruleset requires
([`.github/rulesets/main.json`](.github/rulesets/main.json)):

| Check      | What                                                                                               |
| ---------- | -------------------------------------------------------------------------------------------------- |
| `backend`  | ruff, mypy (strict), pytest against MySQL 9.7 and ElasticMQ                                        |
| `frontend` | ESLint, Prettier, TypeScript, Vitest, the build, and the API types against the OpenAPI document    |
| `image`    | builds the image and smoke-tests the api and the worker (read-only, UID 10001, JSON logs, SIGTERM) |
| `lint`     | actionlint, zizmor, Prettier                                                                       |

## Documentation

- [`docs/project-brief.md`](docs/project-brief.md): the original brief.
- [`docs/project-notes.md`](docs/project-notes.md): every phase, its decisions and its code.
- [`docs/project-questions.md`](docs/project-questions.md): check questions with answers.
- [`docs/claude-code-log.md`](docs/claude-code-log.md): the record of the experiment (this app is built by Claude Code).

## License

[MIT](LICENSE)
