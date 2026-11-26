"""Teacher account/team setup and Student team views."""
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render

from apps.accounts.forms import StudentAccountForm, TeamAssignmentForm, TeamForm
from apps.accounts.models import Account, AccountPermission, Team, TeamMembership
from apps.activities.models import Activity
from apps.accounts.permissions import is_student, is_teacher, require_teacher
from apps.accounts.services import (
    assign_student_to_team,
    create_student_account,
    create_team,
)


@login_required
def home(request):
    if is_teacher(request.user):
        return redirect("accounts:teacher_dashboard")
    if is_student(request.user):
        return redirect("accounts:student_dashboard")
    raise PermissionDenied("這個帳號沒有教師或學生身分。")


@login_required
def teacher_dashboard(request):
    require_teacher(request.user)
    students = Account.objects.filter(
        account_permission__role=AccountPermission.Role.STUDENT
    ).select_related("team_membership__team")
    return render(
        request,
        "accounts/teacher_dashboard.html",
        {
            "students": students,
            "teams": Team.objects.order_by("pk").prefetch_related("memberships__account"),
            "active_count": Activity.objects.filter(teacher=request.user, state=Activity.State.STARTED).count(),
            "memberships": TeamMembership.objects.select_related("account", "team"),
        },
    )


@login_required
def create_team_view(request):
    require_teacher(request.user)
    form = TeamForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            create_team(actor=request.user, name=form.cleaned_data["name"])
        except ValidationError as exc:
            form.add_error("name", exc)
        else:
            return redirect("accounts:teacher_dashboard")
    return render(request, "accounts/team_form.html", {"form": form})


@login_required
def create_student_view(request):
    require_teacher(request.user)
    form = StudentAccountForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            create_student_account(
                actor=request.user,
                username=form.cleaned_data["username"],
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password"],
                team=form.cleaned_data["team"],
            )
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("accounts:teacher_dashboard")
    return render(request, "accounts/student_form.html", {"form": form})


@login_required
def assign_team_view(request):
    require_teacher(request.user)
    form = TeamAssignmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            assign_student_to_team(
                request.user,
                form.cleaned_data["student"],
                form.cleaned_data["team"],
            )
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("accounts:teacher_dashboard")
    return render(request, "accounts/assignment_form.html", {"form": form})


@login_required
def student_dashboard(request):
    if not is_student(request.user):
        raise PermissionDenied("這個頁面只有學生可以使用。")
    membership = TeamMembership.objects.filter(account=request.user).select_related(
        "team"
    ).first()
    return render(
        request,
        "accounts/student_dashboard.html",
        {"membership": membership},
    )
