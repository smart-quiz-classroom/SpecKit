"""Activity and question persistence foundations."""
from django.conf import settings
from django.db import models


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
    current_question = models.ForeignKey(
        "activities.Question", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="current_in_activities",
    )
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

    def question_position(self):
        """Return (1-based index of the current question, total questions)."""
        total = self.questions.count()
        if self.current_question_id is None:
            return None, total
        index = self.questions.filter(pk__lte=self.current_question_id).count()
        return index, total

    @property
    def has_next_question(self):
        if self.current_question_id is None:
            return False
        return self.questions.filter(pk__gt=self.current_question_id).exists()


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
