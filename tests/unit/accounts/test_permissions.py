from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from apps.accounts.models import Account, AccountPermission, Team, TeamMembership
from apps.accounts.permissions import can_access_team, is_teacher, require_teacher
from apps.accounts.services import create_student_account, create_team


class AccountPermissionTests(TestCase):
    def setUp(self):
        self.teacher = Account.objects.create_teacher(
            username="teacher", password="teacher-password"
        )
        self.student = Account.objects.create_student(
            username="student", password="student-password"
        )

    def test_teacher_and_student_roles_are_distinct(self):
        self.assertTrue(is_teacher(self.teacher))
        self.assertFalse(is_teacher(self.student))

    def test_unauthenticated_user_is_not_a_teacher(self):
        from django.contrib.auth.models import AnonymousUser

        self.assertFalse(is_teacher(AnonymousUser()))

    def test_student_cannot_create_accounts_or_teams(self):
        with self.assertRaises(PermissionDenied):
            create_student_account(
                actor=self.student,
                username="another-student",
                password="student-password",
                team=None,
            )
        with self.assertRaises(PermissionDenied):
            create_team(actor=self.student, name="Unauthorized")

    def test_teacher_can_create_student_account_and_assign_team(self):
        team = Team.objects.create(name="Blue")
        student = create_student_account(
            actor=self.teacher,
            username="new-student",
            password="long-test-password-938",
            team=team,
        )
        self.assertEqual(student.account_permission.role, AccountPermission.Role.STUDENT)
        self.assertEqual(student.team_membership.team, team)

    def test_student_creation_requires_a_team_and_valid_password(self):
        team = Team.objects.create(name="Blue")
        with self.assertRaises(ValidationError):
            create_student_account(
                actor=self.teacher,
                username="without-team",
                password="a-safe-test-password-7582",
                team=None,
            )
        with self.assertRaises(ValidationError):
            create_student_account(
                actor=self.teacher,
                username="weak-password",
                password="weak",
                team=team,
            )
        self.assertFalse(Account.objects.filter(username="weak-password").exists())

    def test_teacher_permission_guard_rejects_anonymous_user(self):
        from django.contrib.auth.models import AnonymousUser

        with self.assertRaises(PermissionDenied):
            require_teacher(AnonymousUser())

    def test_student_can_only_access_their_assigned_team(self):
        own_team = Team.objects.create(name="Own")
        other_team = Team.objects.create(name="Other")
        from apps.accounts.services import assign_student_to_team

        assign_student_to_team(self.teacher, self.student, own_team)
        self.assertTrue(can_access_team(self.student, own_team))
        self.assertFalse(can_access_team(self.student, other_team))

    def test_membership_model_rejects_teacher_as_team_member(self):
        membership = TeamMembership(account=self.teacher, team=Team.objects.create(name="Staff"))
        with self.assertRaises(ValidationError):
            membership.full_clean()

    def test_superuser_bootstrap_has_teacher_role(self):
        bootstrap = Account.objects.create_superuser(
            username="bootstrap", password="bootstrap-password"
        )
        self.assertEqual(
            bootstrap.account_permission.role,
            AccountPermission.Role.TEACHER,
        )
