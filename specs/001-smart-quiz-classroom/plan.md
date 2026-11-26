# Implementation Plan: Smart Quiz Classroom MVP

**Branch**: `001-smart-quiz-classroom` | **Date**: 2026-11-20 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification at `specs/001-smart-quiz-classroom/spec.md` and the planning constraints in the current request.

## Summary

Build a local, modular monolithic Django application with Python 3.11, Django, uv, and SQLite, server-rendered HTML, CSS, and vanilla JavaScript. Use Django views and domain services for Teacher and Student workflows. Develop business rules first, then connect each completed capability to a minimal usable interface in the same vertical slice. Use short polling for activity-state synchronization.

The existing PlantUML diagrams are the primary architecture reference. The import/export adapter must recognize the supplied Guided Notes structure from labels, merges, numbered sections, sub-item markers, and relative placement; sample cell addresses are descriptive evidence only. This is a plan, not application implementation.

## Technical Context

**Language/Version**: Python 3.11, managed with `uv`.

**Primary Dependencies**: Django 5.2.19 and `openpyxl` 3.1.5 are locked for the current implementation. Use `uv` to manage Python dependencies. Use Django templates, session authentication, permissions, CSRF protection, and test runner. No frontend framework is proposed.

**Storage**: SQLite for local operation. Guided Notes live in the Teacher's Google Sheets and are read and written through the Google Sheets API v4 (`google-auth` with a service account, `requests`); only a small import manifest (spreadsheet ID and discovered answer cells) is stored locally under `media/`. Winning answers are written into the original spreadsheet's blank answer cells.

**Testing**: Django `TestCase` and test client for domain, view, permissions, visibility, and import/export checks. Use `TransactionTestCase` and separate database connections for duplicate and simultaneous-submission scenarios.

**Target Platform**: One local Django host with browser clients. Whether clients connect on the host or over a classroom LAN, and whether offline operation is required, remain decisions for the team.

**Project Type**: Server-rendered web application with a modular monolithic backend and same-origin JSON polling/submission endpoints.

**Performance Goals**: No numeric audience or latency target is specified. A 500 ms polling interval is a proposed starting value, not an acceptance guarantee; validate it in the intended classroom simulation and make it configurable.

**Constraints**: The server owns activity state and submission timestamps. Enforce one accepted submission per group per question in the database. Keep student responses isolated until activity end. Each answer unit has one combined score: correct teams ranked 1 / 2 / 3 earn 3 / 2 / 1 points (D-028). Correctness-ranking tie/order rules, cross-question aggregation, question grouping, and answer normalization remain deferred; do not implement those rules by assumption.

**Scale/Scope**: MVP only: Teacher and Student roles, the two supplied Guided Notes layouts, group submissions, synchronized activity states, monitoring, results, ranking, and export. Group and device counts remain unspecified. Guided Notes are accessed directly in Google Sheets (TA clarification, 2026-11-23).

## Constitution Check

`.specify/memory/constitution.md` is ratified as version 1.0.0 on 2026-11-20. This check follows its three principles and project stack.

| Gate | Plan alignment | Status |
| --- | --- | --- |
| Requirement consistency | Treat `docs/common-requirements.md`, `docs/decision-log.md`, and clarified `spec.md` as behavioral sources; keep unanswered items as approval gates. | Pass with gates |
| Modular architecture | One Django deployment with responsibility-focused apps; separate business rules, persistence, and presentation. | Pass |
| Data integrity | Server receipt time at millisecond precision; database uniqueness for one answer per team/question; short atomic submission flow. | Pass; correctness-ranking ties and aggregation remain gated |
| Security | Enforce role and activity/team scope on every endpoint; keep CSRF enabled; do not commit secrets. | Pass |
| Testing and verification | Plan automated tests for requested rules and human verification of UI and worksheet output. | Pass |
| Guided Notes compatibility | Read and write the Teacher's Google Sheets, identified by a pasted link, through the Sheets API with a service account; detect structure dynamically from cell values and merges; write only blank answer cells and preserve everything else. | Pass |
| Diagram-first design | Use `diagrams/component.puml`, `class.puml`, and `sequence.puml` as primary references. | Pass |
| Development documentation | Keep specification, plan, research, data model, contracts, quickstart, and diagrams aligned. | Pass |

**Gate result**: Technical direction can be planned. Implementation must wait for the human approvals below. Complete the constitution in a separate constitution workflow; this plan does not amend it.

## Proposed Architecture

### Application modules

Use one Django project with these separate Django apps/modules:

1. `accounts` - custom Django Account, separate AccountPermission role record, Teacher/Student authorization, Team, and globally stable TeamMembership.
2. `activities` - activity preparation, lifecycle, current-question state, and team participation.
3. `guided_notes` - workbook inspection, import mapping, answer-key preparation, and export of each unit's fastest answers.
4. `submissions` - group answer intake, receipt-time capture, duplicate prevention, and privacy-safe response shaping.
5. `answer_validation` - comparison with the Teacher-entered reference answer.
6. `scoring` - per-unit rank among correct submissions and combined 3 / 2 / 1 points.
7. `results` - Teacher monitoring and post-activity Teacher/Student results.
8. `operation_log` - auditable records for important activity operations.

Keep business rules in services owned by relevant modules. Django views validate requests, call services, and return HTML or same-origin JSON. Do not place scoring or authorization rules only in JavaScript or templates.

### Request and synchronization flow

- Teacher views create and prepare an activity; answer keys are entered before start.
- The server validates start/end transitions and stores authoritative activity state.
- Student clients poll a same-origin state endpoint. Its response includes state, current-question representation, a state version/update time, and only the requesting student's own submission status.
- Teacher monitoring uses a separate permission-checked response that can show submissions during the activity.
- A Student response never contains another team's submission before activity end. After end, results may return approved result fields.
- Submission derives the team from server-side membership, captures receipt time itself, and attempts one atomic insert. A database uniqueness constraint is the final duplicate guard; duplicates return a clear conflict.

Polling is preferred to WebSockets for the local MVP. Start with configurable 500 ms polling and validate actual classroom state-update delay and SQLite write behavior. If agreed device counts cannot be served reliably, revisit transport and/or database as an approved design change.

### Backend-first vertical slices

Each slice develops and verifies its business rule first, then connects it to a usable Teacher or Student view:

1. Project shell, Django auth/role gates, and minimal Teacher/Student landing interfaces.
2. Activity creation, Guided Notes import mapping, answer-key entry, and Teacher preparation view.
3. Start/end transitions, current-question synchronization, polling, and Student activity view.
4. Group membership resolution, answer submission, server timestamps, duplicate prevention, and Student feedback.
5. Per-question correctness evaluation, separate speed/correctness rankings, Teacher monitoring, and post-end results after ranking rules are approved.
6. Guided Notes answer export, output verification, and operation logging.

Question grouping and unresolved correctness-ranking rules block completion of affected slices; services and interfaces must not hard-code an interpretation.

## Remaining Human Approval Before Dependent Features

1. **Scoring and ranking**: Simultaneous correct speed answers at the same millisecond share rank and skip the next rank, with ranks 1, 1, 3 receiving 3, 3, 1 points. Define correctness-rank eligibility/order, other correctness-ranking ties, and whether per-question points aggregate across the activity.
2. **Answer matching**: Define exact comparison, whitespace/case/punctuation handling, and accepted variants for the Teacher-entered answer key.
3. **Grouped Guided Notes questions**: Decide whether paired prompts with full-width numbered sub-item markers are one grouped question or two separately played questions, and whether one submission applies to a sub-item or its numbered section.
4. **Guided Notes validation**: Define handling for malformed or unsupported spreadsheet layouts, missing prompt/answer mappings, nonblank export targets, layouts changed after import, and Google authorization or access failures.
5. **Activity behavior**: Approve state names/transitions, question advancement control, behavior when submission races with activity end, and recovery after a disconnected client.
6. **Local operation envelope**: Confirm same-host versus classroom-LAN clients, internet requirement, expected concurrent groups/devices, and acceptable synchronization delay. These decide final polling value and whether SQLite remains suitable.

The Feature 001 schema and account/team direction are approved and implemented.
Remaining items are explicit blockers for Features 002-005, not assumptions to
fill in during implementation.

## Project Structure

Target structure; Feature 001 project, account, team, and schema foundations are present. Later feature modules remain planned.

```text
pyproject.toml
uv.lock
manage.py
smart_quiz/
  settings.py
  urls.py
  asgi.py
  wsgi.py
apps/
  accounts/
  activities/
  guided_notes/
  submissions/
  answer_validation/
  scoring/
  results/
  operation_log/
templates/
  teacher/
  student/
static/
  css/
  js/
tests/
  unit/
  integration/
  guided_notes/
media/                    # Guided Notes import manifests (spreadsheet ID + answer-cell map)
specs/001-smart-quiz-classroom/
  spec.md
  plan.md
  research.md
  data-model.md
  quickstart.md
  contracts/
```

**Structure Decision**: One Django project and responsibility-focused apps. The UI uses Django templates and static CSS/vanilla JavaScript. Each app owns its models and migrations; cross-app changes receive migration review.

## Complexity Tracking

No architecture exception is requested. The modular monolith and polling are the lowest-complexity choices that fit the current local-classroom scope.
