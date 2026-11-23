"""Teacher pages for connecting Google, importing a sheet, and writing answers back."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Account, Team, TeamMembership
from apps.activities.models import Activity, Question
from apps.guided_notes import google_auth
from apps.guided_notes.google_auth import client_for_request as real_client_for_request
from apps.guided_notes.exceptions import GoogleNotConnected
from apps.guided_notes.google_sheets import spreadsheet_url
from apps.guided_notes.services import load_import
from apps.operation_log.models import OperationLog
from apps.scoring.models import Score
from apps.submissions.models import Answer, AnswerTime
from tests.guided_notes.sheets_fakes import FakeSheetsClient, sample_spreadsheet

SHEET_ID = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"
CLIENT_CONFIG = {"web": {
    "client_id": "test-client.apps.googleusercontent.com",
    "client_secret": "test-only-placeholder",
    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
    "token_uri": "https://oauth2.googleapis.com/token",
    "redirect_uris": ["http://127.0.0.1:8000/manage/guided-notes/google/callback/"],
}}


class GoogleSheetsViewTestCase(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        secrets = Path(self.temp.name) / "client_secret_test.json"
        secrets.write_text(json.dumps(CLIENT_CONFIG), encoding="utf-8")
        self.override = override_settings(MEDIA_ROOT=self.temp.name, GOOGLE_OAUTH_CLIENT_SECRETS_FILE=str(secrets))
        self.override.enable()
        self.teacher = Account.objects.create_teacher(username="teacher", password="x")
        self.student = Account.objects.create_student(username="student", password="x")
        self.fake = FakeSheetsClient(sample_spreadsheet(spreadsheet_id=SHEET_ID))
        patcher = patch("apps.guided_notes.views.google_auth.client_for_request", return_value=self.fake)
        self.client_for_request = patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self.override.disable()
        self.temp.cleanup()

    def connect(self):
        self.client.force_login(self.teacher)
        session = self.client.session
        session[google_auth.CREDENTIALS_KEY] = "{}"
        session.save()


class ImportPageTests(GoogleSheetsViewTestCase):
    def test_not_configured_explains_setup(self):
        self.client.force_login(self.teacher)
        with override_settings(GOOGLE_OAUTH_CLIENT_SECRETS_FILE=""):
            response = self.client.get(reverse("guided_notes:import_sheet"))
        self.assertContains(response, "GOOGLE_OAUTH_CLIENT_SECRETS_FILE")
        self.assertNotContains(response, 'name="spreadsheet_id"')

    def test_must_connect_before_importing(self):
        self.client.force_login(self.teacher)
        response = self.client.get(reverse("guided_notes:import_sheet"))
        self.assertContains(response, reverse("guided_notes:google_connect"))
        self.assertNotContains(response, 'name="spreadsheet_id"')

    def test_connected_teacher_sees_drive_spreadsheets_without_pasting_links(self):
        self.connect()
        page = self.client.get(reverse("guided_notes:import_sheet"))
        self.assertContains(page, "Guided Notes")
        self.assertContains(page, f'name="spreadsheet_id" value="{SHEET_ID}"')
        self.assertContains(page, "2026-11-23")
        self.assertNotContains(page, 'name="sheet_url"')

    def test_search_filters_the_list(self):
        self.connect()
        page = self.client.get(reverse("guided_notes:import_sheet"), {"q": "nothing like this"})
        self.assertEqual(self.fake.searches[-1], "nothing like this")
        self.assertContains(page, "No spreadsheets match")
        self.assertNotContains(page, 'name="spreadsheet_id"')

    def test_import_reads_the_sheet_and_shows_mapping(self):
        self.connect()
        response = self.client.post(reverse("guided_notes:import_sheet"), {"spreadsheet_id": SHEET_ID})
        self.assertEqual(response.status_code, 302)
        import_id = response.url.rstrip("/").split("/")[-1]
        imported = load_import(import_id, owner=self.teacher)
        self.assertEqual((imported.spreadsheet_id, imported.prompt_count), (SHEET_ID, 6))
        detail = self.client.get(response.url)
        self.assertContains(detail, "Prompt regions")
        self.assertContains(detail, spreadsheet_url(SHEET_ID))
        self.assertTrue(OperationLog.objects.filter(operation="guided_notes_import",
                                                    details__spreadsheet_id=SHEET_ID).exists())

    def test_view_only_spreadsheet_is_marked_and_refused_at_import(self):
        self.fake.view_only.add(SHEET_ID)
        self.connect()
        page = self.client.get(reverse("guided_notes:import_sheet"))
        self.assertContains(page, "View only")
        self.assertNotContains(page, f'name="spreadsheet_id" value="{SHEET_ID}"')
        response = self.client.post(reverse("guided_notes:import_sheet"), {"spreadsheet_id": SHEET_ID})
        self.assertContains(response, "Make a copy")
        self.assertFalse(OperationLog.objects.filter(operation="guided_notes_import").exists())

    def test_invalid_or_missing_spreadsheet_shows_errors(self):
        self.connect()
        response = self.client.post(reverse("guided_notes:import_sheet"), {"spreadsheet_id": "notes.xlsx"})
        self.assertContains(response, "Choose a spreadsheet from your Google Drive.")
        response = self.client.post(reverse("guided_notes:import_sheet"), {"spreadsheet_id": "0" * 30})
        self.assertContains(response, "was not found")

    def test_expired_authorization_disconnects(self):
        self.connect()
        self.client_for_request.side_effect = GoogleNotConnected("Connect your Google account first.")
        response = self.client.post(reverse("guided_notes:import_sheet"), {"spreadsheet_id": SHEET_ID})
        self.assertContains(response, "Connect your Google account first.")
        self.assertNotIn(google_auth.CREDENTIALS_KEY, self.client.session)

    def test_students_cannot_use_google_pages(self):
        self.client.force_login(self.student)
        for name in ["import_sheet", "google_connect", "google_callback"]:
            self.assertEqual(self.client.get(reverse(f"guided_notes:{name}")).status_code, 403)
        self.assertEqual(self.client.post(reverse("guided_notes:google_disconnect")).status_code, 403)


class GoogleOAuthTests(GoogleSheetsViewTestCase):
    def test_connect_redirects_to_google_with_pkce_and_state(self):
        self.client.force_login(self.teacher)
        response = self.client.get(reverse("guided_notes:google_connect"), {"next": "/teacher/activities/"})
        self.assertEqual(response.status_code, 302)
        target = urlsplit(response.url)
        query = parse_qs(target.query)
        self.assertEqual(target.netloc, "accounts.google.com")
        self.assertEqual(query["scope"], ["https://www.googleapis.com/auth/spreadsheets "
                                          "https://www.googleapis.com/auth/drive.metadata.readonly"])
        self.assertEqual(query["redirect_uri"], [CLIENT_CONFIG["web"]["redirect_uris"][0]])
        self.assertEqual(query["access_type"], ["offline"])
        self.assertIn("code_challenge", query)
        session = self.client.session
        self.assertEqual(session[google_auth.STATE_KEY], query["state"][0])
        self.assertTrue(session[google_auth.VERIFIER_KEY])
        self.assertEqual(session[google_auth.NEXT_KEY], "/teacher/activities/")

    def test_connect_ignores_offsite_next(self):
        self.client.force_login(self.teacher)
        self.client.get(reverse("guided_notes:google_connect"), {"next": "https://evil.example/"})
        self.assertEqual(self.client.session[google_auth.NEXT_KEY], reverse("guided_notes:import_sheet"))

    def test_callback_with_wrong_state_is_rejected(self):
        self.client.force_login(self.teacher)
        self.client.get(reverse("guided_notes:google_connect"))
        response = self.client.get(reverse("guided_notes:google_callback"), {"state": "forged", "code": "x"},
                                   follow=True)
        self.assertContains(response, "could not be verified")
        self.assertNotIn(google_auth.CREDENTIALS_KEY, self.client.session)

    def test_callback_stores_credentials_in_session_only(self):
        self.client.force_login(self.teacher)
        self.client.get(reverse("guided_notes:google_connect"), {"next": "/teacher/activities/"})
        state = self.client.session[google_auth.STATE_KEY]
        verifier = self.client.session[google_auth.VERIFIER_KEY]

        class FakeFlow:
            code_verifier = None
            oauth2session = type("Session", (), {"token": {"scope": google_auth.SCOPES}})()

            def fetch_token(self, authorization_response):
                assert "code=abc" in authorization_response
                self.verifier_used = self.code_verifier

            class credentials:  # noqa: N801 - mimics the google-auth attribute
                @staticmethod
                def to_json():
                    return '{"token": "t", "refresh_token": "r"}'

        flow = FakeFlow()
        with patch("apps.guided_notes.google_auth.build_flow", return_value=flow) as build:
            response = self.client.get(reverse("guided_notes:google_callback"), {"state": state, "code": "abc"})
        build.assert_called_once_with(state=state)
        self.assertEqual(flow.verifier_used, verifier)
        self.assertRedirects(response, "/teacher/activities/", fetch_redirect_response=False)
        stored = json.loads(self.client.session[google_auth.CREDENTIALS_KEY])
        self.assertEqual(stored["refresh_token"], "r")
        self.assertEqual(stored["scopes"], google_auth.SCOPES)
        self.assertNotIn("refresh_token", response.cookies.output())

    def test_partially_granted_access_is_not_stored(self):
        self.client.force_login(self.teacher)
        self.client.get(reverse("guided_notes:google_connect"))
        state = self.client.session[google_auth.STATE_KEY]

        class PartialFlow:
            code_verifier = None
            oauth2session = type("Session", (), {"token": {"scope": google_auth.SCOPES[:1]}})()

            def fetch_token(self, authorization_response):
                pass

            class credentials:  # noqa: N801
                @staticmethod
                def to_json():
                    return '{"token": "t", "refresh_token": "r"}'

        with patch("apps.guided_notes.google_auth.build_flow", return_value=PartialFlow()):
            response = self.client.get(reverse("guided_notes:google_callback"), {"state": state, "code": "abc"},
                                       follow=True)
        self.assertContains(response, "Some access was not granted")
        self.assertNotIn(google_auth.CREDENTIALS_KEY, self.client.session)

    def test_credentials_from_before_drive_access_require_reconnect(self):
        from django.test import RequestFactory

        request = RequestFactory().get("/")
        request.session = {google_auth.CREDENTIALS_KEY: json.dumps({
            "token": "t", "refresh_token": "r", "client_id": "c", "client_secret": "s",
            "token_uri": "https://oauth2.googleapis.com/token",
            "scopes": ["https://www.googleapis.com/auth/spreadsheets"]})}
        with self.assertRaisesMessage(GoogleNotConnected, "Reconnect your Google account"):
            real_client_for_request(request)

    def test_disconnect_clears_credentials(self):
        self.connect()
        self.client.post(reverse("guided_notes:google_disconnect"))
        self.assertNotIn(google_auth.CREDENTIALS_KEY, self.client.session)


class ExportViewTests(GoogleSheetsViewTestCase):
    def setUp(self):
        super().setUp()
        self.connect()
        response = self.client.post(reverse("guided_notes:import_sheet"), {"spreadsheet_id": SHEET_ID})
        self.imported = load_import(response.url.rstrip("/").split("/")[-1], owner=self.teacher)
        team = Team.objects.create(name="Team A")
        TeamMembership.objects.create(account=self.student, team=team)
        self.activity = Activity.objects.create(teacher=self.teacher, title="Export", state=Activity.State.ENDED,
                                                guided_notes_import_id=self.imported.import_id)
        for index, prompt in enumerate(self.imported.prompts):
            question = Question.objects.create(activity=self.activity, number=prompt.section_number,
                                               sub_item=prompt.sub_item or "", expected_answer="x")
            if index == 1:
                continue  # Nobody answered question 2 correctly.
            answer = Answer.objects.create(team=team, question=question, text=f"answer-{index}", is_correct=True)
            AnswerTime.objects.create(answer=answer, submitted_at=timezone.now())
            Score.objects.create(answer=answer, speed_rank=1, speed_points=3)

    def test_writes_winning_answers_into_the_original_sheet(self):
        response = self.client.post(reverse("guided_notes:export_activity", args=[self.activity.pk]), follow=True)
        self.assertContains(response, "Wrote 5 winning answer(s)")
        self.assertContains(response, spreadsheet_url(SHEET_ID))
        self.assertEqual(self.fake.cell(SHEET_ID, "學習單", "G5"), "answer-0")
        self.assertIsNone(self.fake.cell(SHEET_ID, "學習單", "G7"))
        self.assertEqual(self.fake.cell(SHEET_ID, "學習單", "G15"), "answer-5")
        self.assertEqual(OperationLog.objects.filter(activity=self.activity,
                                                     operation="guided_notes_export").count(), 1)

    def test_second_export_reports_error_and_keeps_sheet(self):
        url = reverse("guided_notes:export_activity", args=[self.activity.pk])
        self.client.post(url)
        response = self.client.post(url, follow=True)
        self.assertContains(response, "Export failed")
        self.assertEqual(len(self.fake.writes), 1)
        failure = OperationLog.objects.get(activity=self.activity, operation="guided_notes_export_failed")
        self.assertEqual(failure.details["error_type"], "UnsafeAnswerTarget")
        self.assertIn("not blank", failure.details["error"])

    def test_export_requires_connected_google_account(self):
        self.client_for_request.side_effect = GoogleNotConnected("Connect your Google account first.")
        response = self.client.post(reverse("guided_notes:export_activity", args=[self.activity.pk]), follow=True)
        self.assertContains(response, "Connect your Google account first.")
        self.assertEqual(self.fake.writes, [])
        self.assertTrue(OperationLog.objects.filter(operation="guided_notes_export_failed",
                                                    details__error_type="GoogleNotConnected").exists())
