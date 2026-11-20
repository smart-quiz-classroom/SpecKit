from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import Account
from apps.guided_notes.services import load_import
from django.core.files.uploadedfile import SimpleUploadedFile


SAMPLES = Path(__file__).resolve().parents[2] / "samples" / "guided-notes"


class TeacherImportViewTests(TestCase):
    def setUp(self):
        self.storage_dir = TemporaryDirectory()
        self.storage_settings = override_settings(MEDIA_ROOT=self.storage_dir.name)
        self.storage_settings.enable()
        self.teacher = Account.objects.create_teacher(
            username="teacher", password="teacher-password"
        )
        self.student = Account.objects.create_student(
            username="student", password="student-password"
        )

    def tearDown(self):
        self.storage_settings.disable()
        self.storage_dir.cleanup()

    def test_teacher_upload_returns_mapping_and_keeps_original_copy(self):
        self.client.force_login(self.teacher)
        source_bytes = (SAMPLES / "single-question.xlsx").read_bytes()
        response = self.client.post(
            reverse("guided_notes:import_workbook"),
            {"workbook": SimpleUploadedFile("class.xlsx", source_bytes)},
        )

        self.assertEqual(response.status_code, 302)
        detail = self.client.get(response.url)
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Prompt regions")
        import_id = response.url.rstrip("/").split("/")[-1]
        imported = load_import(import_id, owner=self.teacher)
        self.assertEqual(imported.prompt_count, 6)
        from django.core.files.storage import default_storage
        with default_storage.open(imported.source_path, "rb") as stored:
            self.assertEqual(stored.read(), source_bytes)

    def test_student_is_forbidden_from_import_pages(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("guided_notes:import_workbook"))
        self.assertEqual(response.status_code, 403)
