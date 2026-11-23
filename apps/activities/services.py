from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.activities.models import Activity
from apps.operation_log.services import Operation, record


@transaction.atomic
def transition_activity(activity_id, *, actor, target_state):
    activity = Activity.objects.select_for_update().get(pk=activity_id)
    if activity.teacher_id != actor.pk:
        raise PermissionError("Only the activity's Teacher may change its state.")
    if activity.state == Activity.State.PREPARING and target_state == Activity.State.STARTED:
        question = activity.questions.order_by("pk").first()
        if question is None:
            raise ValidationError("Add at least one question before starting the activity.")
        activity.started_at = timezone.now()
        activity.current_question = question
    elif activity.state == Activity.State.STARTED and target_state == Activity.State.ENDED:
        activity.ended_at = timezone.now()
    else:
        raise ValidationError("The requested activity state transition is not allowed.")
    activity.state = target_state
    activity.state_version += 1
    activity.save()
    record(
        Operation.ACTIVITY_STARTED if target_state == Activity.State.STARTED else Operation.ACTIVITY_ENDED,
        actor=actor, activity=activity, question_id=activity.current_question_id,
    )
    return activity


@transaction.atomic
def advance_question(activity_id, *, actor):
    """Move a started activity to its next question in source (pk) order.

    Questions advance one way only. The previous question closes as soon as the
    current question changes, because submissions are accepted only for the
    activity's current question.
    """
    activity = Activity.objects.select_for_update().get(pk=activity_id)
    if activity.teacher_id != actor.pk:
        raise PermissionError("Only the activity's Teacher may change its question.")
    if activity.state != Activity.State.STARTED:
        raise ValidationError("Questions can only be advanced while the activity is started.")
    next_question = (
        activity.questions.filter(pk__gt=activity.current_question_id).order_by("pk").first()
    )
    if next_question is None:
        raise ValidationError("This is the last question. End the activity instead.")
    activity.current_question = next_question
    activity.state_version += 1
    activity.save()
    record(Operation.QUESTION_ADVANCED, actor=actor, activity=activity,
           question_id=next_question.pk, number=next_question.number,
           sub_item=next_question.sub_item)
    return activity
