from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import Account, Team, TeamMembership
from apps.activities.models import Activity, Question
from apps.activities.services import transition_activity
from apps.guided_notes.services import import_workbook


SAMPLE = Path(__file__).resolve().parents[3] / "samples" / "guided-notes" / "single-question.xlsx"


class ActivityManagementTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.settings = override_settings(MEDIA_ROOT=self.temp.name)
        self.settings.enable()
        self.teacher = Account.objects.create_teacher(username="activity-teacher", password="test")
        self.student = Account.objects.create_student(username="activity-student", password="test")
        self.team = Team.objects.create(name="Activity team")
        TeamMembership.objects.create(account=self.student, team=self.team)
        self.activity = Activity.objects.create(teacher=self.teacher, title="Quiz")
        self.question = Question.objects.create(activity=self.activity, number="1", prompt="Question", expected_answer="answer")

    def tearDown(self):
        self.settings.disable()
        self.temp.cleanup()

    def test_start_requires_question_and_lifecycle_is_one_way(self):
        empty = Activity.objects.create(teacher=self.teacher, title="Empty")
        with self.assertRaisesMessage(Exception, "Add at least one question"):
            transition_activity(empty.pk, actor=self.teacher, target_state=Activity.State.STARTED)
        started = transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.STARTED)
        self.assertEqual(started.current_question_id, self.question.pk)
        ended = transition_activity(started.pk, actor=self.teacher, target_state=Activity.State.ENDED)
        self.assertIsNotNone(ended.ended_at)
        with self.assertRaises(Exception):
            transition_activity(ended.pk, actor=self.teacher, target_state=Activity.State.STARTED)

    def test_only_owner_teacher_can_transition(self):
        other = Account.objects.create_teacher(username="other-teacher", password="test")
        with self.assertRaises(PermissionError):
            transition_activity(self.activity.pk, actor=other, target_state=Activity.State.STARTED)

    def test_student_polling_sees_state_and_question_without_other_answers(self):
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.STARTED)
        self.client.force_login(self.teacher)
        teacher_response = self.client.get(reverse("activities:activity_state", args=[self.activity.pk]))
        self.client.force_login(self.student)
        response = self.client.get(reverse("activities:activity_state", args=[self.activity.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["state"], "started")
        self.assertEqual(response.json()["current_question"]["prompt"], "Question")
        self.assertEqual(response.json()["state_version"], teacher_response.json()["state_version"])
        self.assertEqual(response.json()["state"], teacher_response.json()["state"])
        self.assertNotIn("answers", response.json())

    def test_student_cannot_transition_or_access_teacher_monitor(self):
        self.client.force_login(self.student)
        response = self.client.post(reverse("activities:start_activity", args=[self.activity.pk]))
        self.assertEqual(response.status_code, 403)
        response = self.client.get(reverse("activities:monitor", args=[self.activity.pk]))
        self.assertEqual(response.status_code, 403)
        response = self.client.get(reverse("activities:submission_status", args=[self.activity.pk]))
        self.assertEqual(response.status_code, 403)

    def test_teacher_monitor_reports_team_status_but_student_poll_never_contains_answers(self):
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.STARTED)
        self.client.force_login(self.student)
        answer = self.client.get(reverse("activities:activity_state", args=[self.activity.pk])).json()
        self.assertNotIn("teams", answer)
        self.assertNotIn("answer_key", answer)
        self.client.force_login(self.teacher)
        status = self.client.get(reverse("activities:submission_status", args=[self.activity.pk])).json()
        self.assertEqual(status["teams"][0]["status"], "waiting")

    def test_teacher_activity_creation_imports_one_question_per_prompt_region(self):
        uploaded = SimpleUploadedFile("source.xlsx", SAMPLE.read_bytes())
        imported = import_workbook(uploaded, owner=self.teacher)
        payload = {"title": "Imported", "import_id": imported.import_id,
                   "answers": "\n".join(["key"] * imported.prompt_count)}
        self.client.force_login(self.teacher)
        response = self.client.post(reverse("activities:teacher_activities"), payload)
        self.assertEqual(response.status_code, 302)
        created = Activity.objects.get(title="Imported")
        self.assertEqual(created.questions.count(), imported.prompt_count)
