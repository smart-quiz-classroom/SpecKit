"""Teacher-only Google Sheets connection, import, mapping review, and export."""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.dateparse import parse_datetime
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.accounts.permissions import require_teacher
from apps.activities.models import Activity
from apps.guided_notes import google_auth
from apps.guided_notes.exceptions import GoogleNotConnected, GuidedNotesError
from apps.guided_notes.services import export_answers_to_sheet, import_google_sheet, load_import
from apps.operation_log.services import Operation, record
from apps.results.services import unit_rows


def _safe_next(request, candidate, default):
    if candidate and url_has_allowed_host_and_scheme(candidate, allowed_hosts={request.get_host()}):
        return candidate
    return default


@login_required
def import_sheet_view(request):
    """List the Teacher's Google Sheets and import the one they choose."""
    require_teacher(request.user)
    error = None
    if request.method == "POST":
        try:
            imported = import_google_sheet(
                request.POST.get("spreadsheet_id", ""), owner=request.user,
                client=google_auth.client_for_request(request))
        except GoogleNotConnected as exc:
            google_auth.disconnect(request)
            error = str(exc)
        except GuidedNotesError as exc:
            error = str(exc)
        else:
            record(Operation.GUIDED_NOTES_IMPORTED, actor=request.user,
                   import_id=imported.import_id, spreadsheet_id=imported.spreadsheet_id,
                   spreadsheet_title=imported.spreadsheet_title, prompt_count=imported.prompt_count)
            return redirect("guided_notes:import_detail", import_id=imported.import_id)

    search = request.GET.get("q", "").strip()
    spreadsheets = []
    connected = google_auth.is_connected(request)
    if connected:
        try:
            spreadsheets = google_auth.client_for_request(request).list_spreadsheets(search)
            for sheet in spreadsheets:
                sheet["modified"] = parse_datetime(sheet.get("modifiedTime") or "")
                sheet["owner"] = ", ".join(o.get("displayName", "") for o in sheet.get("owners", []))
        except GoogleNotConnected as exc:
            google_auth.disconnect(request)
            connected = False
            error = error or str(exc)
        except GuidedNotesError as exc:
            error = error or str(exc)
    return render(request, "teacher/guided_notes/import.html", {
        "error": error,
        "search": search,
        "spreadsheets": spreadsheets,
        "google_configured": google_auth.oauth_configured(),
        "google_secrets_path": getattr(settings, "GOOGLE_OAUTH_CLIENT_SECRETS_FILE", ""),
        "google_connected": connected,
    })


@login_required
def import_detail_view(request, import_id):
    require_teacher(request.user)
    try:
        imported = load_import(import_id, owner=request.user)
    except GuidedNotesError:
        raise PermissionDenied("這個帳號無法使用這筆學習單匯入紀錄。")
    return render(request, "teacher/guided_notes/detail.html", {"imported": imported})


@login_required
@require_POST
def export_activity_view(request, activity_id):
    require_teacher(request.user)
    activity = Activity.objects.filter(pk=activity_id, teacher=request.user).first()
    if activity is None or activity.state != Activity.State.ENDED or not activity.guided_notes_import_id:
        raise PermissionDenied("只有已結束、且來自學習單的活動可以寫回。")
    try:
        imported = load_import(activity.guided_notes_import_id, owner=request.user)
        winners = {}
        for unit in activity.answer_units():
            # Fastest correct team for the unit; a group writes all its sub-answers.
            winner = next((row for row in unit_rows(unit) if row["speed_rank"] == 1), None)
            if winner is None:
                continue
            for question, answer in zip(unit.questions, winner["answers"]):
                prompt_id = f"{question.number}:{question.sub_item}" if question.sub_item else question.number
                winners[prompt_id] = answer["text"]
        written = export_answers_to_sheet(imported, winners, client=google_auth.client_for_request(request))
    except GoogleNotConnected as exc:
        google_auth.disconnect(request)
        record(Operation.GUIDED_NOTES_EXPORT_FAILED, actor=request.user, activity=activity,
               error_type=type(exc).__name__, error=str(exc))
        messages.error(request, f"寫回失敗：{exc}請到「匯入學習單」連接後再寫回一次。")
        return redirect("activities:teacher_activities")
    except GuidedNotesError as exc:
        record(Operation.GUIDED_NOTES_EXPORT_FAILED, actor=request.user, activity=activity,
               error_type=type(exc).__name__, error=str(exc))
        messages.error(request, f"寫回失敗：{exc}")
        return redirect("activities:teacher_activities")
    record(Operation.GUIDED_NOTES_EXPORTED, actor=request.user, activity=activity,
           import_id=imported.import_id, spreadsheet_id=imported.spreadsheet_id, winner_count=written)
    messages.success(
        request,
        f"已將 {written} 個搶答成功的答案寫回 Google Sheets「{imported.spreadsheet_title}」。",
    )
    return redirect("activities:teacher_activities")


@login_required
def google_connect_view(request):
    require_teacher(request.user)
    next_url = _safe_next(request, request.GET.get("next"), reverse("guided_notes:import_sheet"))
    try:
        return redirect(google_auth.begin_authorization(request, next_url))
    except GuidedNotesError as exc:
        messages.error(request, str(exc))
        return redirect(next_url)


@login_required
def google_callback_view(request):
    require_teacher(request.user)
    default = reverse("guided_notes:import_sheet")
    try:
        next_url = google_auth.finish_authorization(request)
    except GuidedNotesError as exc:
        messages.error(request, str(exc))
        return redirect(default)
    messages.success(request, "已連接 Google 帳號。")
    return redirect(_safe_next(request, next_url, default))


@login_required
@require_POST
def google_disconnect_view(request):
    require_teacher(request.user)
    google_auth.disconnect(request)
    messages.info(request, "已中斷 Google 帳號連接。")
    return redirect("guided_notes:import_sheet")
