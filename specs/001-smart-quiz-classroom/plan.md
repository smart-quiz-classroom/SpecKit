# Implementation Plan: Smart Quiz Classroom MVP

**Branch**: `001-smart-quiz-classroom` | **Date**: 2026-11-20 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification at `specs/001-smart-quiz-classroom/spec.md` and the planning constraints in the current request.

## Summary

Build a local, modular monolithic Django application with Python 3.11, Django, uv, and SQLite, server-rendered HTML, CSS, and vanilla JavaScript. Use Django views and domain services for Teacher and Student workflows. Develop business rules first, then connect each completed capability to a minimal usable interface in the same vertical slice. Use short polling for activity-state synchronization.

The existing PlantUML diagrams are the primary architecture reference. The import/export adapter must recognize the supplied Guided Notes structure from labels, merges, numbered sections, sub-item markers, and relative placement; sample cell addresses are descriptive evidence only. All five features in `tasks.md` are implemented; this plan has been kept in step with the implementation.

## Technical Context

**Language/Version**: Python 3.11, managed with `uv`.

**Primary Dependencies**: Django 5.2.19, `openpyxl` 3.1.5, `google-auth`, and `requests` are locked in `uv.lock`. Use `uv` to manage Python dependencies. Use Django templates, session authentication, permissions, CSRF protection, and test runner. No frontend framework is proposed.

**Storage**: SQLite for local operation. Guided Notes live in the Teacher's Google Sheets and are read and written through the Google Sheets API v4 (`google-auth` with a service account, `requests`); only a small import manifest (spreadsheet ID and discovered answer cells) is stored locally under `media/`. Winning answers are written into the original spreadsheet's blank answer cells.

**Testing**: Django `TestCase` and test client for domain, view, permissions, visibility, and import/export checks. Duplicate submissions are covered by the database uniqueness constraint and `TestCase` tests; a separate-connection concurrency test (T043) is deferred.

**Target Platform**: One local Django host with browser clients on the same machine (D-032); the assignment does not require a LAN or public server. Guided Notes import/export needs internet access to reach Google; running an activity does not.

**Project Type**: Server-rendered web application with a modular monolithic backend and same-origin JSON polling/submission endpoints.

**Performance Goals**: No numeric audience or latency target is specified. The Teacher monitor and Student activity list poll every 500 ms and the Student answer sheet every 1 s (D-032); these were checked in manual classroom simulation.

**Constraints**: The server owns activity state and submission timestamps. Enforce one accepted submission per group per question in the database. Keep student responses isolated until activity end. Each answer unit has one combined score: correct teams ranked 1 / 2 / 3 earn 3 / 2 / 1 points (D-028). Same-millisecond ties share a rank and skip the next; a team's activity total is the sum of its points. Sub-items sharing one number form one group answer unit (D-022). Answers match after trimming outer whitespace (D-030).

**Scale/Scope**: MVP only: Teacher and Student roles, the two supplied Guided Notes layouts, group submissions, synchronized activity states, monitoring, results, ranking, and export. Group and device counts remain unspecified. Guided Notes are accessed directly in Google Sheets (TA clarification, 2026-11-23).

## Constitution Check

`.specify/memory/constitution.md` is ratified as version 1.0.0 on 2026-11-20. This check follows its three principles and project stack.

| Gate | Plan alignment | Status |
| --- | --- | --- |
| Requirement consistency | Treat `docs/common-requirements.md`, `docs/decision-log.md`, and clarified `spec.md` as behavioral sources. | Pass |
| Modular architecture | One Django deployment with responsibility-focused apps; separate business rules, persistence, and presentation. | Pass |
| Data integrity | Server receipt time at millisecond precision; database uniqueness for one answer per team/question; short atomic submission flow. | Pass |
| Security | Enforce role and activity/team scope on every endpoint; keep CSRF enabled; do not commit secrets. | Pass |
| Testing and verification | Plan automated tests for requested rules and human verification of UI and worksheet output. | Pass |
| Guided Notes compatibility | Read and write the Teacher's Google Sheets, identified by a pasted link, through the Sheets API with a service account; detect structure dynamically from cell values and merges; write only blank answer cells and preserve everything else. | Pass |
| Diagram-first design | Use `diagrams/component.puml`, `class.puml`, and `sequence.puml` as primary references. | Pass |
| Development documentation | Keep specification, plan, research, data model, contracts, quickstart, and diagrams aligned. | Pass |

**Gate result**: All gates pass. The approvals listed below were resolved before or during implementation; see the decision references.

## Proposed Architecture

### Application modules

Use one Django project with these separate Django apps/modules:

1. `accounts` - custom Django Account, separate AccountPermission role record, Teacher/Student authorization, Team, and globally stable TeamMembership.
2. `activities` - activity preparation, lifecycle (`preparing` → `started` → `ended`), answer units, and team participation.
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
- Student clients poll a same-origin state endpoint. Its response includes state, the number of open answer units, a state version, and only the requesting student's own submission status.
- Teacher monitoring uses a separate permission-checked response that can show submissions during the activity.
- A Student response never contains another team's submission before activity end. After end, results may return approved result fields.
- Submission derives the team from server-side membership, captures receipt time itself, and attempts one atomic insert. A database uniqueness constraint is the final duplicate guard; duplicates return a clear conflict.

Polling is preferred to WebSockets for the local MVP. The Teacher monitor and Student activity list poll every 500 ms and the answer sheet every 1 s (D-032). If a larger class cannot be served reliably, revisit transport and/or database as an approved design change.

### Backend-first vertical slices

Each slice develops and verifies its business rule first, then connects it to a usable Teacher or Student view:

1. Project shell, Django auth/role gates, and minimal Teacher/Student landing interfaces.
2. Activity creation, Guided Notes import mapping, answer-key entry, and Teacher preparation view.
3. Start/end transitions, state synchronization by polling, and Student activity view with every answer unit open at once (D-021).
4. Group membership resolution, answer submission, server timestamps, duplicate prevention, and Student feedback.
5. Per-unit correctness evaluation, combined 3 / 2 / 1 ranking among correct teams (D-028), Teacher monitoring, and post-end results.
6. Export of each unit's fastest answers into the original Google Sheets (D-029), output verification, and operation logging.


## Human Approvals (resolved)

These were the approval gates before the dependent features. Each is now
resolved and recorded in `docs/decision-log.md`.

| Gate | Resolution |
| --- | --- |
| Scoring and ranking | One combined score per answer unit: correct teams ranked 1 / 2 / 3 earn 3 / 2 / 1 points; same-millisecond ties share a rank and skip the next; a team's total is the sum over all units (D-004, D-005, D-028). |
| Answer matching | Exact match after trimming leading and trailing whitespace; no accepted variants (D-030). |
| Grouped Guided Notes questions | Sub-items sharing one displayed number form one group answer unit, submitted whole, correct only when every blank is correct (D-022). |
| Guided Notes validation | Unrecognized layouts fail with a clear error; view-only links are refused at import; export re-reads the spreadsheet and writes nothing if the layout changed or a target is not blank (D-019, D-027). |
| Activity behavior | `preparing` → `started` → `ended`; every unit opens at once; a submission received after the end is rejected; reloaded clients read the current state (D-021, D-031). |
| Local operation envelope | Same-host browser clients; polling every 500 ms / 1 s; SQLite kept (D-032). |

## Project Structure

Implemented structure.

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
