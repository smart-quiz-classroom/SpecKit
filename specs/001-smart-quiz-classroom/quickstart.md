# MVP Quickstart and Validation Guide

This guide covers the implemented Feature 001 account/team foundation and the planned MVP validation path.

## Prerequisites

- Python 3.11 and `uv`.
- Django and openpyxl versions pinned in `uv.lock`.
- SQLite as the local database.
- A browser for Teacher and Student sessions.
- The sample workbooks under `samples/guided-notes/`.
- `openpyxl` (locked workbook adapter dependency).

## Local Setup

From the repository root:

```powershell
$env:DJANGO_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
uv sync
uv run python manage.py check
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

Keep `DJANGO_SECRET_KEY` in the local environment and out of Git. Sign in at
`/accounts/login/`, then use `/manage/teacher/` to create Teams, create Student
accounts, and assign Students to Teams. Every Student has one globally stable
Team membership. Run the account foundation tests with
`uv run python manage.py test tests.unit.accounts tests.integration.test_domain_schema`.

## Validation Scenarios

1. **Role access**: Sign in as Teacher and Student. Confirm Teacher controls
   require Teacher permission and are also rejected server-side for Students.
2. **Activity state**: Start and end an activity as Teacher. Open Student
   clients and verify that each poll returns the same state/current-question
   version.
3. **Submission integrity**: Submit as a group. Verify the receipt time is
   server generated at millisecond precision. Submit again for the same
   group/question and verify only the original answer remains accepted.
4. **Concurrent submissions**: Submit twice concurrently for one group and
   question using separate database connections. Verify no more than one
   accepted answer and that database lock/conflict errors are reported clearly.
5. **Student isolation**: Before activity end, query the Student state/results
   interface and verify it contains no peer submissions. Verify the Teacher
   monitor can see submissions.
6. **Answer evaluation and ranking**: Enter a reference answer before start;
   verify correctness evaluation is separate per question and incorrect
   answers receive no speed rank. Same-millisecond correct speed ties produce
   ranks 1, 1, 3 and points 3, 3, 1. Correctness-ranking tie assertions
   remain blocked until the remaining rules are approved.
7. **Guided Notes round trip**: Import both supplied workbooks, retain six
   populated prompt regions in each, record four numbered sections plus six
   prompts in the group layout, export to the sample answer targets, and
   compare the workbook structure and untouched values before/after.
8. **Results visibility**: End the activity and verify post-end Student results
   appear only after the state changes to ended.

## Planned Test Commands

```powershell
uv run python manage.py test
```

Run deterministic domain tests with Django's `TestCase`; use
`TransactionTestCase` for transaction-sensitive and separate-connection
submission cases. The project must not claim completion without test output and
human UI/workbook verification.

## Approval-Dependent Checks

Correctness-ranking ties/order, grouped-question presentation/count, answer
normalization, cross-question aggregation, account/team setup, and local-client
network scope must be approved before their corresponding validation
expectations can be finalized. Google Sheets input and write-back to the original spreadsheet are
confirmed.
