from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, OperationalError, transaction
from django.utils import timezone

from apps.accounts.models import TeamMembership
from apps.activities.models import Activity, Question, build_answer_units
from apps.answer_validation.services import is_correct
from apps.operation_log.services import Operation, record
from apps.scoring.services import recompute_unit_scores
from apps.submissions.models import Answer, AnswerTime


class DuplicateSubmission(Exception):
    pass


def server_receipt_time():
    """Authoritative server receipt time, truncated to millisecond precision."""
    now = timezone.now()
    return now.replace(microsecond=(now.microsecond // 1000) * 1000)


def submit_unit(*, student, activity_id, unit_key, answers):
    """Accept one team's answers for one answer unit (a single blank or a whole group).

    ``answers`` maps question id to answer text and must cover every question
    in the unit with a non-blank answer. All rows share one server receipt
    time. Each team submits each unit once. Returns the created Answers.
    """
    try:
        team = TeamMembership.objects.select_related("team").get(account=student).team
    except TeamMembership.DoesNotExist as exc:
        raise PermissionDenied("你還沒有被分配到組別，請聯絡教師。") from exc
    activity = Activity.objects.filter(pk=activity_id).first()
    questions = list(Question.objects.filter(activity_id=activity_id, number=unit_key).order_by("pk"))
    if activity is None or not questions:
        raise ValidationError("找不到這一題。")
    unit = build_answer_units(questions)[0]
    if activity.state != Activity.State.STARTED:
        reason = "activity_not_started" if activity.state == Activity.State.PREPARING else "activity_ended"
        record(Operation.ANSWER_REJECTED, actor=student, activity=activity,
               team=team.name, unit=unit_key, reason=reason)
        raise ValidationError("活動目前沒有開放作答。")
    try:
        texts = {int(key): value for key, value in dict(answers).items()}
    except (TypeError, ValueError) as exc:
        raise ValidationError("作答內容格式不正確。") from exc
    if set(texts) != set(unit.question_ids):
        raise ValidationError("題組必須整組一起送出。" if unit.is_group else "找不到這一題。")
    if any(not isinstance(text, str) or not text.strip() for text in texts.values()):
        raise ValidationError("題組的每一格都要填寫才能送出。" if unit.is_group else "請輸入答案。")
    receipt = server_receipt_time()
    try:
        with transaction.atomic():
            created = []
            for question in questions:
                answer = Answer.objects.create(
                    team=team, question=question, text=texts[question.pk],
                    is_correct=is_correct(texts[question.pk], question.expected_answer),
                )
                AnswerTime.objects.create(answer=answer, submitted_at=receipt)
                created.append(answer)
            recompute_unit_scores(activity.pk, unit_key)
            record(Operation.ANSWER_ACCEPTED, actor=student, activity=activity,
                   team=team.name, unit=unit_key, question_ids=unit.question_ids,
                   is_correct=all(answer.is_correct for answer in created),
                   submitted_at=receipt.isoformat(timespec="milliseconds"))
            return created
    except IntegrityError as exc:
        record(Operation.ANSWER_REJECTED, actor=student, activity=activity,
               team=team.name, unit=unit_key, reason="duplicate")
        raise DuplicateSubmission("你的組別已經回答過這一題，每組每題只能送出一次。") from exc
    except OperationalError as exc:
        raise ValidationError("系統忙碌中，答案沒有送出，請再送出一次。") from exc


def submit_answer(*, student, activity_id, question_id, answer_text):
    """Submit a single-question unit and return its Answer."""
    question = Question.objects.filter(pk=question_id, activity_id=activity_id).first()
    if question is None:
        raise ValidationError("找不到這一題。")
    return submit_unit(student=student, activity_id=activity_id, unit_key=question.number,
                       answers={question.pk: answer_text})[0]
