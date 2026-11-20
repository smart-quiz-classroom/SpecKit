"""Public adapter for validating and importing local .xlsx uploads."""
from apps.guided_notes.exceptions import InvalidWorkbook
from apps.guided_notes.services import import_workbook


def import_uploaded_workbook(upload, *, owner, storage=None):
    if not getattr(upload, "name", "").casefold().endswith(".xlsx"):
        raise InvalidWorkbook("Upload a local .xlsx workbook exported from Google Sheets.")
    return import_workbook(upload, owner=owner, storage=storage)
