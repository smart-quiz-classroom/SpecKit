"""Per-answer score: one combined speed-and-correctness score per answer unit."""
from django.db import models

from apps.submissions.models import Answer


class Score(models.Model):
    answer = models.OneToOneField(
        Answer, on_delete=models.CASCADE, related_name="score"
    )
    # Order among the teams that answered the unit correctly, by server
    # receipt time (ties share a rank: 1, 1, 3); None when the team is wrong.
    rank = models.PositiveIntegerField(null=True, blank=True)
    # 3 / 2 / 1 for correct teams ranked 1 / 2 / 3, otherwise 0.
    points = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "score"
