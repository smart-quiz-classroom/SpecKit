"""Template context shared by every page: the signed-in user's role and team."""
from apps.accounts.models import TeamMembership
from apps.accounts.permissions import is_student, is_teacher


def user_role(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"user_role": None, "user_team": None}
    if is_teacher(user):
        return {"user_role": "teacher", "user_team": None}
    if is_student(user):
        membership = TeamMembership.objects.filter(account=user).select_related("team").first()
        return {"user_role": "student", "user_team": membership.team if membership else None}
    return {"user_role": None, "user_team": None}
