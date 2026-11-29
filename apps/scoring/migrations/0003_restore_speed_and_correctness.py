"""Restore separate speed and correctness scores with 3/2/1 rank points (D-026).

Reverts 0002_single_winner_score. A non-null rank means the team's unit
submission was correct, so both rankings can be rebuilt from the stored rank.
"""
from django.db import migrations, models

RANK_POINTS = {1: 3, 2: 2, 3: 1}


def restore_points(apps, schema_editor):
    Score = apps.get_model("scoring", "Score")
    for score in Score.objects.all():
        correct = score.speed_rank is not None
        score.speed_points = RANK_POINTS.get(score.speed_rank)
        score.correctness_rank = 1 if correct else None
        score.correctness_points = 3 if correct else None
        score.save(update_fields=["speed_points", "correctness_rank", "correctness_points"])


def single_winner_points(apps, schema_editor):
    Score = apps.get_model("scoring", "Score")
    Score.objects.filter(speed_rank=1).update(speed_points=1)
    Score.objects.exclude(speed_rank=1).update(speed_points=0)


class Migration(migrations.Migration):
    dependencies = [("scoring", "0002_single_winner_score")]

    operations = [
        migrations.RenameField(model_name="score", old_name="rank", new_name="speed_rank"),
        migrations.RenameField(model_name="score", old_name="points", new_name="speed_points"),
        migrations.AlterField(model_name="score", name="speed_points",
                              field=models.PositiveSmallIntegerField(null=True, blank=True)),
        migrations.AddField(model_name="score", name="correctness_rank",
                            field=models.PositiveIntegerField(null=True, blank=True)),
        migrations.AddField(model_name="score", name="correctness_points",
                            field=models.PositiveSmallIntegerField(null=True, blank=True)),
        migrations.RunPython(restore_points, single_winner_points),
    ]
