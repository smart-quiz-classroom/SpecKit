"""Activity and question persistence foundations."""
from dataclasses import dataclass

from django.conf import settings
from django.db import models


@dataclass(frozen=True)
class AnswerUnit:
    """One thing a team submits and is ranked on.

    A single question is its own unit. A group question (題組) is every
    question that shares one displayed number and carries a sub-item marker;
    its sub-items are submitted together and score only if all are correct.
    """

    key: str
    position: int
    questions: tuple

    @property
    def is_group(self):
        return len(self.questions) > 1 or any(q.sub_item for q in self.questions)

    @property
    def question_ids(self):
        return [question.pk for question in self.questions]


def build_answer_units(questions):
    """Group questions (already in source order) into answer units by number."""
    grouped = {}
    for question in questions:
        grouped.setdefault(question.number, []).append(question)
    return [
        AnswerUnit(key=number, position=index, questions=tuple(items))
        for index, (number, items) in enumerate(grouped.items(), start=1)
    ]


class Activity(models.Model):
    class State(models.TextChoices):
        PREPARING = "preparing", "Preparing"
        STARTED = "started", "Started"
        ENDED = "ended", "Ended"

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="activities_created",
    )
    title = models.CharField(max_length=160)
    guided_notes_import_id = models.CharField(max_length=64, blank=True)
    state = models.CharField(max_length=16, choices=State.choices, default=State.PREPARING)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    state_version = models.PositiveBigIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "activity"
        ordering = ["-created_at", "pk"]

    def __str__(self):
        return self.title

    def answer_units(self):
        """All answer units in source order; every unit is open while started."""
        return build_answer_units(self.questions.order_by("pk"))

    def answer_unit(self, key):
        return next((unit for unit in self.answer_units() if unit.key == key), None)


class Question(models.Model):
    activity = models.ForeignKey(
        Activity, on_delete=models.CASCADE, related_name="questions"
    )
    number = models.CharField(max_length=32)
    sub_item = models.CharField(max_length=32, blank=True)
    prompt = models.TextField(blank=True)
    expected_answer = models.TextField(blank=True)

    class Meta:
        db_table = "question"
        ordering = ["pk"]

    def __str__(self):
        suffix = f" {self.sub_item}" if self.sub_item else ""
        return f"{self.activity}: {self.number}{suffix}"

    @property
    def unit_key(self):
        return self.number
