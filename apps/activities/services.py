from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.activities.models import Activity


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
    return activity
