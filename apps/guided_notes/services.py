"""Storage-backed Guided Notes import records and source workbooks."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import PurePosixPath
import json
from uuid import uuid4

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

from apps.guided_notes.exceptions import ImportIntegrityError, ImportNotFound, InvalidWorkbook
from apps.guided_notes.layout_parser import parse_workbook
from apps.guided_notes.models import GuidedNotesImport


def import_workbook(upload, *, owner, storage=None) -> GuidedNotesImport:
    storage = storage or default_storage
    filename = PurePosixPath(getattr(upload, "name", "")).name
    filename = filename.replace("\\", "/").rsplit("/", 1)[-1]
    if PurePosixPath(filename).suffix.casefold() != ".xlsx":
        raise InvalidWorkbook("Upload a local .xlsx workbook exported from Google Sheets.")
    try:
        position = upload.tell()
        data = upload.read()
        upload.seek(position)
    except (AttributeError, OSError, ValueError) as exc:
        raise InvalidWorkbook("The uploaded workbook could not be read.") from exc
    if not isinstance(data, bytes) or not data:
        raise InvalidWorkbook("The uploaded workbook is empty or unreadable.")

    parsed = parse_workbook(data)
    import_id = uuid4().hex
    source_name = storage.save(
        f"guided-notes/{owner.pk}/{import_id}/{filename}",
        ContentFile(data),
    )
    record = GuidedNotesImport(
        import_id=import_id,
        owner_id=str(owner.pk),
        original_filename=filename,
        source_path=source_name,
        source_sha256=sha256(data).hexdigest(),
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
    prefix = f"guided-notes/{owner.pk}/{import_id}/manifest.json"
    try:
        with storage.open(prefix, "rb") as manifest:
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
    if not record.source_path.startswith(f"guided-notes/{owner.pk}/{import_id}/"):
        raise ImportIntegrityError("The source workbook path does not match this import.")
    try:
        with storage.open(record.source_path, "rb") as source:
            data = source.read()
    except OSError as exc:
        raise ImportIntegrityError("The retained source workbook is unavailable.") from exc
    if sha256(data).hexdigest() != record.source_sha256:
        raise ImportIntegrityError("The retained source workbook no longer matches its mapping.")
    return record


def read_source(record: GuidedNotesImport, *, storage=None) -> bytes:
    storage = storage or default_storage
    try:
        with storage.open(record.source_path, "rb") as source:
            data = source.read()
    except OSError as exc:
        raise ImportIntegrityError("The retained source workbook is unavailable.") from exc
    if sha256(data).hexdigest() != record.source_sha256:
        raise ImportIntegrityError("The retained source workbook no longer matches its mapping.")
    return data
