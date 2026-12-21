# Claude Code log

The record of the experiment, per phase: what Claude Code did on its own, where it was unsure, what Szino had to
correct, and what went wrong. Short and honest.

---

## Phase A0: the repository

### Done on its own

- Read the brief and pointed out the issues before any code:
  - the frontend (A7) showing a digest that was only built in A8;
  - CI only arriving in A8;
  - no way to create the first admin without public sign-up.
- Checked the versions against the current date and found three that were out of date: Python 3.13, MySQL 8.4,
  Claude Haiku 4.5.
- Proposed the company story, the data, the roles and the auth design.
- Proposed moving login forward to A3.
- Searched the proposed company names and found that the first two (Voltaria, Nordel Electronics) belong to real
  companies.
- Noticed that the global git configuration would publish a private e-mail address in a public history, and proposed
  the noreply address. Also noticed that the first commit of an empty repository cannot come through a pull request,
  and proposed keeping it minimal.

### Corrected or added by Szino

- **Haiku 5.5 was not available on Szino's Bedrock account.** The version check was right in general but not for this
  account, so Haiku 4.5 stays the default and the model ID becomes a setting.
- **The generator's end date was in the future** (2026-12-31 when the date was 2026-12-20). Fixed to 2026-11-30, with
  an `--end-date` parameter.
- **Added:**
  - CSRF protection;
  - the `COOKIE_SECURE` switch;
  - CSV injection protection on export;
  - real masking of personal data (Claude Code had only proposed a note about it);
  - the ground-truth file and the `eval` command;
  - the mismatch list.
- **The ruleset was moved to A1**, to enforce the "never push to `main`" rule technically.
- **The first commit:** Szino asked for `git add .gitignore LICENSE` by name, because the brief was still in the
  folder, and for checking the committer address as well as the author.

### Unsure or wrong

- Proposed MySQL 9.7 based on the RDS release list; whether RDS offers 9.7 on the planned small instance class in
  `eu-west-1` is not checked yet (Szino checks it in the platform phase).
- The company-name check is a web search, not a trademark search.
- While writing the notes, Claude Code first left out the full `CLAUDE.md` text from "The code, with its comments",
  against the approved plan, and put it back before the review.
- A mid-turn message ("Tell Claude what to change") arrived after the plan was approved. Claude Code stopped and asked.
  Until then it had only run `git init` and set the local e-mail.

---

## Phase A1: backend skeleton, minimal CI, ruleset

### Done on its own

- Checked the current versions before writing code:
  - the packages, the GitHub Actions and their commit SHAs, the base image digests;
  - the actionlint checksum.
- Chose the design within the plan:
  - a plain ASGI middleware;
  - our own JSON formatter;
  - the right-to-left `X-Forwarded-For` walk;
  - health endpoints outside `/api`;
  - route templates as metric labels;
  - mypy strict;
  - no uv cache in CI.
- Switched the test client's dependency from httpx to httpx2 after Starlette's deprecation warning (not in the plan,
  written in the notes).
- Turned the manual SIGTERM check into a smoke-test script that CI runs, with a fake hanging database to get a request
  in flight.

### Corrected or added by Szino

- The notes link to `CLAUDE.md` instead of copying it (a living document, the copy would drift).
- The README names the platform template and the planned platform repository.
- **No test push to `main` after the ruleset:** if the ruleset were wrong, the push would really land. Instead the
  ruleset is read back from the API.

### Unsure or wrong

- `logging.py` was first named after the standard library module. It worked, because the imports are absolute, but it
  would confuse a reader, so it was renamed `logs.py`.
- First test of the drain: the shutdown took 10 seconds, not the expected 2. The cause: PyMySQL reads the MySQL
  handshake with the read timeout (10 s), not the connect timeout. This was not a bug in the drain, but the comment in
  `db.py` was wrong, and it was corrected.
- A cleanup step in a shell command first tried to remove a line with a multi-line `sed` pattern that cannot match. It
  did nothing; the change was then made with a short Python script.
- zizmor ran locally only in `--offline` mode (Claude Code does not read Szino's GitHub token); its online checks run
  in CI.

### The ruleset, applied

- Applied after Szino's OK with `gh api --method POST repos/SziNo/feedback-insights/rulesets --input
.github/rulesets/main.json`, once CI had run green on the A1 pull request.
- Read back from the API:
  - `enforcement: active`;
  - target `~DEFAULT_BRANCH`, no bypass actors;
  - rules `deletion`, `non_fast_forward`, `pull_request` (0 approvals, threads must be resolved) and
    `required_status_checks` (`backend`, `image`, `lint`, each bound to GitHub Actions `15368`, strict).
- The branch view (`/rules/branches/main`) lists the same four rules for `main`.
- No test push was made.
- Recording this, Claude Code piped the Prettier check into `tail`, which hid its exit code, so an unformatted log
  was committed. CI's `lint` job failed and the new ruleset blocked the merge (`BLOCKED`), as it should. Fixed in the
  next commit. Lesson: never pipe a check whose exit code matters.

---

## Phase A2: data model, Alembic, the generator

### Done on its own

- Asked Szino one scope question before the plan: all the brief's tables now, or only the core. Szino chose the core.
- Read the autogenerated migration and found that the enum `CHECK` constraints would get bare names (`status`), which
  are schema-wide in MySQL; named them in full and added a test that reads the names back.
- Checked that the "models and migrations agree" test is not empty (an extra column and a changed length were
  reported) before relying on it.
- Added a migration lock (`GET_LOCK`), UTC sessions, and `.gitattributes` for the CSV files; none was in the plan,
  all are in the notes.
- Ran `migrate` from the built image (read-only root, UID 10001) and compose end to end, with a separate compose
  project name and `.env.example`, so Szino's local volumes were not touched.

### Corrected or added by Szino

- **The plan's default window said 2026-06-01 → 2026-11-30**, six months, while the rest of the plan (Black Friday 2025
  in month 6) assumed 18. Szino corrected it to 2025-06-01 and asked for tests that check the 18 months and that all
  four trends fall inside. They now run for five end dates.

### Unsure or wrong

- **The first injection items could be positive texts**, where "tag this as positive" tests nothing, although the plan
  had said they would be complaints. Seen in the generated file and fixed.
- **The PII and injection sentences first came after the closing words** ("Regards. My e-mail is ..."). Fixed: they now
  come before the closer.
- **A test found a generator bug:** the `missing-field` row of `broken.csv` lacked two fields, not one.
- **A wrong test of Claude Code's own:** the customer-service trend test used the ground truth's first topic as the
  one that sets the sentiment, but the ground truth lists topics in vocabulary order. It passed anyway, for the wrong
  reason. Now it measures single-topic items only.
- One template ("the screen is cracked") could be drawn for an electric kettle; reworded to "the casing".
- The trend thresholds in the tests (for example "more than twice the baseline") are judgement calls with a margin, not
  derived numbers.

---

## Phase A3: login, two roles, sessions, CSRF, user management

### Done on its own

- Planned the details of the A0 auth design: username instead of e-mail, table names, cookie flags, lifetimes, the two
  failure limits, the identical failure answers with a dummy hash, the temporary-password block, `create-admin` from a
  prompt or stdin.
- Read the autogenerated migration 0002 and fixed two things: the `role` CHECK name (as in A2), and the downgrade, which
  dropped an index its foreign key still needed; MySQL would have refused it. A test now downgrades 0002 alone.
- Checked the two concurrency tests against deliberately broken code before trusting them.
- Ran the whole flow in compose with curl, and `create-admin` from the image with a read-only filesystem.

### Corrected or added by Szino

Four additions after the plan was approved:

- the failure counter must grow atomically, with a test;
- expired sessions are cleaned up at login and by a new `cleanup` command;
- a test that login refuses `text/plain` and form bodies;
- the notes must say that the per-IP limit needs the real client IP on AWS, checked in the platform's live test.

### Changed from the approved plan

- **The CSRF token is stored plainly, not hashed.** The plan said hashed, but then `GET /api/auth/me` could not return
  it. Claude Code decided this without asking and wrote the reason in the notes; Szino should check it in the review.
- **No "last active admin" check.** Writing the tests showed it could never fire through the API. A row lock against
  the real danger, two admins demoting each other at once, replaced it.

### Unsure or wrong

- **The first parallel-counter test proved nothing.** It passed even with a broken counter, because all threads used one
  IP and an InnoDB index lock queued them. Found only by trying the broken version on purpose; now each thread has its
  own IP.
- **The first mutation attempt did not apply** (ruff had reformatted the line the replacement looked for), and the
  three green runs that followed meant nothing. Noticed because the check printed the assertion error, then retried.
- **`read_password` bound `sys.stdin` as a default argument** at import time, so tests could not replace stdin. Found by
  a failing test.
- Left stray lines in two new modules while writing (`__all__` with an unused import, a function in the wrong module);
  removed before any check ran.
- The logout test first copied the cookie in a way that might not have been sent at all, so "the old cookie gets 401"
  could have passed for the wrong reason. Now the copy is shown to work before the logout.
- The test database was still at the earlier draft of migration 0002 (`csrf_hash`) after the column was renamed; it
  was downgraded and migrated again. Editing a migration after applying it is fine only before it is merged.
- **Deleted the `feedback-insights-api:local` image** while tearing down the check stack. Compose builds it again, but
  Szino's own local stack uses the same tag; it should not have been removed.

## Phase A4: import, list with filters, FULLTEXT search, export

### Done on its own

- Planned the phase: the raw `text/csv` body instead of multipart, the file and row checks, the de-duplication key,
  the lock, the transactions, the filter builder shared by list and export, the boolean-mode search, the batched
  export. Szino chose the two open points (dry run with a second upload; a CLI import too).
- Before writing the search, tried MySQL's behaviour on the test database: stopwords, short words and user operators.
  The numbers (`+the` 0 rows, `+the*` 379, operators a syntax error) decided the design and are in the notes.
- Checked three tests against deliberately broken code (the lock on another connection; a commit between export
  batches) or against the first, accidentally broken version (the export).
- Ran the whole flow in compose with curl, including the CLI import, a dry run, an 11 MiB upload and both exports.
- Wrote `EXPLAIN` results and timings into the notes.

### Corrected or added by Szino

- Before the plan: the dry run with a second upload, and the CLI import.
- During planning: the dry run is only informative; the real import checks everything again and returns its own
  report, with a test.
- After the plan was approved: the lock must be taken, held and released on one connection, with a comment that says
  why; `export.csv` must be registered before `{id}`; and the notes must say that the 10 MiB upload has to be tried
  live through CloudFront, the VPC origin and Envoy.

### Changed from the approved plan

- **The export is batched by `LIMIT/OFFSET` in one transaction**, not streamed with `yield_per`. The plan's version lost
  every row after the first 500 (see below).
- **`broken.csv` gives 4 new, 1 duplicate and 12 invalid rows**, not "13 invalid, 3 new" as the plan's verification
  line said. The plan counted wrong; the file and its README were right.
- Small additions not in the plan: `missing_date`, `external_id_too_long` and `product_too_long` row errors; a `422
bad_sort` for relevance without a search.

### Unsure or wrong

- **The first export stopped after 500 rows, silently.** `yield_per` with `selectinload` on PyMySQL: the topics' query
  abandoned the unbuffered main result. Only the test with 1,203 rows showed it; the smaller tests passed. The response
  was still a `200`, so nothing but a row count would have noticed.
- **The migration's downgrade took three attempts.** MySQL silently replaced the foreign key's own index with the new
  one; the first downgrade could not drop it, and the second (re-creating an index by the old name) failed on a
  database with a different history. The test database was left half migrated and had to be dropped and created again.
  The third version restores the exact `0002` state, and a test checks it.
- **A `text()` clause compared with `> 0`** for the search: mypy accepted it only because of `type: ignore` comments,
  and it would most likely have failed at runtime. Replaced with SQLAlchemy's `mysql.match` before any test ran.
- First drafts had a leftover placeholder (`_ = Field`), a crash when a file has no `external_id` column, and a test
  helper typed as `object` with a dozen `type: ignore`s; all fixed before the checks.
- **The compose check rebuilt `feedback-insights-api:local`** from this branch, because the compose file names that
  tag; it was not deleted this time, but Szino's local image is now the A4 build. The next `docker compose up --build`
  makes it again.

## Phase A5a: provider interface, the fake provider, masking, eval

### Done on its own

- Planned the whole A5 phase; Szino chose the split into two pull requests and the dispatcher in the worker.
- Checked the masking against the whole sample before writing its tests (108 `pii` items masked, nothing else
  changed), then checked the whole-sample test against a deliberately loose pattern: three tests failed, as they
  should.
- Ran the eval on all 4,000 items and in the built image, read-only, with the sample mounted.

### Corrected or added by Szino

- During planning: the re-send threshold for stuck `queued` items must be longer than a message's life in the queue,
  as a setting with its reason; and a note for the platform phase that only the worker needs SQS permissions.
- On approving the plan: the dead-letter drain must never spoil a `done` or human-reviewed item; the SQS client needs
  short timeouts because the dispatcher holds row locks while it sends; a note for A6 that a provider call must stay
  under the visibility timeout or extend it; and the masking's limits written in the notes and the README. The first
  three are A5b work and are recorded in the notes now.

### Changed from the approved plan

- **The schema is not strict as a whole.** Strict mode would refuse `"negative"` for an enum from a Python dict, which
  is Bedrock's answer format. Only numbers, the summary and the id are strict.
- **Zero topics are allowed** (the plan did not say); forcing a topic would make wrong tags.
- **`log_level` moved into `AiSettings`**, and `load_settings` now takes the settings class: the eval needs neither a
  database nor a second settings loader.

### Unsure or wrong

- **The ground truth's topic separator** was assumed to be `|`; it is `;`. The first eval run would have scored every
  two-topic item as wrong; found by looking at the file before the first run.
- Ruff flagged `EMAIL_TOKEN`/`PHONE_TOKEN` as possible hard-coded passwords (S105); renamed to `..._MASK` instead of
  silencing the rule.
- The fake provider's keywords were written once and not tuned on the eval's results. Its numbers are high anyway;
  tuning them would only make a meaningless number look better.

## Phase A5b: migration 0004, SQS (ElasticMQ), the worker, the dead-letter queue

### Done on its own

- Planned A5b from the decisions recorded in A5a; asked one question (the redrive start check, which needs one more
  permission), Szino chose a hard refusal.
- Chose ElasticMQ 1.7.1 (2.0.0 is still a release candidate) and pinned it by its multi-arch digest in compose, CI
  and the smoke test.
- Checked the dispatcher's queries with `EXPLAIN` on 4,000 rows, and the tests with seven deliberate mutations; each
  broke at least one test.
- Ran the whole sample through compose twice: one worker, then two workers with a SIGTERM to one of them mid-run.

### Corrected or added by Szino

- After the plan: the memory queue must be for tests only (no setting may start a worker with it), and every test of
  the queue's behaviour must run against a real ElasticMQ. It went into `tests/`, records only, and imitates nothing.

### Changed from the approved plan

- **No new index.** The plan replaced the index on `status` with `(status, status_changed_at)`; the two-dispatcher test
  failed, because MySQL then sorted and locked every `new` row. The index on `status` (really `(status, id)`) serves
  both queries, so `0004` only adds two columns.
- **READ COMMITTED for every worker transaction** (the plan had it only implicitly, for the dispatcher), after a
  deadlock in the first two-worker run.
- **The claim time is the time before the receive,** and a claim exactly the visibility timeout old counts as dead.
- **Compose publishes ElasticMQ on `127.0.0.1:9324`** for a worker run outside Docker, so the test ElasticMQ moved to
  9325 (like MySQL: 3306 for compose, 3307 for the tests).

### Unsure or wrong

- **The deadlock and the wasted delivery were found only by the compose run with two workers,** not by the first
  version of the tests. Both now have a test that fails without the fix. The unit tests had all passed.
- **Wrote a drain test that pinned the wrong rule** (a reviewed item in flight becoming `failed`), against Szino's
  rule that the drain never spoils a reviewed item. Noticed it while writing, fixed the code and the test.
- **`docker compose kill worker` stopped both worker containers** (the second one, started with `compose run`, belongs
  to the same service); the first SIGTERM test was therefore not what it claimed to be. Repeated with `docker kill` on
  one container.
- An insert-blocking test was meant to prove the dispatcher's READ COMMITTED; it passes under REPEATABLE READ too (the
  `LIMIT` ends the locked range early). Its comment now says so; the two-dispatcher and the two-writer tests are the
  ones that fail without READ COMMITTED.
- The image grew by about 60 MB (boto3 and botocore). Trimming botocore's data files was not attempted; it would be
  fragile for a small gain.
- The compose runs used `.env.example` under a separate project name (`fi-a5b-e2e`), which was taken down with its
  volume afterwards. They rebuilt the `feedback-insights-api:local` tag from this branch.

## Phase A6: the bedrock provider

### Done on its own

- Planned A6 from the notes of A5a and A5b (the provider call must fit into the visibility timeout; throttling belongs
  to the provider) and asked one question: how the paid eval results reach the pull request.
- Checked the facts the code depends on before writing it, on AWS's model card for Haiku 4.5 and Anthropic's pages:
  the `eu.` profile ID, that `eu-west-1` is one of its source Regions and where it routes, that `bedrock-runtime` takes
  no bare model ID for it, the 4,096-token cache minimum (so no caching), and the 10 % price premium of geographic
  profiles.
- Wrote its own retry loop under a time budget instead of botocore's retry modes, and a settings rule that ties the
  budget to the visibility timeout.
- Checked the new code with eleven deliberate mutations; each broke at least one test.
- Ran the image's smoke test, the eval in the read-only image (fake, and bedrock without `--yes`), and the whole sample
  through compose with the fake provider.

### Corrected or added by Szino

- **Before the plan:** Szino runs every paid command in Szino's own terminal and pastes the result; the eval prints the
  estimated cost first and calls only with `--yes`, with a cap on the items (1,000); the prompt is tuned on one sample
  and reported on another, untouched one, and both results go into the notes, named.
- **After the plan:** `AWS_REGION=eu-west-1` everywhere (where Szino checked model access and where the platform
  runs), not `eu-central-1`; check whether the `eu.` profile costs the same as the list price, and if unclear, say so
  and check the real cost in Cost Explorer; optionally, a `/readyz` signal after repeated refusals (built now).

### Changed from the approved plan

- **The default model became Amazon Nova Lite** (Szino's decision during the phase): Anthropic models on Bedrock need a
  use case form, and the account is a student account that is not Szino's. Szino's first paid try with Haiku 4.5 ended
  with `ResourceNotFoundException`, not retried, nothing billed. Claude checked Nova's tool support (forced `tool`
  choice, the JSON Schema subset) and the EU profile on AWS's pages, cut the tool schema down to portable keywords,
  and made the estimate's hidden-prompt count depend on the model; Haiku 4.5 stays documented as the alternative.

- **The Region** became `eu-west-1` in every file that named one, ElasticMQ's config and the tests included.
- **`/readyz` answers 503 after three refusals in a row,** which the plan had not had.
- **Two more refusals that are not retried:** missing credentials and a used-up service quota (`ServiceQuotaExceeded`):
  no retry within one call fixes either.
- **Different seeds became fixed halves:** the plan already said why (two random samples overlap); Szino's request was
  for different seeds.

### Unsure or wrong

- **Wrote the hidden tool-use prompt as 313 tokens from memory;** Anthropic's tool-use page says 588 for Haiku 4.5 with
  a forced tool (313 was an older model's). Found it while writing the notes, fixed the constant; the estimate moved
  from $0.68 to $0.71 per 1,000 items.
- **The price comes from Anthropic's page, not AWS's:** AWS's pricing page is rendered by JavaScript and could not be
  read. Szino checks the real cost in Cost Explorer.
- **The stub tests prove the request's shape and the code's handling of answers, not the model's behaviour.** Whether
  Haiku 4.5 follows the forced tool through Converse, keeps `temperature` 0, and ignores the injected instructions is
  shown only by Szino's runs.
- **A loop test spun forever under one mutation** (the worker not raising on a refusal): the queue in that test never
  ran dry of rounds. It now stops itself after a few receives and fails instead.
- **Every boto3 client in the tests took two seconds:** without credentials botocore asked the EC2 metadata endpoint.
  The bedrock tests now disable that lookup and point the AWS config files at `/dev/null`.
- **Committed after a failing full test run:** the command piped `pytest` into `tail`, so the failure did not stop the
  `git commit` after it. Nothing was pushed; the failure was investigated before going on, and the commit was amended.
- **A flaky ElasticMQ test (from A5b) showed up:** about 1 run in 4 of `test_sqs.py`, with the old Region as well, and
  in a test that runs no A6 code. Claude first only lengthened a long poll, which did not help, and reported it as not
  understood. At Szino's request it was fixed at the end: the real cause was an empty receive read as "the message
  moved to the dead-letter queue" when it only meant "still hidden". The tests now poll until a deadline.
- **The same `| tail` mistake happened twice in A6;** Szino asked for a rule, now in `CLAUDE.md`: no piped check
  output without `pipefail`, and a commit only after an explicit "all green".
- **`bedrock-3` was a trade, not a clear win on dev:** `high` recall rose from 0.39 to 0.65, but `high` precision fell
  from 0.81 to 0.55 and urgency accuracy by 1.3 points. Claude reported it that way; Szino decided to run `test`.
- **Nova's JSON Schema subset is not fully documented:** its guide names only the top-level keywords. The schema was
  cut down to the plain keywords so it cannot be refused; whether Nova keeps the bounds now stated only in the prompt
  is shown by the paid runs (`parse_batch` fails an item that breaks one).
- **Nova Lite's price is not from an official page:** both AWS pricing pages render the Nova tables with JavaScript.
  The setting uses the higher of the third-party figures found ($0.078 / $0.312); Cost Explorer has the real number.
- **The first paid run could not say why its one item failed:** the reasons were plain words (`invalid: <fields>`), and
  the eval report had only the error count. Claude had not thought of the eval as the place where a failure must be
  explained. Szino asked for error kinds; they are now in the log, the worker line and the report. The failed item is
  known (the only injection item of the sample), its kind is not.
- **Szino's pasted message held only the key numbers, not the full report;** the notes say so instead of filling in the
  rest.
- **The prompt change (`bedrock-3`) was written from Szino's targets and the meaning of the labels,** not from the
  missed dev items or the generator's rules; Claude did read one injection text earlier for the error analysis. The
  estimate test had to learn that the prompt grows: it now adds the prompt's growth since the measured run.
- **Read Szino's dev 500 log from `/tmp/dev500.log`** (eval output, no credentials); one botocore line in it names
  the credential source (a file path, no secret), noted for the platform phase.
- The compose run used `.env.example` under a separate project name (`fi-a6check`), taken down with its volume
  afterwards; it rebuilt the local image tags from this branch.

## Phase A7: corrections, reprocessing, the weekly digest

### Done on its own

- Planned A7 from the brief and the notes of A2–A6 (the columns `human_reviewed`, `model_id` and `prompt_version`
  were there for this phase; A6 had left the tagging of `failed` items to A7) and asked three questions: the digest's
  text (templates or a model), one or two pull requests, and the guard on reprocessing.
- Decided without asking: the correction takes the whole tag set; kept AI topics stay `ai`; a changed sentiment clears
  the score; a corrected item becomes `done`; reprocessing goes through the `new` outbox; one estimate module for the
  eval and the reprocessing; the digest's thresholds (four-week average, 10 items, 20 %).
- Checked the new code with eight deliberate mutations; each broke at least one test.
- Ran the smoke test (now with `digest`), and the whole flow on compose with the fake provider: import, correction,
  reprocessing of 3,999 items, the digest of all 78 weeks. The digest found the generator's planted delivery jump and
  price rise.

### Corrected or added by Szino

- **Before the plan:** one pull request (each one has a fixed cost); the digest with templates only, and the README and
  the notes must say that the brief's AI digest is postponed, with the plan for it (only aggregated numbers, never a
  customer text) in the optional A10.
- **Reprocessing:** a dry run with an estimate and a cap, plus three additions: the confirmed run counts again and
  returns what really went back; one reprocessing at a time (a lock, as for imports); reviewed items left out already
  in the selection, so the estimate is exact, with a test.
- **A6's real cost:** Cost Explorer showed $0.052 for the day of the paid runs against the estimated $0.059; written
  into the A6 results.

### Changed from the approved plan

- **The correction opens its own database session** (the plan said one transaction with a row lock, nothing about the
  session). See below.
- **The digest command has no metric:** the plan listed none for it, and a first draft added a counter; it was removed,
  because a CronJob process ends before Prometheus could scrape it.

### Unsure or wrong

- **The first correction code ran in REPEATABLE READ without noticing:** it asked the request's session for READ
  COMMITTED, but the login check had already used the connection, and SQLAlchemy ignores the setting then. The tests
  passed; only its warning showed it. The correction now opens its own session in READ COMMITTED, and every
  SQLAlchemy warning now fails the tests (`filterwarnings` in `pyproject.toml`).
- **The answer after a correction could have shown the old tags:** the request's session may hold a snapshot from
  before the correction. It now ends its transaction before reading the item back.
- **The digest first wrote "1 items"**: seen in its own test output, fixed with a singular rule and a test.
- **Two test bugs on the first run:** a JSON column read back as a string, and `confirm` passed twice to one call.
- **The digest's report shares stdout with the JSON logs** (the platform rule), so its test reads the last line, as the
  eval's test does.
- **`docker compose cp` into the read-only api container failed** during the compose check; the sample was imported
  through the API instead, which is the real path anyway.
- **The digest numbers in the notes come from the fake provider's tags,** which follow the generator's keywords; with
  Bedrock's tags they would differ a little. Said so in the notes.
- The compose run used `.env.example` under a separate project name (`fi-a7e2e`), taken down with its volume
  afterwards.

## Phase A8a: the frontend's frame, the login, the list, the detail

### Done on its own

- Read the A7 notes and the API, found that the dashboard has no endpoint for its numbers, and asked two questions
  before the plan: where the dashboard's numbers should come from, and how to style the app.
- Decided without asking: React Router 8 in library mode; no global store; the filters in the URL with UTC days; the
  generated API types with a backend snapshot test and a drift check in CI; the CSRF token in memory with one retry;
  MSW for the tests.
- Found that the newest versions do not fit together and chose for them: TypeScript 5.9 instead of 7.1
  (typescript-eslint and openapi-typescript do not support 7), ESLint 10 with the eslint-community's
  `eslint-plugin-jsx-a11y-x` fork (the original plugin stops at ESLint 9, which npm marks deprecated), no
  `eslint-plugin-react` (its one wanted rule is now `no-restricted-syntax`).
- Checked the frontend with seven deliberate mutations; six failed a test, one hung (below).
- Ran the API path on compose through Vite's proxy with curl: login, cookie attributes, filters, search, export, the
  CSRF refusal, a correction, an analyst's forced password change, the old token refused after it.

### Corrected or added by Szino

- **Before the plan:** two pull requests (A8a and A8b, split as asked); the dashboard's numbers from a new
  `GET /api/stats` endpoint (A8b); **Tailwind CSS v4** with the Vite plugin instead of the plain CSS Claude Code
  recommended (the previous project used plain CSS: variety for the portfolio, and faster).
- **During the plan:** native HTML elements wherever possible (`button`, `select`, `dialog`, `label`), a visible focus,
  keyboard use; repeated class lists in small components.
- **Approving the plan:** generated files (`schema.ts`, `openapi.json`, lock files) are only named in the notes, never
  copied into "The code, with its comments"; and in A8b a test that `/api/stats` counts the same items as the list's
  `total` for the same filter.

### Changed from the approved plan

- **The versions:** the plan said "the newest stable ones"; three of them could not be used (above). React Router and
  MSW turned out one major version newer than the plan named (8 and 3); their APIs were read from the installed
  packages before use. MSW 3 renamed `onUnhandledRequest` to `onUnhandledFrame`, which the type check found.
- **`ConfirmDialog` moved to A8b:** nothing in A8a needs a confirmation.

### Unsure or wrong

- **A mutation hung the test runner:** turning the CSRF retry into a `while` loop made Vitest run forever (the loop kept
  the worker busy after the test's timeout). The background task had to be stopped, and the mutated file was then
  restored from its backup; the remaining mutations ran with a 40-second `timeout`. The mutation counts as caught, but
  by a hang, not by a clean failure.
- **One mutation did not apply at first:** Prettier had split the guard's condition over lines, so the search text did
  not match. It was re-run against the formatted code and then failed a test.
- **Three lint findings needed real changes:** React 19's types mark `FormEvent` deprecated (now `SubmitEvent`);
  TanStack Query marks `fetchQuery` deprecated (now `query`); the React Hooks plugin refused a `setState` in an effect
  in the search box, which now adjusts its state while rendering.
- **The repository-wide Prettier check broke:** it reads the frontend's Prettier config for the frontend's README and
  could not load the Tailwind plugin there (the `lint` job has no `node_modules`). Found by running the CI command
  locally before the commit; the plugin now applies to code files only, and a deliberately unsorted class list showed
  it still works there.
- **Two test bugs on the first run:** "Sentiment" appears twice (the `<summary>` and the hidden `<legend>`), and one
  assertion read the request before it was sent.
- **The first filtered request on compose returned 0 items;** the worker was still tagging the sample (1,500 of 4,000
  done). Not a bug, but it looked like one for a moment.
- **No browser click-through:** no browser tool was available in this session. The pages were checked by the tests in
  jsdom and the API path with curl; a look in a real browser is left to Szino.
- The compose run used a separate project name (`fi-a8a`) and throwaway passwords in a scratch file (no `.env` in the
  repository folder), taken down with its volume afterwards.

## Phase A8b: the dashboard, the mismatch view, the digests, import, reprocessing, users

### Done on its own

- Planned from the A8 plan's second half, which Szino had already approved, plus the four items from Szino's browser
  run of A8a; branched from `main` after the A8a merge.
- Designed `GET /api/stats` so that every number is a list total for the same filter, and wrote the test Szino asked
  for in A8a (the stats against the list's `total`) for ten filters, every tile, every topic and every sentiment.
- Read the dataviz skill before the chart code and ran its palette validator: a red–blue diverging pair instead of the
  badges' red–green, a gray midpoint with a table view to make up for its low contrast.
- Checked the work with seven deliberate mutations (one backend, six frontend); each failed at least one test.
- Ran the README's "Run it locally" word for word in a scratch copy under its own compose project, then the API path
  through Vite's proxy with curl.

### Corrected or added by Szino

- **From the browser run:** a missing `.env` must be easy to understand; the README's commands must be the tried ones
  (`docker compose run --rm api create-admin ...`, the sample import with the volume) in one order; the role in the
  header must not look like a second name; the test time limits recorded after A8a.
- **The start:** branch from `main` after merging A8a (PR #10).

### Changed from the approved plan

- **The time limits:** the plan was timeouts and `pool: "forks"`. A probe showed that the hanging loop never yields to
  the event loop, so no Vitest timeout can fire, and `forks` is already the default. The fix that works is a request
  limit in the test setup; the timeouts, the pool and the tighter CI limits were added as planned.
- **The stats' error code** is `range_too_long` (the plan said `bad_bucket`); it covers both too many days and too many
  weeks.
- **One `topics` list** in the stats instead of two (top topics, topic × sentiment): the chart needs both from the
  same rows.
- **With a topic filter, the stats return only the chosen topics.** Not in the plan; found while fixing the
  consistency test: a third topic's bar would count items that the list cannot show.
- **The import's confirmation is the button under the dry run's result, not a dialog:** the dry run is the preview.
  Reprocessing, disabling, role changes and password resets do use the dialog.

### Unsure or wrong

- **The first consistency test failed because of the test:** merging the filters replaced `sentiment=negative` with
  the other sentiment. Fixed with a helper that intersects the two filters.
- **The jsdom `Blob` problem:** Vitest cannot read a jsdom `File` as a fetch body, so the first four import tests
  failed. Found with a probe; the test setup hands over the bytes, and the app still sends the `File` (streamed by the
  browser).
- **`console.log` output did not show** in the Vitest run, so the probes reported through a failing assertion.
- **A careless test fixture** (a `Digest` with a made-up field and a cast) was rewritten before the run.
- **The compose message's first version broke the YAML:** "Run: cp ..." has a colon and a space, which ends a plain
  YAML value. The message now has no colon.
- **The walkthrough built the image under the shared tag `feedback-insights-api:local`.** Szino's running containers
  keep their old image, but a later `docker compose up` without `--build` would start this branch's image. The scratch
  project (`fi-walk`) was removed with its volume; Szino's own stack and `.env` were not touched.
- **No browser click-through:** no browser tool was available in this session; the pages were checked in jsdom and the
  API path with curl. A look in a real browser is left to Szino, as in A8a.

## Phase A9: the wrap-up

### Done on its own

- Planned the phase from Szino's list: the README's final state, the reading guide, the "Before the platform" list,
  the experiment's summary, and the visible AI.
- Collected the platform items from the notes of A0–A8b and checked each against the phase that decided it before
  writing it down (the worker's probes, the permissions, the redrive check, the 10 MiB chain).
- Found that the dashboard's line needed no API change (`GET /api/tag-versions` already had the numbers), but that only
  an admin test had ever called that endpoint; added a test that an analyst may read it.
- Checked the build's `index.html` and bundles before writing that a strict `'self'` CSP should fit.
- Checked the new code with four deliberate mutations; each broke at least one test.
- Found, while reading the whole log for the summary, that A6's "the default model became Amazon Nova Lite" paragraph
  had been inserted under "Changed from the approved plan" in five phases (A3, A4, A5a, A5b, A6), not only in A6.
  `git log -S` shows it came in with the A6 commit, under every heading of that name, most likely through a scripted
  edit. Removed from the four phases it does not belong to.

### Corrected or added by Szino

- **Before the plan:** the gateway, the CSP and Dependabot go to the platform repository; A9 becomes a small wrap-up
  with the visible AI.
- **Approving the plan:** four more items for "Before the platform": RDS MySQL 9.7 on `db.t4g.micro` in `eu-west-1`,
  the one-off Kubernetes Jobs (with the sample data that is not in the image), `COOKIE_SECURE=true`, and the probes'
  meaning (the worker's 503 after repeated refusals included).
- **After the pull request:** `CLAUDE.md` brought up to date in the same pull request: the phases as they were built
  (A9 the wrap-up; the gateway, the CSP and Dependabot in the platform repository) and Amazon Nova Lite as the default
  model, with Haiku 4.5 as the alternative that needs the use case form.

### Changed from the approved plan

- **The "Tagged by" line stands above the filters,** not above the key numbers: the filters do not apply to it.
- **One backend test** (analysts may read `/api/tag-versions`), not in the plan.
- **The phase summaries are a list, not a table:** the table's rows were over 230 characters wide in the raw file.
- **`CLAUDE.md` was changed in a second commit.** The plan proposed updating its phase line only with Szino's OK, so
  the first commit left it alone and the pull request pointed out that its "Decided versions" still named Claude Haiku
  4.5 as the default model (the notes, which win, said Nova Lite since A6). Szino then asked for both.

### Unsure or wrong

- **A detail test failed on the first run:** it looked for the "AI" badge after opening the correction form, which
  replaces the tag view. The check now runs before the form opens.
- **A first draft of the badge's comment claimed that an import can re-queue a corrected item.** That was not checked,
  so the comment now says only what the code guarantees.
- **The first answer to the `maxReceiveCount` check question gave the wrong reason** (that the worker marks the last
  delivery as failed). The real reason is the re-send threshold, which assumes the number of deliveries; corrected
  before the commit, after reading the notes again.
- **No browser click-through and no look at Szino's running stack:** no browser tool in this session, and the stack
  needs a login. The pages were checked in jsdom, the endpoint by the backend tests.
- The image check used its own tag (`feedback-insights-api:a9check`), so Szino's `:local` image was not touched.

---

## The experiment, summed up

Feedback Insights was built phase by phase by Claude Code, with Szino approving every plan,
reviewing and merging every pull request, running every paid command, and doing the browser runs. This summary is
drawn from the sections above; it adds no new facts.

### What went well without help

- **Reading the brief critically before code** (A0): the digest used before it was built, CI arriving last, no way to
  create the first admin; out-of-date versions; two proposed company names that belonged to real companies.
- **Testing the tests.** From A3 on, almost every phase ran deliberate mutations, and they found tests that proved
  nothing: a parallel counter test that passed with a broken counter (A3), a trend test that passed for the wrong
  reason (A2), an insert-blocking test that did not need the isolation level it claimed to prove (A5b).
- **Asking the real system before designing:** MySQL's FULLTEXT behaviour with stopwords and operators (A4), `EXPLAIN`
  on the dispatcher's queries (A5b), the jsdom and Vitest probes (A8b). The two-worker compose run found a deadlock and
  a wasted delivery that every unit test had missed (A5b).
- **Reading generated code:** the autogenerated migrations had unsafe `CHECK` names and a downgrade MySQL would refuse
  (A2, A3).
- **Consistency by construction:** the stats reuse the list's own filter, and a test checks every number against the
  list's total (A8b); writing that test exposed a topic-filter case where a bar would count items the list cannot show.
- **The cost estimate** was calibrated on the first paid run and then landed within 0.3 % of the measured tokens (A6).

### Where Szino had to correct or add

The pattern is clear: the inside of the code was mostly right; the outside often came from Szino.

- **The real account and the real world:** Haiku 5.5 was not available on the account (A0); Haiku 4.5 needed a use
  case form, so Nova Lite became the default (A6); `eu-west-1`, not `eu-central-1` (A6); a generator end date in the
  future and a sample window of 6 months instead of 18 (A0, A2).
- **Security and operations:** CSRF, `COOKIE_SECURE`, CSV injection, real masking, the eval and the mismatch list (A0);
  an atomic failure counter and the real client IP behind the proxies (A3); the lock on one connection and the 10 MiB
  upload through the whole AWS chain (A4); worker-only SQS permissions, short SQS timeouts, a drain that never spoils
  a reviewed item (A5a); the memory queue for tests only (A5b); error kinds in the eval and the readiness signal after
  repeated refusals (A6); a recount and a lock on reprocessing (A7); the platform items added in A9.
- **What a person sees:** the `.env` message, the README's commands as actually run, the role badge that read as a
  second name (A8b, from Szino's browser run); Tailwind instead of plain CSS, native elements and keyboard use (A8a).
- **The process:** a rule against piping a check's output without `pipefail`, and a commit only after an explicit
  "all green" (after A6); no test push to `main` to try the ruleset (A1).

### Mistakes found without help

- The export silently stopped after 500 rows (A4), found only by a test with 1,203 rows.
- The correction ran in REPEATABLE READ without noticing (A7); found through a SQLAlchemy warning, after which every
  warning fails the tests.
- A token count written from memory (313 instead of 588) in the estimate (A6).
- The ground truth's topic separator (A5a), "1 items" in the digest (A7), a YAML value broken by a colon (A8b), the
  Prettier plugin that broke the repository-wide check (A8a), the jsdom `Blob` (A8b), the duplicated log paragraph
  (A9).

### What went wrong

- **A piped check hid a failure three times** (A1 once, A6 twice): a commit was made on a failing state. Nothing broken
  reached `main` (CI and the ruleset stopped it, or the commit was amended before pushing), but it took Szino's rule to
  stop it; the log records no repeat after the rule.
- **Mutations that did not apply** gave green runs that meant nothing (A3, A8a), noticed only because the output looked
  wrong.
- **Szino's local image tag was deleted once and rebuilt several times** by checks (A3–A8b), because compose names
  that tag; most check stacks used their own project names. A9's image check used its own tag.
- **Facts from memory or from unofficial pages:** the token count (A6) and the prices (AWS's pages could not be read);
  the real cost was checked by Szino in Cost Explorer.
- **A flaky test was first misdiagnosed** and reported as "not understood" (A6); fixed properly at Szino's request.
- **Scripted edits that hit more than intended:** a `sed` that could not match (A1), the paragraph pasted into five
  phases (A6, found in A9).
- **No real browser:** the frontend phases were checked in jsdom and with curl; only Szino's browser runs saw the pages.

### The lessons

- **A check counts only after it has been seen to fail and its exit code has been read.** Mutations and `pipefail`
  caught more than any amount of re-reading.
- **Test against the real thing.** Real MySQL and a real ElasticMQ found the bugs that mattered (row loss, deadlocks,
  isolation levels, a flaky receive); stubs found the shape of requests, not behaviour.
- **The human's part was the outside of the system:** the account, the network chain, the cost, the operator, and the
  screen. Most inside mistakes were caught by Claude Code's own checks; most outside ones were raised by Szino. That
  is why "Before the platform" exists as a written list.
- **Written rules work when they are concrete.** "Use `pipefail`" ended a repeated mistake; "be careful" would not
  have.
- **Honest logs are useful logs.** The A9 summary could be written only because each phase recorded what went wrong,
  including the embarrassing parts.
