from pathlib import Path

from django.test import SimpleTestCase

from apps.guided_notes.layout_parser import parse_workbook


SAMPLES = Path(__file__).resolve().parents[2] / "samples" / "guided-notes"


class GroupAndSingleImportTests(SimpleTestCase):
    def test_group_and_single_sample_retains_six_prompt_regions(self):
        source = (SAMPLES / "group-and-single.xlsx").read_bytes()
        imported = parse_workbook(source)

        self.assertEqual(imported.prompt_count, 6)
        self.assertEqual(imported.section_count, 4)
        self.assertEqual(imported.layout_kind, "group_question_plus_single_question")
        self.assertEqual(
            [entry.section_number for entry in imported.prompts],
            ["1", "1", "2", "2", "3", "4"],
        )
        self.assertEqual(
            [entry.sub_item for entry in imported.prompts],
            ["1", "2", "1", "2", None, None],
        )
        self.assertEqual(
            [entry.marker_text for entry in imported.prompts],
            ["\uff081\uff09", "\uff082\uff09", "\uff081\uff09", "\uff082\uff09", None, None],
        )
        self.assertEqual(
            [entry.answer_target["range"] for entry in imported.prompts],
            ["H5", "H6", "H8", "H9", "G11:H11", "G13:H13"],
        )
        self.assertTrue(all(entry.prompt_text for entry in imported.prompts))
