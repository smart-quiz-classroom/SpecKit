from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.models import TeamMembership
from apps.accounts.permissions import is_student
from apps.activities.models import Activity
from apps.submissions.models import Answer
from apps.submissions.services import DuplicateSubmission, submit_unit

ANSWER_FIELD_PREFIX = "answer_"


def _wants_json(request):
    return "application/json" in request.headers.get("Accept", "")


@login_required
def answer_page(request, activity_id):
    """Every blank of the activity at once; each unit has its own submit button."""
    if not is_student(request.user):
        raise PermissionDenied("這個頁面只有學生可以使用。")
    activity = get_object_or_404(Activity, pk=activity_id)
    if activity.state == Activity.State.ENDED:
        return redirect("results:activity_results", activity_id=activity.pk)
    if activity.state != Activity.State.STARTED:
        messages.info(request, "活動還沒開始。")
        return redirect("activities:student_activities")
    membership = TeamMembership.objects.filter(account=request.user).select_related("team").first()
    own = {}
    if membership:
        for answer in (Answer.objects.filter(team=membership.team, question__activity=activity)
                       .select_related("receipt_time")):
            own[answer.question_id] = answer
    units = []
    for unit in activity.answer_units():
        submitted = [own.get(question.pk) for question in unit.questions]
        units.append({
            "unit": unit,
            "rows": list(zip(unit.questions, submitted)),
            "submitted": all(submitted),
            "submitted_at": submitted[0].receipt_time.submitted_at if all(submitted) else None,
        })
    return render(request, "student/activities/answer.html", {
        "activity": activity, "units": units,
        "team": membership.team if membership else None,
        "submitted_count": sum(1 for item in units if item["submitted"]),
    })


@login_required
@require_POST
def submit_answer_view(request, activity_id):
    """Submit one answer unit: ``unit`` plus ``answer_<question id>`` per blank."""
    if not is_student(request.user):
        raise PermissionDenied("這個頁面只有學生可以使用。")
    answers = {key[len(ANSWER_FIELD_PREFIX):]: value for key, value in request.POST.items()
               if key.startswith(ANSWER_FIELD_PREFIX)}
    try:
        created = submit_unit(student=request.user, activity_id=activity_id,
                              unit_key=request.POST.get("unit", ""), answers=answers)
    except DuplicateSubmission as exc:
        status, error = 409, str(exc)
    except ValidationError as exc:
        status, error = 400, exc.messages[0]
    except PermissionDenied as exc:
        status, error = 403, str(exc)
    else:
        if _wants_json(request):
            return JsonResponse({"accepted": True,
                                 "submitted_at": created[0].receipt_time.submitted_at.isoformat()})
        messages.success(request, "答案已送出！這一題無法再修改。")
        return redirect("submissions:answer_page", activity_id=activity_id)
    if _wants_json(request):
        return JsonResponse({"error": error}, status=status)
    messages.error(request, error)
    return redirect("submissions:answer_page", activity_id=activity_id)
