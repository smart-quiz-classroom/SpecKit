# Research: Smart Quiz Classroom MVP

**Date**: 2026-11-20

## Decisions and Findings

### Project stack

**Decision**: Use Python 3.11, Django, `uv`, and SQLite for local operation,
as specified by the course project. Use `uv` for dependency management. No
specific Django release pin is confirmed in the project requirements; select and
record a compatible stable release during implementation setup.

**Guided Notes** (superseded on 2026-11-23 by direct Google Sheets access; see the addenda at the end): Use uploaded local `.xlsx` workbooks exported from Google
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

**Decision**: Propose `openpyxl` for the two supplied `.xlsx` templates. (Since 2026-11-23 the same parser runs on an in-memory workbook rebuilt from the Google Sheets API response; see the addenda.) Parse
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

## Addendum 2026-11-23: Direct Google Sheets access

The TA clarified that Guided Notes "stored as Google Sheets" must be read and
written online through Google Sheets, not downloaded as `.xlsx`. The earlier
local `.xlsx` upload and generated-copy export findings above are superseded
(decision log D-017–D-019).

### Authorization (superseded by D-027, see the 2026-11-26 addendum)

**Decision (historical)**: OAuth 2.0 web server flow with PKCE (`google-auth-oauthlib`),
scope `https://www.googleapis.com/auth/spreadsheets`. The Teacher connects
their own Google account; credentials are kept only in the Teacher's
server-side Django session. The OAuth client JSON is referenced by
`GOOGLE_OAUTH_CLIENT_SECRETS_FILE` and never committed.

**Alternatives considered**: A service account needs no interactive sign-in,
but each spreadsheet must be shared with the service account's address, and
its long-lived key file is a larger secret to manage. The team chose OAuth so
Teachers use spreadsheets in their own account as-is.

### Choosing the spreadsheet (superseded by D-027, see the 2026-11-26 addendum)

**Decision (historical)**: List the Teacher's spreadsheets with the Drive API v3
(`files.list`, spreadsheet MIME type, not trashed, newest first, optional name
search) using the read-only `drive.metadata.readonly` scope, so the Teacher
picks a spreadsheet instead of pasting a link.

**Rationale**: The team wanted direct integration with the Teacher's own
online Google Sheets without copying links. The metadata scope returns only
names, dates, and owners; it cannot read contents or modify files. Granted
scopes are checked after sign-in, and a Teacher who connected before the scope
was added is asked to reconnect.

**Alternatives considered**: The Google Picker API needs an additional API key
and browser-side JavaScript. The broader `drive.readonly` scope would also
expose file contents, which is unnecessary.

### Reading and writing

**Decision**: Read with `spreadsheets.get` (`includeGridData`, fields limited
to titles, hidden flags, merges, and `effectiveValue`), rebuild an in-memory
`openpyxl` workbook, and reuse the existing structural parser unchanged. Write
answers with `values.batchUpdate` using `valueInputOption=RAW` to the
discovered A1 cells only.

**Rationale**: The parser already locates prompts and answer cells from labels,
merges, markers, and relative positions; reusing it keeps one tested source of
truth for both layouts and for differing TA spreadsheets. Sending only the
answer cells means formatting and all other cells cannot be changed.

**Alternatives considered**: The `google-api-python-client` discovery client
adds a large dependency for two endpoints; plain `requests` through
`google.auth.transport.requests.AuthorizedSession` is sufficient. Writing a
copy via the Drive API was rejected because the requirement says to write into
the original Guided Notes.

### Safety on export

Re-read the spreadsheet before writing. If the discovered answer cells differ
from the import (layout edited after import) or any target is no longer blank
(for example an earlier export), write nothing and show an error.

## Addendum 2026-11-26: Link import with a service account (D-027)

The Teacher now pastes the spreadsheet link instead of signing in with Google
and choosing from a Drive list. Writing through the Sheets API always needs
Google credentials (an API key can only read public data), so the server uses
a service account. A spreadsheet whose general access is "Anyone with the link:
Editor" can be read and written by the service account without sharing it
explicitly; a Teacher who prefers not to publish the link may share the sheet
with the service account's address instead. Before importing, Drive
`files.get` with the read-only metadata scope checks `capabilities.canEdit`,
so a view-only link is refused before an activity is played. OAuth sign-in,
session credentials, the PKCE flow, and `google-auth-oauthlib` are removed. The
key file path comes from `GOOGLE_SERVICE_ACCOUNT_FILE` and the file stays
outside the repository.

Export now writes, for each answer unit, the answers of the team that
submitted first regardless of correctness (D-029), while scoring awards one
combined 3 / 2 / 1 score to correct teams only (D-028).

