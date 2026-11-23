from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.models import TeamMembership
from apps.accounts.permissions import is_student, is_teacher, require_teacher
from apps.activities.models import Activity, Question
from apps.activities.services import advance_question, transition_activity
from apps.submissions.models import Answer
from apps.accounts.models import Team
from apps.guided_notes.exceptions import GuidedNotesError
from apps.guided_notes.services import load_import
from apps.operation_log.services import Operation, record


@login_required
def teacher_activities(request):
    require_teacher(request.user)
    error = None
    if request.method == "POST":
        import_id = request.POST.get("import_id", "").strip()
        title = request.POST.get("title", "").strip()
        try:
            imported = load_import(import_id, owner=request.user)
            if not title or len(title) > 160:
                raise ValidationError("Enter an activity title up to 160 characters.")
            answers = [answer.strip() for answer in request.POST.get("answers", "").splitlines()]
            if len(answers) != imported.prompt_count or any(not answer for answer in answers):
                raise ValidationError("Enter a reference answer for every prompt.")
            with transaction.atomic():
                activity = Activity.objects.create(teacher=request.user, title=title, guided_notes_import_id=imported.import_id)
                for prompt, answer in zip(imported.prompts, answers):
                    Question.objects.create(
                        activity=activity, number=prompt.section_number,
                        sub_item=prompt.sub_item or "", prompt=prompt.prompt_text,
                        expected_answer=answer,
                    )
                record(Operation.ACTIVITY_CREATED, actor=request.user, activity=activity,
                       import_id=imported.import_id, question_count=imported.prompt_count)
            return redirect("activities:teacher_activities")
        except (GuidedNotesError, ValidationError) as exc:
            error = exc.messages[0] if isinstance(exc, ValidationError) else str(exc)
    # Prefill the form (from the mapping page link or a failed submission) and
    # list the imported prompts so each answer line matches its question.
    form_import_id = (request.POST.get("import_id") or request.GET.get("import_id") or "").strip()
    form_import = None
    if form_import_id:
        try:
            form_import = load_import(form_import_id, owner=request.user)
        except GuidedNotesError:
            form_import = None
    activities = list(Activity.objects.filter(teacher=request.user).prefetch_related("questions"))
    for activity in activities:
        activity.sheet_url = None
        if activity.guided_notes_import_id:
            try:
                activity.sheet_url = load_import(activity.guided_notes_import_id, owner=request.user).spreadsheet_url
            except GuidedNotesError:
                pass
    return render(request, "teacher/activities/list.html", {
        "activities": activities,
        "error": error,
        "form_import_id": form_import_id,
        "form_import": form_import,
        "form_title": request.POST.get("title", ""),
        "form_answers": request.POST.get("answers", ""),
    })


@login_required
@require_POST
def set_activity_state(request, activity_id, target_state):
    require_teacher(request.user)
    activity = get_object_or_404(Activity, pk=activity_id, teacher=request.user)
    try:
        transition_activity(activity.pk, actor=request.user, target_state=target_state)
    except ValidationError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    return redirect("activities:teacher_activities")


@login_required
@require_POST
def next_question(request, activity_id):
    require_teacher(request.user)
    activity = get_object_or_404(Activity, pk=activity_id, teacher=request.user)
    try:
        advance_question(activity.pk, actor=request.user)
    except ValidationError as exc:
        return JsonResponse({"error": exc.messages[0]}, status=400)
    if request.POST.get("return_to") == "monitor":
        return redirect("activities:monitor", activity_id=activity.pk)
    return redirect("activities:teacher_activities")


def _question_payload(activity, question):
    if question is None:
        return None
    index, total = activity.question_position()
    return {"id": question.pk, "number": question.number,
            "sub_item": question.sub_item, "prompt": question.prompt,
            "index": index, "total": total}


def _authorized_activity(request, activity_id):
    if is_teacher(request.user):
        return get_object_or_404(Activity, pk=activity_id, teacher=request.user)
    if is_student(request.user):
        if not TeamMembership.objects.filter(account=request.user).exists():
            raise PermissionDenied("Student must belong to a Team.")
        return get_object_or_404(Activity, pk=activity_id)
    raise PermissionDenied("Teacher or Student permission is required.")


@login_required
@require_GET
def activity_state(request, activity_id):
    activity = _authorized_activity(request, activity_id)
    question = activity.current_question if activity.state == Activity.State.STARTED else None
    return JsonResponse({
        "activity_id": activity.pk, "state": activity.state,
        "state_version": activity.state_version,
        "updated_at": activity.updated_at.isoformat(),
        "current_question": _question_payload(activity, question),
        "own_submission": None,
    })


@login_required
def student_activities(request):
    if not is_student(request.user):
        raise PermissionDenied("Student permission is required.")
    if not TeamMembership.objects.filter(account=request.user).exists():
        raise PermissionDenied("Student must belong to a Team.")
    return render(request, "student/activities/list.html", {
        "activities": Activity.objects.all()
    })


@login_required
def teacher_monitor(request, activity_id):
    require_teacher(request.user)
    activity = get_object_or_404(Activity, pk=activity_id, teacher=request.user)
    return render(request, "teacher/activities/monitor.html", {"activity": activity})


@login_required
@require_GET
def teacher_submission_status(request, activity_id):
    require_teacher(request.user)
    activity = get_object_or_404(Activity, pk=activity_id, teacher=request.user)
    question = activity.current_question
    teams = []
    for team in Team.objects.order_by("name"):
        answer = Answer.objects.filter(team=team, question=question).select_related("receipt_time").first() if question else None
        teams.append({"team": team.name, "status": "submitted" if answer else "waiting",
                      "answer": answer.text if answer else None,
                      "is_correct": answer.is_correct if answer else None,
                      "submitted_at": answer.receipt_time.submitted_at.isoformat() if answer else None})
    return JsonResponse({
        "state": activity.state,
        "state_version": activity.state_version,
        "current_question": _question_payload(
            activity, question if activity.state == Activity.State.STARTED else None),
        "has_next_question": activity.state == Activity.State.STARTED and activity.has_next_question,
        "teams": teams,
    })
