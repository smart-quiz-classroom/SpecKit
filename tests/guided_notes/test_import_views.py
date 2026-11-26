"""Teacher pages for importing a sheet by link and writing the fastest answers back."""
from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import NoReverseMatch, reverse
from django.utils import timezone

from apps.accounts.models import Account, Team, TeamMembership
from apps.activities.models import Activity, Question
from apps.guided_notes import google_auth
from apps.guided_notes.exceptions import GoogleNotConfigured
from apps.guided_notes.google_sheets import SCOPES, spreadsheet_url
from apps.guided_notes.services import load_import
from apps.operation_log.models import OperationLog
from apps.scoring.models import Score
from apps.submissions.models import Answer, AnswerTime
from tests.guided_notes.sheets_fakes import FakeSheetsClient, sample_spreadsheet

SHEET_ID = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"
SHEET_LINK = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit?usp=sharing"
SERVICE_EMAIL = "quiz-bot@test-project.iam.gserviceaccount.com"


class GoogleSheetsViewTestCase(TestCase):
    patch_client = True

    def setUp(self):
        self.temp = TemporaryDirectory()
        key = Path(self.temp.name) / "service-account-test.json"
        # Placeholder content only; the client factory is patched in these tests.
        key.write_text(json.dumps({"type": "service_account", "client_email": SERVICE_EMAIL}), encoding="utf-8")
        self.key_path = str(key)
        self.override = override_settings(MEDIA_ROOT=self.temp.name, GOOGLE_SERVICE_ACCOUNT_FILE=self.key_path)
        self.override.enable()
        self.teacher = Account.objects.create_teacher(username="teacher", password="x")
        self.student = Account.objects.create_student(username="student", password="x")
        self.fake = FakeSheetsClient(sample_spreadsheet(spreadsheet_id=SHEET_ID))
        if self.patch_client:
            patcher = patch("apps.guided_notes.views.google_auth.get_client", return_value=self.fake)
            self.get_client = patcher.start()
            self.addCleanup(patcher.stop)

    def tearDown(self):
        self.override.disable()
        self.temp.cleanup()


class ImportPageTests(GoogleSheetsViewTestCase):
    def test_not_configured_explains_setup(self):
        self.client.force_login(self.teacher)
        with override_settings(GOOGLE_SERVICE_ACCOUNT_FILE=""):
            response = self.client.get(reverse("guided_notes:import_sheet"))
        self.assertContains(response, "GOOGLE_SERVICE_ACCOUNT_FILE")
        self.assertNotContains(response, 'name="sheet_url"')

    def test_wrong_key_path_is_shown(self):
        self.client.force_login(self.teacher)
        with override_settings(GOOGLE_SERVICE_ACCOUNT_FILE="C:/nowhere/key.json"):
            response = self.client.get(reverse("guided_notes:import_sheet"))
        self.assertContains(response, "C:/nowhere/key.json")

    def test_teacher_pastes_a_link_without_signing_in_to_google(self):
        self.client.force_login(self.teacher)
        page = self.client.get(reverse("guided_notes:import_sheet"))
        self.assertContains(page, 'name="sheet_url"')
        self.assertContains(page, "知道連結的任何人")
        self.assertNotContains(page, "連接 Google 帳號")

    def test_import_reads_the_linked_sheet_and_shows_mapping(self):
        self.client.force_login(self.teacher)
        response = self.client.post(reverse("guided_notes:import_sheet"), {"sheet_url": SHEET_LINK})
        self.assertEqual(response.status_code, 302)
        import_id = response.url.rstrip("/").split("/")[-1]
        imported = load_import(import_id, owner=self.teacher)
        self.assertEqual((imported.spreadsheet_id, imported.prompt_count), (SHEET_ID, 6))
        detail = self.client.get(response.url)
        self.assertContains(detail, "題目數")
        self.assertContains(detail, spreadsheet_url(SHEET_ID))
        self.assertTrue(OperationLog.objects.filter(operation="guided_notes_import",
                                                    details__spreadsheet_id=SHEET_ID).exists())

    def test_view_only_link_is_refused_with_sharing_instructions(self):
        self.fake.view_only.add(SHEET_ID)
        self.client.force_login(self.teacher)
        response = self.client.post(reverse("guided_notes:import_sheet"), {"sheet_url": SHEET_LINK})
        self.assertContains(response, "知道連結的任何人")
        self.assertContains(response, "編輯者")
        self.assertFalse(OperationLog.objects.filter(operation="guided_notes_import").exists())

    def test_invalid_or_unknown_link_shows_errors(self):
        self.client.force_login(self.teacher)
        response = self.client.post(reverse("guided_notes:import_sheet"), {"sheet_url": "notes.xlsx"})
        self.assertContains(response, "請貼上 Google Sheets 試算表的連結")
        self.assertContains(response, 'value="notes.xlsx"')
        response = self.client.post(reverse("guided_notes:import_sheet"),
                                    {"sheet_url": f"https://docs.google.com/spreadsheets/d/{'0' * 30}/edit"})
        self.assertContains(response, "找不到這份試算表")

    def test_invalid_service_account_is_reported(self):
        self.get_client.side_effect = GoogleNotConfigured("Google 服務帳號的金鑰檔無法讀取或格式不正確。")
        self.client.force_login(self.teacher)
        response = self.client.post(reverse("guided_notes:import_sheet"), {"sheet_url": SHEET_LINK})
        self.assertContains(response, "金鑰檔無法讀取")

    def test_students_cannot_import(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("guided_notes:import_sheet")).status_code, 403)
        self.assertEqual(self.client.post(reverse("guided_notes:import_sheet"),
                                          {"sheet_url": SHEET_LINK}).status_code, 403)

    def test_google_account_sign_in_routes_are_gone(self):
        for name in ["google_connect", "google_callback", "google_disconnect"]:
            with self.subTest(name=name), self.assertRaises(NoReverseMatch):
                reverse(f"guided_notes:{name}")


class ServiceAccountTests(GoogleSheetsViewTestCase):
    patch_client = False

    def test_reads_the_service_account_email(self):
        self.assertTrue(google_auth.configured())
        self.assertEqual(google_auth.service_account_email(), SERVICE_EMAIL)

    def test_client_uses_the_key_file_with_sheets_scopes(self):
        with patch("google.oauth2.service_account.Credentials.from_service_account_file",
                   return_value=object()) as load:
            client = google_auth.get_client()
        load.assert_called_once_with(self.key_path, scopes=SCOPES)
        self.assertIsNotNone(client.session)

    def test_missing_or_broken_key_is_a_clear_error(self):
        with override_settings(GOOGLE_SERVICE_ACCOUNT_FILE=""):
            with self.assertRaisesMessage(GoogleNotConfigured, "尚未設定 Google 服務帳號"):
                google_auth.get_client()
        with self.assertRaisesMessage(GoogleNotConfigured, "金鑰檔無法讀取"):
            google_auth.get_client()  # The placeholder file has no private key.


class ExportViewTests(GoogleSheetsViewTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.teacher)
        response = self.client.post(reverse("guided_notes:import_sheet"), {"sheet_url": SHEET_LINK})
        self.imported = load_import(response.url.rstrip("/").split("/")[-1], owner=self.teacher)
        fast, slow = Team.objects.create(name="Team A"), Team.objects.create(name="Team B")
        TeamMembership.objects.create(account=self.student, team=fast)
        self.activity = Activity.objects.create(teacher=self.teacher, title="Export", state=Activity.State.ENDED,
                                                guided_notes_import_id=self.imported.import_id)
        now = timezone.now()
        for index, prompt in enumerate(self.imported.prompts):
            question = Question.objects.create(activity=self.activity, number=prompt.section_number,
                                               sub_item=prompt.sub_item or "", expected_answer="x")
            if index == 1:
                continue  # Nobody answered question 2.
            # Team A is always faster; on question 1 it is wrong and Team B is right.
            wrong = index == 0
            first = Answer.objects.create(team=fast, question=question, text=f"fast-{index}", is_correct=not wrong)
            AnswerTime.objects.create(answer=first, submitted_at=now)
            Score.objects.create(answer=first, rank=None if wrong else 1, points=0 if wrong else 3)
            second = Answer.objects.create(team=slow, question=question, text=f"slow-{index}", is_correct=True)
            AnswerTime.objects.create(answer=second, submitted_at=now + timedelta(seconds=1))
            Score.objects.create(answer=second, rank=1 if wrong else 2, points=3 if wrong else 2)

    def test_writes_the_fastest_answers_even_when_wrong(self):
        response = self.client.post(reverse("guided_notes:export_activity", args=[self.activity.pk]), follow=True)
        self.assertContains(response, "已將 5 格「最快送出」的答案寫回")
        self.assertEqual(self.fake.cell(SHEET_ID, "學習單", "G5"), "fast-0")  # Fastest, though wrong.
        self.assertIsNone(self.fake.cell(SHEET_ID, "學習單", "G7"))
        self.assertEqual(self.fake.cell(SHEET_ID, "學習單", "G15"), "fast-5")
        self.assertEqual(OperationLog.objects.filter(activity=self.activity,
                                                     operation="guided_notes_export").count(), 1)

    def test_results_page_names_the_team_whose_answer_is_written(self):
        response = self.client.get(reverse("results:activity_results", args=[self.activity.pk]))
        self.assertContains(response, "寫回 Google Sheets 的答案：Team A")

    def test_second_export_reports_error_and_keeps_sheet(self):
        url = reverse("guided_notes:export_activity", args=[self.activity.pk])
        self.client.post(url)
        response = self.client.post(url, follow=True)
        self.assertContains(response, "寫回失敗")
        self.assertEqual(len(self.fake.writes), 1)
        failure = OperationLog.objects.get(activity=self.activity, operation="guided_notes_export_failed")
        self.assertEqual(failure.details["error_type"], "UnsafeAnswerTarget")
        self.assertIn("不是空白", failure.details["error"])

    def test_export_reports_missing_service_account(self):
        self.get_client.side_effect = GoogleNotConfigured("尚未設定 Google 服務帳號。")
        response = self.client.post(reverse("guided_notes:export_activity", args=[self.activity.pk]), follow=True)
        self.assertContains(response, "尚未設定 Google 服務帳號")
        self.assertEqual(self.fake.writes, [])
        self.assertTrue(OperationLog.objects.filter(operation="guided_notes_export_failed",
                                                    details__error_type="GoogleNotConfigured").exists())
