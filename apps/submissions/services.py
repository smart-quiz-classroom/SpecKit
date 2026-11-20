from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, OperationalError, transaction
from django.utils import timezone

from apps.accounts.models import TeamMembership
from apps.activities.models import Activity, Question
from apps.answer_validation.services import is_correct
from apps.scoring.services import recompute_question_scores
from apps.submissions.models import Answer, AnswerTime


class DuplicateSubmission(Exception):
    pass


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
        raise ValidationError("This question is not open for submissions.")
    receipt = timezone.now()
    receipt = receipt.replace(microsecond=(receipt.microsecond // 1000) * 1000)
    try:
        with transaction.atomic():
            answer = Answer.objects.create(
                team=team, question=question, text=answer_text,
                is_correct=is_correct(answer_text, question.expected_answer),
            )
            AnswerTime.objects.create(answer=answer, submitted_at=receipt)
            recompute_question_scores(question.pk)
            return answer
    except IntegrityError as exc:
        raise DuplicateSubmission("This Team already submitted an answer for this question.") from exc
    except OperationalError as exc:
        raise ValidationError("Submission could not be saved due to a database lock. Retry once.") from exc
