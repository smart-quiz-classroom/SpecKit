"""Import Guided Notes from Google Sheets and write winning answers back."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from uuid import uuid4

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

from apps.guided_notes.exceptions import (
    GoogleSheetsAccessDenied,
    ImportIntegrityError,
    ImportNotFound,
    UnsafeAnswerTarget,
)
from apps.guided_notes.google_sheets import (
    a1_range,
    parse_spreadsheet_id,
    restore_titles,
    spreadsheet_to_workbook,
)
from apps.guided_notes.layout_parser import parse_workbook
from apps.guided_notes.models import GuidedNotesImport, ParsedGuidedNotes


def read_spreadsheet(client, spreadsheet_id: str) -> tuple[dict, ParsedGuidedNotes]:
    """Fetch a spreadsheet and discover its prompts and blank answer cells."""
    spreadsheet = client.get_spreadsheet(spreadsheet_id)
    data, titles = spreadsheet_to_workbook(spreadsheet)
    return spreadsheet, restore_titles(parse_workbook(data), titles)


def import_google_sheet(sheet_link: str, *, owner, client, storage=None) -> GuidedNotesImport:
    storage = storage or default_storage
    spreadsheet_id = parse_spreadsheet_id(sheet_link)
    # Winning answers are written back at the end, so a view-only spreadsheet
    # is refused now rather than after a whole activity has been played.
    editable, name = client.can_edit(spreadsheet_id)
    if not editable:
        raise GoogleSheetsAccessDenied(
            f"You can only view “{name or spreadsheet_id}”, so answers could not be written back to it. "
            "In Google Sheets choose File → Make a copy, then import your copy."
        )
    spreadsheet, parsed = read_spreadsheet(client, spreadsheet_id)
    import_id = uuid4().hex
    record = GuidedNotesImport(
        import_id=import_id,
        owner_id=str(owner.pk),
        spreadsheet_id=spreadsheet_id,
        spreadsheet_title=spreadsheet.get("properties", {}).get("title", spreadsheet_id),
        worksheet_name=parsed.worksheet_name,
        header_labels=parsed.header_labels,
        layout_kind=parsed.layout_kind,
        prompts=parsed.prompts,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    manifest_name = storage.save(
        f"guided-notes/{owner.pk}/{import_id}/manifest.json",
        ContentFile(json.dumps(record.to_dict(), ensure_ascii=True).encode("utf-8")),
    )
    if not manifest_name:
        raise ImportIntegrityError("The import manifest could not be stored.")
    return record


def load_import(import_id: str, *, owner, storage=None) -> GuidedNotesImport:
    storage = storage or default_storage
    path = f"guided-notes/{owner.pk}/{import_id}/manifest.json"
    try:
        with storage.open(path, "rb") as manifest:
            payload = json.loads(manifest.read().decode("utf-8"))
    except FileNotFoundError as exc:
        raise ImportNotFound("This Guided Notes import was not found.") from exc
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ImportIntegrityError("The Guided Notes import record is unreadable.") from exc
    try:
        record = GuidedNotesImport.from_dict(payload)
    except (TypeError, ValueError, KeyError) as exc:
        raise ImportIntegrityError("The Guided Notes import record is incomplete or invalid.") from exc
    if record.import_id != import_id or record.owner_id != str(owner.pk):
        raise ImportIntegrityError("The Guided Notes import record does not match its owner.")
    return record


def export_answers_to_sheet(imported: GuidedNotesImport, answers: dict[str, object], *, client) -> int:
    """Write answers into the original spreadsheet's blank answer cells.

    The spreadsheet is read again first. Writing stops before any change if
    its layout no longer matches the import (so a cell is never written to the
    wrong question) or if any answer cell is no longer blank (so existing
    content, including an earlier export, is never overwritten).
    Returns the number of cells written.
    """
    known = {prompt.prompt_id: prompt for prompt in imported.prompts}
    unknown = set(answers) - known.keys()
    if unknown:
        raise KeyError(f"Unknown Guided Notes prompt identifier(s): {', '.join(sorted(unknown))}")
    try:
        _spreadsheet, current = read_spreadsheet(client, imported.spreadsheet_id)
    except UnsafeAnswerTarget as exc:
        raise UnsafeAnswerTarget(
            f"{exc} Answers may already have been exported; clear the answer cells in Google Sheets to export again."
        ) from exc
    current_targets = {item.prompt_id: item.answer_target for item in current.prompts}
    expected_targets = {item.prompt_id: item.answer_target for item in imported.prompts}
    if current.worksheet_name != imported.worksheet_name or current_targets != expected_targets:
        raise ImportIntegrityError(
            "The Google Sheets layout changed after it was imported. Import it again before exporting."
        )
    updates = {
        a1_range(known[prompt_id].answer_target["worksheet_name"], known[prompt_id].answer_target["anchor"]):
            "" if answer is None else str(answer)
        for prompt_id, answer in answers.items()
    }
    if updates:
        client.write_values(imported.spreadsheet_id, updates)
    return len(updates)
