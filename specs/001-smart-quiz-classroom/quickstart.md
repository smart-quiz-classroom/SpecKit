# MVP Quickstart and Validation Guide

This guide sets up the implemented MVP locally and lists the scenarios used to
validate it. Step-by-step setup in Traditional Chinese, including Google Cloud
service account creation, is in the repository `README.md`. Manual verification
results are recorded in `docs/manual-verification.md`.

## Prerequisites

- Python 3.11 and `uv`.
- Dependencies pinned in `uv.lock` (Django, `openpyxl`, `google-auth`,
  `requests`).
- SQLite as the local database.
- A browser for Teacher and Student sessions (use separate browser profiles or
  private windows for different accounts).
- A Google Cloud service account with the Google Sheets API and Google Drive
  API enabled. Keep its key JSON outside the repository.
- Copies of the two Guided Notes templates in Google Sheets, with general
  access set to "Anyone with the link: Editor".

## Local Setup

From the repository root:

```powershell
copy .env.example .env
# Edit .env: DJANGO_SECRET_KEY, DJANGO_DEBUG=true, and
# GOOGLE_SERVICE_ACCOUNT_FILE=<path to the key JSON outside the repository>
uv sync
uv run python manage.py migrate
uv run python manage.py createsuperuser   # becomes the Teacher
uv run python manage.py runserver
```

`.env` is git-ignored. Values set in the terminal take precedence over `.env`.
Sign in at `/accounts/login/`, then use `/manage/teacher/` to create Teams and
Student accounts and assign each Student to one Team.

## Validation Scenarios

1. **Role access**: Sign in as Teacher and Student. Teacher pages and actions
   are rejected server-side for Students (`403`).
2. **Guided Notes import**: Paste the link of each template copy at
   `/manage/guided-notes/`. The single-question copy shows six answer units;
   the group-and-single copy shows six blanks in four answer units. A view-only
   link is refused.
3. **Activity state**: Create an activity from an import with an answer key
   for every blank, start it, and open two Student sessions from different
   Teams. Every Student sees every answer unit at once; ending the activity
   moves every client to the ended state without a manual reload.
4. **Submission integrity**: Submit a unit as a Team. The receipt time is
   server-generated at millisecond precision. A second submission for the same
   Team and unit is rejected and the first answer is kept. A group unit must be
   submitted whole.
5. **Student isolation**: Before the activity ends, the Student state response
   and pages contain no other Team's answers; the Teacher monitor shows every
   Team's submissions live.
6. **Answer evaluation and ranking**: Answers match the key after trimming
   outer whitespace. Only correct submissions are ranked; ranks 1 / 2 / 3 earn
   3 / 2 / 1 points, and same-millisecond ties share a rank (1, 1, 3 → 3, 3, 1).
7. **Results visibility**: Student results appear only after the activity has
   ended; the Teacher results page shows totals and the operation log.
8. **Guided Notes export**: Export after the end. Each unit's fastest answers,
   correct or not, appear in the blank answer cells of the original
   spreadsheet; nothing else changes. Exporting again, or after inserting a row
   above the table, writes nothing and shows an error.

## Test Commands

```powershell
uv run python manage.py test
```

Google Sheets calls are replaced by in-memory fakes
(`tests/guided_notes/sheets_fakes.py`), so the automated suite needs no
network or Google account. Real Google Sheets behavior is covered by the
manual verification in `docs/manual-verification.md` section 六.
