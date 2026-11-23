"""Teacher-driven, one-way advancement through an activity's questions."""
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Account, Team, TeamMembership
from apps.activities.models import Activity, Question
from apps.activities.services import advance_question, transition_activity
from apps.submissions.models import Answer
from apps.submissions.services import submit_answer


class QuestionAdvancementTests(TestCase):
    def setUp(self):
        self.teacher = Account.objects.create_teacher(username="next-teacher", password="x")
        self.other_teacher = Account.objects.create_teacher(username="next-other", password="x")
        self.student = Account.objects.create_student(username="next-student", password="x")
        self.team = Team.objects.create(name="Next team")
        TeamMembership.objects.create(account=self.student, team=self.team)
        self.activity = Activity.objects.create(teacher=self.teacher, title="Three questions")
        self.questions = [
            Question.objects.create(activity=self.activity, number=str(i), prompt=f"Q{i}",
                                    expected_answer=f"a{i}")
            for i in (1, 2, 3)
        ]

    def start(self):
        return transition_activity(self.activity.pk, actor=self.teacher,
                                   target_state=Activity.State.STARTED)

    def submit(self, question, text):
        return submit_answer(student=self.student, activity_id=self.activity.pk,
                             question_id=question.pk, answer_text=text)

    def test_advances_in_order_and_bumps_state_version(self):
        started = self.start()
        self.assertEqual(started.current_question_id, self.questions[0].pk)
        advanced = advance_question(self.activity.pk, actor=self.teacher)
        self.assertEqual(advanced.current_question_id, self.questions[1].pk)
        self.assertEqual(advanced.state_version, started.state_version + 1)
        self.assertEqual(advanced.question_position(), (2, 3))
        advanced = advance_question(self.activity.pk, actor=self.teacher)
        self.assertEqual(advanced.current_question_id, self.questions[2].pk)
        self.assertFalse(advanced.has_next_question)

    def test_cannot_advance_past_last_question(self):
        self.start()
        advance_question(self.activity.pk, actor=self.teacher)
        advance_question(self.activity.pk, actor=self.teacher)
        with self.assertRaisesMessage(ValidationError, "last question"):
            advance_question(self.activity.pk, actor=self.teacher)
        self.activity.refresh_from_db()
        self.assertEqual(self.activity.current_question_id, self.questions[2].pk)

    def test_cannot_advance_unless_started(self):
        with self.assertRaises(ValidationError):
            advance_question(self.activity.pk, actor=self.teacher)
        self.start()
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.ENDED)
        with self.assertRaises(ValidationError):
            advance_question(self.activity.pk, actor=self.teacher)

    def test_only_owner_teacher_can_advance(self):
        self.start()
        with self.assertRaises(PermissionError):
            advance_question(self.activity.pk, actor=self.other_teacher)
        self.client.force_login(self.student)
        response = self.client.post(reverse("activities:next_question", args=[self.activity.pk]))
        self.assertEqual(response.status_code, 403)
        self.client.force_login(self.other_teacher)
        response = self.client.post(reverse("activities:next_question", args=[self.activity.pk]))
        self.assertEqual(response.status_code, 404)
        self.activity.refresh_from_db()
        self.assertEqual(self.activity.current_question_id, self.questions[0].pk)

    def test_previous_question_closes_and_team_can_answer_next_question(self):
        self.start()
        first = self.submit(self.questions[0], "a1")
        self.assertTrue(first.is_correct)
        advance_question(self.activity.pk, actor=self.teacher)
        with self.assertRaisesMessage(ValidationError, "not open"):
            self.submit(self.questions[0], "late")
        second = self.submit(self.questions[1], "a2")
        self.assertTrue(second.is_correct)
        self.assertEqual(Answer.objects.filter(team=self.team).count(), 2)
        self.assertEqual(second.score.speed_rank, 1)

    def test_view_advances_and_returns_to_requested_page(self):
        self.start()
        self.client.force_login(self.teacher)
        response = self.client.post(reverse("activities:next_question", args=[self.activity.pk]),
                                    {"return_to": "monitor"})
        self.assertRedirects(response, reverse("activities:monitor", args=[self.activity.pk]))
        response = self.client.post(reverse("activities:next_question", args=[self.activity.pk]))
        self.assertRedirects(response, reverse("activities:teacher_activities"))
        response = self.client.post(reverse("activities:next_question", args=[self.activity.pk]))
        self.assertEqual(response.status_code, 400)
        self.assertIn("last question", response.json()["error"])

    def test_student_poll_and_teacher_monitor_report_question_position(self):
        self.start()
        advance_question(self.activity.pk, actor=self.teacher)
        self.client.force_login(self.student)
        state = self.client.get(reverse("activities:activity_state", args=[self.activity.pk])).json()
        self.assertEqual(state["current_question"]["id"], self.questions[1].pk)
        self.assertEqual((state["current_question"]["index"], state["current_question"]["total"]), (2, 3))
        self.client.force_login(self.teacher)
        monitor = self.client.get(reverse("activities:submission_status", args=[self.activity.pk])).json()
        self.assertEqual(monitor["current_question"]["id"], self.questions[1].pk)
        self.assertTrue(monitor["has_next_question"])

    def test_pages_show_next_button_only_when_another_question_exists(self):
        self.start()
        self.client.force_login(self.teacher)
        next_url = reverse("activities:next_question", args=[self.activity.pk])
        for _ in range(2):
            self.assertContains(self.client.get(reverse("activities:teacher_activities")), next_url)
            self.assertContains(self.client.get(reverse("activities:monitor", args=[self.activity.pk])), next_url)
            advance_question(self.activity.pk, actor=self.teacher)
        self.assertNotContains(self.client.get(reverse("activities:teacher_activities")), next_url)
        self.assertNotContains(self.client.get(reverse("activities:monitor", args=[self.activity.pk])), next_url)
