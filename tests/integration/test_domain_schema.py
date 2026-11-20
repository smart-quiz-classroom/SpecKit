from django.test import TestCase

from apps.activities.models import Activity, Question
from apps.accounts.models import Account, AccountPermission, Team, TeamMembership
from apps.operation_log.models import OperationLog
from apps.scoring.models import Score
from apps.submissions.models import Answer, AnswerTime


class AccountTeamSchemaTests(TestCase):
    def test_approved_account_and_permission_categories_are_separate(self):
        account = Account.objects.create_student(
            username="student", password="student-password"
        )
        self.assertEqual(account.account_permission.account_id, account.pk)
        self.assertNotEqual(
            AccountPermission._meta.db_table,
            Account._meta.db_table,
        )

    def test_membership_is_separate_and_one_to_one_with_account(self):
        account = Account.objects.create_student(
            username="student", password="student-password"
        )
        team = Team.objects.create(name="Blue")
        TeamMembership.objects.create(account=account, team=team)
        self.assertEqual(TeamMembership._meta.get_field("account").one_to_one, True)
        self.assertEqual(account.team_membership.team, team)

    def test_all_agreed_and_added_categories_have_separate_tables(self):
        models = (
            Account,
            AccountPermission,
            Activity,
            Team,
            TeamMembership,
            Question,
            Answer,
            AnswerTime,
            Score,
            OperationLog,
        )
        tables = [model._meta.db_table for model in models]
        self.assertEqual(len(tables), len(set(tables)))
        self.assertEqual(
            set(tables),
            {
                "account",
                "account_permission",
                "activity",
                "team",
                "team_membership",
                "question",
                "answer",
                "answer_time",
                "score",
                "operation_log",
            },
        )

    def test_question_belongs_to_activity_without_join_entity(self):
        teacher = Account.objects.create_teacher(
            username="teacher", password="teacher-password"
        )
        activity = Activity.objects.create(teacher=teacher, title="Quiz")
        question = Question.objects.create(activity=activity, number="1")
        self.assertEqual(question.activity, activity)

    def test_one_answer_per_team_and_question_is_a_database_constraint(self):
        from django.db import IntegrityError, transaction

        teacher = Account.objects.create_teacher(
            username="teacher", password="teacher-password"
        )
        team = Team.objects.create(name="Blue")
        activity = Activity.objects.create(teacher=teacher, title="Quiz")
        question = Question.objects.create(activity=activity, number="1")
        Answer.objects.create(team=team, question=question, text="first")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Answer.objects.create(team=team, question=question, text="duplicate")
