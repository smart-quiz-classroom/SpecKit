"""Single entry point for writing operation log records."""
from apps.operation_log.models import OperationLog


class Operation:
    """Operation names stored in ``OperationLog.operation``."""

    TEAM_CREATED = "team_created"
    STUDENT_CREATED = "student_created"
    TEAM_ASSIGNED = "team_assigned"
    GUIDED_NOTES_IMPORTED = "guided_notes_import"
    ACTIVITY_CREATED = "activity_created"
    ACTIVITY_STARTED = "activity_started"
    QUESTION_ADVANCED = "question_advanced"
    ACTIVITY_ENDED = "activity_ended"
    ANSWER_ACCEPTED = "answer_accepted"
    ANSWER_REJECTED = "answer_rejected"
    GUIDED_NOTES_EXPORTED = "guided_notes_export"
    GUIDED_NOTES_EXPORT_FAILED = "guided_notes_export_failed"


def record(operation, *, actor=None, activity=None, **details):
    """Store one operation with its actor, activity, and JSON-safe details."""
    return OperationLog.objects.create(
        operation=operation, actor=actor, activity=activity, details=details
    )
