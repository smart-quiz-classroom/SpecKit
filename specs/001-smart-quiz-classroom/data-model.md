# Data Model: Smart Quiz Classroom MVP

This model records the team's approved Feature 001 schema direction. The seven
initial logical categories are preserved with `Activity`, `Team`, and a separate
`TeamMembership` entity. Django authentication/session support tables are
allowed. It matches the implemented models and migrations; decision IDs refer
to `docs/decision-log.md`.

## Logical Categories

| Category | Purpose and proposed data | Important rules / open points |
| --- | --- | --- |
| `Account` | Custom Django user identity for Teacher or Student authentication. | The Teacher is created with `createsuperuser`; Teachers create Student accounts. Teachers cannot create other Teachers (D-033). |
| `AccountPermission` | Separate one-to-one role record for Teacher/Student; Django auth permissions remain available for framework administration. | Role-specific feature boundaries remain governed by the stated user capabilities and server-side checks. |
| `Activity` (confirmed addition) | Teacher-owned quiz activity. | `state`: `preparing` → `started` → `ended` (one way, owning Teacher only); `state_version` increments on every change; `started_at`, `ended_at`, and the source `guided_notes_import_id` are stored (D-031). |
| `Team` (confirmed addition) | Stable group identity. | Created by a Teacher with a unique name. |
| `TeamMembership` (approved separate entity) | One-to-one Student-to-Team membership, assigned by a Teacher and stable across activities. | Membership change history is not specified. |
| `Question` | Activity question, section number, optional sub-item marker, optional prompt text, and Teacher-entered expected answer. | Questions sharing one `number` form one answer unit; a group unit is submitted whole (D-022). Matching trims outer whitespace, otherwise exact (D-030). Question belongs to Activity by foreign key. |
| `Answer` | One group's submitted answer to a question. | A database unique constraint allows one row per team/question; `is_correct` is stored at submission. |
| `AnswerTime` | Server-side receipt time associated one-to-one with the accepted answer. | Separate table, one-to-one with Answer. Recorded at millisecond precision; a client-supplied timestamp is never used. All blanks of a group unit share one receipt time. |
| `Score` | Per-answer `rank` (order among correct submissions of the unit, null when wrong) and combined `points`. | Ranks 1 / 2 / 3 earn 3 / 2 / 1 points, others 0; same-millisecond ties share a rank and skip the next (1, 1, 3 → 3, 3, 1; 1, 2, 3, 3 → 3, 2, 1, 1). Separate correctness score removed by D-028 (migration `apps/scoring/migrations/0004_combined_score.py`). |
| `OperationLog` | Actor, activity, operation type, and event time for auditable operations. | `operation` names: `team_created`, `student_created`, `team_assigned`, `guided_notes_import`, `activity_created`, `activity_started`, `activity_ended`, `answer_accepted`, `answer_rejected`, `guided_notes_export`, `guided_notes_export_failed`; details stored as JSON. Retention is not specified. |

## Guided Notes Source Concepts (Not Table Decisions)

- **Numbered section**: displayed question number.
- **Prompt entry**: populated prompt region, with its section number and optional
  full-width numbered sub-item marker.
- **Answer target**: blank merged area for a single prompt or adjacent blank cell
  for a marked sub-item.
- **Source locator**: a per-import mapping discovered from the worksheet's
  labels, merged ranges, markers, and relative positions. It may store the
  resolved address for that specific workbook, but parser logic must not depend
  on fixed addresses.

These concepts do not add database tables. Paired prompts become separate
`Question` rows that share one number and therefore one group answer unit
(D-022).

## Relationships

```text
Account -- AccountPermission
Account -- Team membership -- Team
Teacher Account -- owns -- Activity
Activity -- contains/uses -- Question
Team -- submits -- Answer -- for -- Question
Answer -- has one receipt time -- AnswerTime
Team + Question -- receives rank and combined points -- Score
Account + Activity -- generates -- OperationLog
```

Approved cardinalities: each Student has one global TeamMembership; Activity
has many Questions, represented by an Activity foreign key on Question; a
separate activity-question join table is not planned. Django auth/session
support tables are allowed.

## State and Validation Rules

- Activity lifecycle: `preparing -> started -> ended`, one way only (D-031).
  When an activity starts, every answer unit opens at once (D-021).
- Only a Teacher can start/end an activity within their permitted scope.
- A Student may submit only while the activity is `started`, and only for
  their own Team (resolved on the server from TeamMembership). A submission
  received after the activity ended is rejected.
- Capture server receipt time at millisecond precision when accepting the
  submission.
- A database uniqueness constraint prevents a second accepted submission for
  the same team/question (and therefore the same answer unit). The server returns a duplicate conflict rather than
  replacing the first answer.
- Evaluate correctness separately for each question against the expected answer
  entered during preparation, after trimming outer whitespace (D-030). A group
  unit is correct only when every sub-item is correct.
- Incorrect answers are retained and evaluated, but receive no rank and no
  points.
- A Student's data scope excludes other teams' submissions until activity end.
- Correct units are ranked by receipt time; ranks 1 / 2 / 3 earn 3 / 2 / 1
  points, ties share a rank and skip the next (D-028).
- Export writes, for each unit, the answers of the team that submitted first,
  correct or not (D-029), into mapped blank answer targets only; existing
  markers and worksheet formatting remain unchanged.

## Django-Specific Table Accounting

Django authentication/session support tables are allowed in addition to the
domain categories. `Account` uses Django's custom user model integration;
`AccountPermission` is a separate role record. `TeamMembership` is a distinct
entity with one membership per Student. Question-to-Activity is a foreign key.
Migrations for every app are in `apps/*/migrations/`.
