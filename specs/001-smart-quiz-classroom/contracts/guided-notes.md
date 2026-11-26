# Guided Notes Spreadsheet Contract

This contract describes the two supplied Guided Notes templates and the
import/export behavior the MVP must preserve. Guided Notes are Google Sheets:
the system reads the Teacher's spreadsheet through the Google Sheets API and
writes winning answers back into the same spreadsheet (TA clarification,
2026-11-23). Offline `.xlsx` copies of the templates in `samples/guided-notes/`
are test fixtures only.

## Supplied Layouts

Both sample workbooks contain one worksheet, a merged title, and columns labeled
for question number, question/prompt, and answer/response. Prompt text is Chinese
and uses merged regions. The exporter must preserve Unicode content, merged
ranges, styles, row heights, column widths, and spacer rows.

### Single-question workbook

- Six numbered question entries.
- Each prompt occupies a merged prompt region.
- Each prompt has a blank answer region merged across two answer columns.
- Write the answer to the blank merged region's anchor.

### Group-question plus single-question workbook

- Four displayed numbered sections contain six populated prompt regions.
- The first two sections each have two prompt regions, labeled with full-width
  numbered sub-item markers (1) and (2).
- For those paired prompts, preserve the marker and write into its adjacent
  blank answer cell.
- The other two sections each have one prompt and one blank merged answer
  region.
- The importer retains all six prompt regions. Sub-items that share one
  displayed number form one group answer unit that is submitted and scored as
  a whole (D-022).

## Import Mapping

- Discover header labels, merged prompt/answer regions, section numbers,
  sub-item markers, and relative relationships at runtime.
- The sample addresses may be used as inspection evidence, never as fixed
  coordinates in parsing logic.
- Retain the source worksheet name, section number, optional marker, prompt text
  if imported, and a per-import answer-target locator.
- Importing prompt text is optional, but the source prompt count/structure must
  be retained and reported.
- Refuse or flag a source whose structure cannot be mapped safely; do not
  overwrite a nonblank answer target.

## Export Mapping

- For a paired sub-item, leave the marker cell unchanged and write only into its
  associated blank answer cell.
- For a single prompt, write only into its blank merged answer region.
- Preserve the original worksheet structure and all values outside those
  targets.
- Export writes into the original spreadsheet. Before writing, re-read it and
  write nothing if its layout no longer matches the import or any answer cell
  is no longer blank (for example after an earlier export).
- Write plain text with `valueInputOption=RAW`, so an answer is never
  evaluated as a formula.

## Adapter

1. Authorization: the server uses a service account whose key file path comes
   from `GOOGLE_SERVICE_ACCOUNT_FILE` (D-027). Scopes are
   `https://www.googleapis.com/auth/spreadsheets` and
   `https://www.googleapis.com/auth/drive.metadata.readonly`. The Teacher does
   not sign in to Google; the key never reaches the browser or the repository.
1. Choose: the Teacher pastes the spreadsheet link (or ID). The spreadsheet's
   general access is "Anyone with the link: Editor", or it is shared with the
   service account's address. Before importing, `GET drive/v3/files/{id}` with
   `fields=name,capabilities(canEdit)` refuses a view-only spreadsheet.
2. Read: `GET spreadsheets/{id}?includeGridData=true` with fields limited to
   sheet titles, hidden flags, merges, and cell `effectiveValue`.
3. Analyze: rebuild values and merges as an in-memory `openpyxl` workbook and
   run the same structural parser (labels, merges, section numbers, markers,
   relative positions). Worksheet titles are mapped back to their real names.
4. Write: `POST spreadsheets/{id}/values:batchUpdate` with A1 ranges such as
   `'學習單'!G5` for the discovered answer cells only.

Formatting, dimensions, and other cells are never sent to the API, so they
cannot change.
