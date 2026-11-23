"""Offline stand-ins for the Google Sheets API used by tests.

``workbook_to_spreadsheet`` converts an .xlsx file (the supplied samples, or a
generated layout variant) into the JSON shape returned by
``spreadsheets.get?includeGridData=true``. ``FakeSheetsClient`` serves that
JSON and applies ``values:batchUpdate`` writes to it, so a test can read the
spreadsheet back after an export exactly as the real API would return it.
"""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import re

from openpyxl import load_workbook
from openpyxl.cell.cell import MergedCell
from openpyxl.utils import column_index_from_string

from apps.guided_notes.exceptions import GoogleSheetNotFound

SAMPLES = Path(__file__).resolve().parents[2] / "samples" / "guided-notes"
_A1 = re.compile(r"^'((?:[^']|'')*)'!([A-Z]+)(\d+)$")


def _api_value(value):
    if isinstance(value, bool):
        return {"effectiveValue": {"boolValue": value}, "formattedValue": str(value).upper()}
    if isinstance(value, (int, float)):
        return {"effectiveValue": {"numberValue": float(value)}, "formattedValue": str(value)}
    return {"effectiveValue": {"stringValue": str(value)}, "formattedValue": str(value)}


def workbook_to_spreadsheet(xlsx: bytes, *, title="Guided Notes", spreadsheet_id="sheet-id-0123456789abcdef") -> dict:
    workbook = load_workbook(BytesIO(xlsx))
    sheets = []
    for index, worksheet in enumerate(workbook.worksheets):
        rows = []
        for row in worksheet.iter_rows(min_row=1, max_row=worksheet.max_row, max_col=worksheet.max_column):
            rows.append({"values": [
                {} if isinstance(cell, MergedCell) or cell.value is None else _api_value(cell.value)
                for cell in row
            ]})
        merges = [{
            "sheetId": index,
            "startRowIndex": merged.min_row - 1, "endRowIndex": merged.max_row,
            "startColumnIndex": merged.min_col - 1, "endColumnIndex": merged.max_col,
        } for merged in worksheet.merged_cells.ranges]
        sheets.append({
            "properties": {"sheetId": index, "title": worksheet.title,
                           "hidden": worksheet.sheet_state != "visible"},
            "merges": merges,
            "data": [{"startRow": 0, "startColumn": 0, "rowData": rows}],
        })
    return {"spreadsheetId": spreadsheet_id, "properties": {"title": title}, "sheets": sheets}


def sample_spreadsheet(name="single-question.xlsx", **kwargs) -> dict:
    return workbook_to_spreadsheet((SAMPLES / name).read_bytes(), **kwargs)


class FakeSheetsClient:
    def __init__(self, *spreadsheets):
        self.spreadsheets = {item["spreadsheetId"]: deepcopy(item) for item in spreadsheets}
        self.writes = []
        self.view_only = set()  # Spreadsheet IDs shared with the Teacher as view-only.

    def list_spreadsheets(self, search="", limit=50):
        self.searches = getattr(self, "searches", []) + [search]
        files = [
            {"id": sid, "name": data["properties"]["title"], "modifiedTime": "2026-11-23T09:30:00.000Z",
             "owners": [{"displayName": "Test Teacher", "me": True}],
             "capabilities": {"canEdit": sid not in self.view_only}}
            for sid, data in self.spreadsheets.items()
        ]
        if search:
            files = [f for f in files if search.casefold() in f["name"].casefold()]
        return files[:limit]

    def can_edit(self, spreadsheet_id):
        if spreadsheet_id not in self.spreadsheets:
            raise GoogleSheetNotFound("That spreadsheet was not found in Google Sheets.")
        return spreadsheet_id not in self.view_only, self.spreadsheets[spreadsheet_id]["properties"]["title"]

    def get_spreadsheet(self, spreadsheet_id):
        if spreadsheet_id not in self.spreadsheets:
            raise GoogleSheetNotFound("That spreadsheet was not found in Google Sheets.")
        return deepcopy(self.spreadsheets[spreadsheet_id])

    def write_values(self, spreadsheet_id, updates):
        spreadsheet = self.spreadsheets[spreadsheet_id]
        self.writes.append((spreadsheet_id, dict(updates)))
        for a1, value in updates.items():
            match = _A1.fullmatch(a1)
            assert match, f"Not quoted A1 notation: {a1}"
            title = match.group(1).replace("''", "'")
            row = int(match.group(3)) - 1
            col = column_index_from_string(match.group(2)) - 1
            sheet = next(s for s in spreadsheet["sheets"] if s["properties"]["title"] == title)
            rows = sheet["data"][0]["rowData"]
            while len(rows) <= row:
                rows.append({"values": []})
            values = rows[row].setdefault("values", [])
            while len(values) <= col:
                values.append({})
            values[col] = _api_value(value)
        return {"totalUpdatedCells": len(updates)}

    def cell(self, spreadsheet_id, title, coordinate):
        """Return a cell's value as the API reports it (None if blank)."""
        from openpyxl.utils.cell import coordinate_from_string

        letters, number = coordinate_from_string(coordinate)
        sheet = next(s for s in self.spreadsheets[spreadsheet_id]["sheets"] if s["properties"]["title"] == title)
        rows = sheet["data"][0]["rowData"]
        row, col = number - 1, column_index_from_string(letters) - 1
        if row >= len(rows) or col >= len(rows[row].get("values", [])):
            return None
        effective = rows[row]["values"][col].get("effectiveValue")
        return next(iter(effective.values())) if effective else None


def import_sample(owner, name="single-question.xlsx", spreadsheet_id="sample-sheet-0123456789abcdef"):
    """Import a supplied sample as if it were the owner's Google Sheet."""
    from apps.guided_notes.google_sheets import spreadsheet_url
    from apps.guided_notes.services import import_google_sheet

    client = FakeSheetsClient(sample_spreadsheet(name, spreadsheet_id=spreadsheet_id))
    return import_google_sheet(spreadsheet_url(spreadsheet_id), owner=owner, client=client), client
