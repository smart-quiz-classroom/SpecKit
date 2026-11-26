# Feature Specification: Smart Quiz Classroom MVP

**Feature Branch**: `[001-smart-quiz-classroom]`
**Created**: 2026-11-20
**Status**: Implemented (2026-11-26). Decisions are recorded in `docs/decision-log.md`; the few items still open are listed under Unresolved Decisions.
**Input**: User description: Create the first working local classroom quiz and buzzer system for teacher-managed, group-based activities, with Guided Notes import/export, synchronized submissions, and results.

## Clarifications

### Session 2026-11-20

- Q: How does the system obtain correct reference answers without teacher confirmation? → A: The Teacher enters the answer key during activity preparation; the system evaluates submissions automatically.
- Q: How are speed and correctness scores calculated? → A (updated 2026-11-26): One combined score per answer unit (D-028): only correct submissions are ranked by server receipt time, and ranks 1, 2 and 3 earn 3, 2 and 1 points; everyone else earns 0. Same-millisecond correct submissions share a rank and the next rank is skipped: two teams tied for first both earn 3 and the next team is third (1 point); two teams tied for third both earn 1. The earlier separate speed and correctness scores (D-001/D-002) and the single-winner rule (D-025) are superseded.
- Q: Do incorrect answers participate in speed ranking? → A: No. Only correct submissions participate in speed ranking; incorrect answers receive no speed rank or speed points.
- Q: What timestamp precision defines simultaneous submissions? → A: Submissions with the same server-side receipt timestamp at millisecond precision are simultaneous.
- Q: How should Activity and Team data be represented while preserving the initial seven table categories? → A: Preserve all seven categories and add Activity and Team categories; explicitly model team membership as a relationship or separate table as needed.
**Deferred**: Items still open are listed in the Unresolved Decisions section; behavior decided during implementation is recorded in Session 2026-11-26 below.

### Additional Confirmed Decisions (2026-11-20)

- Teachers create accounts and assign Students to teams; each Student belongs to exactly one globally stable Team.
- Feature 001 uses a separate AccountPermission role record and TeamMembership entity; Django auth/session support tables are permitted. Activity has many Questions through a direct Question-to-Activity relationship.

- A valid answer is a team's first non-duplicate submission received while the quiz and question are open that matches the Teacher-entered answer key.
- Simultaneous correct speed-ranked submissions at the same server millisecond share rank and skip the next rank; the 1, 1, 3 example receives 3, 3, 1 points.
- ~~Guided Notes input is an uploaded local `.xlsx` workbook exported from Google Sheets; export creates a new copy and leaves the uploaded source unchanged.~~ Superseded on 2026-11-23; see the session below.

### Session 2026-11-23 (TA clarification on Google Sheets)

The TA clarified that "Guided Notes are stored as Google Sheets" means the system must read and write the Teacher's online Google Sheets directly, not download them as `.xlsx` files and process them offline.

- Q: How does the system access the Teacher's Google Sheets? → A (updated 2026-11-26, D-027): The Teacher pastes the spreadsheet link and does not sign in to Google. The spreadsheet's general access is set to "Anyone with the link: Editor" (or it is shared with the service account). The server reads and writes it with a service account whose key file stays outside the repository and is referenced by `GOOGLE_SERVICE_ACCOUNT_FILE`.
- Q: Which answers are exported, and where? → A (updated 2026-11-26, D-029): For each answer unit, the answers of the team that submitted first, whether correct or not (a group writes all of that team's sub-answers), are written directly into the blank answer cells of the original imported spreadsheet. No copy is created.
- Q: How does the Teacher choose which spreadsheet to import? → A (updated 2026-11-26, D-027): By pasting its Google Sheets link. The Drive spreadsheet list and Google sign-in (D-020, D-018) are removed.
- Q: Is local `.xlsx` upload kept? → A: No. Local `.xlsx` upload and `.xlsx` export are removed. The supplied `.xlsx` samples remain in the repository only as offline test fixtures that represent the two Google Sheets templates.

### Session 2026-11-26 (behavior settled during implementation, D-030–D-033)

- Q: How is a submission compared with the answer key? → A: Exact string match after trimming leading and trailing whitespace; letter case, inner spaces, and punctuation must match. Accepted variants are not supported (D-030).
- Q: What are the activity states? → A: `preparing` → `started` → `ended`, one way only, controlled by the owning Teacher. Every change increments `state_version`, which clients poll (D-021, D-031).
- Q: What happens to a submission that arrives when the Teacher ends the activity? → A: The server checks the activity state when it receives the submission; a submission received after the state is `ended` is rejected and logged as `answer_rejected` (D-031).
- Q: How do clients synchronize and recover after a disconnect? → A: Short polling of the state endpoint (Teacher monitor and Student activity list every 500 ms, Student answer sheet every 1 s). A reconnected or reloaded page reads the current state from the server, so no separate recovery step is needed (D-032).
- Q: Where do clients run? → A: On the same local machine as the Django server; a LAN or public server is not required by the assignment (D-032).
- Q: Can a Teacher create other Teacher accounts? → A: No. The Teacher account is created with `createsuperuser`; Teachers create Student accounts and Teams (D-033).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Run a synchronized group quiz (Priority: P1)

A Teacher imports Guided Notes, creates and manages a quiz activity, and starts it. Students join as groups, see every blank of the activity at once, and submit one answer per group for each answer unit (a single question or a whole group question). All participants receive synchronized activity states. A Teacher can end the activity and view results.
**Why this priority**: This is the central classroom activity that replaces manual buzzer play.
**Independent Test**: Run one activity with a Teacher and at least two student groups. Verify preparing/started/ended states with every answer unit open while started, one submission per group per answer unit, authoritative submission timestamps, hidden peer submissions before the end, and post-end results.
**Acceptance Scenarios**:
1. **Given** a Teacher has prepared an activity and entered its answer key, **When** the Teacher starts it, **Then** the activity state is synchronized for all users and every answer unit becomes available to Students at once.
2. **Given** a question is active, **When** a group submits an answer, **Then** the system records the group's answer and its server-side receipt timestamp.
3. **Given** a group has submitted for a question, **When** that group attempts another submission for the same question, **Then** the system does not accept a second submission.
4. **Given** an activity has not ended, **When** a Student views the activity, **Then** that Student cannot see other groups' submissions.
5. **Given** a Teacher ends an activity, **When** participants view results, **Then** Students can view results and rankings, and the Teacher can monitor submissions and results.

---

### User Story 2 - Import and export Guided Notes (Priority: P1)

A Teacher pastes the link of a Guided Notes spreadsheet that anyone with the link may edit, prepares an activity from either supplied layout, and after the activity writes each unit's fastest group answer (correct or not) into the corresponding blank answer cells of that same spreadsheet.
**Why this priority**: Guided Notes are the question source and the required destination for the exported answers.
**Independent Test**: Import each supplied template from Google Sheets, compare the imported question count with the source, complete an activity, export the fastest answers, and reopen the spreadsheet to confirm that only the intended blank answer cells changed.
**Acceptance Scenarios**:
1. **Given** a Teacher imports the supplied single-question template, **When** the import completes, **Then** the imported question count matches the question entries in that source.
2. **Given** a Teacher imports the supplied group-question plus single-question template, **When** the import completes, **Then** all six populated prompt regions across its four numbered sections are retained with their section numbers and sub-item markers.
3. **Given** an activity has submitted group answers, **When** a Teacher exports them, **Then** grouped sub-item answers are written into their adjacent blank answer cells and single-prompt answers into their blank merged answer areas, while preserving markers and worksheet structure.
4. **Given** a Guided Notes layout has changed, **When** it is imported, **Then** the system does not depend on fixed cell coordinates to identify question and answer areas.

---

### User Story 3 - Monitor submissions and review results (Priority: P2)

A Teacher monitors group submissions while an activity is active, then reviews per-question correctness, ranks, and points after ending the activity.
**Why this priority**: Teachers need visibility during play and a clear account of the outcome after play.
**Independent Test**: Run an activity with multiple groups and questions. Verify that the Teacher can monitor submissions while Students cannot see peer submissions, and that results are evaluated per question after the activity ends.
**Acceptance Scenarios**:
1. **Given** an activity is active, **When** groups submit answers, **Then** the Teacher can monitor those submissions.
2. **Given** an activity has ended, **When** the Teacher views results, **Then** results show, for each question, every team's correctness, rank, and points, and each team's total.
3. **Given** multiple correct valid answers have the same millisecond receipt timestamp, **When** the system determines their speed ranking, **Then** they share rank 1, the next rank is skipped, and ranks 1, 1, 3 receive 3, 3, 1 points.

---

### Edge Cases

- A group attempts a duplicate submission for the same question.
- Multiple correct submissions have the same server-side receipt timestamp at millisecond precision.
- A submission is received at the same time the Teacher ends the activity.
- Users have different views of the activity state (for example after a reload or lost connection); every client re-reads the state from the server.
- A group submits an incorrect answer; it is evaluated for correctness but does not participate in speed ranking.
- A submission differs from the Teacher-entered answer key only in leading or trailing whitespace; it is treated as correct (D-030).
- A Guided Notes file has a different layout, missing expected content, or a different number of populated question entries.
- The group-and-single template contains two numbered sections with paired prompt regions and full-width sub-item markers, plus two single-prompt sections.
- An exported answer's corresponding target cell is already nonblank or the merged answer region differs from the supplied sample.
- A Student attempts to view another group's submission before the activity ends.
- The service account is not configured or its key is invalid, or the pasted link is not a Google Sheets link.
- The linked spreadsheet does not exist, is not shared by link, is shared view-only, or the Google Sheets or Drive API is not enabled.
- The spreadsheet layout is changed in Google Sheets after import (for example, rows inserted above the table), so stored answer targets would point at the wrong cells.
- Answers are exported a second time, or a Teacher typed into an answer cell after import.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST provide Teacher and Student roles.
- **FR-002**: The system MUST allow a Teacher to import Guided Notes directly from an online Google Sheets spreadsheet by pasting its link, through the Google Sheets API, based on the supplied single-question and group-question plus single-question templates. The Teacher does not sign in to Google. Local `.xlsx` upload is not supported.
- **FR-003**: The system MUST retain all populated prompt regions and keep the imported question count consistent with the source's logical question units. It MAY omit question text; importing question text is not mandatory. For the group-and-single sample, the source has six prompt regions across four numbered sections, played as four answer units (D-022).
- **FR-004**: The system MUST allow a Teacher to create and manage quiz activities, start them, and end them.
- **FR-005**: The system MUST allow Students to take part in an activity as their Teacher-assigned team. When the Teacher starts the activity, every answer unit MUST be shown to Students at once as fillable blanks, and Students MAY answer the units in any order until the Teacher ends the activity (D-021).
- **FR-006**: The system MUST accept one submission per team per answer unit. An answer unit is a single question, or all sub-items of one numbered group question (題組). A team cannot resubmit a unit, including after an incorrect first answer or a client retry after the server accepted it (D-022).
- **FR-007**: For each accepted answer, the system MUST record the server-side receipt timestamp at millisecond precision. The server-side receipt time is authoritative.
- **FR-008**: The system MUST process, evaluate, and rank each answer unit separately. The unit's scoring team is the fastest team among those whose submission is correct; when a faster submission is wrong, the fastest correct submission scores instead (D-023).
- **FR-009**: The Teacher MUST enter an expected answer for each question during preparation and before the activity starts. Correctness MUST be checked automatically per question against that answer; per-answer Teacher confirmation is not required. A valid answer for fastest-answer selection is the team's first non-duplicate submission received while the quiz and question are open that matches the Teacher-entered answer key. Only valid answers participate in speed ranking. Comparison trims leading and trailing whitespace and otherwise requires an exact match; accepted variants are not supported (D-030).
- **FR-010**: The system MUST synchronize the activity state for all users in an activity, and MUST show every member of a team which answer units their team has already submitted.
- **FR-011**: Before an activity ends, the system MUST prevent Students from viewing other groups' submissions. A Teacher MUST be able to monitor submissions during the activity.
- **FR-012**: After an activity ends, Students MUST be able to view results. Teachers MUST be able to view results and rankings.
- **FR-013**: For each answer unit, the system MUST calculate and store each team's rank among correct submissions and its points.
- **FR-014**: One combined score per answer unit (D-028): only correct submissions are ranked by server receipt time, and ranks 1, 2 and 3 earn 3, 2 and 1 points; everyone else earns 0. Same-millisecond correct submissions share a rank and the next rank is skipped: two teams tied for first both earn 3 and the next team is third (1 point); two teams tied for third both earn 1.
- **FR-015**: Correct valid submissions with the same server receipt millisecond MUST share the same rank and the next rank MUST be skipped. Ranks 1, 1, 3 earn 3, 3, 1 points; ranks 1, 2, 3, 3 earn 3, 2, 1, 1 points.
- **FR-016**: The system MUST check correctness separately for each question. Teacher confirmation of answer correctness is not required.
- **FR-017**: For each answer unit, the system MUST export the answers of the team that submitted first, whether correct or not (D-029); a group exports all of that team's sub-answers. For the supplied single-question layout, each answer goes into its blank merged answer area. For the group-and-single layout, a sub-item answer goes into the blank cell adjacent to its existing `（1）` or `（2）`, and a single prompt into its blank merged answer area. Answers are written directly into the original Google Sheets spreadsheet through the Google Sheets API, as plain text that is never evaluated as a formula.
- **FR-018**: The system MUST identify question and answer areas from worksheet labels, merged-range relationships, section numbers, sub-item markers, and their relative positions; it MUST NOT rely on fixed cell coordinates.
- **FR-019**: The system MUST preserve the seven initially agreed logical table categories: `Account`, `Score`, `AnswerTime`, `Question`, `Answer`, `AccountPermission`, and `OperationLog`.
- **FR-020**: The system MUST add logical `Activity` and `Team` categories to represent activity management and group participation while preserving the initial seven categories.
- **FR-021**: The system MUST explicitly model the relationship between accounts and teams. Each Student MUST belong to exactly one globally stable Team. A separate `TeamMembership` entity MUST represent this relationship; Teachers assign Students to teams.
- **FR-022**: The data model MUST represent the relationship between activities and their questions. Each `Question` belongs to one `Activity` through a direct foreign key; no separate association table is used (D-013).
- **FR-023**: The system MUST retain every populated prompt region in the supplied Guided Notes and preserve its displayed section number and optional sub-item marker. Sub-items that share one displayed number form one group answer unit: they MUST be submitted together with every blank filled, share one receipt time, and count as correct only when every sub-item is correct (D-022).
- **FR-024**: When exporting, the system MUST change only the corresponding blank answer cells of the original spreadsheet; worksheet names, Unicode text, existing values and markers, merged ranges, formatting, row heights, column widths, and spacer rows MUST remain unchanged. Before writing, the system MUST read the spreadsheet again and write nothing if its layout no longer matches the import or if any answer cell is no longer blank.
- **FR-025**: The system MUST access Google Sheets with a server-side service account (D-027). The service account key MUST NOT be stored in source code, documentation, or the repository and MUST NOT be sent to the browser; its path is configured by `GOOGLE_SERVICE_ACCOUNT_FILE`. The requested scopes MUST be limited to editing spreadsheets and read-only Drive file metadata (used to refuse a view-only link before an activity is played). Teachers do not sign in to Google, and Students never access Google Sheets.

### Guided Notes Sample Inspection

The two templates are provided as Google Sheets. The repository contains offline `.xlsx` copies of them, used only as test fixtures:
- `samples/guided-notes/single-question.xlsx`
- `samples/guided-notes/group-and-single.xlsx`
Inspection findings relevant to the specification:
- Each workbook contains one worksheet named `學習單`. The title and question content are Chinese; import/export MUST preserve Unicode text.
- Both worksheets have a title merged across the table width, followed by headers `題號` (question number), `題目` (question), and `作答` (answer/response). The question text occupies merged regions; layouts also contain deliberately spaced rows and varied row heights. The samples contain no formulas, images, hidden rows, or hidden columns.
- In `single-question.xlsx`, six numbered entries appear in column B. For each populated question row, the prompt area is merged across columns C:F and its blank answer area is merged across G:H. Blank spacer rows separate the entries.
- In `group-and-single.xlsx`, four displayed numbered sections appear in column B, but there are six populated prompt regions. The first two section numbers are vertically merged across two prompt rows each; each prompt area is merged across C:F. In those paired rows, column G contains the full-width sub-item marker `（1）` or `（2）`, and the adjacent column H cell is blank for the answer. The other two numbered sections each have one prompt and a blank G:H merged answer area.
- Example coordinates from these workbooks are recorded to describe the supplied files, not as fixed parser rules: both titles are merged B2:H2; headers are on row 4; prompts begin below the header. The importer MUST discover equivalent structure through labels, merges, and relative relationships rather than requiring these addresses.
- A displayed section number alone is not a unique identifier for every populated prompt region in the group-and-single template. Retain the section number and its sub-item marker where present; do not overwrite the marker when exporting an answer.
- For the supplied layouts, an exported answer MUST be written into the corresponding blank answer cell: the separate blank cell adjacent to a `（1）`/`（2）` marker for a grouped sub-item, or the blank merged answer area for a single prompt. Export MUST preserve the worksheet name, text, markers, merged ranges, styles, row heights, column widths, and spacer rows; only the intended blank answer cells in the spreadsheet may change.
- The MVP reads the Google Sheets spreadsheet's cell values and merged ranges through the Google Sheets API and applies the same structural analysis; it writes answers back to the same spreadsheet.
- The group-and-single sample contains six populated prompt regions in four numbered sections. Sub-items that share one displayed number form one group answer unit (D-022), so this sample is played as four answer units: two groups of two blanks and two single questions.
- For import/export analysis, distinguish a **numbered section** (the displayed question number), a **prompt region** (one populated question-text region, optionally accompanied by a sub-item marker), and an **answer target** (the blank cell or merged range associated with that prompt). These are source-layout concepts and do not by themselves add database tables.

### Initial Data Categories and Approved Feature 001 Structure

The seven team-confirmed logical categories MUST be preserved: `Account`, `Score`, `AnswerTime`, `Question`, `Answer`, `AccountPermission`, and `OperationLog`. `Activity` and `Team` are confirmed additions. For Feature 001, the team approved a separate `AccountPermission` role record, a separate `TeamMembership` entity, and Django authentication/session support tables. Each Student belongs to exactly one globally stable Team; Teachers create accounts and assign Students to teams. `Question` belongs to one `Activity` through a direct relationship; a separate activity-question join entity is not planned. Detailed fields for later features remain governed by their implementation decisions.

### Key Entities

- **Account**: Custom Django-authenticated identity for Teacher or Student.
- **AccountPermission**: Separate Teacher/Student role record for an Account.
- **Activity**: Teacher-owned quiz activity with states `preparing`, `started`, and `ended` and a `state_version` for polling (D-031).
- **Team**: Stable group identity.
- **TeamMembership**: One Student-to-Team membership, globally stable across activities.
- **Question**: Belongs to one Activity and holds its displayed number, optional sub-item, prompt, and Teacher-entered answer key.
- **Answer**: A Team's response to a Question, unique per Team/Question.
- **AnswerTime**: Separate server receipt timestamp associated one-to-one with Answer.
- **Score**: Rank among correct submissions and combined points (3 / 2 / 1 for ranks 1 / 2 / 3, otherwise 0) associated with Answer.
- **OperationLog**: Record of an operation, its actor, activity, time, and JSON details. Logged operations: team and Student setup, Guided Notes import and export (including failures), activity creation, start and end, and accepted or rejected answers.

### Unresolved Decisions

- Retention of activity data and operation logs is not specified; data stays in the local SQLite database until removed by hand.
- No numeric target for concurrent devices or synchronization delay is specified; the polling intervals in D-032 were checked in manual classroom simulation only.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Both supplied workbooks retain all six populated prompt regions; the single-question template has six numbered entries, while the group-and-single template has six prompts across four numbered sections. The group-and-single template is played as four answer units (D-022).
- **SC-002**: In every tested question, a group has at most one accepted submission; each accepted submission has one recorded server-side receipt timestamp.
- **SC-003**: In every tested activity state transition, all participating users are shown the same activity state, and every Student sees all answer units while the activity is started.
- **SC-004**: In every pre-end visibility scenario, no Student can view another group's submission, while the Teacher can monitor submissions.
- **SC-005**: For each question, correctness is evaluated against the Teacher-entered answer key, and only correct submissions participate in speed ranking.
- **SC-006**: For each answer unit, correct teams ranked 1 / 2 / 3 earn 3 / 2 / 1 points and every other team 0, including the tie cases in FR-015; per-team totals are reproducible from recorded submissions.
- **SC-007**: Exported answers occupy the adjacent blank cell for each marked grouped sub-item or the blank merged answer area for each single prompt. No other cell of the spreadsheet changes; worksheet name, text, markers, merges, formatting, row/column dimensions, and spacer rows are preserved.
- **SC-008**: A Teacher can complete the MVP flow of importing notes, preparing and running an activity, monitoring submissions, ending the activity, reviewing results, and exporting the fastest answers without using a manual buzzer.

## Assumptions

- The two supplied Google Sheets templates are the concrete examples of the Guided Notes layouts; Teachers keep their Guided Notes in Google Sheets and can set a spreadsheet's general access to "Anyone with the link: Editor" (or share it with the service account).
- Displayed section numbers identify single-prompt sections. In the group-and-single sample, a section number together with its `（1）`/`（2）` sub-item marker distinguishes the two prompt regions; the sub-items of one number form one group answer unit (D-022).
- The application runs locally, but Guided Notes import and export need internet access to reach the Google Sheets and Drive APIs. Running an activity does not.
- Answer matching (D-030), ranking and ties (D-028), and the schema (D-013) follow the decisions recorded above; a team's activity total is the sum of its points over all answer units.
- Analytics and unrelated optional features are outside MVP scope.

## Scope Boundary

The MVP covers Teacher and Student roles, group-based quiz activities, synchronized activity states, per-question submissions and evaluation, teacher monitoring, post-activity results and rankings, and Guided Notes import from, and export of the fastest answers back into, the Teacher's Google Sheets for the two supplied layouts. Optional analytics and unrelated functionality are excluded. All five features are implemented; the remaining open items are listed under Unresolved Decisions.
