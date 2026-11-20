from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from apps.accounts.models import Account, Team, TeamMembership
from apps.accounts.services import assign_student_to_team


class TeamMembershipTests(TestCase):
    def setUp(self):
        self.teacher = Account.objects.create_teacher(
            username="teacher", password="teacher-password"
        )
        self.student = Account.objects.create_student(
            username="student", password="student-password"
        )
        self.team = Team.objects.create(name="Blue")
        self.other_team = Team.objects.create(name="Gold")

    def test_teacher_assigns_student_to_one_global_team(self):
        membership = assign_student_to_team(self.teacher, self.student, self.team)
        self.assertEqual(membership.team, self.team)
        self.assertEqual(TeamMembership.objects.filter(account=self.student).count(), 1)

    def test_reassignment_keeps_one_membership_record(self):
        assign_student_to_team(self.teacher, self.student, self.team)
        membership = assign_student_to_team(
            self.teacher, self.student, self.other_team
        )
        self.assertEqual(membership.team, self.other_team)
        self.assertEqual(TeamMembership.objects.filter(account=self.student).count(), 1)

    def test_student_cannot_assign_team_membership(self):
        with self.assertRaises(PermissionDenied):
            assign_student_to_team(self.student, self.student, self.team)

    def test_teacher_account_cannot_be_assigned_to_a_student_team(self):
        with self.assertRaises(ValidationError):
            assign_student_to_team(self.teacher, self.teacher, self.team)
