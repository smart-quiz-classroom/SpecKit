# Data Model: Smart Quiz Classroom MVP

This model records the team's approved Feature 001 schema direction. The seven
initial logical categories are preserved with `Activity`, `Team`, and a separate
`TeamMembership` entity. Django authentication/session support tables are
allowed. Fields and behavior for later activity, answer, scoring, and logging
features remain subject to their listed decisions.

## Logical Categories

| Category | Purpose and proposed data | Important rules / open points |
| --- | --- | --- |
| `Account` | Custom Django user identity for Teacher or Student authentication. | Teachers create accounts; teacher bootstrap and Teacher-to-Teacher account creation remain open. |
| `AccountPermission` | Separate one-to-one role record for Teacher/Student; Django auth permissions remain available for framework administration. | Role-specific feature boundaries remain governed by the stated user capabilities and server-side checks. |
| `Activity` (confirmed addition) | Teacher-owned quiz activity. | Lifecycle and current-question behavior remain deferred. |
| `Team` (confirmed addition) | Stable group identity. | Team naming/creation interface details remain open. |
| `TeamMembership` (approved separate entity) | One-to-one Student-to-Team membership, assigned by a Teacher and stable across activities. | Membership change history is not specified. |
| `Question` | Activity question, section number, optional sub-item marker, optional prompt text, and Teacher-entered expected answer. | Grouped prompt mapping and answer normalization are deferred. A separate Activity-to-Question link is needed only if questions are reused across activities. |
| `Answer` | One group's submitted answer to a question. | Enforce one accepted row per team/question (or per activity/team/question if Question is reusable). |
| `AnswerTime` | Server-side receipt time associated one-to-one with the accepted answer. | Record at millisecond precision; never accept a client-supplied timestamp. Whether this remains a separate physical table or a field needs approval. |
| `Score` | Per-answer `rank` (order among correct submissions of the unit, null when wrong) and combined `points`. | Ranks 1 / 2 / 3 earn 3 / 2 / 1 points, others 0; same-millisecond ties share a rank and skip the next (1, 1, 3 → 3, 3, 1; 1, 2, 3, 3 → 3, 2, 1, 1). Separate correctness score removed by D-028 (migration `apps/scoring/migrations/0004_combined_score.py`). |
| `OperationLog` | Actor, activity, operation type, and event time for auditable operations. | Required events, payload fields, and retention are not yet specified. |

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

These concepts must not silently add database tables. Whether paired prompts
become one or multiple quiz questions remains a pre-implementation approval gate.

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
support tables are allowed. Detailed later-feature field constraints remain
open.

## State and Validation Rules

- Proposed minimal activity lifecycle: `draft -> active -> ended`. This is a
  design proposal; the team has not confirmed state names, additional states,
  or recovery transitions.
- Only a Teacher can start/end an activity within their permitted scope.
- A Student may submit only while the activity is active and only for a team
  associated with that activity.
- Capture server receipt time at millisecond precision when accepting the
  submission.
- A database uniqueness constraint prevents a second accepted submission for
  the same team/question. The server returns a duplicate conflict rather than
  replacing the first answer.
- Evaluate correctness separately for each question against the expected answer
  entered during preparation. Matching/normalization rules remain deferred.
- Incorrect answers are retained and evaluated, but receive no rank and no
  points.
- A Student's data scope excludes other teams' submissions until activity end.
- Export writes only mapped blank answer targets; existing markers and source
  worksheet formatting remain unchanged.

## Django-Specific Table Accounting

Django authentication/session support tables are allowed in addition to the
domain categories. `Account` uses Django's custom user model integration;
`AccountPermission` is a separate role record. `TeamMembership` is a distinct
entity with one membership per Student. Question-to-Activity is a foreign key.
These decisions authorize Feature 001's account/team foundation. Later-feature
field details and behavior remain deferred; do not infer their business rules.
