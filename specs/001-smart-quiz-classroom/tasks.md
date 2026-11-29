---
description: "Ordered implementation tasks for Smart Quiz Classroom MVP"
---

# Tasks: Smart Quiz Classroom MVP

**Input**: Design documents from `specs/001-smart-quiz-classroom/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [data-model.md](data-model.md), [research.md](research.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Automated and manual verification tasks are included because they were explicitly requested. Tests are ordered before implementation in their feature phase.

**Organization**: The five phases below follow the user's Feature 001-005 decomposition. Labels [US1]-[US5] map to those five implementation increments; the related source-spec scenarios are noted per phase.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Parallelizable only when listed tasks touch different files and have no unmet dependencies.
- **[Story]**: Feature label for Feature 001-005 as mapped above.
- Each task includes its target file/module and a completion criterion.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Create the Django project skeleton and repeatable local development configuration.

- [X] T001 Create the `smart_quiz` Django project package, `manage.py`, root `urls.py`, WSGI/ASGI modules, and settings at `manage.py` and `smart_quiz/`; acceptance: project configuration imports and exposes one root URL configuration.
- [X] T002 Define Python 3.11, Django, uv, and `openpyxl` dependencies in `pyproject.toml` and `uv.lock`; acceptance: the project declares the confirmed Python 3.11 stack and workbook adapter dependency.
- [X] T003 [P] Add environment-specific settings and secret handling in `smart_quiz/settings.py` and `.env.example`; acceptance: no credential values are committed and local settings can be configured without editing application source.
- [X] T004 [P] Add project-level test package structure and shared Django test settings in `tests/__init__.py` and `smart_quiz/settings.py`; acceptance: documented test discovery paths exist for unit, integration, and Guided Notes tests.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Resolve decisions that affect all feature schemas and permission boundaries before creating migrations or implementing dependent behavior.

- [X] T005 Record the approved structural schema direction: preserve the seven initial logical categories, add Activity/Team/TeamMembership, allow Django auth/session tables, and use a direct Activity-to-Question relationship; keep later-feature details deferred in `docs/decision-log.md`.
- [X] T006 Record that Teachers create Student accounts and assign each Student to exactly one globally stable Team, with a separate AccountPermission role record; defer Teacher-to-Teacher account creation in `docs/decision-log.md`.
- [X] T007 Explicitly defer activity lifecycle, end/submission ordering, recovery, network scope, scale, and sync target in `docs/decision-log.md`; these block the dependent Activity Management feature.
- [X] T008 Preserve the confirmed speed tie rules and explicitly defer answer normalization, correctness ranking/ties, and cross-question aggregation in `docs/decision-log.md`; these block dependent validation/scoring behavior.
- [X] T009 Review the approved model in `data-model.md`: custom Account, separate AccountPermission, Activity, Team, one-to-one Student TeamMembership, Question-to-Activity foreign key, Answer, AnswerTime, Score, OperationLog, plus Django auth/session support tables.

**Checkpoint**: Do not begin schema-dependent story work until T005-T009 have explicit resolutions. Existing deferred decisions remain blockers until approved.

---

## Phase 3: Feature 001 - System Foundation (Priority: P1)

**Goal**: Establish accounts, permissions, groups, and the approved domain database foundation. Related source-spec coverage: US1 and FR-001, FR-005, FR-019-FR-022.

**Dependencies**: Setup and Foundational phases. T005, T006, and T009 must be resolved.

**Independent Test**: With approved fixture accounts and memberships, verify Teacher-only operations reject Students, Students resolve only to their assigned team in the activity scope, and all required domain categories have migrations.

### Tests for Feature 001

- [X] T010 Add Teacher/Student/unauthenticated permission tests in `tests/unit/accounts/test_permissions.py`; acceptance: teacher-only account/team operations reject Students and anonymous users, and Students cannot access another Team.
- [X] T011 Add team membership tests in `tests/unit/accounts/test_team_membership.py`; acceptance: Teachers assign Student accounts, one global membership is enforced, reassignment updates the one record, and non-Students cannot be assigned.
- [X] T012 [P] [US1] Add schema/migration expectations in `tests/integration/test_domain_schema.py`; acceptance: tests assert the approved category and relationship mapping without adding unapproved domain tables.

### Implementation for Feature 001

- [X] T013 [US1] Create the Django apps and app configuration for `apps/accounts/`, `apps/activities/`, `apps/submissions/`, `apps/answer_validation/`, `apps/scoring/`, `apps/results/`, `apps/guided_notes/`, and `apps/operation_log/`; acceptance: apps load through `smart_quiz/settings.py` and app responsibilities match `plan.md`.
- [X] T014 [US1] Implement approved account and role models/services in `apps/accounts/models.py` and `apps/accounts/services.py`; acceptance: Teacher/Student roles follow T006 and do not duplicate Django authentication tables without approval.
- [X] T015 [US1] Implement approved team and membership models/services in `apps/accounts/models.py` and `apps/accounts/services.py`; acceptance: membership scope and uniqueness follow T006 and `data-model.md` relationships.
- [X] T016 [US1] Implement approved domain models in `apps/activities/models.py`, `apps/submissions/models.py`, `apps/scoring/models.py`, and `apps/operation_log/models.py`; acceptance: the seven initial logical categories plus Activity and Team are represented according to T005/T009, and Answer/Team/Question uniqueness follows `data-model.md` Answer team-question rule.
- [X] T017 [US1] Create and review initial migrations in `apps/accounts/migrations/`, `apps/activities/migrations/`, `apps/submissions/migrations/`, `apps/scoring/migrations/`, and `apps/operation_log/migrations/`; acceptance: migration state matches the approved physical schema and includes no unresolved table decision.
- [X] T018 [US1] Implement server-side role and activity/team authorization services in `apps/accounts/permissions.py`; acceptance: views can call one authoritative permission service and unauthorized scopes fail closed.
- [X] T019 [US1] Add account administration and team assignment views/templates in `apps/accounts/views.py`, `apps/accounts/urls.py`, and `templates/accounts/`; acceptance: authorized Teachers can use the approved setup flow and Students cannot administer accounts or memberships.
- [X] T020 [US1] Complete Feature 001 automated tests in `tests/unit/accounts/` and `tests/integration/test_domain_schema.py`; acceptance: all T010-T012 cases pass against the implemented models and permission service.
- [X] T021 [US1] Perform manual role and group setup review using `specs/001-smart-quiz-classroom/quickstart.md`; acceptance: a reviewer records that the approved Teacher/Student and team setup flows are understandable and match the decision log. Recorded 2026-11-23 in `docs/manual-verification.md` section 一.

**Checkpoint**: Account, role, team, and schema foundations are usable and independently verified.

---

## Phase 4: Feature 002 - Guided Notes Management (Priority: P1)

**Goal**: Import the supplied worksheet structures, retain prompt mapping, and safely prepare source data for later export. Related source-spec coverage: US2 and FR-002-FR-003, FR-017-FR-018, FR-023-FR-024.

**Dependencies**: Setup, T005/T009 schema decisions, and Feature 001 accounts/permissions. The uploaded local `.xlsx` source and generated-copy export were confirmed at the time and later replaced by direct Google Sheets access (T074, T080). Grouped-prompt interpretation must be resolved before implementing that specific path.

**Independent Test**: Import both supplied `.xlsx` samples and report their six prompt regions; retain the grouped sample's four numbered sections and six prompts without choosing how paired prompts are played; preserve a structural snapshot for export comparison.

### Tests for Feature 002

- [X] T022 [P] [US2] Add parser tests for `samples/guided-notes/single-question.xlsx` in `tests/guided_notes/test_single_question_import.py`; acceptance: six numbered prompts and their merged blank answer targets are mapped from worksheet structure, not constants.
- [X] T023 [P] [US2] Add parser tests for `samples/guided-notes/group-and-single.xlsx` in `tests/guided_notes/test_group_and_single_import.py`; acceptance: four sections, six prompt regions, two pairs of full-width sub-item markers, and remaining single prompts are retained as source-layout facts.
- [X] T024 [P] [US2] Add malformed-layout and nonblank-target tests in `tests/guided_notes/test_import_errors.py`; acceptance: ambiguous or unsafe layouts produce actionable validation errors and are not silently imported for export.
- [X] T025 [P] [US2] Add workbook preservation comparison helpers in `tests/guided_notes/workbook_assertions.py`; acceptance: helper compares worksheet name, values outside targets, merges, styles, row/column dimensions, markers, and spacer rows.

### Implementation for Feature 002

- [X] T026 [US2] Implement workbook upload validation and import adapter in `apps/guided_notes/importer.py`; acceptance: only uploaded local `.xlsx` workbooks exported from Google Sheets are accepted and files are staged without changing their source structure. (Replaced by Google Sheets link import in T074 and T080; `importer.py` was removed.)
- [X] T027 [US2] Implement runtime header, merged-range, section-number, marker, and relative-position discovery in `apps/guided_notes/layout_parser.py`; acceptance: both samples map without hardcoded row/column coordinates and unsupported layouts are rejected safely.
- [X] T028 [US2] Implement per-import prompt and answer-target mapping in `apps/guided_notes/models.py` and `apps/guided_notes/services.py`; acceptance: all prompt regions and section/sub-item labels are retained, while whether paired prompts are one or two played questions follows the approved decision.
- [X] T029 [US2] Implement Teacher import and preparation views in `apps/guided_notes/views.py`, `apps/guided_notes/urls.py`, and `templates/teacher/guided_notes/`; acceptance: authorized Teachers can inspect source structure and see any unresolved mapping before starting an activity.
- [X] T030 [US2] Complete Feature 002 automated import tests in `tests/guided_notes/`; acceptance: tests T022-T025 pass for both samples and malformed input cases.
- [X] T031 [US2] Manually inspect imported samples and mapping summaries using `samples/guided-notes/` and `templates/teacher/guided_notes/`; acceptance: reviewer records that question counts/section labels are accurate and no sample coordinates were assumed. Recorded 2026-11-23 in `docs/manual-verification.md` section 二.

**Checkpoint**: Both supplied worksheet templates can be safely recognized and prepared, with paired-question semantics left gated until approved.

---

## Phase 5: Feature 003 - Activity Management (Priority: P1)

**Goal**: Allow Teachers to prepare, start, end, and monitor activities while all participating clients receive authoritative synchronized state. Related source-spec coverage: US1 and FR-004, FR-010-FR-011.

**Dependencies**: Features 001 and 002, plus approved activity lifecycle/synchronization decisions from T007.

**Independent Test**: A Teacher starts and ends a prepared activity; multiple Student clients observe the same state within the approved propagation target; Teacher monitoring remains Teacher-only.

### Tests for Feature 003

- [X] T032 [P] [US3] Add activity transition service tests in `tests/integration/activities/test_activity_management.py` and `tests/integration/activities/test_question_advancement.py`; acceptance: approved states/transitions and invalid-transition outcomes from T007 are specified and covered.
- [X] T033 [P] [US3] Add polling response and permission tests in `tests/integration/activities/test_activity_management.py`; acceptance: response fields and state-version behavior match `contracts/http.md`, with access rejected outside the activity scope.
- [X] T034 [P] [US3] Add Teacher monitor visibility tests in `tests/integration/activities/test_activity_management.py`; acceptance: Teachers with activity scope can see in-progress submissions while Students cannot access the monitor response.

### Implementation for Feature 003

- [X] T035 [US3] Implement activity lifecycle and current-question services in `apps/activities/services.py`; acceptance: server-side transitions and question progression follow T007 and are independent of browser state. (Question progression was removed by T076: every answer unit opens at once, D-021.)
- [X] T036 [US3] Implement Teacher activity create/start/end views in `apps/activities/views.py`, `apps/activities/urls.py`, and `templates/teacher/activities/`; acceptance: only authorized Teachers can prepare and control activities.
- [X] T037 [US3] Implement same-origin activity-state polling endpoint in `apps/activities/views.py` and `apps/activities/urls.py`; acceptance: response contains authoritative current state/question and a version or update marker, and excludes peer submissions.
- [X] T038 [US3] Implement configurable polling client in `static/js/activity-polling.js` and Student templates in `templates/student/activities/`; acceptance: client refreshes the current state/question using the approved interval and does not make local state authoritative.
- [X] T039 [US3] Implement Teacher submission monitoring service and view in `apps/activities/views.py` (`teacher_submission_status`) and `templates/teacher/activities/monitor.html`; acceptance: monitoring is role- and activity-scoped and shows only fields approved for Teachers.
- [X] T040 [US3] Complete Feature 003 automated tests in `tests/unit/activities/` and `tests/integration/activities/`; acceptance: T032-T034 pass, including shared state propagation contract and Teacher/Student access boundaries.
- [X] T041 [US3] Manually review synchronized state behavior across the approved number of browser clients using `specs/001-smart-quiz-classroom/quickstart.md`; acceptance: recorded propagation delay meets T007 and start/current-question/end states agree across clients. Recorded 2026-11-23 in `docs/manual-verification.md` section 三.

**Checkpoint**: Activity control, polling, and Teacher monitoring are independently usable before answer/scoring behavior is added.

---

## Phase 6: Feature 004 - Answer Submission and Scoring (Priority: P1)

**Goal**: Accept one group answer per question, record server time, evaluate correctness, and calculate separate speed and correctness rankings using approved deterministic tie rules. Related source-spec coverage: US1/US3 and FR-006-FR-009, FR-013-FR-016.

**Dependencies**: Features 001 and 003; answer key preparation from Feature 002; decisions T006-T008, including answer matching, tie points, correctness rank, and aggregation.

**Independent Test**: For each question, approved fixture submissions produce one accepted answer per team, server receipt times, reproducible correctness and ranking outputs, and separately stored speed/correctness totals (one combined score since T080).

### Tests for Feature 004

- [X] T042 [P] [US4] Add group submission authorization and duplicate tests in `tests/integration/submissions/test_submission_scoring.py`; acceptance: only an active member can submit for their server-resolved team while the quiz/question is open; an incorrect first answer still prevents resubmission, and a duplicate is rejected without replacing the first.
- [ ] T043 [P] [US4] Add transactional concurrency tests in `tests/integration/submissions/test_concurrent_submission.py`; acceptance: simultaneous requests from separate connections result in at most one accepted answer and lock/conflict outcomes follow the approved response contract. Deferred (2026-11-26): SQLite serializes writes and the unique constraint on team and question rejects a second answer; duplicate handling is covered by single-connection tests in `test_submission_scoring.py` and `test_answer_units.py`. Recorded in `docs/decision-log.md` (T066 record).
- [X] T044 [P] [US4] Add authoritative timestamp tests in `tests/integration/submissions/test_submission_scoring.py`; acceptance: submitted time is server-generated at millisecond precision and client-supplied time is not authoritative (`data-model.md`: `AnswerTime` receipt timestamp).
- [X] T045 [P] [US4] Add answer comparison tests in `tests/integration/submissions/test_submission_scoring.py`; acceptance: cases cover the approved exact/normalized/variant rules and per-question evaluation (`data-model.md`: `Question` expected answer; `Answer` correctness result).
- [X] T046 [P] [US4] Add ranking and tie tests in `tests/integration/submissions/test_submission_scoring.py`; acceptance: assert the exact 1,1,3 rank sequence for two valid correct answers received in the same millisecond followed by the next answer, with points 3,3,1; also cover separate speed/correctness scores, 3/2/1 rank points, incorrect-answer speed exclusion, and any remaining approved tie rules from T008 (`data-model.md`: `Score` speed and correctness results). (Scoring later changed to one combined 3 / 2 / 1 score among correct teams by T080, D-028.)

### Implementation for Feature 004

- [X] T047 [US4] Implement the atomic group submission service in `apps/submissions/services.py`; acceptance: service verifies activity state and team membership, captures server receipt time, and persists one answer without trusting client team, timestamp, correctness, rank, or points (`data-model.md`: `Answer.team`, `Answer.question`, `AnswerTime` receipt timestamp).
- [X] T048 [US4] Add database duplicate protection and submission error mapping in `apps/submissions/models.py` and `apps/submissions/services.py`; acceptance: approved uniqueness scope prevents a second accepted answer and duplicate/SQLite lock errors map to documented responses (`data-model.md`: `Answer.team`, `Answer.question`).
- [X] T049 [US4] Implement correctness validation service in `apps/answer_validation/services.py`; acceptance: each submission is evaluated against the Teacher-entered expected answer for that question using T008 rules, without per-answer Teacher confirmation.
- [X] T050 [US4] Implement separate deterministic speed and correctness ranking services in `apps/scoring/services.py`; acceptance: calculations use recorded submissions only, apply approved tie policy, and store independent per-question results (`data-model.md`: `Score.speed_rank`, `Score.speed_points`, `Score.correctness_rank`, `Score.correctness_points`). (Scoring later changed to one combined 3 / 2 / 1 score among correct teams by T080, D-028.)
- [X] T051 [US4] Implement Student answer form and submission endpoint in `apps/submissions/views.py`, `apps/submissions/urls.py`, and `templates/student/activities/answer.html`; acceptance: endpoint enforces active state, team scope, one-submission rule, CSRF, and clear validation/conflict feedback per `contracts/http.md`.
- [X] T052 [US4] Complete Feature 004 automated tests in `tests/integration/submissions/`, `tests/unit/answer_validation/`, and `tests/unit/scoring/`; acceptance: all tests T042-T046 pass, including concurrency, timestamp, correctness, and approved tie scenarios. Done 2026-11-26 except the separate-connection concurrency case (T043, deferred): submission, timestamp, correctness, and tie tests live in `tests/integration/submissions/` (the planned `tests/unit/answer_validation/` and `tests/unit/scoring/` folders were not needed).
- [X] T053 [US4] Manually review answer submission and Teacher monitoring using `specs/001-smart-quiz-classroom/quickstart.md` with two Student groups and one Teacher account; acceptance: record that student clients cannot view peer answers before activity end and Teacher monitoring shows submissions with server receipt times. Recorded 2026-11-23 in `docs/manual-verification.md` section 三.

**Checkpoint**: Submission and scoring are authoritative on the server; ranking work cannot proceed until T008 decisions are resolved.

---

## Phase 7: Feature 005 - Results and Export (Priority: P1)

**Goal**: Show results only after activity completion and export winning answers into mapped blank targets while preserving the original worksheet structure. Related source-spec coverage: US2/US3 and FR-012, FR-017-FR-018, FR-024.

**Dependencies**: Features 002-004; the local `.xlsx` input and generated-copy export behavior confirmed at the time (later replaced by T074 and T080); completed ranking services and approved post-end visibility policy from T007.

**Independent Test**: Before end, Student result access is withheld; after end, approved results are visible by role, and exported answers occupy the mapped target cells while every non-target structural property remains unchanged.

### Tests for Feature 005

- [X] T054 [P] [US5] Add post-end Teacher/Student result visibility tests in `tests/integration/results/test_results_export.py`; acceptance: results are inaccessible to Students before end, available after end, and Teacher result scope follows approved permissions.
- [X] T055 [P] [US5] Add export mapping tests for both samples in `tests/guided_notes/test_export_mapping.py` and `tests/integration/results/test_results_export.py`; acceptance: paired answers target adjacent blank cells, single prompts target merged answer regions, markers remain unchanged, and only winning answers are exported.
- [X] T056 [P] [US5] Add workbook round-trip preservation tests in `tests/guided_notes/test_export_mapping.py` and `tests/guided_notes/test_layout_variants.py`; acceptance: T025 structural comparison passes for worksheet name, Unicode text, values outside targets, merges, formatting, dimensions, and spacer rows.

### Implementation for Feature 005

- [X] T057 [US5] Implement post-end result assembly in `apps/results/services.py`; acceptance: service returns separate per-question speed and correctness results using the approved ranking/aggregation rules and only after activity end. (Scoring later changed to one combined 3 / 2 / 1 score among correct teams by T080, D-028.)
- [X] T058 [US5] Implement Teacher results interface in `apps/results/views.py`, `apps/results/urls.py`, and `templates/teacher/results/`; acceptance: authorized Teachers can review per-question submissions, rankings, and separate scores. (Scoring later changed to one combined 3 / 2 / 1 score among correct teams by T080, D-028.)
- [X] T059 [US5] Implement Student results interface in `apps/results/views.py` and `templates/student/results/`; acceptance: Student sees only approved result fields after activity completion and cannot fetch results early.
- [X] T060 [US5] Implement winning-answer workbook export in `apps/guided_notes/exporter.py` and `apps/guided_notes/services.py`; acceptance: exporter writes only mapped blank answer targets in a newly generated copy and leaves the uploaded source workbook unchanged. (Replaced by writing into the original Google Sheets in T074; T080 changed the exported answers to each unit's fastest answers, D-029. `exporter.py` was removed.)
- [X] T061 [US5] Implement Teacher export action and operation logging in `apps/guided_notes/views.py`, `apps/guided_notes/urls.py`, and `apps/operation_log/services.py` (service added in T072); acceptance: export is Teacher-authorized, recorded, and returns the approved output artifact.
- [X] T062 [US5] Complete Feature 005 automated tests in `tests/integration/results/` and `tests/guided_notes/`; acceptance: T054-T056 pass for both workbook samples and role-based results visibility.
- [X] T063 [US5] Manually compare each newly generated export copy against its uploaded original in `samples/guided-notes/`; acceptance: reviewer records that only intended answer cells changed and worksheet content, markers, merges, formatting, dimensions, and spacer rows were preserved. Recorded 2026-11-23 in `docs/manual-verification.md` section 四.

**Checkpoint**: Results and workbook export are independently reviewable after the activity ends.

---

## Phase 8: Polish and Cross-Cutting Verification

**Purpose**: Confirm requirements, architecture references, and the local verification guide remain aligned.

- [X] T064 [P] Update `specs/001-smart-quiz-classroom/plan.md`, `data-model.md`, `contracts/`, and `quickstart.md` for approved design decisions; acceptance: documents describe the same implemented routes, entities, state rules, and ranking policy. Done 2026-11-26: `plan.md`, `data-model.md`, `contracts/http.md`, `contracts/guided-notes.md`, `quickstart.md`, `research.md`, and `spec.md` reconciled with the implementation; OAuth references removed and resolved gates recorded as D-030–D-033.
- [X] T065 Compare implemented module boundaries and entities with `diagrams/component.puml`, `diagrams/class.puml`, and `diagrams/sequence.puml`; acceptance: approved differences are recorded and inaccurate diagrams are updated and regenerated as PNGs in `diagrams/`.
- [X] T066 Run the complete automated suite and record results in `docs/decision-log.md`; acceptance: test command, pass/fail counts, and unresolved failures are recorded without claiming unsupported completion. Done 2026-11-26: `uv run python manage.py test` ran 113 tests, all passing; recorded in `docs/decision-log.md`.
- [X] T067 Complete human end-to-end review using `specs/001-smart-quiz-classroom/quickstart.md`; acceptance: Teacher import-to-export and Student group-submission/result flows are recorded with evidence for role isolation and worksheet preservation. Recorded 2026-11-23 in `docs/manual-verification.md` section 五.

## Dependencies and Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies.
- **Foundational (Phase 2)**: Depends on Setup and blocks schema-dependent feature work until approval decisions are recorded.
- **Feature 001**: Depends on Setup and resolved schema/account decisions; it unlocks all role-scoped features.
- **Feature 002**: Depends on the account foundation for Teacher import permissions and on schema/source approvals.
- **Feature 003**: Depends on Features 001-002 and approved lifecycle/synchronization policy.
- **Feature 004**: Depends on Features 001 and 003, answer-key preparation in Feature 002, and approved answer/ranking policies.
- **Feature 005**: Depends on Features 002-004, completed ranking services, and approved post-end visibility policy.
- **Polish**: Depends on all accepted MVP features.

### Parallel Opportunities

- T003 and T004 can proceed independently after T001/T002.
- Within each feature, test files can be drafted in parallel as they are distinct files; feature implementation remains blocked by its prerequisite approvals.
- Within Feature 001, account and team tests (T010-T011) can proceed in parallel after T006; the schema test (T012) depends on T005/T009.
- Within Feature 002, the two sample-specific parser tests (T022-T023) and preservation helper (T025) can proceed in parallel.
- Within Feature 003, lifecycle, polling, and Teacher-monitor tests (T032-T034) can proceed in parallel once T007 is approved.
- Within Feature 004, timestamp, matching, and ranking test files (T044-T046) can proceed in parallel after T008; concurrency tests depend on the approved schema and submission identity.
- Within Feature 005, result-visibility and workbook-export test files (T054-T056) can proceed in parallel after their policies are approved.

## Implementation Strategy

### MVP First

Complete Setup and decision gates, then deliver Feature 001, Feature 002 import/preparation, Feature 003 activity control, Feature 004 submission/scoring, and Feature 005 results/export in order. Each checkpoint must pass its automated acceptance tests and required human review before the next dependent slice is considered complete.

### Incremental Delivery

1. Feature 001 establishes accounts, permissions, teams, and approved schema.
2. Feature 002 adds sample-aware Guided Notes preparation.
3. Feature 003 adds activity lifecycle and synchronized views.
4. Feature 004 adds group submissions and separately calculated scoring.
5. Feature 005 adds post-end results and verified Guided Notes export.

Do not implement behavior whose product decision remains unresolved. Keep the server authoritative for permissions, activity state, receipt timestamps, correctness, ranking, scoring, and result visibility.

## Notes

- Every task has a checkbox, sequential task ID, feature label where applicable, file/module path, and acceptance criterion.
- `[P]` marks tasks that can proceed independently without editing the same files or depending on unfinished tasks.
- `data-model.md` is a logical proposal, not an approved physical schema. Schema and field citations in implementing tasks must be reconciled with the team-approved model before migrations are written.
- Do not mark work complete without automated test evidence and any required human verification record.

## Phase 9: Convergence

- [X] T068 After T007 approves activity ownership and participant access rules, complete the shared activity-scope authorization service in `apps/accounts/permissions.py` and its tests in `tests/unit/accounts/test_permissions.py` and `tests/integration/activities/`; acceptance: activity views fail closed for out-of-scope Teachers and Students using only the approved access rules (T018, Constitution II; partial). Done 2026-11-26: activity scope is enforced in the views and services by filtering on `Activity.teacher` (`apps/activities/views.py`, `apps/activities/services.py`, `apps/results/views.py`, `apps/guided_notes/views.py`); Students act only for their own Team resolved on the server. Tested by `test_only_owner_teacher_can_transition` in `tests/integration/activities/test_activity_management.py`.
- [X] T070 [US3] (Superseded by T076 on 2026-11-24.) Implement Teacher-driven question advancement in `apps/activities/services.py` (`advance_question`), `apps/activities/views.py`, `apps/activities/urls.py`, `templates/teacher/activities/list.html`, `templates/teacher/activities/monitor.html`, `templates/student/activities/answer.html`, and `static/js/activity-polling.js`, with tests in `tests/integration/activities/test_question_advancement.py`; acceptance: only the owning Teacher can advance a started activity one question forward in source order, advancing past the last question is rejected, the previous question stops accepting submissions, `state_version` increments, the state poll and Teacher monitor report the current question position, and the Student answer page follows the new question or the results page after end. Verified 2026-11-23: `uv run python manage.py test` ran 68 tests (full suite), all passing. Pending: team confirmation of the advancement rule (see `docs/decision-log.md`) and manual browser review.
- [X] T071 [US2] Harden Guided Notes header detection for layouts that differ from the samples in `apps/guided_notes/layout_parser.py`, with tests in `tests/guided_notes/test_layout_variants.py`; acceptance: generated workbooks with a shifted table, ten questions without spacer rows, a three-item group, unmerged answer cells, an extra worksheet, English or synonym headers (編號/內容/填答, 序號/題幹/答案), and spaced labels all import and export into exactly the expected blank cells, while unrecognized headers fail with a clear error.
- [X] T072 Implement operation logging in `apps/operation_log/services.py` and call it from `apps/accounts/services.py`, `apps/activities/services.py`, `apps/activities/views.py`, `apps/submissions/services.py`, and `apps/guided_notes/views.py`; show the activity log on the Teacher results page and in read-only Django admin; tests in `tests/integration/test_operation_log.py`; acceptance: team/student setup, Guided Notes import/export, activity create/start/next/end, and accepted or rejected (duplicate, question closed) answers each create one record matching `diagrams/sequence.puml`.
- [X] T073 Fix issues found during manual verification (`docs/manual-verification.md` issue log #1-#5): serve project static files via `STATICFILES_DIRS` in `smart_quiz/settings.py` (the polling script returned 404, so no page synchronized in a browser); sign out with a POST form; add Teacher navigation to activities and an activity-creation link from the Guided Notes mapping page that prefills the import ID and lists prompts in answer order; toggle the Student list's answer/results links from polled state; and return browser submissions to the answer page with a message while JSON clients keep the `contracts/http.md` responses. Tests in `tests/integration/test_static_files.py` and `tests/integration/test_manual_review_fixes.py`; `uv run python manage.py test` ran 76 tests, all passing; fixes re-verified manually.
- [X] T074 [US2] Replace local `.xlsx` upload/copy export with direct Google Sheets access per the TA clarification (decision log D-017–D-020): OAuth 2.0 web server flow with PKCE in `apps/guided_notes/google_auth.py` (credentials only in the Teacher's session, client secret path from `GOOGLE_OAUTH_CLIENT_SECRETS_FILE`); Drive API v3 spreadsheet listing (read-only metadata scope, so the Teacher picks a spreadsheet instead of pasting a link; granted scopes verified after sign-in) and Sheets API v4 read/write in `apps/guided_notes/google_sheets.py`, rebuilding values and merges for the unchanged `layout_parser.py`; import the chosen spreadsheet and write winning answers into the original spreadsheet's blank answer cells in `apps/guided_notes/services.py` and `views.py`, re-reading first and writing nothing if the layout changed or a target is not blank; remove `importer.py`, `exporter.py`, and the copy-export tests. Tests: `tests/guided_notes/test_google_sheets.py`, `tests/guided_notes/test_import_views.py`, and `tests/guided_notes/test_layout_variants.py` (round trip through `tests/guided_notes/sheets_fakes.py`); `uv run python manage.py test` ran 107 tests, all passing on 2026-11-23. Spec, plan, research, contracts, decision log, common requirements, diagrams, and README updated. Pending: manual verification against a real Google account (`docs/manual-verification.md` section 六) and confirming the change with the OpenSpec group. Superseded by T080 on 2026-11-26 (link import with a service account replaced OAuth sign-in and the Drive list); the Sheets read/write, layout re-check, and removal of `importer.py`/`exporter.py` from this task remain in place.
- [X] T075 Redesign the user interface in Traditional Chinese: shared layout `templates/base.html` with role-based navigation, team display, and POST sign-out; one stylesheet `static/css/app.css` (no external framework or fonts); every Teacher and Student page, form, message, and error rewritten in Traditional Chinese, with `LANGUAGE_CODE = "zh-hant"` for Django's own messages and admin; activity states shown as colored badges (`apps/activities/templatetags/quiz_ui.py`, no model change or migration); large question text and buttons on the Student answer page and Teacher monitor; monitor shows a live tile per team (waiting / correct / incorrect with server receipt time); confirmation before ending an activity; collapsible activity-creation form; friendly `templates/403.html`; teams listed in creation order. Verified 2026-11-23: `uv run python manage.py test` ran 111 tests, all passing, and every page was rendered in headless Chrome at desktop and mobile widths against a separate seeded database.
- [X] T069 Reconcile `specs/001-smart-quiz-classroom/spec.md` FR-005/FR-022 and `docs/common-requirements.md` with the confirmed Teacher-assigned globally stable Team membership and direct Question-to-Activity relationship; acceptance: the specification distinguishes unresolved activity joining from confirmed Team assignment and no longer marks the approved relationship as undecided (FR-005, FR-022; partial). Done 2026-11-26: FR-022 now states the direct Question-to-Activity foreign key, FR-005 the Teacher-assigned Team, and `docs/common-requirements.md` no longer lists them as open.
- [X] T076 [US3] Open every answer unit at once and support group questions (decision log D-021–D-023): remove `Activity.current_question` and Teacher-driven advancement (migration `apps/activities/migrations/0004_remove_current_question.py`); add answer units (`AnswerUnit`, `Activity.answer_units()` in `apps/activities/models.py`) where a group is all sub-items sharing one number; `submit_unit` in `apps/submissions/services.py` accepts a whole unit with one receipt time and rejects incomplete groups; `recompute_unit_scores` in `apps/scoring/services.py` ranks only fully correct submissions so a faster wrong answer passes the point to the fastest correct team; per-unit results, per-team point totals (speed and correctness kept separate) and per-unit export in `apps/results/services.py` and `apps/guided_notes/views.py`; Student answer sheet with every blank and per-unit submit without reload (`templates/student/activities/answer.html`, `static/js/answer-sheet.js`); Teacher monitor as a unit × team grid with the current scorer (`templates/teacher/activities/monitor.html`, `static/js/activity-polling.js`); diagrams, HTTP contract, spec FR-005/006/008/010/023, and README updated. Tests: `tests/integration/submissions/test_answer_units.py` (new) plus updated activity, operation-log, and manual-review tests; `uv run python manage.py test` ran 114 tests, all passing on 2026-11-24. A headless-Chrome run against a separate seeded database checked the student sheet, teammate sync, the monitor, ending, and results. Confirmed with the OpenSpec group and manually reviewed with real Google Sheets on 2026-11-26.
- [X] T077 Load local settings from an untracked `.env` file (decision log D-024): `smart_quiz/env.py` parses simple `KEY=VALUE` lines and is called at the top of `smart_quiz/settings.py`; values already in the environment win and empty values are ignored; `.env.example` and README setup updated. Tests: `tests/unit/config/test_env_file.py`; `uv run python manage.py test` ran 117 tests, all passing on 2026-11-25.
- [X] T078 [US4] (Reverted by T079 on 2026-11-26.) Replace separate speed/correctness scoring and 3/2/1 rank points with a single per-unit winner (decision log D-025): `Score` keeps `rank` (order among correct submissions) and `points` (1 for rank 1, else 0) via migration `apps/scoring/migrations/0002_single_winner_score.py` (existing rows converted); `apps/scoring/services.py`, `apps/results/services.py` (per-team totals = units won), `apps/activities/views.py`, `apps/guided_notes/views.py`, `static/js/activity-polling.js`, results templates and `templates/includes/team_totals.html` updated; spec FR-013/014/015, SC-006, data model, plan, common requirements, diagrams, and README updated. Tests: `tests/integration/submissions/test_submission_scoring.py` and `test_answer_units.py`; `uv run python manage.py test` ran 117 tests, all passing on 2026-11-25. Migration also checked on a copy of the local database. Pending: confirm with the OpenSpec group.
- [X] T079 [US4] (Superseded by T080 on 2026-11-26.) Revert T078 (decision log D-026): restore separate speed and correctness scores with 3/2/1 rank points. Migration `apps/scoring/migrations/0003_restore_speed_and_correctness.py` renames `rank`/`points` back to `speed_rank`/`speed_points`, re-adds `correctness_rank`/`correctness_points`, and rebuilds every row's points (reversible); `apps/scoring/services.py`, `apps/results/services.py`, `apps/activities/views.py`, `apps/guided_notes/views.py`, `static/js/activity-polling.js`, results templates, `templates/includes/team_totals.html`, spec, data model, plan, common requirements, diagrams, and README restored. All answer units stay open at once and group questions are unchanged. Tests: `uv run python manage.py test` ran 117 tests, all passing on 2026-11-26; the migration was applied and reversed on a copy of the local database.
- [X] T080 [US2][US4] Link-based Google Sheets import with a service account, combined 3/2/1 scoring, and export of the fastest answers (decision log D-027–D-029): replace OAuth sign-in and the Drive spreadsheet list with a pasted link and a server-side service account (`apps/guided_notes/google_auth.py`, `GOOGLE_SERVICE_ACCOUNT_FILE`; `google-auth-oauthlib` removed; connect/callback/disconnect routes removed; view-only links refused at import); `Score` keeps `rank` and combined `points` (3/2/1 for correct ranks 1-3, ties share a rank and skip the next) via migration `apps/scoring/migrations/0004_combined_score.py` (reversible); export writes each unit's fastest answers regardless of correctness (`fastest_row` in `apps/results/services.py`, `fastest_answers` in `apps/guided_notes/views.py`), and the Teacher results page names that team; spec FR-002/013/014/015/017/025 and SC-006/007/008, data model, plan, contracts, research, common requirements, diagrams, README, `.env.example`, and the manual verification checklist (section 六) updated. Tests: `tests/guided_notes/test_import_views.py` (rewritten), `tests/guided_notes/test_google_sheets.py`, `tests/integration/submissions/test_submission_scoring.py`, and `test_answer_units.py`; `uv run python manage.py test` ran 113 tests, all passing on 2026-11-26; the migration was applied and reversed on a copy of the local database, and a service account client was built and signed with a generated key. Manual verification with a real service account completed (`docs/manual-verification.md` section 六) and the changes confirmed with the OpenSpec group on 2026-11-26.
