"""Activity and question persistence foundations."""
from django.conf import settings
from django.db import models


class Activity(models.Model):
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="activities_created",
    )
    title = models.CharField(max_length=160)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "activity"
        ordering = ["-created_at", "pk"]

    def __str__(self):
        return self.title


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
