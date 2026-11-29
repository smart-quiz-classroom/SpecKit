# Decision Log

This log records confirmed team decisions separately from proposals and open
questions. It is synchronized with the clarified feature specification.

## Confirmed Team Decisions

| ID | Decision | Status |
| --- | --- | --- |
| D-001 | Speed and correctness scores are calculated and stored separately. | Superseded by D-028 (2026-11-26) |
| D-002 | Rank points are 3 for first, 2 for second, and 1 for third place in each ranking. | Superseded by D-028 (2026-11-26) |
| D-003 | Each team submits once per question; resubmission is not allowed. | Confirmed |
| D-004 | Correct answers received in the same server millisecond share speed rank; the next rank is skipped. | Confirmed |
| D-005 | The tie example is ranks 1, 1, 3; the rank-point mapping gives 3, 3, and 1 points. | Confirmed |
| D-006 | The Teacher enters an answer key during preparation; automatic per-question correctness checking requires no manual Teacher confirmation. | Confirmed |
| D-007 | Correctness is checked separately for each question. | Confirmed |
| D-008 | A valid answer for fastest-answer selection is a team's first non-duplicate submission received while the quiz/question is open that matches its Teacher-entered answer key. | Confirmed |
| D-009 | The seven initial logical categories are Account, Score, AnswerTime, Question, Answer, AccountPermission, and OperationLog; Activity and Team are confirmed additions. | Confirmed logical categories |
| D-010 | ~~Guided Notes input is an uploaded local .xlsx workbook exported from Google Sheets; export produces a newly generated workbook copy.~~ | Superseded by D-017–D-019 (2026-11-23) |
| D-011 | Guided Notes target detection is dynamic and must not rely on static cell coordinates. | Confirmed |
| D-012 | The course project uses Python 3.11, Django, uv, and SQLite and runs locally. | Confirmed project direction |
| D-013 | Keep the seven initial logical categories and add Activity, Team, and a separate TeamMembership entity; Django auth/session support tables are permitted. | Confirmed schema direction |
| D-014 | Teachers create accounts and assign Students to teams. | Confirmed |
| D-015 | A Student belongs to exactly one globally stable Team. | Confirmed |
| D-016 | Store Teacher/Student role assignment in a separate AccountPermission record; retain Django auth permissions for authentication and framework administration. | Confirmed |
| D-017 | Per the TA's clarification, the system reads and writes the Teacher's online Google Sheets directly through the Google Sheets API instead of processing downloaded .xlsx files. | Confirmed (2026-11-23) |
| D-018 | The Teacher authorizes access with their own Google account through OAuth 2.0 (web server flow with PKCE). Credentials live only in the Teacher's server-side session; the client secret file stays outside the repository. | Superseded by D-027 (2026-11-26) |
| D-020 | After connecting, the Teacher chooses the spreadsheet from a list of the spreadsheets in their Google Drive instead of pasting a link. This adds the read-only scope `drive.metadata.readonly` (file names and dates only). | Superseded by D-027 (2026-11-26) |
| D-021 | When the Teacher starts an activity, every blank opens at once; Students answer any blank in any order until the Teacher ends the activity. Teacher-driven "next question" (T070) is removed. | Confirmed (2026-11-24) |
| D-022 | The submission unit is an answer unit: a single question, or all sub-items of one numbered group question (題組). A group must be submitted whole with every blank filled; it is correct only when every sub-item is correct. One submission per team per unit. | Confirmed (2026-11-24) |
| D-023 | Each answer unit is ranked separately: only correct submissions are ranked by server receipt time, so if the fastest team is wrong the fastest correct team scores. The scorer shown live to the Teacher and after the activity ends is the fastest correct team. | Confirmed (2026-11-24) |
| D-024 | Local settings may be kept in an untracked `.env` file in the project root, loaded by `smart_quiz/env.py` (no extra dependency). Real environment variables take precedence; `.env` stays git-ignored and the Google key file (since D-027, the service account key) stays outside the repository. | Confirmed (2026-11-25) |
| D-025 | One score only: in each answer unit the fastest correct team (or teams tied in the same millisecond) scores 1 point and all other teams 0. Separate speed/correctness scores and 3/2/1 rank points are dropped. A team's activity total is the number of units it won. | Reverted by D-026 (2026-11-26) |
| D-026 | Revert D-025: speed and correctness are scored separately again with 3/2/1 rank points per ranking (D-001, D-002). Only correct submissions take part in the speed ranking, so the fastest correct team still wins each unit; all answer units stay open at once and group questions are unchanged. Migration `apps/scoring/migrations/0003_restore_speed_and_correctness.py`. | Superseded by D-028 (2026-11-26) |
| D-027 | Teachers import by pasting a Google Sheets link and never sign in to Google. The spreadsheet's general access is "Anyone with the link: Editor" (or it is shared with the service account). The server reads and writes it with a service account; the key file stays outside the repository, referenced by `GOOGLE_SERVICE_ACCOUNT_FILE`. A view-only link is refused at import. Replaces OAuth sign-in (D-018) and the Drive spreadsheet list (D-020). | Confirmed (2026-11-26) |
| D-028 | One combined speed-and-correctness score per answer unit: only correct submissions are ranked by server receipt time; ranks 1, 2, 3 earn 3, 2, 1 points and everyone else 0. Ties share a rank and skip the next: two firsts both earn 3 and the next team is third (1 point); two thirds both earn 1. Supersedes D-001, D-002, and D-026. | Confirmed (2026-11-26) |
| D-029 | Export writes, for each answer unit, the answers of the team that submitted first, whether correct or not; a group writes all of that team's sub-answers. Same-millisecond submissions are ordered by arrival. | Confirmed (2026-11-26) |
| D-030 | Answer matching: a submission is correct when it equals the Teacher-entered answer key after trimming leading and trailing whitespace. Case, inner spaces, and punctuation must match; accepted variants are not supported. | Confirmed (2026-11-26, as implemented in `apps/answer_validation/services.py`) |
| D-031 | Activity lifecycle is `preparing` → `started` → `ended`, one way, changed only by the owning Teacher; each change increments `state_version`. The server checks the state when a submission arrives, so a submission received after the end is rejected and logged as `answer_rejected`. | Confirmed (2026-11-26) |
| D-032 | Clients run on the same local machine as the server. Synchronization uses short polling: Teacher monitor and Student activity list every 500 ms, Student answer sheet every 1 s. A reloaded or reconnected page reads the current state from the server; no separate recovery step exists. SQLite is kept. | Confirmed (2026-11-26) |
| D-033 | Teachers cannot create other Teacher accounts; the Teacher is created with `createsuperuser`. Teachers create Student accounts and Teams. | Confirmed (2026-11-26) |
| D-019 | Winning answers are written directly into the blank answer cells of the original imported spreadsheet (no copy). Local .xlsx upload and .xlsx export are removed; the .xlsx samples remain only as test fixtures. | Confirmed; which answers are written is amended by D-029 |

## Initially Agreed Database Categories

The seven initial logical categories remain required: `Account`, `Score`,
`AnswerTime`, `Question`, `Answer`, `AccountPermission`, and `OperationLog`.
`Activity` and `Team` are logical additions. The approved Feature 001 direction
also includes a separate `TeamMembership` entity, Django auth/session support
tables, and a custom Django Account linked to a separate AccountPermission role
record. Each Student has one globally stable Team membership; Teachers create
accounts and assign Students to teams. Activity owns Questions through a
one-to-many relationship; no separate activity-question join entity is planned.
This is an approved structural direction; detailed field constraints outside
Feature 001 remain subject to the related feature decisions.

## Proposed Technical Choices

The approved account/team implementation uses a Django custom Account, a
separate AccountPermission role record, Team, and one-to-one Student
TeamMembership. Django authentication and session support tables are allowed.
Teachers create accounts and assign Students to one globally stable Team.
The initial local Teacher is bootstrapped with Django `createsuperuser`; the
Teacher interface creates Student accounts. Teacher-to-Teacher creation remains
unimplemented pending the open decision about creating other Teacher accounts.

## Implemented Proposal Awaiting Team Confirmation

**Question advancement (T070, 2026-11-23) — superseded by D-021 on 2026-11-24.**
The earlier proposal, kept for history:

- Only the activity's owning Teacher advances questions, manually, by pressing
  "Next question".
- Questions run in source order (the order they were imported) and advance one
  way; there is no going back and no automatic timer.
- When the Teacher advances, the previous question closes immediately: later
  submissions for it are rejected.
- On the last question, "Next question" is unavailable; the Teacher ends the
  activity instead.

Verification: `uv run python manage.py test` ran 68 tests, all passing
(2026-11-23). Manual browser review is still pending.

## Unresolved Decisions

- Retention of activity data and operation logs.
- A numeric target for concurrent devices and synchronization delay.

Earlier open items are resolved: answer matching (D-030), group questions
(D-022), Teacher account creation (D-033), activity lifecycle and
submission-at-end (D-021, D-031), synchronization and recovery (D-032), and the
schema (D-013 and the migrations in `apps/*/migrations/`). Workbook-copy naming
no longer applies because export writes into the original spreadsheet (D-019).

## Assignment Requirements (Reference)

- Teacher and Student roles; Teacher activity controls, monitoring, and results.
- Guided Notes import from, and export of winning answers into, the Teacher's
  online Google Sheets (TA clarification, 2026-11-23), preserving the
  worksheet structure.
- Group answers, one submission per team per answer unit, and no peer visibility
  before activity end.
- Synchronized activity states and selection of the fastest valid answer.

## Feature 001 Verification Record

- `uv run python manage.py test tests.unit.accounts tests.integration.test_domain_schema`: 23 tests passed.
- `uv run python manage.py check`: no issues.
- `uv run python manage.py makemigrations --check --dry-run`: no migration drift.
- Manual Teacher/Student setup review: completed, see `docs/manual-verification.md` section 一 (T021).

## Full Suite Verification Record (T066)

- 2026-11-26: `uv run python manage.py test` ran 113 tests, all passing
  (about 117 s). No unresolved failures.
- Not automated: a separate-connection concurrency test (T043). Duplicate
  submissions are prevented by the database unique constraint on team and
  question and covered by single-connection tests.
