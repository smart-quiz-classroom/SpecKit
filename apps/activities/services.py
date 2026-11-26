from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.activities.models import Activity
from apps.operation_log.services import Operation, record


@transaction.atomic
def transition_activity(activity_id, *, actor, target_state):
    """Start or end an activity.

    Starting opens every answer unit at once: Students see all blanks and may
    answer them in any order until the Teacher ends the activity.
    """
    activity = Activity.objects.select_for_update().get(pk=activity_id)
    if activity.teacher_id != actor.pk:
        raise PermissionError("只有建立活動的教師可以變更活動狀態。")
    if activity.state == Activity.State.PREPARING and target_state == Activity.State.STARTED:
        if not activity.questions.exists():
            raise ValidationError("活動至少要有一題才能開始。")
        activity.started_at = timezone.now()
    elif activity.state == Activity.State.STARTED and target_state == Activity.State.ENDED:
        activity.ended_at = timezone.now()
    else:
        raise ValidationError("活動目前的狀態無法進行這個操作。")
    activity.state = target_state
    activity.state_version += 1
    activity.save()
    record(
        Operation.ACTIVITY_STARTED if target_state == Activity.State.STARTED else Operation.ACTIVITY_ENDED,
        actor=actor, activity=activity, question_count=activity.questions.count(),
    )
    return activity
