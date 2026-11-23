"""Teacher-only Guided Notes import and mapping review pages."""
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.http import HttpResponse
from django.views.decorators.http import require_POST

from apps.accounts.permissions import require_teacher
from apps.guided_notes.exceptions import GuidedNotesError
from apps.guided_notes.importer import import_uploaded_workbook
from apps.guided_notes.services import load_import
from apps.guided_notes.services import read_source
from apps.guided_notes.exporter import write_answers_to_copy
from apps.activities.models import Activity
from apps.submissions.models import Answer
from apps.operation_log.services import Operation, record


@login_required
def import_workbook_view(request):
    require_teacher(request.user)
    error = None
    if request.method == "POST":
        uploaded = request.FILES.get("workbook")
        if not uploaded:
            error = "Choose a .xlsx workbook to import."
        else:
            try:
                imported = import_uploaded_workbook(uploaded, owner=request.user)
            except GuidedNotesError as exc:
                error = str(exc)
            else:
                record(Operation.GUIDED_NOTES_IMPORTED, actor=request.user,
                       import_id=imported.import_id, filename=imported.original_filename,
                       prompt_count=imported.prompt_count)
                return redirect("guided_notes:import_detail", import_id=imported.import_id)
    return render(request, "teacher/guided_notes/import.html", {"error": error})


@login_required
def import_detail_view(request, import_id):
    require_teacher(request.user)
    try:
        imported = load_import(import_id, owner=request.user)
    except GuidedNotesError:
        raise PermissionDenied("This Guided Notes import is unavailable to this account.")
    return render(request, "teacher/guided_notes/detail.html", {"imported": imported})


@login_required
@require_POST
def export_activity_view(request, activity_id):
    require_teacher(request.user)
    activity = Activity.objects.filter(pk=activity_id, teacher=request.user).first()
    if activity is None or activity.state != Activity.State.ENDED or not activity.guided_notes_import_id:
        raise PermissionDenied("Only ended activities with a Guided Notes source can be exported.")
    try:
        imported = load_import(activity.guided_notes_import_id, owner=request.user)
        source = read_source(imported)
        winners = {}
        for question in activity.questions.all():
            winner = Answer.objects.filter(question=question, score__speed_rank=1).order_by("pk").first()
            if winner:
                prompt_id = f"{question.number}:{question.sub_item}" if question.sub_item else question.number
                winners[prompt_id] = winner.text
        output = write_answers_to_copy(source, imported, winners)
    except GuidedNotesError as exc:
        return HttpResponse(str(exc), status=400)
    record(Operation.GUIDED_NOTES_EXPORTED, actor=request.user, activity=activity,
           import_id=imported.import_id, winner_count=len(winners))
    response = HttpResponse(output, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = f'attachment; filename="{activity.pk}-results.xlsx"'
    return response
