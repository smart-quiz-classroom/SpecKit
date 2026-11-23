"""Guided Notes layouts that differ from the supplied samples.

The TA tests with a different Guided Notes workbook, so the parser must find
question and answer cells from labels and merged ranges rather than positions.
Each case builds a workbook in memory, imports it, exports answers into a copy,
and checks that only the expected blank answer cells changed.
"""
from io import BytesIO

from django.test import SimpleTestCase
from openpyxl import Workbook, load_workbook

from apps.guided_notes.exceptions import UnsupportedGuidedNotesLayout
from apps.guided_notes.exporter import write_answers_to_copy
from apps.guided_notes.layout_parser import parse_workbook

ZH = ("題號", "題目", "作答")


def build_workbook(sheet_title, header_row, first_col, labels, entries, *,
                   prompt_span=4, answer_span=2, spacer=True, extra_sheet=False):
    """Return (xlsx bytes, {prompt_id: expected answer anchor}).

    ``entries`` is a list of (number, [prompt, ...]); more than one prompt makes
    a group whose rows carry full-width （n） markers.
    """
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = sheet_title
    number_col, prompt_col = first_col, first_col + 1
    answer_col = prompt_col + prompt_span
    last_col = answer_col + answer_span - 1
    sheet.cell(header_row - 2, number_col, "Guided Notes title")
    sheet.merge_cells(start_row=header_row - 2, start_column=number_col,
                      end_row=header_row - 2, end_column=last_col)
    for col, label in zip((number_col, prompt_col, answer_col), labels):
        sheet.cell(header_row, col, label)
    expected = {}
    row = header_row + 1
    for number, prompts in entries:
        first_row = row
        sheet.cell(row, number_col, number)
        for index, prompt in enumerate(prompts, 1):
            sheet.cell(row, prompt_col, prompt)
            sheet.merge_cells(start_row=row, start_column=prompt_col,
                              end_row=row, end_column=answer_col - 1)
            if len(prompts) > 1:
                sheet.cell(row, answer_col, f"（{index}）")
                if answer_span > 2:
                    sheet.merge_cells(start_row=row, start_column=answer_col + 1,
                                      end_row=row, end_column=last_col)
                expected[f"{number}:{index}"] = sheet.cell(row, answer_col + 1).coordinate
            else:
                if answer_span > 1:
                    sheet.merge_cells(start_row=row, start_column=answer_col,
                                      end_row=row, end_column=last_col)
                expected[str(number)] = sheet.cell(row, answer_col).coordinate
            row += 1
        if len(prompts) > 1:
            sheet.merge_cells(start_row=first_row, start_column=number_col,
                              end_row=row - 1, end_column=number_col)
        if spacer:
            row += 1
    if extra_sheet:
        workbook.create_sheet("Teacher notes")["A1"] = "Not a question sheet"
    output = BytesIO()
    workbook.save(output)
    return output.getvalue(), expected


class LayoutVariantRoundTripTests(SimpleTestCase):
    def assert_round_trip(self, data, expected):
        parsed = parse_workbook(data)
        found = {prompt.prompt_id: prompt.answer_target["anchor"] for prompt in parsed.prompts}
        self.assertEqual(found, expected)
        answers = {prompt_id: f"ANS-{prompt_id}" for prompt_id in found}
        exported = write_answers_to_copy(data, parsed, answers)
        source = load_workbook(BytesIO(data))[parsed.worksheet_name]
        result = load_workbook(BytesIO(exported))[parsed.worksheet_name]
        for prompt_id, coordinate in expected.items():
            self.assertEqual(result[coordinate].value, f"ANS-{prompt_id}")
        changed = {cell.coordinate for row in result.iter_rows() for cell in row
                   if cell.value != source[cell.coordinate].value}
        self.assertEqual(changed, set(expected.values()))
        self.assertEqual({str(r) for r in result.merged_cells.ranges},
                         {str(r) for r in source.merged_cells.ranges})

    def test_shifted_table_with_ten_questions_and_no_spacer_rows(self):
        self.assert_round_trip(*build_workbook(
            "Week 12", 9, 4, ZH, [(i, [f"Prompt {i}"]) for i in range(1, 11)], spacer=False))

    def test_three_item_group_and_wider_answer_area(self):
        self.assert_round_trip(*build_workbook(
            "學習單", 5, 2, ZH,
            [(1, ["a", "b", "c"]), (2, ["d"]), (3, ["e", "f"]), (4, ["g"])], answer_span=3))

    def test_unmerged_answer_cells_and_extra_worksheet(self):
        self.assert_round_trip(*build_workbook(
            "Sheet1", 4, 2, ZH, [(1, ["x"]), (2, ["y"]), (3, ["z"])],
            answer_span=1, extra_sheet=True))

    def test_english_headers_and_text_question_numbers(self):
        self.assert_round_trip(*build_workbook(
            "Notes", 6, 3, ("No.", "Question", "Answer"), [("Q1", ["p1"]), ("Q2", ["p2", "p3"])]))

    def test_header_synonyms_and_spacing(self):
        for labels in [("題 號", "題  目", "作 答"), ("編號", "內容", "填答"),
                       ("序號", "題幹", "答案"), ("題號", "題目敘述", "作答區")]:
            with self.subTest(labels=labels):
                self.assert_round_trip(*build_workbook(
                    "學習單", 4, 2, labels, [(1, ["p"]), (2, ["q", "r"])]))

    def test_unrecognized_headers_are_rejected_with_a_clear_error(self):
        data, _ = build_workbook("學習單", 4, 2, ("A", "B", "C"), [(1, ["p"])])
        with self.assertRaisesMessage(UnsupportedGuidedNotesLayout, "headers"):
            parse_workbook(data)
