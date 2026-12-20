# Feedback Insights

Feedback Insights helps a customer-experience team understand the feedback a company already has: reviews, complaints,
survey answers and chats. An AI model tags every item (sentiment, topics from a fixed list, urgency, a one-line
summary). The tags are stored in plain database columns, so the team can filter, search and follow trends over time
with SQL. It is not a chatbot.

> **Status:** under construction. Phase A0 (the repository) is done; the application code comes in the next phases.

## The data is generated

The sample company, **Ohmora**, a European online electronics shop, and all of its products are **fictional**. Any
resemblance to a real company, brand or product is coincidental. The sample feedback is produced by a seeded generator
script in this repository, with built-in trends for the dashboard to find. No real customer data and no downloaded
dataset is used.

## Architecture (planned)

```text
import / new item → MySQL (status: new) → SQS message (item ids) → worker → AI provider (tags) → MySQL (status: done)
                                                                          ↘ failed too many times → DLQ, status: failed
```

| Part     | Choice                                                                                        |
| -------- | --------------------------------------------------------------------------------------------- |
| backend  | Python 3.14, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic                                      |
| database | MySQL 9.7 LTS, FULLTEXT search                                                                |
| queue    | Amazon SQS with a dead-letter queue; locally ElasticMQ                                        |
| AI       | a swappable provider: `fake` (keyword-based, free, local) or `bedrock` (Claude Haiku 4.5, EU) |
| frontend | React, TypeScript, Vite, TanStack Query, a chart library                                      |

One container image runs as `api`, `worker`, `migrate` or `digest`. The app is built to run later on an EKS platform;
the cloud setup lives in a separate repository.

## Phases

| Phase | What                                                                      | Status |
| ----- | ------------------------------------------------------------------------- | ------ |
| A0    | the repository, rules and docs                                            | done   |
| A1    | backend skeleton, minimal CI, branch ruleset                              | next   |
| A2    | data model, migrations, the data generator                                |        |
| A3    | login and the two roles (admin, analyst)                                  |        |
| A4    | import, list with filters, full-text search, export                       |        |
| A5    | the provider interface, the `fake` provider, masking, queue, worker, eval |        |
| A6    | the `bedrock` provider                                                    |        |
| A7    | human corrections, reprocessing, the weekly digest                        |        |
| A8    | the frontend                                                              |        |
| A9    | the full `docker compose`, Dependabot                                     |        |
| (A10) | optional: natural-language filter                                         |        |

How to run and test it locally will be described here from phase A1 on.

## Documentation

- [`docs/project-brief.md`](docs/project-brief.md): the original brief.
- [`docs/project-notes.md`](docs/project-notes.md): every phase, its decisions and its code.
- [`docs/project-questions.md`](docs/project-questions.md): check questions with answers.
- [`docs/claude-code-log.md`](docs/claude-code-log.md): the record of the experiment (this app is built by Claude Code).

## License

[MIT](LICENSE)
