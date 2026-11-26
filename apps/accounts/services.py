"""Validated account and Team operations owned by the accounts module."""
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounts.models import Account, AccountPermission, Team, TeamMembership
from apps.accounts.permissions import require_teacher
from apps.operation_log.services import Operation, record


@transaction.atomic
def create_student_account(*, actor, username, password, email="", team):
    require_teacher(actor)
    if team is None:
        raise ValidationError({"team": "請為學生選擇組別。"})
    candidate = Account(username=username, email=email)
    candidate.full_clean(exclude=["password"])
    validate_password(password, user=candidate)
    account = Account.objects.create_student(
        username=username, email=email, password=password
    )
    record(Operation.STUDENT_CREATED, actor=actor, student=account.username)
    assign_student_to_team(actor, account, team)
    return account


@transaction.atomic
def create_team(*, actor, name):
    require_teacher(actor)
    team = Team(name=name.strip())
    team.full_clean()
    team.save()
    record(Operation.TEAM_CREATED, actor=actor, team=team.name)
    return team


@transaction.atomic
def assign_student_to_team(actor, student, team):
    require_teacher(actor)
    try:
        role = student.account_permission.role
    except AccountPermission.DoesNotExist as exc:
        raise ValidationError("帳號必須是教師或學生。") from exc
    if role != AccountPermission.Role.STUDENT:
        raise ValidationError("只有學生帳號可以分配組別。")
    membership, _created = TeamMembership.objects.update_or_create(
        account=student,
        defaults={"team": team, "assigned_by": actor},
    )
    record(Operation.TEAM_ASSIGNED, actor=actor, student=student.username, team=team.name)
    return membership
