# Research: Smart Quiz Classroom MVP

**Date**: 2026-11-20

## Decisions and Findings

### Project stack

**Decision**: Use Python 3.11, Django, `uv`, and SQLite for local operation,
as specified by the course project. Use `uv` for dependency management. No
specific Django release pin is confirmed in the project requirements; select and
record a compatible stable release during implementation setup.

**Guided Notes**: Use uploaded local `.xlsx` workbooks exported from Google
Sheets. Export winning answers into a newly generated copy and leave the
uploaded source unchanged. `openpyxl` remains a proposed adapter for the supplied
samples; it is not a Google Sheets API client.

### SQLite and submission integrity

**Decision**: Use SQLite as requested for local simulation; keep write
transactions short and enforce duplicate prevention with a database uniqueness
constraint in addition to request-level validation.

**Rationale**: The previously researched Django/SQLite compatibility guidance should be checked against the Django release selected for Python 3.11 before dependency lock-in. Django documents
SQLite as lightweight but warns that concurrent writes can produce
`database is locked`; it also documents that `select_for_update()` has no
effect on SQLite. A unique constraint on the team/question submission identity
is therefore more reliable than a read-then-write check alone. Capture the
server receipt timestamp and create the answer/time records in one short atomic
operation. Handle both duplicate conflicts and database-lock errors explicitly.

**Alternatives considered**:

- PostgreSQL -more concurrency capability, but outside the requested
  lightweight local stack unless classroom load shows SQLite is insufficient.
- Application-only duplicate checks -rejected because simultaneous requests
  can race.
- `select_for_update()` as the duplicate guard -rejected for SQLite because
  Django states it has no effect on that backend.

**Sources**: [Django SQLite notes](https://docs.djangoproject.com/en/5.2/ref/databases/#sqlite-notes),
[Python 3.11 sqlite3 transactions](https://docs.python.org/3.11/library/sqlite3.html).

### Browser synchronization and permissions

**Decision**: Use regular same-origin polling GET views for activity state and
separate role-scoped views for teacher monitoring. Use Django sessions and
authorization checks on every view/endpoint; keep CSRF protection enabled on
state-changing requests.

**Rationale**: The project is a local classroom simulation and specifically
prefers simple polling. Polling is sufficient for state/current-question
refresh unless the accepted classroom latency or device count shows otherwise.
The UI must not be the security boundary: Student responses must omit other
teams' answers until the activity ends. Django's built-in auth, view permission
tools, CSRF middleware, and `JsonResponse` fit this server-rendered design.

**Alternatives considered**:

- WebSockets -not justified before polling is measured against the classroom
  synchronization target.
- Client-side role hiding only -rejected; access checks belong on every
  server request.
- Disabling CSRF on JSON posts -rejected; same-origin vanilla-JS requests can
  carry the CSRF token.

**Sources**: [Django authentication](https://docs.djangoproject.com/en/5.2/topics/auth/),
[Django CSRF guidance](https://docs.djangoproject.com/en/5.2/howto/csrf/),
[Django JSON responses](https://docs.djangoproject.com/en/5.2/ref/request-response/#jsonresponse-objects),
[Django testing](https://docs.djangoproject.com/en/5.2/topics/testing/overview/).

### Guided Notes workbook adapter

**Decision**: Propose `openpyxl` for the two supplied `.xlsx` templates. Parse
the workbook's labels, merged regions, section numbers, sub-item markers, and
relative layout; store a per-import target mapping, then write only the
corresponding blank answer cells.

**Rationale**: The sample workbooks use merged prompt/answer regions, styles,
row heights, blank spacer rows, and full-width sub-item markers. Openpyxl
documents loading/saving workbooks, merged cells, styles, and row/column
dimensions. It does not provide a direct Google Sheets API. Its documentation
also warns that unsupported workbook features, including some shapes, may be
lost when a file is opened and saved; broad compatibility therefore needs an
explicit boundary and output verification.

**Alternatives considered**:

- Direct Google Sheets API -outside the confirmed local-workbook scope.
- Fixed cell coordinates -rejected by requirement and inconsistent with the
  two different sample answer layouts.
- Rebuilding a new workbook from cell values -rejected because it risks
  losing the original worksheet's structure and formatting.

**Sources**: [openpyxl loading/saving](https://openpyxl.readthedocs.io/en/stable/tutorial.html),
[merged cells](https://openpyxl.readthedocs.io/en/stable/editing_worksheets.html),
[styles](https://openpyxl.readthedocs.io/en/stable/styles.html),
[row/column dimensions](https://openpyxl.readthedocs.io/en/stable/api/openpyxl.worksheet.dimensions.html).

### Local server and polling interval

**Decision**: Use the Django development/local server for simulation and
propose 500 ms as the initial polling interval. Keep it configurable and treat
it as a tuning proposal, not a committed acceptance target.

**Rationale**: It creates a simple path for one local host and a small number of
browser clients. The project has not supplied a group/device count or a
maximum acceptable state-change delay, so the interval must be validated with
the agreed classroom scenario before implementation acceptance.

**Alternatives considered**: WebSockets or a background broker are deferred
until measured polling behavior demonstrates a need.

## Human Approval Gates

Research confirms technical compatibility; it does not resolve the product
decisions listed in the specification. Before implementation, the team must
approve:

- Correctness-ranking eligibility/order and tie handling, plus cross-question
  aggregation. The same-millisecond correct speed tie and 1, 1, 3 point mapping
  are confirmed.
- Answer matching/normalization and accepted variants.
- Whether paired Guided Notes sub-items are separate questions or one grouped
  question, and which unit the one-submission rule applies to.
- Physical schema and table accounting, including the Team membership
  relationship and Django auth/session support tables.
- Account/team join flow, activity lifecycle, question advancement, end/submission
  race, local network boundary, expected group count, and synchronization target.
