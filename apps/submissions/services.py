from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, OperationalError, transaction
from django.utils import timezone

from apps.accounts.models import TeamMembership
from apps.activities.models import Activity, Question
from apps.answer_validation.services import is_correct
from apps.operation_log.services import Operation, record
from apps.scoring.services import recompute_question_scores
from apps.submissions.models import Answer, AnswerTime


class DuplicateSubmission(Exception):
    pass


def server_receipt_time():
    """Authoritative server receipt time, truncated to millisecond precision."""
    now = timezone.now()
    return now.replace(microsecond=(now.microsecond // 1000) * 1000)


def submit_answer(*, student, activity_id, question_id, answer_text):
    if not isinstance(answer_text, str) or not answer_text.strip():
        raise ValidationError("Enter an answer.")
    try:
        team = TeamMembership.objects.select_related("team").get(account=student).team
    except TeamMembership.DoesNotExist as exc:
        raise PermissionDenied("Student must belong to a Team.") from exc
    question = Question.objects.select_related("activity").filter(pk=question_id, activity_id=activity_id).first()
    if question is None:
        raise ValidationError("Question not found.")
    if question.activity.state != Activity.State.STARTED or question.activity.current_question_id != question.pk:
        record(Operation.ANSWER_REJECTED, actor=student, activity=question.activity,
               team=team.name, question_id=question.pk, reason="question_closed")
        raise ValidationError("This question is not open for submissions.")
    receipt = server_receipt_time()
    try:
        with transaction.atomic():
            answer = Answer.objects.create(
                team=team, question=question, text=answer_text,
                is_correct=is_correct(answer_text, question.expected_answer),
            )
            AnswerTime.objects.create(answer=answer, submitted_at=receipt)
            recompute_question_scores(question.pk)
            record(Operation.ANSWER_ACCEPTED, actor=student, activity=question.activity,
                   team=team.name, question_id=question.pk, is_correct=answer.is_correct,
                   submitted_at=receipt.isoformat(timespec="milliseconds"))
            return answer
    except IntegrityError as exc:
        record(Operation.ANSWER_REJECTED, actor=student, activity=question.activity,
               team=team.name, question_id=question.pk, reason="duplicate")
        raise DuplicateSubmission("This Team already submitted an answer for this question.") from exc
    except OperationalError as exc:
        raise ValidationError("Submission could not be saved due to a database lock. Retry once.") from exc
