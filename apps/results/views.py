from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, render

from apps.accounts.permissions import is_student, is_teacher
from apps.activities.models import Activity
from apps.operation_log.models import OperationLog
from apps.results.services import activity_results


@login_required
def activity_results_view(request, activity_id):
    activity = get_object_or_404(Activity, pk=activity_id)
    if is_teacher(request.user):
        if activity.teacher_id != request.user.pk:
            raise PermissionDenied
        template = "teacher/results/activity.html"
    elif is_student(request.user):
        if activity.state != Activity.State.ENDED:
            raise PermissionDenied("Results are available after the activity ends.")
        template = "student/results/activity.html"
    else:
        raise PermissionDenied
    results = activity_results(activity)
    if results is None:
        raise PermissionDenied("Results are available after the activity ends.")
    context = {"activity": activity, "questions": results}
    if is_teacher(request.user):
        context["operation_logs"] = (
            OperationLog.objects.filter(activity=activity)
            .select_related("actor").order_by("occurred_at", "pk")
        )
    return render(request, template, context)
