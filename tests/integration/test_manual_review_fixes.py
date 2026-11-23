"""Regression tests for issues found during manual verification.

See docs/manual-verification.md, issue log #2-#5.
"""
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import Account, Team, TeamMembership
from apps.activities.models import Activity, Question
from apps.activities.services import transition_activity
from apps.guided_notes.services import import_workbook
from apps.submissions.models import Answer

SAMPLE = Path(__file__).resolve().parents[2] / "samples" / "guided-notes" / "single-question.xlsx"


class ManualReviewFixTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.media = override_settings(MEDIA_ROOT=self.temp.name)
        self.media.enable()
        self.teacher = Account.objects.create_teacher(username="fix-teacher", password="x")
        self.student = Account.objects.create_student(username="fix-student", password="x")
        self.teammate = Account.objects.create_student(username="fix-teammate", password="x")
        self.team = Team.objects.create(name="Fix team")
        TeamMembership.objects.create(account=self.student, team=self.team)
        TeamMembership.objects.create(account=self.teammate, team=self.team)
        self.activity = Activity.objects.create(teacher=self.teacher, title="Fix quiz")
        self.question = Question.objects.create(activity=self.activity, number="1",
                                                prompt="Q1", expected_answer="a")

    def tearDown(self):
        self.media.disable()
        self.temp.cleanup()

    def start(self):
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.STARTED)

    # Issue #2: sign out must POST.
    def test_dashboards_sign_out_with_post_form_and_logout_works(self):
        logout_url = reverse("logout")
        for user, page in [(self.teacher, "accounts:teacher_dashboard"),
                           (self.student, "accounts:student_dashboard")]:
            self.client.force_login(user)
            html = self.client.get(reverse(page)).content.decode()
            self.assertIn(f'<form method="post" action="{logout_url}">', html)
            self.assertNotIn(f'<a href="{logout_url}"', html)
            response = self.client.post(logout_url)
            self.assertEqual(response.status_code, 302)
            self.assertNotIn("_auth_user_id", self.client.session)

    # Issue #3: navigation and creating an activity from an import.
    def test_teacher_can_reach_activities_and_create_from_mapping_page(self):
        imported = import_workbook(SimpleUploadedFile("notes.xlsx", SAMPLE.read_bytes()), owner=self.teacher)
        self.client.force_login(self.teacher)
        activities_url = reverse("activities:teacher_activities")
        self.assertContains(self.client.get(reverse("accounts:teacher_dashboard")), activities_url)
        mapping = self.client.get(reverse("guided_notes:import_detail", args=[imported.import_id]))
        self.assertContains(mapping, f"{activities_url}?import_id={imported.import_id}")
        form = self.client.get(activities_url, {"import_id": imported.import_id})
        self.assertContains(form, f'value="{imported.import_id}"')
        self.assertContains(form, f"{imported.prompt_count} questions")
        self.assertContains(form, "<li>", count=imported.prompt_count)

    def test_failed_activity_creation_keeps_entered_values_and_clean_error(self):
        imported = import_workbook(SimpleUploadedFile("notes.xlsx", SAMPLE.read_bytes()), owner=self.teacher)
        self.client.force_login(self.teacher)
        response = self.client.post(reverse("activities:teacher_activities"), {
            "title": "Kept title", "import_id": imported.import_id, "answers": "only one"})
        self.assertContains(response, "Enter a reference answer for every prompt.")
        self.assertNotContains(response, "[&#x27;")
        self.assertContains(response, 'value="Kept title"')
        self.assertContains(response, "only one</textarea>")

    # Issue #4: the answer link is present and toggled by state, not by reload.
    def test_student_list_renders_state_driven_links(self):
        self.client.force_login(self.student)
        url = reverse("activities:student_activities")
        answer_url = reverse("submissions:answer_page", args=[self.activity.pk])
        html = self.client.get(url).content.decode()
        self.assertIn(f'<a data-answer-link href="{answer_url}" hidden>', html)
        self.start()
        html = self.client.get(url).content.decode()
        self.assertIn(f'<a data-answer-link href="{answer_url}">', html)
        script = (Path(__file__).resolve().parents[2] / "static" / "js" / "activity-polling.js").read_text(encoding="utf-8")
        self.assertIn('answerLink.hidden = data.state !== "started"', script)

    # Issue #5: browser submissions return to the answer page with a message.
    def test_browser_submission_redirects_with_messages_and_hides_form(self):
        self.start()
        submit_url = reverse("submissions:submit_answer", args=[self.activity.pk])
        page_url = reverse("submissions:answer_page", args=[self.activity.pk])
        self.client.force_login(self.student)
        response = self.client.post(submit_url, {"question_id": self.question.pk, "answer_text": "a"}, follow=True)
        self.assertRedirects(response, page_url)
        self.assertContains(response, "Answer submitted.")
        self.assertContains(response, "Your team's answer: <strong>a</strong>")
        self.assertNotContains(response, 'name="answer_text"')
        self.client.force_login(self.teammate)
        response = self.client.post(submit_url, {"question_id": self.question.pk, "answer_text": "b"}, follow=True)
        self.assertContains(response, "already submitted")
        self.assertEqual(Answer.objects.get(team=self.team, question=self.question).text, "a")

    def test_json_clients_still_receive_json(self):
        self.start()
        submit_url = reverse("submissions:submit_answer", args=[self.activity.pk])
        self.client.force_login(self.student)
        ok = self.client.post(submit_url, {"question_id": self.question.pk, "answer_text": "a"},
                              HTTP_ACCEPT="application/json")
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(ok.json()["accepted"])
        duplicate = self.client.post(submit_url, {"question_id": self.question.pk, "answer_text": "a"},
                                     HTTP_ACCEPT="application/json")
        self.assertEqual(duplicate.status_code, 409)

    def test_answer_page_redirects_when_not_started_or_ended(self):
        self.client.force_login(self.student)
        page_url = reverse("submissions:answer_page", args=[self.activity.pk])
        self.assertRedirects(self.client.get(page_url), reverse("activities:student_activities"))
        self.start()
        self.assertEqual(self.client.get(page_url).status_code, 200)
        transition_activity(self.activity.pk, actor=self.teacher, target_state=Activity.State.ENDED)
        self.assertRedirects(self.client.get(page_url),
                             reverse("results:activity_results", args=[self.activity.pk]))
