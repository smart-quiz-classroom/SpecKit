"""Read and write Guided Notes directly in the Teacher's Google Sheets.

The Sheets API returns each worksheet's cell values and merged ranges. They
are rebuilt as an in-memory openpyxl workbook so the existing layout parser
(labels, merged ranges, section numbers, sub-item markers, relative
positions; no fixed coordinates) finds prompts and blank answer cells.
Answers are then written back to those cells with the Sheets API.
"""
from __future__ import annotations

from dataclasses import replace
from io import BytesIO
import re
from urllib.parse import quote

from openpyxl import Workbook

from apps.guided_notes.exceptions import (
    GoogleNotConnected,
    GoogleSheetNotFound,
    GoogleSheetsAccessDenied,
    GoogleSheetsError,
    InvalidSpreadsheetUrl,
)
from apps.guided_notes.models import ParsedGuidedNotes

# Sheets: read and write spreadsheet cells. Drive metadata (read-only): list
# the Teacher's spreadsheets by name so they can be chosen without a link;
# it cannot read file contents or change any file.
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.metadata.readonly",
]
API_ROOT = "https://sheets.googleapis.com/v4/spreadsheets"
DRIVE_FILES_URL = "https://www.googleapis.com/drive/v3/files"
SPREADSHEET_MIME_TYPE = "application/vnd.google-apps.spreadsheet"
GRID_FIELDS = (
    "spreadsheetId,properties.title,"
    "sheets(properties(sheetId,title,hidden),merges,"
    "data(startRow,startColumn,rowData(values(effectiveValue,formattedValue))))"
)
_URL_ID = re.compile(r"/spreadsheets/(?:u/\d+/)?d/([A-Za-z0-9_-]{20,})")
_BARE_ID = re.compile(r"^[A-Za-z0-9_-]{20,}$")
_TIMEOUT_SECONDS = 20


def parse_spreadsheet_id(value: str) -> str:
    """Validate a spreadsheet ID (a Google Sheets URL is also accepted)."""
    text = (value or "").strip()
    match = _URL_ID.search(text)
    if match:
        return match.group(1)
    if _BARE_ID.fullmatch(text):
        return text
    raise InvalidSpreadsheetUrl("請從你的 Google 雲端硬碟選擇一份試算表。")


def spreadsheet_url(spreadsheet_id: str) -> str:
    return f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"


def a1_range(worksheet_name: str, cell: str) -> str:
    """Quote a worksheet name for A1 notation, e.g. 'My sheet'!G5."""
    return "'" + worksheet_name.replace("'", "''") + "'!" + cell


class SheetsClient:
    """Minimal Sheets API v4 client over an authorized requests-style session."""

    def __init__(self, session):
        self.session = session

    def get_spreadsheet(self, spreadsheet_id: str) -> dict:
        return self._call(
            "get",
            f"{API_ROOT}/{quote(spreadsheet_id)}",
            params={"includeGridData": "true", "fields": GRID_FIELDS},
        )

    def list_spreadsheets(self, search: str = "", limit: int = 50) -> list[dict]:
        """List spreadsheets the Teacher can open, most recently modified first."""
        query = f"mimeType='{SPREADSHEET_MIME_TYPE}' and trashed=false"
        search = (search or "").strip()
        if search:
            # Drive query strings escape backslashes and single quotes with a backslash.
            escaped = search.replace("\\", "\\\\").replace("'", "\\'")
            query += f" and name contains '{escaped}'"
        payload = self._call(
            "get",
            DRIVE_FILES_URL,
            params={
                "q": query,
                "orderBy": "modifiedTime desc",
                "pageSize": str(limit),
                "fields": "files(id,name,modifiedTime,owners(displayName,me),capabilities(canEdit))",
                "includeItemsFromAllDrives": "true",
                "supportsAllDrives": "true",
            },
            forbidden="無法列出 Google 雲端硬碟的檔案。請確認 Google Cloud 專案已啟用 Google Drive API"
                      "（見 README），並在授權時允許查看雲端硬碟檔案。",
        )
        return payload.get("files", [])

    def can_edit(self, spreadsheet_id: str) -> tuple[bool, str]:
        """Return (whether the signed-in user can edit the file, its name)."""
        payload = self._call(
            "get",
            f"{DRIVE_FILES_URL}/{quote(spreadsheet_id)}",
            params={"fields": "name,capabilities(canEdit)", "supportsAllDrives": "true"},
        )
        return bool(payload.get("capabilities", {}).get("canEdit")), payload.get("name", "")

    def write_values(self, spreadsheet_id: str, updates: dict[str, str]) -> dict:
        """Write plain text (RAW: never evaluated as a formula) to A1 ranges."""
        body = {
            "valueInputOption": "RAW",
            "data": [{"range": rng, "values": [[value]]} for rng, value in updates.items()],
        }
        return self._call("post", f"{API_ROOT}/{quote(spreadsheet_id)}/values:batchUpdate", json=body)

    def _call(self, method, url, forbidden=None, **kwargs):
        from google.auth.exceptions import GoogleAuthError, RefreshError, TransportError
        import requests

        try:
            response = getattr(self.session, method)(url, timeout=_TIMEOUT_SECONDS, **kwargs)
        except RefreshError as exc:
            raise GoogleNotConnected("Google 授權已過期，請重新連接 Google 帳號。") from exc
        except (requests.RequestException, TransportError) as exc:
            raise GoogleSheetsError("無法連線到 Google Sheets，請檢查網路後再試一次。") from exc
        except GoogleAuthError as exc:
            raise GoogleNotConnected(f"Google 授權失敗（{type(exc).__name__}），請重新連接。") from exc
        if response.status_code == 401:
            raise GoogleNotConnected("Google 授權已過期，請重新連接 Google 帳號。")
        if response.status_code == 403:
            message = forbidden or (
                "你的 Google 帳號沒有這份試算表的編輯權限。如果它是以「檢視者」身分共用給你的，"
                "請在 Google Sheets 選「檔案 → 建立副本」，再匯入副本。"
            )
            detail = _google_error_message(response)
            raise GoogleSheetsAccessDenied(f"{message} (Google: {detail})" if detail else message)
        if response.status_code == 404:
            raise GoogleSheetNotFound("在 Google Sheets 找不到這份試算表。")
        if response.status_code >= 400:
            detail = _google_error_message(response)
            raise GoogleSheetsError(
                f"Google Sheets 回傳錯誤（HTTP {response.status_code}）" + (f"：{detail}" if detail else "。")
            )
        return response.json()


def _google_error_message(response) -> str:
    """Google's own explanation from an error response body, if any."""
    try:
        return str(response.json().get("error", {}).get("message", ""))[:300]
    except (ValueError, AttributeError):
        return ""


def _cell_value(cell: dict):
    effective = cell.get("effectiveValue") or {}
    for key in ("stringValue", "numberValue", "boolValue"):
        if key in effective:
            return effective[key]
    return cell.get("formattedValue")


def spreadsheet_to_workbook(spreadsheet: dict) -> tuple[bytes, dict[str, str]]:
    """Rebuild cell values and merges as .xlsx bytes for the layout parser.

    Google worksheet titles may be longer than, or contain characters not
    allowed by, Excel worksheet names, so worksheets get placeholder names.
    The returned mapping converts placeholders back to the real titles.
    """
    workbook = Workbook()
    workbook.remove(workbook.active)
    titles: dict[str, str] = {}
    for index, sheet in enumerate(spreadsheet.get("sheets", [])):
        properties = sheet.get("properties", {})
        placeholder = f"Sheet{index + 1}"
        titles[placeholder] = properties.get("title", placeholder)
        worksheet = workbook.create_sheet(placeholder)
        if properties.get("hidden"):
            worksheet.sheet_state = "hidden"
        for block in sheet.get("data", []):
            first_row = block.get("startRow", 0)
            first_col = block.get("startColumn", 0)
            for row_offset, row in enumerate(block.get("rowData", [])):
                for col_offset, cell in enumerate(row.get("values", [])):
                    value = _cell_value(cell)
                    if value is not None and value != "":
                        worksheet.cell(first_row + row_offset + 1, first_col + col_offset + 1, value)
        for merge in sheet.get("merges", []):
            if "endRowIndex" not in merge or "endColumnIndex" not in merge:
                continue  # Whole-row/column merges cannot hold a Guided Notes table.
            worksheet.merge_cells(
                start_row=merge.get("startRowIndex", 0) + 1,
                end_row=merge["endRowIndex"],
                start_column=merge.get("startColumnIndex", 0) + 1,
                end_column=merge["endColumnIndex"],
            )
    if not workbook.worksheets:
        raise GoogleSheetsError("這份試算表沒有任何工作表。")
    output = BytesIO()
    workbook.save(output)
    return output.getvalue(), titles


def restore_titles(parsed: ParsedGuidedNotes, titles: dict[str, str]) -> ParsedGuidedNotes:
    """Replace placeholder worksheet names in a parse result with real titles."""

    def real(locator: dict) -> dict:
        updated = dict(locator)
        if "worksheet_name" in updated:
            updated["worksheet_name"] = titles.get(updated["worksheet_name"], updated["worksheet_name"])
        return updated

    prompts = tuple(
        replace(prompt, source_locator=real(prompt.source_locator), answer_target=real(prompt.answer_target))
        for prompt in parsed.prompts
    )
    return replace(
        parsed,
        worksheet_name=titles.get(parsed.worksheet_name, parsed.worksheet_name),
        prompts=prompts,
    )
