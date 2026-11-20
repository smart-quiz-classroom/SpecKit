"""Group answers and their authoritative server receipt times."""
from django.db import models

from apps.accounts.models import Team
from apps.activities.models import Question


class Answer(models.Model):
    team = models.ForeignKey(Team, on_delete=models.PROTECT, related_name="answers")
    question = models.ForeignKey(
        Question, on_delete=models.PROTECT, related_name="answers"
    )
    text = models.TextField()
    is_correct = models.BooleanField(null=True, blank=True)

    class Meta:
        db_table = "answer"
        constraints = [
            models.UniqueConstraint(
                fields=["team", "question"], name="one_answer_per_team_question"
            )
        ]

    def __str__(self):
        return f"{self.team} — {self.question}"


class AnswerTime(models.Model):
    answer = models.OneToOneField(
        Answer, on_delete=models.CASCADE, related_name="receipt_time"
    )
    submitted_at = models.DateTimeField()

    class Meta:
        db_table = "answer_time"

