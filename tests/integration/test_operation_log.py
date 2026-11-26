"""Every key classroom operation leaves an OperationLog record."""
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Account
from apps.accounts.services import create_student_account, create_team
from apps.activities.models import Activity, Question
from apps.activities.services import transition_activity
from apps.operation_log.models import OperationLog
from apps.operation_log.services import Operation
from apps.submissions.services import DuplicateSubmission, submit_answer


class OperationLogTests(TestCase):
    def setUp(self):
        self.teacher = Account.objects.create_teacher(username="log-teacher", password="x")
        self.team = create_team(actor=self.teacher, name="Log team")
        self.student = create_student_account(
            actor=self.teacher, username="log-student", password="A-strong-pass-123", team=self.team)
        self.activity = Activity.objects.create(teacher=self.teacher, title="Logged quiz")
        self.q1 = Question.objects.create(activity=self.activity, number="1", expected_answer="a")
        self.q2 = Question.objects.create(activity=self.activity, number="2", expected_answer="b")

    def operations(self, **filters):
        return list(OperationLog.objects.filter(**filters).order_by("pk")
                    .values_list("operation", flat=True))

    def test_account_setup_is_logged(self):
        self.assertEqual(self.operations(actor=self.teacher), [
            Operation.TEAM_CREATED, Operation.STUDENT_CREATED, Operation.TEAM_ASSIGNED])

    def test_activity_lifecycle_and_answers_are_logged(self):
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.STARTED)
        submit_answer(student=self.student, activity_id=self.activity.pk,
                      question_id=self.q1.pk, answer_text="a")
        with self.assertRaises(DuplicateSubmission):
            submit_answer(student=self.student, activity_id=self.activity.pk,
                          question_id=self.q1.pk, answer_text="again")
        submit_answer(student=self.student, activity_id=self.activity.pk,
                      question_id=self.q2.pk, answer_text="b")
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.ENDED)
        with self.assertRaises(ValidationError):
            submit_answer(student=self.student, activity_id=self.activity.pk,
                          question_id=self.q2.pk, answer_text="late")

        self.assertEqual(self.operations(activity=self.activity), [
            Operation.ACTIVITY_STARTED, Operation.ANSWER_ACCEPTED, Operation.ANSWER_REJECTED,
            Operation.ANSWER_ACCEPTED, Operation.ACTIVITY_ENDED, Operation.ANSWER_REJECTED])
        rejected = OperationLog.objects.filter(operation=Operation.ANSWER_REJECTED).order_by("pk")
        self.assertEqual([log.details["reason"] for log in rejected], ["duplicate", "activity_ended"])
        accepted = OperationLog.objects.filter(operation=Operation.ANSWER_ACCEPTED).first()
        self.assertEqual(accepted.actor, self.student)
        self.assertEqual(accepted.details["team"], "Log team")
        self.assertTrue(accepted.details["is_correct"])

    def test_log_is_shown_to_teacher_results_but_not_student_results(self):
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.STARTED)
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.ENDED)
        url = reverse("results:activity_results", args=[self.activity.pk])
        self.client.force_login(self.teacher)
        self.assertContains(self.client.get(url), Operation.ACTIVITY_ENDED)
        self.client.force_login(self.student)
        self.assertNotContains(self.client.get(url), Operation.ACTIVITY_ENDED)
