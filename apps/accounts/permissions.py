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
        raise PermissionDenied("Teacher permission is required for this action.")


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
        raise PermissionDenied("You do not have access to this team's information.")
