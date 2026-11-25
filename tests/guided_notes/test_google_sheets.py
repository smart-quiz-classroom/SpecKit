"""Google Sheets adapter: link parsing, API calls, grid conversion, write-back."""
from pathlib import Path
from tempfile import TemporaryDirectory

import requests
from django.test import SimpleTestCase, TestCase, override_settings

from apps.accounts.models import Account
from apps.guided_notes.exceptions import (
    GoogleNotConnected,
    GoogleSheetNotFound,
    GoogleSheetsAccessDenied,
    GoogleSheetsError,
    ImportIntegrityError,
    InvalidSpreadsheetUrl,
    UnsafeAnswerTarget,
)
from apps.guided_notes.google_sheets import (
    API_ROOT,
    SheetsClient,
    a1_range,
    parse_spreadsheet_id,
    restore_titles,
    spreadsheet_to_workbook,
    spreadsheet_url,
)
from apps.guided_notes.layout_parser import parse_workbook
from apps.guided_notes.services import export_answers_to_sheet, import_google_sheet
from tests.guided_notes.sheets_fakes import SAMPLES, FakeSheetsClient, sample_spreadsheet

SHEET_ID = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"


class SpreadsheetLinkTests(SimpleTestCase):
    def test_accepts_edit_share_and_bare_ids(self):
        for value in [
            f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit#gid=0",
            f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit?usp=sharing",
            f"  https://docs.google.com/spreadsheets/u/1/d/{SHEET_ID}  ",
            SHEET_ID,
        ]:
            with self.subTest(value=value):
                self.assertEqual(parse_spreadsheet_id(value), SHEET_ID)
        self.assertEqual(spreadsheet_url(SHEET_ID), f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit")

    def test_rejects_other_links(self):
        for value in ["", "https://example.com/file.xlsx", "notes.xlsx", "https://docs.google.com/document/d/x/edit"]:
            with self.subTest(value=value), self.assertRaises(InvalidSpreadsheetUrl):
                parse_spreadsheet_id(value)

    def test_a1_range_quotes_sheet_names(self):
        self.assertEqual(a1_range("學習單", "G5"), "'學習單'!G5")
        self.assertEqual(a1_range("Bob's notes", "H6"), "'Bob''s notes'!H6")


class GridConversionTests(SimpleTestCase):
    def test_samples_parse_identically_from_google_sheets_grid(self):
        for name in ["single-question.xlsx", "group-and-single.xlsx"]:
            with self.subTest(sample=name):
                direct = parse_workbook((SAMPLES / name).read_bytes())
                data, titles = spreadsheet_to_workbook(sample_spreadsheet(name))
                via_sheets = restore_titles(parse_workbook(data), titles)
                self.assertEqual(via_sheets.worksheet_name, "學習單")
                self.assertEqual(
                    [(p.prompt_id, p.prompt_text, p.answer_target) for p in via_sheets.prompts],
                    [(p.prompt_id, p.prompt_text, p.answer_target) for p in direct.prompts],
                )

    def test_titles_that_are_invalid_in_excel_are_restored(self):
        spreadsheet = sample_spreadsheet()
        long_title = "Week 12: notes [draft] / final version for the class"
        spreadsheet["sheets"][0]["properties"]["title"] = long_title
        data, titles = spreadsheet_to_workbook(spreadsheet)
        parsed = restore_titles(parse_workbook(data), titles)
        self.assertEqual(parsed.worksheet_name, long_title)
        self.assertTrue(all(p.answer_target["worksheet_name"] == long_title for p in parsed.prompts))

    def test_hidden_sheets_are_ignored(self):
        spreadsheet = sample_spreadsheet()
        copy = {**spreadsheet["sheets"][0], "properties": {"sheetId": 9, "title": "Old copy", "hidden": True}}
        spreadsheet["sheets"].append(copy)
        data, titles = spreadsheet_to_workbook(spreadsheet)
        self.assertEqual(restore_titles(parse_workbook(data), titles).worksheet_name, "學習單")


class _Response:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload


class _Session:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    def get(self, url, **kwargs):
        return self._respond("get", url, kwargs)

    def post(self, url, **kwargs):
        return self._respond("post", url, kwargs)

    def _respond(self, method, url, kwargs):
        self.calls.append((method, url, kwargs))
        if self.error:
            raise self.error
        return self.response


class SheetsClientTests(SimpleTestCase):
    def test_reads_grid_data_with_values_and_merges(self):
        session = _Session(_Response(200, {"spreadsheetId": SHEET_ID}))
        SheetsClient(session).get_spreadsheet(SHEET_ID)
        method, url, kwargs = session.calls[0]
        self.assertEqual((method, url), ("get", f"{API_ROOT}/{SHEET_ID}"))
        self.assertEqual(kwargs["params"]["includeGridData"], "true")
        self.assertIn("merges", kwargs["params"]["fields"])
        self.assertIn("effectiveValue", kwargs["params"]["fields"])

    def test_lists_spreadsheets_from_drive_newest_first(self):
        session = _Session(_Response(200, {"files": [{"id": SHEET_ID, "name": "Week 12"}]}))
        files = SheetsClient(session).list_spreadsheets()
        self.assertEqual(files, [{"id": SHEET_ID, "name": "Week 12"}])
        method, url, kwargs = session.calls[0]
        self.assertEqual((method, url), ("get", "https://www.googleapis.com/drive/v3/files"))
        self.assertEqual(kwargs["params"]["q"],
                         "mimeType='application/vnd.google-apps.spreadsheet' and trashed=false")
        self.assertEqual(kwargs["params"]["orderBy"], "modifiedTime desc")
        self.assertNotIn("webContentLink", kwargs["params"]["fields"])

    def test_search_terms_are_escaped_in_the_drive_query(self):
        session = _Session(_Response(200, {}))
        SheetsClient(session).list_spreadsheets(r"Bob's \ notes")  # one quote, one backslash
        query = session.calls[0][2]["params"]["q"]
        # Drive query syntax: each ' and \ inside a string literal is preceded by a backslash.
        self.assertTrue(query.endswith(r" and name contains 'Bob\'s \\ notes'"), query)

    def test_drive_listing_forbidden_explains_drive_api(self):
        with self.assertRaisesMessage(GoogleSheetsAccessDenied, "Google Drive API is enabled"):
            SheetsClient(_Session(_Response(403))).list_spreadsheets()

    def test_writes_raw_text_so_answers_are_never_formulas(self):
        session = _Session(_Response(200, {}))
        SheetsClient(session).write_values(SHEET_ID, {"'學習單'!G5": "=1+1"})
        method, url, kwargs = session.calls[0]
        self.assertEqual((method, url), ("post", f"{API_ROOT}/{SHEET_ID}/values:batchUpdate"))
        self.assertEqual(kwargs["json"], {"valueInputOption": "RAW",
                                          "data": [{"range": "'學習單'!G5", "values": [["=1+1"]]}]})

    def test_http_errors_become_clear_messages(self):
        for status, error in [(401, GoogleNotConnected), (403, GoogleSheetsAccessDenied),
                              (404, GoogleSheetNotFound), (500, GoogleSheetsError)]:
            with self.subTest(status=status), self.assertRaises(error):
                SheetsClient(_Session(_Response(status))).get_spreadsheet(SHEET_ID)

    def test_forbidden_write_includes_googles_reason(self):
        response = _Response(403, {"error": {"message": "The caller does not have permission"}})
        with self.assertRaisesMessage(GoogleSheetsAccessDenied, "(Google: The caller does not have permission)"):
            SheetsClient(_Session(response)).write_values(SHEET_ID, {"'學習單'!G5": "x"})

    def test_can_edit_reads_drive_capabilities(self):
        session = _Session(_Response(200, {"name": "Week 12", "capabilities": {"canEdit": False}}))
        self.assertEqual(SheetsClient(session).can_edit(SHEET_ID), (False, "Week 12"))
        method, url, kwargs = session.calls[0]
        self.assertEqual(url, f"https://www.googleapis.com/drive/v3/files/{SHEET_ID}")
        self.assertIn("capabilities(canEdit)", kwargs["params"]["fields"])

    def test_network_failure_is_reported(self):
        with self.assertRaisesMessage(GoogleSheetsError, "Could not reach Google Sheets"):
            SheetsClient(_Session(error=requests.ConnectionError())).get_spreadsheet(SHEET_ID)

    def test_google_auth_library_errors_become_clear_messages(self):
        from google.auth.exceptions import DefaultCredentialsError, TransportError

        with self.assertRaisesMessage(GoogleSheetsError, "Could not reach Google Sheets"):
            SheetsClient(_Session(error=TransportError("dns"))).get_spreadsheet(SHEET_ID)
        with self.assertRaises(GoogleNotConnected):
            SheetsClient(_Session(error=DefaultCredentialsError("bad"))).write_values(SHEET_ID, {})


class ExportToSheetTests(TestCase):
    def setUp(self):
        self.media = TemporaryDirectory()
        self.settings_override = override_settings(MEDIA_ROOT=self.media.name)
        self.settings_override.enable()
        self.teacher = Account.objects.create_teacher(username="sheet-teacher", password="x")
        self.client_api = FakeSheetsClient(sample_spreadsheet("group-and-single.xlsx", spreadsheet_id=SHEET_ID))
        self.imported = import_google_sheet(spreadsheet_url(SHEET_ID), owner=self.teacher, client=self.client_api)

    def tearDown(self):
        self.settings_override.disable()
        self.media.cleanup()

    def test_import_records_the_spreadsheet(self):
        self.assertEqual(self.imported.spreadsheet_id, SHEET_ID)
        self.assertEqual(self.imported.spreadsheet_title, "Guided Notes")
        self.assertEqual(self.imported.prompt_count, 6)
        self.assertEqual(self.imported.section_count, 4)

    def test_writes_into_original_cells_beside_markers_and_merged_areas(self):
        written = export_answers_to_sheet(self.imported, {"1:1": "CPU", "1:2": "OS", "4": "IP"},
                                          client=self.client_api)
        self.assertEqual(written, 3)
        self.assertEqual(self.client_api.writes, [(SHEET_ID, {
            "'學習單'!H5": "CPU", "'學習單'!H6": "OS", "'學習單'!G13": "IP"})])
        self.assertEqual(self.client_api.cell(SHEET_ID, "學習單", "G5"), "（1）")
        self.assertIsNone(self.client_api.cell(SHEET_ID, "學習單", "H8"))

    def test_second_export_refuses_to_overwrite(self):
        export_answers_to_sheet(self.imported, {"3": "0"}, client=self.client_api)
        with self.assertRaisesMessage(UnsafeAnswerTarget, "may already have been exported"):
            export_answers_to_sheet(self.imported, {"4": "IP"}, client=self.client_api)
        self.assertEqual(len(self.client_api.writes), 1)

    def test_changed_layout_blocks_export_without_writing(self):
        sheet = self.client_api.spreadsheets[SHEET_ID]["sheets"][0]
        sheet["data"][0]["rowData"].insert(0, {"values": []})  # Teacher inserted a row above the table.
        for merge in sheet["merges"]:
            merge["startRowIndex"] += 1
            merge["endRowIndex"] += 1
        with self.assertRaises(ImportIntegrityError):
            export_answers_to_sheet(self.imported, {"3": "0"}, client=self.client_api)
        self.assertEqual(self.client_api.writes, [])

    def test_unknown_prompt_is_rejected(self):
        with self.assertRaises(KeyError):
            export_answers_to_sheet(self.imported, {"9": "x"}, client=self.client_api)
