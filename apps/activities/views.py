from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.models import TeamMembership
from apps.accounts.permissions import is_student, is_teacher, require_teacher
from apps.activities.models import Activity, Question
from apps.activities.services import transition_activity
from apps.accounts.models import Team
from apps.results.services import unit_rows, winners
from apps.submissions.models import Answer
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
                raise ValidationError("請輸入活動名稱（最多 160 字）。")
            answers = [answer.strip() for answer in request.POST.get("answers", "").splitlines()]
            if len(answers) != imported.prompt_count or any(not answer for answer in answers):
                raise ValidationError("請為每一題輸入一行標準答案，行數要與題數相同。")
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


def _authorized_activity(request, activity_id):
    if is_teacher(request.user):
        return get_object_or_404(Activity, pk=activity_id, teacher=request.user)
    if is_student(request.user):
        if not TeamMembership.objects.filter(account=request.user).exists():
            raise PermissionDenied("你還沒有被分配到組別，請聯絡教師。")
        return get_object_or_404(Activity, pk=activity_id)
    raise PermissionDenied("需要教師或學生身分。")


def _own_submissions(user, activity):
    """The requesting Student's own team submissions, keyed by answer unit."""
    membership = TeamMembership.objects.filter(account=user).first() if is_student(user) else None
    if membership is None:
        return {}
    answers = (Answer.objects.filter(team_id=membership.team_id, question__activity=activity)
               .select_related("question", "receipt_time").order_by("question_id"))
    submitted = {}
    for answer in answers:
        entry = submitted.setdefault(answer.question.number, {
            "submitted_at": answer.receipt_time.submitted_at.isoformat(), "answers": {}})
        entry["answers"][str(answer.question_id)] = answer.text
    return submitted


@login_required
@require_GET
def activity_state(request, activity_id):
    activity = _authorized_activity(request, activity_id)
    return JsonResponse({
        "activity_id": activity.pk, "state": activity.state,
        "state_version": activity.state_version,
        "updated_at": activity.updated_at.isoformat(),
        "unit_count": len(activity.answer_units()),
        "own_submissions": _own_submissions(request.user, activity),
    })


@login_required
def student_activities(request):
    if not is_student(request.user):
        raise PermissionDenied("這個頁面只有學生可以使用。")
    if not TeamMembership.objects.filter(account=request.user).exists():
        raise PermissionDenied("你還沒有被分配到組別，請聯絡教師。")
    return render(request, "student/activities/list.html", {
        "activities": Activity.objects.all()
    })


@login_required
def teacher_monitor(request, activity_id):
    require_teacher(request.user)
    activity = get_object_or_404(Activity, pk=activity_id, teacher=request.user)
    return render(request, "teacher/activities/monitor.html", {"activity": activity})


def _unit_label(unit):
    return f"第 {unit.key} 題" + ("（題組）" if unit.is_group else "")


def _team_status(team, row):
    if row is None:
        return {"team": team.name, "status": "waiting", "answers": None,
                "is_correct": None, "rank": None, "points": 0, "submitted_at": None}
    return {"team": team.name, "status": "submitted",
            "answers": [answer["text"] for answer in row["answers"]],
            "is_correct": row["correct"], "rank": row["rank"], "points": row["points"],
            "submitted_at": row["submitted_at"].isoformat()}


@login_required
@require_GET
def teacher_submission_status(request, activity_id):
    """Live per-unit status of every team, visible only to the owning Teacher."""
    require_teacher(request.user)
    activity = get_object_or_404(Activity, pk=activity_id, teacher=request.user)
    teams = list(Team.objects.order_by("pk"))
    units = []
    for unit in activity.answer_units():
        rows = {row["team_id"]: row for row in unit_rows(unit)}
        units.append({
            "key": unit.key, "label": _unit_label(unit), "is_group": unit.is_group,
            "questions": [{"id": q.pk, "sub_item": q.sub_item, "prompt": q.prompt} for q in unit.questions],
            "leaders": winners(list(rows.values())),
            "teams": [_team_status(team, rows.get(team.pk)) for team in teams],
        })
    return JsonResponse({
        "state": activity.state,
        "state_version": activity.state_version,
        "team_names": [team.name for team in teams],
        "units": units,
    })
