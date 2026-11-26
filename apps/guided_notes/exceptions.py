"""Typed errors for unsafe or unsupported Guided Notes workbooks."""


class GuidedNotesError(Exception):
    """Base class for user-correctable Guided Notes errors."""


class InvalidWorkbook(GuidedNotesError):
    pass


class UnsupportedGuidedNotesLayout(GuidedNotesError):
    pass


class MissingQuestionIdentifier(GuidedNotesError):
    pass


class DuplicateQuestionIdentifier(GuidedNotesError):
    pass


class MissingAnswerTarget(GuidedNotesError):
    pass


class UnsafeAnswerTarget(GuidedNotesError):
    pass


class ImportNotFound(GuidedNotesError):
    pass


class ImportIntegrityError(GuidedNotesError):
    pass


class InvalidSpreadsheetUrl(GuidedNotesError):
    pass


class GoogleSheetsError(GuidedNotesError):
    """Google Sheets could not be read or written."""


class GoogleNotConfigured(GoogleSheetsError):
    """The server's service account is missing, invalid, or was refused."""


class GoogleSheetsAccessDenied(GoogleSheetsError):
    pass


class GoogleSheetNotFound(GoogleSheetsError):
    pass
