"""Server-side role and team authorization helpers."""
from django.core.exceptions import PermissionDenied

from apps.accounts.models import AccountPermission, TeamMembership


def is_teacher(user):
    if not getattr(user, "is_authenticated", False):
        return False
    try:
        return user.account_permission.role == AccountPermission.Role.TEACHER
    except AccountPermission.DoesNotExist:
        return False


def is_student(user):
    if not getattr(user, "is_authenticated", False):
        return False
    try:
        return user.account_permission.role == AccountPermission.Role.STUDENT
    except AccountPermission.DoesNotExist:
        return False


def require_teacher(user):
    if not is_teacher(user):
        raise PermissionDenied("這個操作需要教師權限。")


def can_access_team(user, team):
    if is_teacher(user):
        return True
    if not is_student(user):
        return False
    try:
        return user.team_membership.team_id == team.pk
    except TeamMembership.DoesNotExist:
        return False


def require_team_access(user, team):
    if not can_access_team(user, team):
        raise PermissionDenied("你沒有權限查看這個組別的資料。")
