from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from datetime import datetime, timezone as datetime_timezone
from unittest.mock import patch

from apps.accounts.models import Account, Team, TeamMembership
from apps.activities.models import Activity, Question
from apps.activities.services import transition_activity
from apps.scoring.models import Score
from apps.submissions.models import Answer
from apps.submissions.services import DuplicateSubmission, submit_answer


class SubmissionScoringTests(TestCase):
    def setUp(self):
        self.teacher = Account.objects.create_teacher(username="score-teacher", password="x")
        self.students = [Account.objects.create_student(username=f"score{i}", password="x") for i in range(3)]
        self.teams = [Team.objects.create(name=f"Score team {i}") for i in range(3)]
        for student, team in zip(self.students, self.teams):
            TeamMembership.objects.create(account=student, team=team)
        self.activity = Activity.objects.create(teacher=self.teacher, title="Score test")
        self.question = Question.objects.create(activity=self.activity, number="1", expected_answer="  exact  ")
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.STARTED)

    def submit(self, index, text):
        return submit_answer(student=self.students[index], activity_id=self.activity.pk,
                             question_id=self.question.pk, answer_text=text)

    def test_trimmed_exact_match_incorrect_and_duplicate(self):
        correct = self.submit(0, "exact")
        wrong = self.submit(1, "Exact!")
        self.assertTrue(correct.is_correct)
        self.assertFalse(wrong.is_correct)
        self.assertEqual(correct.receipt_time.submitted_at.microsecond % 1000, 0)
        with self.assertRaises(DuplicateSubmission):
            self.submit(0, "retry")
        self.assertEqual(Answer.objects.filter(team=self.teams[0], question=self.question).count(), 1)
        wrong_score = Score.objects.get(answer=wrong)
        self.assertIsNone(wrong_score.rank)
        self.assertEqual(wrong_score.points, 0)

    def test_two_teams_tied_for_third_both_earn_one_point(self):
        base = datetime(2026, 1, 1, tzinfo=datetime_timezone.utc)
        moments = [base.replace(microsecond=ms * 1000) for ms in (0, 1, 2, 2)]
        extra = Account.objects.create_student(username="score-extra", password="x")
        team = Team.objects.create(name="Score team 3")
        TeamMembership.objects.create(account=extra, team=team)
        students = self.students + [extra]
        with patch("apps.submissions.services.server_receipt_time", side_effect=moments):
            answers = [submit_answer(student=s, activity_id=self.activity.pk, question_id=self.question.pk,
                                     answer_text="exact") for s in students]
        scores = [Score.objects.get(answer=answer) for answer in answers]
        self.assertEqual([score.rank for score in scores], [1, 2, 3, 3])
        self.assertEqual([score.points for score in scores], [3, 2, 1, 1])

    def test_fourth_place_and_wrong_answers_earn_nothing(self):
        base = datetime(2026, 1, 1, tzinfo=datetime_timezone.utc)
        extra = Account.objects.create_student(username="score-extra", password="x")
        team = Team.objects.create(name="Score team 3")
        TeamMembership.objects.create(account=extra, team=team)
        moments = [base.replace(microsecond=ms * 1000) for ms in (0, 1, 2, 3)]
        texts = ["wrong", "exact", "exact", "exact"]
        with patch("apps.submissions.services.server_receipt_time", side_effect=moments):
            answers = [submit_answer(student=s, activity_id=self.activity.pk, question_id=self.question.pk,
                                     answer_text=t) for s, t in zip(self.students + [extra], texts)]
        scores = [Score.objects.get(answer=answer) for answer in answers]
        self.assertEqual([score.rank for score in scores], [None, 1, 2, 3])
        self.assertEqual([score.points for score in scores], [0, 3, 2, 1])

    def test_incorrect_first_answer_still_blocks_resubmission(self):
        wrong = self.submit(0, "wrong")
        self.assertFalse(wrong.is_correct)
        with self.assertRaises(DuplicateSubmission):
            self.submit(0, "exact")
        self.assertEqual(Answer.objects.get(team=self.teams[0], question=self.question).text, "wrong")

    def test_student_without_team_cannot_submit(self):
        loner = Account.objects.create_student(username="no-team", password="x")
        with self.assertRaises(PermissionDenied):
            submit_answer(student=loner, activity_id=self.activity.pk,
                          question_id=self.question.pk, answer_text="exact")
        self.assertFalse(Answer.objects.filter(question=self.question).exists())

    def test_question_must_belong_to_activity(self):
        other = Activity.objects.create(teacher=self.teacher, title="Other")
        question = Question.objects.create(activity=other, number="2", expected_answer="x")
        with self.assertRaises(ValidationError):
            submit_answer(student=self.students[0], activity_id=self.activity.pk,
                          question_id=question.pk, answer_text="x")

    def test_two_first_places_both_earn_three_and_skip_second(self):
        t0 = datetime(2026, 1, 1, tzinfo=datetime_timezone.utc)
        with patch("apps.submissions.services.server_receipt_time", side_effect=[t0, t0, t0.replace(microsecond=1000)]):
            answers = [self.submit(i, "exact") for i in range(3)]
        scores = [Score.objects.get(answer=answer) for answer in answers]
        self.assertEqual([score.rank for score in scores], [1, 1, 3])
        self.assertEqual([score.points for score in scores], [3, 3, 1])

    def test_top_three_correct_teams_earn_three_two_one(self):
        base = datetime(2026, 1, 1, tzinfo=datetime_timezone.utc)
        moments = [base, base.replace(microsecond=1000), base.replace(microsecond=2000)]
        with patch("apps.submissions.services.server_receipt_time", side_effect=moments):
            answers = [self.submit(i, "exact") for i in range(3)]
        scores = [Score.objects.get(answer=answer) for answer in answers]
        self.assertEqual([score.rank for score in scores], [1, 2, 3])
        self.assertEqual([score.points for score in scores], [3, 2, 1])
