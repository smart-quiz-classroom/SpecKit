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
from apps.submissions.services import DuplicateSubmission, submit_answer


def _wants_json(request):
    return "application/json" in request.headers.get("Accept", "")


@login_required
def answer_page(request, activity_id):
    if not is_student(request.user):
        raise PermissionDenied("Student permission is required.")
    activity = get_object_or_404(Activity, pk=activity_id)
    if activity.state == Activity.State.ENDED:
        return redirect("results:activity_results", activity_id=activity.pk)
    if activity.state != Activity.State.STARTED or activity.current_question is None:
        messages.info(request, "This activity has not started yet.")
        return redirect("activities:student_activities")
    question = activity.current_question
    membership = TeamMembership.objects.filter(account=request.user).select_related("team").first()
    own_answer = None
    if membership:
        own_answer = (Answer.objects.filter(team=membership.team, question=question)
                      .select_related("receipt_time").first())
    index, total = activity.question_position()
    return render(request, "student/activities/answer.html", {
        "activity": activity, "question": question, "own_answer": own_answer,
        "team": membership.team if membership else None,
        "question_index": index, "question_total": total,
    })


@login_required
@require_POST
def submit_answer_view(request, activity_id):
    if not is_student(request.user):
        raise PermissionDenied("Student permission is required.")
    try:
        answer = submit_answer(student=request.user, activity_id=activity_id, question_id=request.POST.get("question_id"), answer_text=request.POST.get("answer_text", ""))
    except DuplicateSubmission as exc:
        status, error = 409, str(exc)
    except ValidationError as exc:
        status, error = 400, exc.messages[0]
    except PermissionDenied as exc:
        status, error = 403, str(exc)
    else:
        if _wants_json(request):
            return JsonResponse({"accepted": True, "submitted_at": answer.receipt_time.submitted_at.isoformat()})
        messages.success(request, "Answer submitted. Your team cannot change it for this question.")
        return redirect("submissions:answer_page", activity_id=activity_id)
    if _wants_json(request):
        return JsonResponse({"error": error}, status=status)
    messages.error(request, error)
    return redirect("submissions:answer_page", activity_id=activity_id)
