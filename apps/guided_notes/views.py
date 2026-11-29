"""Teacher-only Google Sheets import by link, mapping review, and export."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import require_teacher
from apps.activities.models import Activity
from apps.guided_notes import google_auth
from apps.guided_notes.exceptions import GuidedNotesError
from apps.guided_notes.services import export_answers_to_sheet, import_google_sheet, load_import
from apps.operation_log.services import Operation, record
from apps.results.services import fastest_row, unit_rows


@login_required
def import_sheet_view(request):
    """Import a Guided Notes spreadsheet from a pasted Google Sheets link."""
    require_teacher(request.user)
    error = None
    sheet_url = ""
    if request.method == "POST":
        sheet_url = request.POST.get("sheet_url", "").strip()
        try:
            imported = import_google_sheet(sheet_url, owner=request.user, client=google_auth.get_client())
        except GuidedNotesError as exc:
            error = str(exc)
        else:
            record(Operation.GUIDED_NOTES_IMPORTED, actor=request.user,
                   import_id=imported.import_id, spreadsheet_id=imported.spreadsheet_id,
                   spreadsheet_title=imported.spreadsheet_title, prompt_count=imported.prompt_count)
            return redirect("guided_notes:import_detail", import_id=imported.import_id)
    return render(request, "teacher/guided_notes/import.html", {
        "error": error,
        "sheet_url": sheet_url,
        "google_configured": google_auth.configured(),
        "service_account_file": google_auth.service_account_file(),
    })


@login_required
def import_detail_view(request, import_id):
    require_teacher(request.user)
    try:
        imported = load_import(import_id, owner=request.user)
    except GuidedNotesError:
        raise PermissionDenied("這個帳號無法使用這筆學習單匯入紀錄。")
    return render(request, "teacher/guided_notes/detail.html", {"imported": imported})


def fastest_answers(activity):
    """For each answer unit, the fastest team's answers, correct or not.

    A group writes every sub-answer of that team. Keys are Guided Notes
    prompt identifiers (``number`` or ``number:sub_item``).
    """
    answers = {}
    for unit in activity.answer_units():
        row = fastest_row(unit_rows(unit))
        if row is None:
            continue
        for question, answer in zip(unit.questions, row["answers"]):
            prompt_id = f"{question.number}:{question.sub_item}" if question.sub_item else question.number
            answers[prompt_id] = answer["text"]
    return answers


@login_required
@require_POST
def export_activity_view(request, activity_id):
    require_teacher(request.user)
    activity = Activity.objects.filter(pk=activity_id, teacher=request.user).first()
    if activity is None or activity.state != Activity.State.ENDED or not activity.guided_notes_import_id:
        raise PermissionDenied("只有已結束、且來自學習單的活動可以寫回。")
    try:
        imported = load_import(activity.guided_notes_import_id, owner=request.user)
        written = export_answers_to_sheet(imported, fastest_answers(activity), client=google_auth.get_client())
    except GuidedNotesError as exc:
        record(Operation.GUIDED_NOTES_EXPORT_FAILED, actor=request.user, activity=activity,
               error_type=type(exc).__name__, error=str(exc))
        messages.error(request, f"寫回失敗：{exc}")
        return redirect("activities:teacher_activities")
    record(Operation.GUIDED_NOTES_EXPORTED, actor=request.user, activity=activity,
           import_id=imported.import_id, spreadsheet_id=imported.spreadsheet_id, written_count=written)
    messages.success(
        request,
        f"已將 {written} 格「最快送出」的答案寫回 Google Sheets「{imported.spreadsheet_title}」。",
    )
    return redirect("activities:teacher_activities")
