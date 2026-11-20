from io import BytesIO
from pathlib import Path

from django.test import SimpleTestCase
from openpyxl import load_workbook
from openpyxl.workbook import Workbook

from apps.guided_notes.exceptions import (
    DuplicateQuestionIdentifier,
    InvalidWorkbook,
    MissingQuestionIdentifier,
    UnsupportedGuidedNotesLayout,
    UnsafeAnswerTarget,
)
from apps.guided_notes.layout_parser import parse_workbook


SAMPLES = Path(__file__).resolve().parents[2] / "samples" / "guided-notes"


def reserialize(path, edit):
    workbook = load_workbook(path)
    edit(workbook.active)
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


class ImportErrorTests(SimpleTestCase):
    def test_missing_question_identifier_is_rejected(self):
        source = reserialize(
            SAMPLES / "single-question.xlsx", lambda sheet: setattr(sheet["B7"], "value", None)
        )
        with self.assertRaises(MissingQuestionIdentifier):
            parse_workbook(source)

    def test_duplicate_section_and_sub_item_identifier_is_rejected(self):
        source = reserialize(
            SAMPLES / "group-and-single.xlsx",
            lambda sheet: setattr(sheet["B8"], "value", 1),
        )
        with self.assertRaises(DuplicateQuestionIdentifier):
            parse_workbook(source)

    def test_nonblank_marked_answer_target_is_rejected(self):
        source = reserialize(
            SAMPLES / "group-and-single.xlsx",
            lambda sheet: setattr(sheet["H5"], "value", "already filled"),
        )
        with self.assertRaises(UnsafeAnswerTarget):
            parse_workbook(source)

    def test_unknown_headers_are_reported_as_unsupported(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet["A2"] = "Unknown"
        output = BytesIO()
        workbook.save(output)
        with self.assertRaises(UnsupportedGuidedNotesLayout):
            parse_workbook(output.getvalue())

    def test_invalid_zip_or_non_xlsx_content_is_rejected(self):
        with self.assertRaises(InvalidWorkbook):
            parse_workbook(b"not an Excel workbook")

    def test_column_and_row_positions_are_discovered_from_headers(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Alternate"
        sheet["A3"] = "Question No."
        sheet["D3"] = "Prompt"
        sheet["F3"] = "Answer"
        sheet["A9"] = 77
        sheet["D9"] = "Question text"
        sheet.merge_cells("D9:E9")
        sheet.merge_cells("F9:G9")
        output = BytesIO()
        workbook.save(output)

        imported = parse_workbook(output.getvalue())

        self.assertEqual(imported.prompt_count, 1)
        self.assertEqual(imported.worksheet_name, "Alternate")
        self.assertEqual(imported.prompts[0].section_number, "77")
        self.assertEqual(imported.prompts[0].answer_target["range"], "F9:G9")
