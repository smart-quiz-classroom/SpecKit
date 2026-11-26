"""All blanks open at once; each answer unit (single blank or whole group) is scored separately."""
from datetime import datetime, timedelta, timezone as datetime_timezone
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import Account, Team, TeamMembership
from apps.activities.models import Activity, Question
from apps.activities.services import transition_activity
from apps.results.services import activity_results
from apps.scoring.models import Score
from apps.submissions.models import Answer
from apps.submissions.services import DuplicateSubmission, submit_unit
from tests.guided_notes.sheets_fakes import import_sample

T0 = datetime(2026, 1, 1, tzinfo=datetime_timezone.utc)


def at(ms):
    return T0 + timedelta(milliseconds=ms)


class AnswerUnitTests(TestCase):
    def setUp(self):
        self.teacher = Account.objects.create_teacher(username="unit-teacher", password="x")
        self.students = [Account.objects.create_student(username=f"unit{i}", password="x") for i in range(3)]
        self.teams = [Team.objects.create(name=f"Team {i}") for i in range(3)]
        for student, team in zip(self.students, self.teams):
            TeamMembership.objects.create(account=student, team=team)
        self.activity = Activity.objects.create(teacher=self.teacher, title="Units")
        # Group 1 with two sub-items, then single questions 2 and 3.
        self.g1 = Question.objects.create(activity=self.activity, number="1", sub_item="1", expected_answer="a")
        self.g2 = Question.objects.create(activity=self.activity, number="1", sub_item="2", expected_answer="b")
        self.q2 = Question.objects.create(activity=self.activity, number="2", expected_answer="c")
        self.q3 = Question.objects.create(activity=self.activity, number="3", expected_answer="d")
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.STARTED)

    def submit(self, team_index, unit, answers):
        return submit_unit(student=self.students[team_index], activity_id=self.activity.pk,
                           unit_key=unit, answers=answers)

    def speed(self, team_index, question):
        return Score.objects.get(answer__team=self.teams[team_index], answer__question=question).speed_rank

    def points(self, team_index, question):
        score = Score.objects.get(answer__team=self.teams[team_index], answer__question=question)
        return score.speed_points, score.correctness_points

    def test_units_follow_source_order_and_group_by_number(self):
        units = self.activity.answer_units()
        self.assertEqual([unit.key for unit in units], ["1", "2", "3"])
        self.assertTrue(units[0].is_group)
        self.assertEqual(units[0].question_ids, [self.g1.pk, self.g2.pk])
        self.assertFalse(units[1].is_group)

    def test_any_unit_can_be_answered_in_any_order_while_started(self):
        self.submit(0, "3", {self.q3.pk: "d"})
        self.submit(0, "1", {self.g1.pk: "a", self.g2.pk: "b"})
        self.submit(0, "2", {self.q2.pk: "c"})
        self.assertEqual(Answer.objects.filter(team=self.teams[0]).count(), 4)

    def test_fastest_wrong_answer_passes_the_point_to_fastest_correct(self):
        with patch("apps.submissions.services.server_receipt_time", side_effect=[at(0), at(5), at(9)]):
            self.submit(0, "2", {self.q2.pk: "wrong"})
            self.submit(1, "2", {self.q2.pk: "c"})
            self.submit(2, "2", {self.q2.pk: "c"})
        self.assertIsNone(self.speed(0, self.q2))
        self.assertEqual(self.speed(1, self.q2), 1)
        self.assertEqual(self.speed(2, self.q2), 2)
        # Wrong answers earn no speed or correctness points; correct teams get 3/2 speed and 3 correctness.
        self.assertEqual([self.points(i, self.q2) for i in range(3)], [(None, None), (3, 3), (2, 3)])
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.ENDED)
        self.activity.refresh_from_db()
        unit = next(item for item in activity_results(self.activity) if item["unit"].key == "2")
        self.assertEqual(unit["winners"], ["Team 1"])

    def test_each_unit_is_ranked_separately(self):
        with patch("apps.submissions.services.server_receipt_time", side_effect=[at(0), at(1), at(2), at(3)]):
            self.submit(0, "2", {self.q2.pk: "c"})
            self.submit(1, "3", {self.q3.pk: "d"})
            self.submit(1, "2", {self.q2.pk: "c"})
            self.submit(0, "3", {self.q3.pk: "d"})
        self.assertEqual((self.speed(0, self.q2), self.speed(1, self.q2)), (1, 2))
        self.assertEqual((self.speed(1, self.q3), self.speed(0, self.q3)), (1, 2))

    def test_group_scores_only_when_every_sub_item_is_correct(self):
        with patch("apps.submissions.services.server_receipt_time", side_effect=[at(0), at(5)]):
            self.submit(0, "1", {self.g1.pk: "a", self.g2.pk: "wrong"})
            self.submit(1, "1", {self.g1.pk: "a", self.g2.pk: "b"})
        team0 = Score.objects.filter(answer__team=self.teams[0], answer__question__number="1")
        self.assertEqual({(s.speed_rank, s.correctness_points) for s in team0}, {(None, None)})
        team1 = Score.objects.filter(answer__team=self.teams[1], answer__question__number="1")
        self.assertEqual({(s.speed_rank, s.speed_points, s.correctness_points) for s in team1}, {(1, 3, 3)})

    def test_group_must_be_submitted_whole_and_complete(self):
        with self.assertRaisesMessage(ValidationError, "題組必須整組一起送出"):
            self.submit(0, "1", {self.g1.pk: "a"})
        with self.assertRaisesMessage(ValidationError, "每一格都要填寫"):
            self.submit(0, "1", {self.g1.pk: "a", self.g2.pk: "  "})
        with self.assertRaises(ValidationError):
            self.submit(0, "1", {self.g1.pk: "a", self.q2.pk: "c"})
        self.assertFalse(Answer.objects.exists())

    def test_group_shares_one_receipt_time_and_cannot_be_resubmitted(self):
        created = self.submit(0, "1", {self.g1.pk: "a", self.g2.pk: "b"})
        self.assertEqual(len({answer.receipt_time.submitted_at for answer in created}), 1)
        with self.assertRaises(DuplicateSubmission):
            self.submit(0, "1", {self.g1.pk: "x", self.g2.pk: "y"})
        self.assertEqual(Answer.objects.filter(team=self.teams[0]).count(), 2)

    def test_no_unit_accepts_answers_after_end(self):
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.ENDED)
        with self.assertRaisesMessage(ValidationError, "沒有開放作答"):
            self.submit(0, "2", {self.q2.pk: "c"})

    def test_answer_page_shows_every_blank_and_student_poll_reports_own_team_only(self):
        self.submit(1, "2", {self.q2.pk: "c"})
        self.client.force_login(self.students[0])
        page = self.client.get(reverse("submissions:answer_page", args=[self.activity.pk]))
        for question in (self.g1, self.g2, self.q2, self.q3):
            self.assertContains(page, f'name="answer_{question.pk}"')
        self.assertContains(page, "送出整個題組")
        state = self.client.get(reverse("activities:activity_state", args=[self.activity.pk])).json()
        self.assertEqual(state["unit_count"], 3)
        self.assertEqual(state["own_submissions"], {})
        self.client.post(reverse("submissions:submit_answer", args=[self.activity.pk]),
                         {"unit": "1", f"answer_{self.g1.pk}": "a", f"answer_{self.g2.pk}": "b"},
                         HTTP_ACCEPT="application/json")
        state = self.client.get(reverse("activities:activity_state", args=[self.activity.pk])).json()
        self.assertEqual(list(state["own_submissions"]), ["1"])
        self.assertEqual(state["own_submissions"]["1"]["answers"], {str(self.g1.pk): "a", str(self.g2.pk): "b"})

    def test_teacher_monitor_reports_every_unit_with_current_scorer(self):
        with patch("apps.submissions.services.server_receipt_time", side_effect=[at(0), at(5)]):
            self.submit(0, "2", {self.q2.pk: "wrong"})
            self.submit(1, "2", {self.q2.pk: "c"})
        self.client.force_login(self.teacher)
        data = self.client.get(reverse("activities:submission_status", args=[self.activity.pk])).json()
        self.assertEqual([unit["key"] for unit in data["units"]], ["1", "2", "3"])
        unit2 = data["units"][1]
        self.assertEqual(unit2["leaders"], ["Team 1"])
        self.assertEqual([team["status"] for team in unit2["teams"]], ["submitted", "submitted", "waiting"])
        self.assertFalse(unit2["teams"][0]["is_correct"])


class GroupExportTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.media = override_settings(MEDIA_ROOT=self.temp.name)
        self.media.enable()
        self.teacher = Account.objects.create_teacher(username="export-teacher", password="x")
        self.students = [Account.objects.create_student(username=f"exp{i}", password="x") for i in range(2)]
        self.teams = [Team.objects.create(name=f"Export {i}") for i in range(2)]
        for student, team in zip(self.students, self.teams):
            TeamMembership.objects.create(account=student, team=team)
        self.imported, self.sheets = import_sample(self.teacher, name="group-and-single.xlsx")
        self.activity = Activity.objects.create(teacher=self.teacher, title="Export",
                                                guided_notes_import_id=self.imported.import_id)
        for prompt in self.imported.prompts:
            Question.objects.create(activity=self.activity, number=prompt.section_number,
                                    sub_item=prompt.sub_item or "", expected_answer=f"key-{prompt.prompt_id}")
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.STARTED)

    def tearDown(self):
        self.media.disable()
        self.temp.cleanup()

    def test_export_writes_the_whole_group_from_the_fastest_fully_correct_team(self):
        group = list(self.activity.questions.filter(number="1"))
        with patch("apps.submissions.services.server_receipt_time", side_effect=[at(0), at(5)]):
            # Team 0 is faster but gets one sub-item wrong, so Team 1 wins the group.
            submit_unit(student=self.students[0], activity_id=self.activity.pk, unit_key="1",
                        answers={group[0].pk: group[0].expected_answer, group[1].pk: "wrong"})
            submit_unit(student=self.students[1], activity_id=self.activity.pk, unit_key="1",
                        answers={q.pk: q.expected_answer for q in group})
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.ENDED)
        self.client.force_login(self.teacher)
        with patch("apps.guided_notes.views.google_auth.client_for_request", return_value=self.sheets):
            self.client.post(reverse("guided_notes:export_activity", args=[self.activity.pk]))
        sheet_id = self.imported.spreadsheet_id
        self.assertEqual(self.sheets.cell(sheet_id, "學習單", "H5"), "key-1:1")
        self.assertEqual(self.sheets.cell(sheet_id, "學習單", "H6"), "key-1:2")
