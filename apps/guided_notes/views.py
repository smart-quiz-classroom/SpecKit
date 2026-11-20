"""Teacher-only Guided Notes import and mapping review pages."""
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render

from apps.accounts.permissions import require_teacher
from apps.guided_notes.exceptions import GuidedNotesError
from apps.guided_notes.importer import import_uploaded_workbook
from apps.guided_notes.services import load_import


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
                record = import_uploaded_workbook(uploaded, owner=request.user)
            except GuidedNotesError as exc:
                error = str(exc)
            else:
                return redirect("guided_notes:import_detail", import_id=record.import_id)
    return render(request, "teacher/guided_notes/import.html", {"error": error})


@login_required
def import_detail_view(request, import_id):
    require_teacher(request.user)
    try:
        record = load_import(import_id, owner=request.user)
    except GuidedNotesError:
        raise PermissionDenied("This Guided Notes import is unavailable to this account.")
    return render(request, "teacher/guided_notes/detail.html", {"imported": record})
