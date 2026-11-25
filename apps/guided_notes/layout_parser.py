"""Discover supported Guided Notes tables without fixed cell positions."""
from __future__ import annotations

from io import BytesIO
import re
import unicodedata
import zipfile

from openpyxl import load_workbook
from openpyxl.cell.cell import MergedCell
from apps.guided_notes.exceptions import (
    DuplicateQuestionIdentifier,
    InvalidWorkbook,
    MissingAnswerTarget,
    MissingQuestionIdentifier,
    UnsafeAnswerTarget,
    UnsupportedGuidedNotesLayout,
)
from apps.guided_notes.models import ParsedGuidedNotes, PromptMapping


# Header synonyms are compared after NFKC normalization, case folding, and
# removal of spaces/punctuation. All three roles must appear in one row.
_HEADER_LABELS = {
    "question_number": {
        "\u984c\u865f", "\u984c\u6b21", "\u984c\u5e8f", "\u7de8\u865f", "\u5e8f\u865f", "\u865f\u78bc",
        "questionnumber", "questionno", "no", "number", "qno", "id",
    },
    "prompt": {
        "\u984c\u76ee", "\u554f\u984c", "\u984c\u5e79", "\u5167\u5bb9", "\u984c\u76ee\u5167\u5bb9", "\u984c\u76ee\u6558\u8ff0", "\u6558\u8ff0",
        "question", "prompt", "content", "description",
    },
    "answer": {
        "\u4f5c\u7b54", "\u7b54\u6848", "\u586b\u7b54", "\u56de\u7b54", "\u89e3\u7b54", "\u7b54\u6848\u6b04", "\u4f5c\u7b54\u5340", "\u4f5c\u7b54\u6b04",
        "answer", "response", "answers",
    },
}
_SUB_ITEM_PATTERN = re.compile(r"^\(\s*(\d+)\s*\)$")


def _normalized_label(value: object) -> str:
    normalized = unicodedata.normalize("NFKC", str(value)).casefold()
    return re.sub(r"[\W_]+", "", normalized, flags=re.UNICODE)


def _source_bytes(source) -> bytes:
    if isinstance(source, bytes):
        return source
    if isinstance(source, bytearray):
        return bytes(source)
    if not hasattr(source, "read"):
        raise InvalidWorkbook("Upload a readable .xlsx workbook.")
    position = source.tell() if hasattr(source, "tell") else None
    try:
        data = source.read()
    finally:
        if position is not None and hasattr(source, "seek"):
            source.seek(position)
    if not isinstance(data, bytes):
        raise InvalidWorkbook("Workbook content must be binary .xlsx data.")
    return data


def _open_workbook(source):
    data = _source_bytes(source)
    try:
        if not zipfile.is_zipfile(BytesIO(data)):
            raise InvalidWorkbook("The uploaded file is not a valid .xlsx workbook.")
        workbook = load_workbook(
            BytesIO(data), data_only=False, read_only=False, keep_links=False
        )
    except InvalidWorkbook:
        raise
    except Exception as exc:
        raise InvalidWorkbook("The .xlsx workbook could not be opened safely.") from exc
    return data, workbook


def _find_header_rows(worksheet):
    matches = []
    ambiguous_rows = []
    for row_index in range(1, worksheet.max_row + 1):
        found = {key: [] for key in _HEADER_LABELS}
        labels = {key: [] for key in _HEADER_LABELS}
        for column_index in range(1, worksheet.max_column + 1):
            value = worksheet.cell(row_index, column_index).value
            if value is None:
                continue
            normalized = _normalized_label(value)
            for key, accepted in _HEADER_LABELS.items():
                if normalized in accepted:
                    found[key].append(column_index)
                    labels[key].append(str(value).strip())
        if all(found[key] for key in found):
            if any(len(found[key]) != 1 for key in found):
                ambiguous_rows.append(row_index)
            else:
                matches.append((row_index, {key: found[key][0] for key in found},
                                {key: labels[key][0] for key in labels}))
    if ambiguous_rows:
        raise UnsupportedGuidedNotesLayout(
            "A header row contains duplicated question, prompt, or answer labels."
        )
    return matches


def _header_for_workbook(workbook):
    candidates = []
    for worksheet in workbook.worksheets:
        if worksheet.sheet_state != "visible":
            continue
        for header in _find_header_rows(worksheet):
            candidates.append((worksheet, header))
    if len(candidates) != 1:
        if not candidates:
            raise UnsupportedGuidedNotesLayout(
                "Could not find one row containing question number, prompt, and answer headers."
            )
        raise UnsupportedGuidedNotesLayout(
            "More than one visible worksheet contains a Guided Notes header row."
        )
    return candidates[0]


def _identifier(value, *, worksheet_name: str, row_index: int) -> str:
    if value is None or isinstance(value, bool):
        raise MissingQuestionIdentifier(
            f"A populated prompt in worksheet {worksheet_name!r}, row {row_index}, has no question number."
        )
    if isinstance(value, (int, float)):
        number = float(value)
        if not number.is_integer():
            raise MissingQuestionIdentifier(
                f"The question number in worksheet {worksheet_name!r}, row {row_index}, is not a whole identifier."
            )
        return str(int(number))
    result = unicodedata.normalize("NFKC", str(value)).strip()
    if not result or result.startswith("="):
        raise MissingQuestionIdentifier(
            f"A populated prompt in worksheet {worksheet_name!r}, row {row_index}, has no usable question number."
        )
    return result


def _section_number(worksheet, row_index: int, column_index: int) -> str:
    value = worksheet.cell(row_index, column_index).value
    if value is not None:
        return _identifier(value, worksheet_name=worksheet.title, row_index=row_index)
    merged_values = []
    for merged in worksheet.merged_cells.ranges:
        if (
            merged.min_row <= row_index <= merged.max_row
            and merged.min_col <= column_index <= merged.max_col
        ):
            anchor_value = worksheet.cell(merged.min_row, merged.min_col).value
            if anchor_value is not None:
                merged_values.append(anchor_value)
    if len(merged_values) == 1:
        return _identifier(
            merged_values[0], worksheet_name=worksheet.title, row_index=row_index
        )
    raise MissingQuestionIdentifier(
        f"A populated prompt in worksheet {worksheet.title!r}, row {row_index}, has no unambiguous question number."
    )


def _merged_range_for_row(worksheet, row_index, column_index):
    ranges = [
        merged
        for merged in worksheet.merged_cells.ranges
        if merged.min_row <= row_index <= merged.max_row
        and merged.min_col <= column_index <= merged.max_col
    ]
    if len(ranges) > 1:
        raise UnsupportedGuidedNotesLayout(
            f"Overlapping merged regions make the answer target ambiguous in row {row_index}."
        )
    return ranges[0] if ranges else None


def _blank_target(worksheet, row_index, column_index, *, marker_cell=None):
    merged = _merged_range_for_row(worksheet, row_index, column_index)
    if merged is not None:
        if marker_cell is not None and merged.min_col != column_index:
            raise UnsupportedGuidedNotesLayout(
                "A sub-item answer target must begin immediately beside its marker."
            )
        cells = [
            worksheet.cell(row, column)
            for row in range(merged.min_row, merged.max_row + 1)
            for column in range(merged.min_col, merged.max_col + 1)
        ]
        if any(cell.value is not None for cell in cells):
            raise UnsafeAnswerTarget(
                f"The answer target beside {marker_cell.coordinate if marker_cell else worksheet.cell(row_index, column_index).coordinate} is not blank."
            )
        anchor = worksheet.cell(merged.min_row, merged.min_col)
        return {"range": str(merged), "anchor": anchor.coordinate}
    cell = worksheet.cell(row_index, column_index)
    if isinstance(cell, MergedCell):
        raise MissingAnswerTarget(
            f"No writable answer target is associated with {cell.coordinate}."
        )
    if cell.value is not None:
        raise UnsafeAnswerTarget(
            f"The answer target {cell.coordinate} is not blank."
        )
    return {"range": cell.coordinate, "anchor": cell.coordinate}


def _sub_item_marker(worksheet, row_index, first_column):
    matches = []
    for column_index in range(first_column, worksheet.max_column + 1):
        cell = worksheet.cell(row_index, column_index)
        if not isinstance(cell.value, str):
            continue
        candidate = unicodedata.normalize("NFKC", cell.value).strip()
        match = _SUB_ITEM_PATTERN.fullmatch(candidate)
        if match:
            matches.append((cell, match.group(1)))
    if len(matches) > 1:
        raise UnsupportedGuidedNotesLayout(
            f"More than one sub-item marker appears in row {row_index}."
        )
    return matches[0] if matches else None


def parse_workbook(source) -> ParsedGuidedNotes:
    """Return source prompt entries and dynamic blank-answer locators."""
    _data, workbook = _open_workbook(source)
    worksheet, (header_row, columns, labels) = _header_for_workbook(workbook)
    number_column = columns["question_number"]
    prompt_column = columns["prompt"]
    answer_column = columns["answer"]

    prompts = []
    identifiers = set()
    used_marker_cells = set()
    used_sections = set()
    for row_index in range(header_row + 1, worksheet.max_row + 1):
        prompt_cell = worksheet.cell(row_index, prompt_column)
        if prompt_cell.value is None or not str(prompt_cell.value).strip():
            continue

        section_number = _section_number(worksheet, row_index, number_column)
        used_sections.add(section_number)
        marker = _sub_item_marker(worksheet, row_index, prompt_column + 1)
        if marker:
            marker_cell, sub_item = marker
            used_marker_cells.add(marker_cell.coordinate)
            target = _blank_target(
                worksheet,
                row_index,
                marker_cell.column + 1,
                marker_cell=marker_cell,
            )
            marker_text = marker_cell.value
        else:
            sub_item = None
            marker_text = None
            merged_answer = _merged_range_for_row(
                worksheet, row_index, answer_column
            )
            target_column = (
                merged_answer.min_col if merged_answer else answer_column
            )
            target = _blank_target(worksheet, row_index, target_column)

        prompt_id = (
            f"{section_number}:{sub_item}" if sub_item is not None else section_number
        )
        if prompt_id in identifiers:
            raise DuplicateQuestionIdentifier(
                f"Question identifier {prompt_id!r} is duplicated in worksheet {worksheet.title!r}."
            )
        identifiers.add(prompt_id)
        prompt_range = _merged_range_for_row(
            worksheet, row_index, prompt_column
        )
        source_locator = {
            "worksheet_name": worksheet.title,
            "prompt_range": str(prompt_range) if prompt_range else prompt_cell.coordinate,
            "prompt_anchor": prompt_cell.coordinate,
        }
        prompts.append(
            PromptMapping(
                prompt_id=prompt_id,
                section_number=section_number,
                sub_item=sub_item,
                marker_text=marker_text,
                prompt_text=str(prompt_cell.value).strip(),
                source_locator=source_locator,
                answer_target={
                    "worksheet_name": worksheet.title,
                    **target,
                },
            )
        )

    if not prompts:
        raise UnsupportedGuidedNotesLayout(
            "No populated prompt regions were found below the recognized header row."
        )

    for row_index in range(header_row + 1, worksheet.max_row + 1):
        for column_index in range(prompt_column + 1, worksheet.max_column + 1):
            cell = worksheet.cell(row_index, column_index)
            if not isinstance(cell.value, str):
                continue
            if _SUB_ITEM_PATTERN.fullmatch(
                unicodedata.normalize("NFKC", cell.value).strip()
            ) and cell.coordinate not in used_marker_cells:
                raise UnsupportedGuidedNotesLayout(
                    f"Sub-item marker {cell.value!r} in row {row_index} has no matching prompt."
                )

    numbered_sections = set()
    for row_index in range(header_row + 1, worksheet.max_row + 1):
        value = worksheet.cell(row_index, number_column).value
        if value is not None:
            numbered_sections.add(
                _identifier(value, worksheet_name=worksheet.title, row_index=row_index)
            )
    for merged in worksheet.merged_cells.ranges:
        if merged.min_col <= number_column <= merged.max_col and merged.max_row > merged.min_row:
            value = worksheet.cell(merged.min_row, merged.min_col).value
            if value is not None:
                numbered_sections.add(
                    _identifier(value, worksheet_name=worksheet.title, row_index=merged.min_row)
                )
    if numbered_sections - used_sections:
        missing = sorted(numbered_sections - used_sections)
        raise UnsupportedGuidedNotesLayout(
            f"Numbered section(s) {', '.join(missing)} have no populated prompt region."
        )

    kind = (
        "group_question_plus_single_question"
        if any(prompt.sub_item is not None for prompt in prompts)
        else "single_question"
    )
    return ParsedGuidedNotes(
        worksheet_name=worksheet.title,
        header_labels=labels,
        layout_kind=kind,
        prompts=tuple(prompts),
    )
