from pathlib import Path

from django.test import SimpleTestCase

from apps.guided_notes.layout_parser import parse_workbook


SAMPLES = Path(__file__).resolve().parents[2] / "samples" / "guided-notes"


class SingleQuestionImportTests(SimpleTestCase):
    def test_single_question_sample_maps_six_numbered_prompts_and_answers(self):
        source = (SAMPLES / "single-question.xlsx").read_bytes()
        imported = parse_workbook(source)

        self.assertEqual(imported.worksheet_name, "\u5b78\u7fd2\u55ae")
        self.assertEqual(imported.prompt_count, 6)
        self.assertEqual(imported.section_count, 6)
        self.assertEqual(imported.layout_kind, "single_question")
        self.assertEqual(
            [entry.section_number for entry in imported.prompts],
            ["1", "2", "3", "4", "5", "6"],
        )
        self.assertTrue(all(entry.prompt_text for entry in imported.prompts))
        self.assertTrue(all(entry.sub_item is None for entry in imported.prompts))
        self.assertEqual(
            [entry.answer_target["range"] for entry in imported.prompts],
            ["G5:H5", "G7:H7", "G9:H9", "G11:H11", "G13:H13", "G15:H15"],
        )
        self.assertEqual(len({entry.prompt_id for entry in imported.prompts}), 6)
        self.assertEqual(len({entry.source_locator["prompt_range"] for entry in imported.prompts}), 6)
