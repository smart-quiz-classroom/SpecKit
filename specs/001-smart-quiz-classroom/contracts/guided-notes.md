# Guided Notes Workbook Contract

This contract describes the two supplied `.xlsx` examples and the import/export
behavior the MVP must preserve. Teachers upload local `.xlsx` workbook files
exported from Google Sheets; export creates a newly generated copy and leaves
the uploaded source unchanged.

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
- Whether each pair is one grouped quiz question or two separately played
  questions remains unresolved. The importer must retain all six prompt regions
  without deciding that product behavior.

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
- Export creates a newly generated populated copy. The imported source workbook
  remains unchanged.

## Proposed Adapter

Use `openpyxl` for the supplied `.xlsx` samples, with a post-save structural
comparison covering sheet name, merged ranges, styles, dimensions, markers,
spacer rows, and untouched values. The adapter does not add direct Google Sheets API access or guarantee
compatibility with every possible Excel drawing/shape feature.
