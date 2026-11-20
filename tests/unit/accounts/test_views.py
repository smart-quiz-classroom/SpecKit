from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Account, Team, TeamMembership


class AccountViewsTests(TestCase):
    def setUp(self):
        self.teacher = Account.objects.create_teacher(
            username="teacher", password="teacher-password"
        )
        self.student = Account.objects.create_student(
            username="student", password="student-password"
        )
        self.team = Team.objects.create(name="Blue")
        TeamMembership.objects.create(
            account=self.student, team=self.team, assigned_by=self.teacher
        )

    def test_unauthenticated_teacher_page_redirects_to_login(self):
        response = self.client.get(reverse("accounts:teacher_dashboard"))
        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('accounts:teacher_dashboard')}",
        )

    def test_student_cannot_open_teacher_account_setup(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("accounts:teacher_dashboard"))
        self.assertEqual(response.status_code, 403)

    def test_teacher_can_create_team(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("accounts:create_team"), {"name": "Gold"}
        )
        self.assertRedirects(response, reverse("accounts:teacher_dashboard"))
        self.assertTrue(Team.objects.filter(name="Gold").exists())

    def test_teacher_can_create_student_with_team(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("accounts:create_student"),
            {
                "username": "new-student",
                "email": "",
                "password": "a-safe-test-password-7582",
                "team": self.team.pk,
            },
        )
        self.assertRedirects(response, reverse("accounts:teacher_dashboard"))
        account = Account.objects.get(username="new-student")
        self.assertEqual(account.team_membership.team, self.team)

    def test_student_can_only_view_own_team_identity(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("accounts:student_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Blue")
        self.assertNotContains(response, "Gold")
