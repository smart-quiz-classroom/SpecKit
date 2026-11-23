# Browser Interface Contracts

These are proposed same-origin browser contracts for the modular monolith, not
implemented routes. The route paths are illustrative; the user-visible rules
and permission boundaries are the contract.

## Authentication and Request Protection

- Authenticate Teacher and Student sessions on the server.
- Check the role and activity/team scope on every view and endpoint; hiding a
  link in HTML is not an authorization check.
- Keep Django CSRF protection enabled. HTML forms include the CSRF token;
  vanilla JavaScript POST requests send the CSRF header.
- The server derives the submitting team from the authenticated account's
  activity membership. A Student cannot choose another team's identity in the
  request body.

## Proposed Endpoints

| Method / route | Role | Contract |
| --- | --- | --- |
| `GET /teacher/activities/` | Teacher | Lists activities the Teacher may manage. |
| `POST /teacher/activities/` | Teacher | Creates an activity from an imported Guided Notes source. |
| `POST /teacher/activities/{activity_id}/start/` | Teacher | Starts an eligible activity and publishes the active state. |
| `POST /teacher/activities/{activity_id}/end/` | Teacher | Ends the activity and unlocks the approved result view. |
| `POST /teacher/activities/{activity_id}/next/` | Owning Teacher | Moves a started activity to its next question in source order and increments `state_version`. Rejected with `400` on the last question or when the activity is not started. Optional form field `return_to=monitor` redirects back to the monitor page. |
| `GET /activities/{activity_id}/state/` | Teacher or Student | Returns the caller-safe activity state/current-question snapshot for polling. |
| `GET /teacher/activities/{activity_id}/submissions/` | Teacher | Returns submissions and receipt times for the Teacher's activity. |
| `POST /activities/{activity_id}/answers/` | Student | Accepts one answer for the caller's team and question while the activity is active. |
| `GET /activities/{activity_id}/results/` | Teacher or Student after end | Returns results according to the approved visibility and ranking rules. |
| `GET /manage/guided-notes/?q=` | Teacher | Shows Google connection status and, once connected, lists up to 50 spreadsheets from the Teacher's Google Drive (newest first, optional name search `q`). |
| `POST /manage/guided-notes/` | Teacher | Form field `spreadsheet_id` (chosen from the list). Reads the spreadsheet through the Sheets API and records its prompt/answer-cell mapping. |
| `GET /manage/guided-notes/google/connect/` | Teacher | Starts Google OAuth (state + PKCE kept in the session) and redirects to Google. Optional same-site `next`. |
| `GET /manage/guided-notes/google/callback/` | Teacher | Verifies `state`, exchanges the code, stores credentials in the session only. |
| `POST /manage/guided-notes/google/disconnect/` | Teacher | Discards the session's Google credentials. |
| `POST /manage/guided-notes/activities/{activity_id}/export/` | Owning Teacher, after end | Writes each question's winning answer into its blank answer cell in the original spreadsheet, then redirects to the activity list with a message. Writes nothing if the layout changed or a target is not blank. |

## State Poll Response

Proposed fields:

```json
{
  "activity_id": "<id>",
  "state": "<approved state>",
  "state_version": "<monotonic version or update timestamp>",
  "current_question": {
    "id": "<id>",
    "number": "<displayed section number>",
    "sub_item": "<marker or empty>",
    "prompt": "<optional text>",
    "index": "<1-based position of the current question>",
    "total": "<number of questions in the activity>"
  },
  "own_submission": "<status or null>"
}
```

Before activity end, this response MUST NOT include another team's answer,
submission timestamp, correctness, rank, or score. Teacher monitoring is a
separate Teacher-authorized response. A proposed starting poll interval is 500
ms; the final interval and acceptable propagation delay require classroom
validation.

## Answer Submission Contract

Proposed request body:

```json
{
  "question_id": "<id>",
  "answer_text": "<student answer>"
}
```

The server verifies active state and membership, captures the server-side
receipt timestamp at millisecond precision, evaluates correctness, and stores
the answer and timestamp atomically. Client-supplied team IDs, correctness,
rank, score, or timestamp are ignored/rejected. A second submission for the
same group/question is not accepted.

Expected response behavior:

- Accepted submission: success status with its own submission receipt/status.
- Duplicate group/question submission: `409 Conflict`; keep the original
  answer.
- Inactive activity or unknown/ineligible question: conflict or validation
  response with a clear user-safe error.
- Unauthorized role or out-of-scope activity: `403` or non-disclosing `404`,
  according to the approved account security policy.
- SQLite lock: meaningful retryable service error; never acknowledge an answer
  that was not committed.

Exact JSON names and status codes are proposed and can be finalized during
implementation planning after the team approves the product gates.
