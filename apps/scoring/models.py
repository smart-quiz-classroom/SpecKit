"""Separate per-answer speed and correctness ranking fields."""
from django.db import models

from apps.submissions.models import Answer


class Score(models.Model):
    answer = models.OneToOneField(
        Answer, on_delete=models.CASCADE, related_name="score"
    )
    speed_rank = models.PositiveIntegerField(null=True, blank=True)
    speed_points = models.PositiveSmallIntegerField(null=True, blank=True)
    correctness_rank = models.PositiveIntegerField(null=True, blank=True)
    correctness_points = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        db_table = "score"

