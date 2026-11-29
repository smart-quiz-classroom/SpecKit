"""One combined score per answer unit (D-028).

Only correct teams are ranked by server receipt time; ranks 1, 2 and 3 earn
3, 2 and 1 points, ties share a rank (1, 1, 3 earn 3, 3, 1; two teams tied
for third both earn 1). The separate correctness score is removed. The
existing speed rank already ranked only correct teams, so it becomes the rank.
"""
from django.db import migrations, models

RANK_POINTS = {1: 3, 2: 2, 3: 1}


def combined_points(apps, schema_editor):
    Score = apps.get_model("scoring", "Score")
    for score in Score.objects.all():
        score.points = RANK_POINTS.get(score.rank, 0)
        score.save(update_fields=["points"])


def split_points(apps, schema_editor):
    Score = apps.get_model("scoring", "Score")
    for score in Score.objects.all():
        correct = score.rank is not None
        score.points = RANK_POINTS.get(score.rank)
        score.correctness_rank = 1 if correct else None
        score.correctness_points = 3 if correct else None
        score.save(update_fields=["points", "correctness_rank", "correctness_points"])


class Migration(migrations.Migration):
    dependencies = [("scoring", "0003_restore_speed_and_correctness")]

    operations = [
        migrations.RenameField(model_name="score", old_name="speed_rank", new_name="rank"),
        migrations.RenameField(model_name="score", old_name="speed_points", new_name="points"),
        migrations.RunPython(combined_points, split_points),
        migrations.RemoveField(model_name="score", name="correctness_rank"),
        migrations.RemoveField(model_name="score", name="correctness_points"),
        migrations.AlterField(model_name="score", name="points",
                              field=models.PositiveSmallIntegerField(default=0)),
    ]
