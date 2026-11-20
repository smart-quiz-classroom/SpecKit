from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import is_student
from apps.activities.models import Activity
from apps.submissions.services import DuplicateSubmission, submit_answer


@login_required
def answer_page(request, activity_id):
    if not is_student(request.user):
        raise PermissionDenied("Student permission is required.")
    activity = Activity.objects.filter(pk=activity_id, state=Activity.State.STARTED).first()
    if activity is None or activity.current_question is None:
        raise PermissionDenied("There is no open question.")
    return render(request, "student/activities/answer.html", {"activity": activity, "question": activity.current_question})


@login_required
@require_POST
def submit_answer_view(request, activity_id):
    if not is_student(request.user):
        raise PermissionDenied("Student permission is required.")
    try:
        answer = submit_answer(student=request.user, activity_id=activity_id, question_id=request.POST.get("question_id"), answer_text=request.POST.get("answer_text", ""))
    except DuplicateSubmission as exc:
        return JsonResponse({"error": str(exc)}, status=409)
    except (ValidationError, PermissionDenied) as exc:
        return JsonResponse({"error": str(exc)}, status=400 if isinstance(exc, ValidationError) else 403)
    return JsonResponse({"accepted": True, "submitted_at": answer.receipt_time.submitted_at.isoformat()})
