"""Per-answer score: only the fastest correct team of each answer unit scores."""
from django.db import models

from apps.submissions.models import Answer


class Score(models.Model):
    answer = models.OneToOneField(
        Answer, on_delete=models.CASCADE, related_name="score"
    )
    # Order among the teams that answered the unit correctly (ties share a
    # rank: 1, 1, 3); None when the team's unit submission is wrong.
    rank = models.PositiveIntegerField(null=True, blank=True)
    # 1 for the fastest correct team(s) of the unit, otherwise 0.
    points = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "score"
