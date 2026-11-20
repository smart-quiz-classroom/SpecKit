from pathlib import Path

from django.test import SimpleTestCase

from apps.guided_notes.exceptions import ImportIntegrityError
from apps.guided_notes.exporter import write_answers_to_copy
from apps.guided_notes.layout_parser import parse_workbook
from tests.guided_notes.workbook_assertions import assert_workbook_preserved


SAMPLES = Path(__file__).resolve().parents[2] / "samples" / "guided-notes"


class ExportMappingTests(SimpleTestCase):
    def test_answers_write_to_mapped_blanks_in_a_new_copy_only(self):
        source_bytes = (SAMPLES / "group-and-single.xlsx").read_bytes()
        imported = parse_workbook(source_bytes)
        answers = {
            imported.prompts[0].prompt_id: "CPU",
            imported.prompts[4].prompt_id: "Binary",
        }

        output_bytes = write_answers_to_copy(source_bytes, imported, answers)

        self.assertNotEqual(output_bytes, source_bytes)
        self.assertEqual((SAMPLES / "group-and-single.xlsx").read_bytes(), source_bytes)
        assert_workbook_preserved(
            self,
            source_bytes,
            output_bytes,
            target_cells={"H5", "G11", "H11"},
        )

    def test_writeback_rejects_unknown_prompt_ids(self):
        source_bytes = (SAMPLES / "single-question.xlsx").read_bytes()
        imported = parse_workbook(source_bytes)
        with self.assertRaises(KeyError):
            write_answers_to_copy(source_bytes, imported, {"unknown": "answer"})

    def test_writeback_rejects_a_source_that_does_not_match_the_mapping(self):
        source_bytes = (SAMPLES / "single-question.xlsx").read_bytes()
        other_source = (SAMPLES / "group-and-single.xlsx").read_bytes()
        imported = parse_workbook(source_bytes)

        with self.assertRaises(ImportIntegrityError):
            write_answers_to_copy(other_source, imported, {})
