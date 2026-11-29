# Browser Interface Contracts

These are the implemented same-origin browser contracts of the modular
monolith. Routes are defined in `smart_quiz/urls.py` and `apps/*/urls.py`.

## Authentication and Request Protection

- Authenticate Teacher and Student sessions on the server.
- Check the role and activity/team scope on every view and endpoint; hiding a
  link in HTML is not an authorization check.
- Keep Django CSRF protection enabled. HTML forms include the CSRF token;
  vanilla JavaScript POST requests send the CSRF header.
- The server derives the submitting team from the authenticated account's
  Team membership. A Student cannot choose another team's identity in the
  request body.

## Endpoints

| Method / route | Role | Contract |
| --- | --- | --- |
| `GET /manage/teacher/` | Teacher | Teacher dashboard: Teams, Student accounts, and Team assignment. |
| `POST /manage/teacher/teams/new/`, `/manage/teacher/students/new/`, `/manage/teacher/assign-team/` | Teacher | Create a Team, create a Student account, assign a Student to a Team. |
| `GET /manage/student/` | Student | Student dashboard with the Student's Team. |
| `GET /teacher/activities/` | Teacher | Lists the Teacher's own activities. |
| `POST /teacher/activities/` | Teacher | Creates an activity from an imported Guided Notes source, with an answer key for each blank. |
| `POST /teacher/activities/{activity_id}/start/` | Teacher | Starts an eligible activity and publishes the active state. |
| `POST /teacher/activities/{activity_id}/end/` | Teacher | Ends the activity and unlocks the approved result view. |
| `GET /teacher/activities/{activity_id}/monitor/` | Owning Teacher | Live monitor page: answer unit × team grid. |
| `GET /activities/` | Student | Lists activities with links to answer or view results, updated by polling. |
| `GET /activities/{activity_id}/answer/` | Student | Answer sheet with every blank of every unit while the activity is started. |
| `GET /activities/{activity_id}/state/` | Teacher or Student | Returns the caller-safe activity state snapshot for polling (number of open answer units and, for a Student, only their own team's submitted units). |
| `GET /teacher/activities/{activity_id}/submissions/` | Teacher | Returns, per answer unit, every team's answers, correctness, receipt time, rank, points, and the current scorer (fastest correct team). |
| `POST /activities/{activity_id}/answers/` | Student | Accepts one answer unit (a single blank or a whole group) for the caller's team while the activity is started. |
| `GET /activities/{activity_id}/results/` | Teacher or Student after end | Owning Teacher: every team's answers, correctness, receipt time, rank, points, totals, the team whose answers are exported, and the operation log. Student: results only after the activity has ended. |
| `GET /manage/guided-notes/` | Teacher | Shows the link form and the sharing instructions ("Anyone with the link: Editor"); explains setup if `GOOGLE_SERVICE_ACCOUNT_FILE` is missing. |
| `POST /manage/guided-notes/` | Teacher | Form field `sheet_url` (a Google Sheets link or ID). Refuses a view-only spreadsheet, reads it through the Sheets API with the service account, and records its prompt/answer-cell mapping. |
| `GET /manage/guided-notes/{import_id}/` | Teacher | Shows the detected prompts and answer cells of one import. |
| `POST /manage/guided-notes/activities/{activity_id}/export/` | Owning Teacher, after end | Writes each answer unit's fastest answers, correct or not (for a group, all sub-answers of the fastest team) into its blank answer cell in the original spreadsheet, then redirects to the activity list with a message. Writes nothing if the layout changed or a target is not blank. |

## State Poll Response

Fields:

```json
{
  "activity_id": "<id>",
  "state": "preparing | started | ended",
  "state_version": "<monotonic version or update timestamp>",
  "unit_count": "<number of answer units, all open while started>",
  "own_submissions": {
    "<unit key>": {"submitted_at": "<ISO time>", "answers": {"<question id>": "<text>"}}
  }
}
```

Before activity end, this response MUST NOT include another team's answer,
submission timestamp, correctness, rank, or score. Teacher monitoring is a
separate Teacher-authorized response. The Teacher monitor and Student
activity list poll every 500 ms and the Student answer sheet every 1 s (D-032).

## Answer Submission Contract

Request body (form-encoded):

```json
{
  "unit": "<displayed question number of the answer unit>",
  "answer_<question id>": "<student answer, one field per blank in the unit>"
}
```

The server verifies active state and membership, captures the server-side
receipt timestamp at millisecond precision, evaluates correctness, and stores
the answer and timestamp atomically. Client-supplied team IDs, correctness,
rank, score, or timestamp are ignored/rejected. A second submission for the
same group/unit is not accepted. A group unit must include every sub-item
with a non-blank answer (`400` otherwise); all its answers share one receipt
time and it counts as correct only when every sub-item is correct.

Expected response behavior:

Responses to a JSON client (`Accept: application/json`):

- Accepted submission: `200` with `{"accepted": true, "submitted_at": "<ISO time>"}`.
- Duplicate team/unit submission: `409` with `{"error": "..."}`; the original
  answer is kept.
- Activity not started or already ended, unknown unit, incomplete group, or
  blank answer: `400` with `{"error": "..."}`.
- Not a Student, or no Team assigned: `403`.
- SQLite lock: `400` asking the Student to submit again; an answer that was
  not committed is never acknowledged.

A browser form submission is redirected back to the answer sheet with the same
message shown as a success or error notice.
