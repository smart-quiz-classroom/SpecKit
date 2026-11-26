# Common Requirements

This document is the shared source of truth for assignment requirements and
confirmed team decisions. Proposed choices and unresolved questions are labeled
separately. Do not infer rules from an unresolved question.

## 1. Assignment Requirements

- The two user roles are Teacher and Student.
- Teachers can import Guided Notes, create/manage quiz activities, start/end
  activities, monitor submissions/results, and export the fastest group answers
  into the blank answer cells of the original Guided Notes spreadsheet on
  Google Sheets.
- Students join activities as groups, view the current question, and submit
  answers as groups.
- Before an activity ends, Students cannot see other groups' submissions.
- Activity state and the current question are synchronized for participants.
- The fastest valid group answer is selected. A valid answer is the team's
  first non-duplicate submission received while the quiz/question is open that
  matches the Teacher-entered answer key.

## 2. Team-Confirmed Decisions

### Submission and correctness

- Each team may submit only once per question; there is no resubmission.
- The server receipt time is authoritative and is recorded at millisecond
  precision. Correct submissions with the same receipt millisecond share the
  speed rank and skip the next rank.
- The Teacher enters an answer key for each question during preparation.
  Correctness is checked automatically per question; manual Teacher
  confirmation is not required.
- A team's first submission for a question determines its answer for that
  question. Only a first submission received while the question is open and
  matching the answer key is a valid answer for fastest-answer selection.

### Scoring and ranking

- (Updated 2026-11-26, decision log D-028.) One combined score per question
  or group: only correct answers are ranked by server receipt time, and the
  first, second, and third fastest correct teams earn 3, 2, and 1 points.
  Wrong answers and fourth place onward earn 0.
- Simultaneous correct answers share rank and the next rank is skipped. The
  confirmed example is ranks 1, 1, 3, earning 3, 3, 1 points (there is no second
  place); two teams tied for third both earn 1 point.
- Correctness is evaluated separately for each question.

### Initially agreed database categories

The seven initial logical categories are preserved:

1. `Account`
2. `Score`
3. `AnswerTime` (also called Answer Time)
4. `Question`
5. `Answer`
6. `AccountPermission` (also called Account Permission)
7. `OperationLog` (also called Operation Log)

`Activity` and `Team` are confirmed additional logical categories. For Feature 001, the approved structure also has a separate `TeamMembership` entity, a separate `AccountPermission` role record, and Django authentication/session support tables. Each Student has exactly one globally stable Team; Teachers create accounts and assign Students to teams. `Question` belongs to `Activity` through a direct one-to-many relationship. Later-feature field details remain deferred.

## 3. Confirmed Project Direction

- This is the NCU SE6005 Smart Quiz Classroom university course project.
- The local stack is Python 3.11, Django, `uv`, and SQLite.
- Guided Notes are read from and written to the Teacher's online Google Sheets
  through the Google Sheets API (TA clarification, 2026-11-23). The Teacher
  pastes the spreadsheet link (shared as "Anyone with the link: Editor") and
  does not sign in to Google; the server uses a service account (D-027). For
  each question or group, the fastest team's answers, correct or not, are
  written into the original spreadsheet (D-029). Local `.xlsx` upload is
  not supported.
- Guided Notes question and answer targets are detected dynamically from
  worksheet structure and markers; fixed cell coordinates are not allowed.

## 4. Unresolved Questions

- What exact answer normalization and accepted-variant rules are used when
  comparing a submission with the answer key?
- How are groups ordered and ties handled in the correctness ranking?
- How, if at all, are per-question speed and correctness scores aggregated
  across an activity?
- In the grouped Guided Notes sample, are paired sub-items separate quiz
  questions or one grouped question, and what is the one-submission unit?
- What activity states/transitions, question advancement, end/submission race,
  and disconnect-recovery behavior are required?
- What are the physical fields, keys, constraints, cardinalities, membership
  representation, and activity-question representation? Are Django support
  tables accepted alongside the logical categories?
- What details must appear in Teacher monitoring and result views?
- What naming and retention policy applies to generated workbook copies?

These questions remain open; they are not additional requirements.
