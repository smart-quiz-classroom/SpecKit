# Feature Specification: Smart Quiz Classroom MVP

**Feature Branch**: `[001-smart-quiz-classroom]`
**Created**: 2026-11-20
**Status**: Draft; clarified decisions recorded, with remaining decisions deferred.
**Input**: User description: Create the first working local classroom quiz and buzzer system for teacher-managed, group-based activities, with Guided Notes import/export, synchronized submissions, and results.

## Clarifications

### Session 2026-11-20

- Q: How does the system obtain correct reference answers without teacher confirmation? → A: The Teacher enters the answer key during activity preparation; the system evaluates submissions automatically.
- Q: How are speed and correctness scores calculated separately? → A: Apply 3, 2, and 1 rank points separately to both the speed ranking and the correctness ranking for each question. (A single-winner rule, D-025, was tried on 2026-11-25 and reverted by D-026 on 2026-11-26.)
- Q: Do incorrect answers participate in speed ranking? → A: No. Only correct submissions participate in speed ranking; incorrect answers receive no speed rank or speed points.
- Q: What timestamp precision defines simultaneous submissions? → A: Submissions with the same server-side receipt timestamp at millisecond precision are simultaneous.
- Q: How should Activity and Team data be represented while preserving the initial seven table categories? → A: Preserve all seven categories and add Activity and Team categories; explicitly model team membership as a relationship or separate table as needed.
**Deferred**: Remaining decisions are listed in the Unresolved Decisions section. They were not inferred or approved.

### Additional Confirmed Decisions (2026-11-20)

- Teachers create accounts and assign Students to teams; each Student belongs to exactly one globally stable Team.
- Feature 001 uses a separate AccountPermission role record and TeamMembership entity; Django auth/session support tables are permitted. Activity has many Questions through a direct Question-to-Activity relationship.

- A valid answer is a team's first non-duplicate submission received while the quiz and question are open that matches the Teacher-entered answer key.
- Simultaneous correct speed-ranked submissions at the same server millisecond share rank and skip the next rank; the 1, 1, 3 example receives 3, 3, 1 points.
- ~~Guided Notes input is an uploaded local `.xlsx` workbook exported from Google Sheets; export creates a new copy and leaves the uploaded source unchanged.~~ Superseded on 2026-11-23; see the session below.

### Session 2026-11-23 (TA clarification on Google Sheets)

The TA clarified that "Guided Notes are stored as Google Sheets" means the system must read and write the Teacher's online Google Sheets directly, not download them as `.xlsx` files and process them offline.

- Q: How does the system access the Teacher's Google Sheets? → A: The Teacher signs in with their own Google account through OAuth 2.0 and grants the Google Sheets scope. Credentials stay in the Teacher's server-side session and are discarded on sign out or disconnect; the OAuth client secret file is kept outside the repository and referenced by an environment variable.
- Q: Where are winning answers exported? → A: Directly into the blank answer cells of the same (original) Google Sheets spreadsheet that was imported. No copy is created.
- Q: How does the Teacher choose which spreadsheet to import? → A: After connecting, the system lists the spreadsheets in the Teacher's Google Drive (including ones shared with them), newest first and searchable by name, and the Teacher picks one; no link needs to be pasted. This uses the read-only Drive metadata scope, which cannot read file contents or change files.
- Q: Is local `.xlsx` upload kept? → A: No. Local `.xlsx` upload and `.xlsx` export are removed. The supplied `.xlsx` samples remain in the repository only as offline test fixtures that represent the two Google Sheets templates.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Run a synchronized group quiz (Priority: P1)

A Teacher imports Guided Notes, creates and manages a quiz activity, and starts it. Students join as groups, see every blank of the activity at once, and submit one answer per group for each answer unit (a single question or a whole group question). All participants receive synchronized activity states. A Teacher can end the activity and view results.
**Why this priority**: This is the central classroom activity that replaces manual buzzer play.
**Independent Test**: Run one activity with a Teacher and at least two student groups. Verify start/current-question/end states, one submission per group per question, authoritative submission timestamps, hidden peer submissions before the end, and post-end results.
**Acceptance Scenarios**:
1. **Given** a Teacher has prepared an activity and entered its answer key, **When** the Teacher starts it, **Then** the activity state is synchronized for all users and every answer unit becomes available to Students at once.
2. **Given** a question is active, **When** a group submits an answer, **Then** the system records the group's answer and its server-side receipt timestamp.
3. **Given** a group has submitted for a question, **When** that group attempts another submission for the same question, **Then** the system does not accept a second submission.
4. **Given** an activity has not ended, **When** a Student views the activity, **Then** that Student cannot see other groups' submissions.
5. **Given** a Teacher ends an activity, **When** participants view results, **Then** Students can view results and rankings, and the Teacher can monitor submissions and results.

---

### User Story 2 - Import and export Guided Notes (Priority: P1)

A Teacher connects their Google account, chooses a Guided Notes spreadsheet from the list of spreadsheets in their Google Drive, prepares an activity from either supplied layout, and after the activity writes the winning group answers into the corresponding blank answer cells of that same spreadsheet.
**Why this priority**: Guided Notes are the question source and the required destination for winning answers.
**Independent Test**: Import each supplied template from Google Sheets, compare the imported question count with the source, complete an activity, export winning answers, and reopen the spreadsheet to confirm that only the intended blank answer cells changed.
**Acceptance Scenarios**:
1. **Given** a Teacher imports the supplied single-question template, **When** the import completes, **Then** the imported question count matches the question entries in that source.
2. **Given** a Teacher imports the supplied group-question plus single-question template, **When** the import completes, **Then** all six populated prompt regions across its four numbered sections are retained with their section numbers and sub-item markers.
3. **Given** an activity has winning group answers, **When** a Teacher exports them, **Then** grouped sub-item answers are written into their adjacent blank answer cells and single-prompt answers into their blank merged answer areas, while preserving markers and worksheet structure.
4. **Given** a Guided Notes layout has changed, **When** it is imported, **Then** the system does not depend on fixed cell coordinates to identify question and answer areas.

---

### User Story 3 - Monitor submissions and review results (Priority: P2)

A Teacher monitors group submissions while an activity is active, then reviews per-question correctness, speed and correctness scores, and rankings after ending the activity.
**Why this priority**: Teachers need visibility during play and a clear account of the outcome after play.
**Independent Test**: Run an activity with multiple groups and questions. Verify that the Teacher can monitor submissions while Students cannot see peer submissions, and that results are evaluated per question after the activity ends.
**Acceptance Scenarios**:
1. **Given** an activity is active, **When** groups submit answers, **Then** the Teacher can monitor those submissions.
2. **Given** an activity has ended, **When** the Teacher views results, **Then** results show separate speed and correctness rankings and score totals for each question.
3. **Given** multiple correct valid answers have the same millisecond receipt timestamp, **When** the system determines their speed ranking, **Then** they share rank 1, the next rank is skipped, and ranks 1, 1, 3 receive 3, 3, 1 points.

---

### Edge Cases

- A group attempts a duplicate submission for the same question.
- Multiple correct submissions have the same server-side receipt timestamp at millisecond precision.
- A submission is received at the same time the Teacher ends the activity.
- Users have different views of the activity state or current question.
- A group submits an incorrect answer; it is evaluated for correctness but does not participate in speed ranking.
- A submission cannot be compared to the Teacher-entered answer key under the eventual answer-matching rules; answer normalization and accepted variants remain unresolved.
- A Guided Notes file has a different layout, missing expected content, or a different number of populated question entries.
- The group-and-single template contains two numbered sections with paired prompt regions and full-width sub-item markers, plus two single-prompt sections.
- A winning answer's corresponding target cell is already nonblank or the merged answer region differs from the supplied sample.
- A Student attempts to view another group's submission before the activity ends.
- The Teacher has not connected a Google account, the authorization has expired or been revoked, or the account cannot edit the spreadsheet.
- The Teacher's Google Drive has no spreadsheets, a search matches none, the chosen spreadsheet was deleted, or the Google Drive API is not enabled.
- The Teacher unticks one of the requested permissions on Google's consent screen, or connected before a permission was added.
- The spreadsheet layout is changed in Google Sheets after import (for example, rows inserted above the table), so stored answer targets would point at the wrong cells.
- Answers are exported a second time, or a Teacher typed into an answer cell after import.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST provide Teacher and Student roles.
- **FR-002**: The system MUST allow a Teacher to import Guided Notes directly from an online Google Sheets spreadsheet in their own Google account, chosen from a list of the spreadsheets in their Google Drive (no link needs to be pasted), through the Google Sheets API, based on the supplied single-question and group-question plus single-question templates. Local `.xlsx` upload is not supported.
- **FR-003**: The system MUST retain all populated prompt regions and keep the imported question count consistent with the source's logical question units. It MAY omit question text; importing question text is not mandatory. For the group-and-single sample, the source has six prompt regions across four numbered sections; how those units become quiz questions remains deferred.
- **FR-004**: The system MUST allow a Teacher to create and manage quiz activities, start them, and end them.
- **FR-005**: The system MUST allow Students to take part in an activity as their Teacher-assigned team. When the Teacher starts the activity, every answer unit MUST be shown to Students at once as fillable blanks, and Students MAY answer the units in any order until the Teacher ends the activity (D-021).
- **FR-006**: The system MUST accept one submission per team per answer unit. An answer unit is a single question, or all sub-items of one numbered group question (題組). A team cannot resubmit a unit, including after an incorrect first answer or a client retry after the server accepted it (D-022).
- **FR-007**: For each accepted answer, the system MUST record the server-side receipt timestamp at millisecond precision. The server-side receipt time is authoritative.
- **FR-008**: The system MUST process, evaluate, and rank each answer unit separately. The unit's scoring team is the fastest team among those whose submission is correct; when a faster submission is wrong, the fastest correct submission scores instead (D-023).
- **FR-009**: The Teacher MUST enter an expected answer for each question during preparation and before the activity starts. Correctness MUST be checked automatically per question against that answer; per-answer Teacher confirmation is not required. A valid answer for fastest-answer selection is the team's first non-duplicate submission received while the quiz and question are open that matches the Teacher-entered answer key. Only valid answers participate in speed ranking. Answer normalization and accepted variants remain deferred.
- **FR-010**: The system MUST synchronize the activity state for all users in an activity, and MUST show every member of a team which answer units their team has already submitted.
- **FR-011**: Before an activity ends, the system MUST prevent Students from viewing other groups' submissions. A Teacher MUST be able to monitor submissions during the activity.
- **FR-012**: After an activity ends, Students MUST be able to view results. Teachers MUST be able to view results and rankings.
- **FR-013**: For each question, the system MUST calculate and store separate speed and correctness rankings and score totals.
- **FR-014**: For each question, the system MUST calculate and store speed and correctness points separately. Rank positions receive 3 points for first, 2 for second, and 1 for third in each ranking. For simultaneous correct speed-ranked answers, each team sharing first place receives 3 points and the next rank is skipped. Other correctness-ranking tie behavior remains unresolved.
- **FR-015**: Correct valid submissions with the same server receipt millisecond MUST share the same speed rank and the next rank MUST be skipped. The confirmed example is ranks 1, 1, 3; the resulting points are 3, 3, and 1. This rule does not define ties in the correctness ranking.
- **FR-016**: The system MUST check correctness separately for each question. Teacher confirmation of answer correctness is not required.
- **FR-017**: For the supplied single-question layout, the system MUST write each winning answer into its corresponding blank merged answer area. For the group-and-single layout, it MUST write a sub-item answer into the blank cell adjacent to its existing `（1）` or `（2）`, or into the blank merged answer area for a single prompt. The system MUST write these answers directly into the original Google Sheets spreadsheet through the Google Sheets API, as plain text that is never evaluated as a formula.
- **FR-018**: The system MUST identify question and answer areas from worksheet labels, merged-range relationships, section numbers, sub-item markers, and their relative positions; it MUST NOT rely on fixed cell coordinates.
- **FR-019**: The system MUST preserve the seven initially agreed logical table categories: `Account`, `Score`, `AnswerTime`, `Question`, `Answer`, `AccountPermission`, and `OperationLog`.
- **FR-020**: The system MUST add logical `Activity` and `Team` categories to represent activity management and group participation while preserving the initial seven categories.
- **FR-021**: The system MUST explicitly model the relationship between accounts and teams. Each Student MUST belong to exactly one globally stable Team. A separate `TeamMembership` entity MUST represent this relationship; Teachers assign Students to teams.
- **FR-022**: The data model MUST represent the relationship between activities and their questions. This specification does not define whether a separate association table is required.
- **FR-023**: The system MUST retain every populated prompt region in the supplied Guided Notes and preserve its displayed section number and optional sub-item marker. Sub-items that share one displayed number form one group answer unit: they MUST be submitted together with every blank filled, share one receipt time, and count as correct only when every sub-item is correct (D-022).
- **FR-024**: When exporting, the system MUST change only the corresponding blank answer cells of the original spreadsheet; worksheet names, Unicode text, existing values and markers, merged ranges, formatting, row heights, column widths, and spacer rows MUST remain unchanged. Before writing, the system MUST read the spreadsheet again and write nothing if its layout no longer matches the import or if any answer cell is no longer blank.
- **FR-025**: The Teacher MUST authorize Google Sheets access with their own Google account through OAuth 2.0. OAuth credentials MUST NOT be stored in source code, documentation, or the repository, MUST NOT be sent to the browser, and MUST be discarded when the Teacher signs out or disconnects. The requested Google permissions MUST be limited to editing spreadsheets and read-only Drive file metadata; if either is not granted, the system MUST ask the Teacher to reconnect. Students never access Google Sheets.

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
- For the supplied layouts, a winning answer MUST be written into the corresponding blank answer cell: the separate blank cell adjacent to a `（1）`/`（2）` marker for a grouped sub-item, or the blank merged answer area for a single prompt. Export MUST preserve the worksheet name, text, markers, merged ranges, styles, row heights, column widths, and spacer rows; only the intended blank answer cells in the spreadsheet may change.
- The MVP reads the Google Sheets spreadsheet's cell values and merged ranges through the Google Sheets API and applies the same structural analysis; it writes answers back to the same spreadsheet.
- The group-and-single sample clearly contains six populated prompt regions in four numbered sections, but it does not establish whether each pair of sub-items is presented as two separately played questions or as one grouped quiz question. The activity question count and evaluation unit remain unresolved.
- For import/export analysis, distinguish a **numbered section** (the displayed question number), a **prompt region** (one populated question-text region, optionally accompanied by a sub-item marker), and an **answer target** (the blank cell or merged range associated with that prompt). These are source-layout concepts and do not by themselves add database tables.

### Initial Data Categories and Approved Feature 001 Structure

The seven team-confirmed logical categories MUST be preserved: `Account`, `Score`, `AnswerTime`, `Question`, `Answer`, `AccountPermission`, and `OperationLog`. `Activity` and `Team` are confirmed additions. For Feature 001, the team approved a separate `AccountPermission` role record, a separate `TeamMembership` entity, and Django authentication/session support tables. Each Student belongs to exactly one globally stable Team; Teachers create accounts and assign Students to teams. `Question` belongs to one `Activity` through a direct relationship; a separate activity-question join entity is not planned. Detailed fields for later features remain governed by their implementation decisions.

### Key Entities

- **Account**: Custom Django-authenticated identity for Teacher or Student.
- **AccountPermission**: Separate Teacher/Student role record for an Account.
- **Activity**: Teacher-owned quiz activity; lifecycle behavior remains deferred.
- **Team**: Stable group identity.
- **TeamMembership**: One Student-to-Team membership, globally stable across activities.
- **Question**: Belongs to one Activity and holds its displayed number, optional sub-item, prompt, and Teacher-entered answer key.
- **Answer**: A Team's response to a Question, unique per Team/Question.
- **AnswerTime**: Separate server receipt timestamp associated one-to-one with Answer.
- **Score**: Separate speed and correctness rank/point values associated with Answer.
- **OperationLog**: Record of an operation and its actor/time; event details remain open.

### Unresolved Decisions

- Answer normalization and accepted variants for correctness comparison.
- Correctness-ranking eligibility, order, and tie behavior; cross-question score aggregation.
- Activity lifecycle (resolved: all units open at once, D-021), submission-at-end ordering, state recovery, client network scope, and synchronization target.
- Whether Teachers may create other Teacher accounts. The initial local Teacher is bootstrapped with Django `createsuperuser`; creating additional Teachers through the Teacher interface is not included.
- Activity, Question, Answer, AnswerTime, Score, and OperationLog details that depend on the decisions above.
- Teacher monitoring/result fields and generated workbook-copy naming/retention.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Both supplied workbooks retain all six populated prompt regions; the single-question template has six numbered entries, while the group-and-single template has six prompts across four numbered sections. Quiz-question grouping follows the team-approved interpretation.
- **SC-002**: In every tested question, a group has at most one accepted submission; each accepted submission has one recorded server-side receipt timestamp.
- **SC-003**: In every tested activity state transition, all participating users are shown the same activity state, and every Student sees all answer units while the activity is started.
- **SC-004**: In every pre-end visibility scenario, no Student can view another group's submission, while the Teacher can monitor submissions.
- **SC-005**: For each question, correctness is evaluated against the Teacher-entered answer key, and only correct submissions participate in speed ranking.
- **SC-006**: For each question, speed and correctness rankings award 3/2/1 points independently; separate score totals are reproducible from recorded submissions. The confirmed simultaneous-correct speed tie awards 3, 3, and 1 points for ranks 1, 1, 3. Other correctness-ranking ties and cross-question aggregation remain deferred.
- **SC-007**: Exported winning answers occupy the adjacent blank cell for each marked grouped sub-item or the blank merged answer area for each single prompt. No other cell of the spreadsheet changes; worksheet name, text, markers, merges, formatting, row/column dimensions, and spacer rows are preserved.
- **SC-008**: A Teacher can complete the MVP flow of importing notes, preparing and running an activity, monitoring submissions, ending the activity, reviewing results, and exporting winning answers without using a manual buzzer.

## Assumptions

- The two supplied Google Sheets templates are the concrete examples of the Guided Notes layouts; Teachers keep their Guided Notes in Google Sheets in an account they can sign in with.
- Displayed section numbers identify single-prompt sections. In the group-and-single sample, a section number together with its `（1）`/`（2）` sub-item marker distinguishes the two prompt regions; whether these are separate quiz questions or one grouped question remains deferred.
- The local classroom deployment boundary does not by itself specify whether the application must operate without internet access. No offline guarantee is added here.
- No answer normalization, correctness-ranking tie/order, cross-question aggregation, or physical database schema is assumed beyond the decisions explicitly recorded above.
- Analytics and unrelated optional features are outside MVP scope.

## Scope Boundary

The MVP covers Teacher and Student roles, group-based quiz activities, synchronized activity states, per-question submissions and evaluation, teacher monitoring, post-activity results and rankings, and Guided Notes import from, and winning-answer export back into, the Teacher's Google Sheets for the two supplied layouts. Optional analytics and unrelated functionality are excluded. Remaining deferred decisions gate the dependent features; Feature 001 account/team schema direction is approved and implemented.
