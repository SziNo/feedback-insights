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
