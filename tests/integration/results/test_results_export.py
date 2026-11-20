from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from openpyxl import load_workbook

from apps.accounts.models import Account, Team, TeamMembership
from apps.activities.models import Activity, Question
from apps.guided_notes.services import import_workbook
from apps.operation_log.models import OperationLog
from apps.scoring.models import Score
from apps.submissions.models import Answer, AnswerTime


SAMPLE = Path(__file__).resolve().parents[3] / "samples" / "guided-notes" / "single-question.xlsx"


class ResultsExportTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.override = override_settings(MEDIA_ROOT=self.temp.name)
        self.override.enable()
        self.teacher = Account.objects.create_teacher(username="results-teacher", password="x")
        self.student = Account.objects.create_student(username="results-student", password="x")
        self.team = Team.objects.create(name="Results team")
        TeamMembership.objects.create(account=self.student, team=self.team)
        self.source = SAMPLE.read_bytes()
        self.imported = import_workbook(SimpleUploadedFile("sample.xlsx", self.source), owner=self.teacher)
        self.activity = Activity.objects.create(teacher=self.teacher, title="Results", state=Activity.State.ENDED,
                                               guided_notes_import_id=self.imported.import_id)
        for index, prompt in enumerate(self.imported.prompts):
            question = Question.objects.create(activity=self.activity, number=prompt.section_number,
                sub_item=prompt.sub_item or "", prompt=prompt.prompt_text, expected_answer="answer")
            answer = Answer.objects.create(team=self.team, question=question, text=f"answer-{index}", is_correct=True)
            AnswerTime.objects.create(answer=answer, submitted_at=__import__("django.utils.timezone", fromlist=["now"]).now())
            Score.objects.create(answer=answer, speed_rank=1, speed_points=3, correctness_rank=1, correctness_points=3)

    def tearDown(self):
        self.override.disable()
        self.temp.cleanup()

    def test_results_are_hidden_before_end_then_available_by_role(self):
        self.activity.state = Activity.State.STARTED
        self.activity.save()
        self.client.force_login(self.student)
        response = self.client.get(reverse("results:activity_results", args=[self.activity.pk]))
        self.assertEqual(response.status_code, 403)
        self.activity.state = Activity.State.ENDED
        self.activity.save()
        self.assertEqual(self.client.get(reverse("results:activity_results", args=[self.activity.pk])).status_code, 200)
        self.client.force_login(self.teacher)
        self.assertEqual(self.client.get(reverse("results:activity_results", args=[self.activity.pk])).status_code, 200)

    def test_teacher_export_returns_copy_and_logs_operation(self):
        self.client.force_login(self.teacher)
        response = self.client.post(reverse("guided_notes:export_activity", args=[self.activity.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.source, SAMPLE.read_bytes())
        self.assertEqual(OperationLog.objects.filter(activity=self.activity, operation="guided_notes_export").count(), 1)
        workbook = load_workbook(BytesIO(response.content))
        self.assertEqual(workbook["學習單"]["G5"].value, "answer-0")
        self.assertEqual(workbook["學習單"]["G15"].value, "answer-5")
