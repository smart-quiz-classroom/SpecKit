"""Write mapped answers into a new in-memory copy of a source workbook."""
from hashlib import sha256
from io import BytesIO

from openpyxl import load_workbook

from apps.guided_notes.exceptions import ImportIntegrityError, UnsafeAnswerTarget
from apps.guided_notes.layout_parser import parse_workbook
from apps.guided_notes.models import GuidedNotesImport, ParsedGuidedNotes


def write_answers_to_copy(
    source: bytes,
    imported: GuidedNotesImport | ParsedGuidedNotes,
    answers: dict[str, object],
) -> bytes:
    """Return a new .xlsx byte string; the caller's source is never modified."""
    source_hash = getattr(imported, "source_sha256", None)
    if source_hash and sha256(source).hexdigest() != source_hash:
        raise ImportIntegrityError("The source workbook does not match this import mapping.")
    current = parse_workbook(source)
    current_targets = {item.prompt_id: item.answer_target for item in current.prompts}
    expected_targets = {item.prompt_id: item.answer_target for item in imported.prompts}
    if current.worksheet_name != imported.worksheet_name or current_targets != expected_targets:
        raise ImportIntegrityError("The stored answer mapping does not match the source workbook.")
    known = {prompt.prompt_id: prompt for prompt in imported.prompts}
    unknown = set(answers) - known.keys()
    if unknown:
        raise KeyError(f"Unknown Guided Notes prompt identifier(s): {', '.join(sorted(unknown))}")
    try:
        workbook = load_workbook(BytesIO(source), data_only=False, keep_links=False)
    except Exception as exc:
        raise ImportIntegrityError("The retained source workbook could not be reopened.") from exc
    for prompt_id, answer in answers.items():
        prompt = known[prompt_id]
        target = prompt.answer_target
        if target.get("worksheet_name") != imported.worksheet_name:
            raise ImportIntegrityError("An answer mapping points to a different worksheet.")
        if target["worksheet_name"] not in workbook.sheetnames:
            raise ImportIntegrityError("The mapped worksheet is missing from the source workbook.")
        worksheet = workbook[target["worksheet_name"]]
        anchor = target.get("anchor")
        if not anchor:
            raise ImportIntegrityError("An answer mapping has no writable anchor.")
        cell = worksheet[anchor]
        if cell.value is not None:
            raise UnsafeAnswerTarget(f"Mapped answer target {anchor} is no longer blank.")
        for merged in worksheet.merged_cells.ranges:
            if anchor in merged:
                if any(
                    worksheet.cell(row, col).value is not None
                    for row in range(merged.min_row, merged.max_row + 1)
                    for col in range(merged.min_col, merged.max_col + 1)
                ):
                    raise UnsafeAnswerTarget(f"Mapped answer target {merged} is no longer blank.")
                break
        cell.value = "" if answer is None else str(answer)
        if isinstance(answer, str) and answer.startswith("="):
            cell.data_type = "s"
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
