from django.db import migrations, models


def winner_points(apps, schema_editor):
    Score = apps.get_model("scoring", "Score")
    Score.objects.filter(rank=1).update(points=1)
    Score.objects.exclude(rank=1).update(points=0)


class Migration(migrations.Migration):
    dependencies = [("scoring", "0001_initial")]

    operations = [
        migrations.RemoveField(model_name="score", name="correctness_rank"),
        migrations.RemoveField(model_name="score", name="correctness_points"),
        migrations.RenameField(model_name="score", old_name="speed_rank", new_name="rank"),
        migrations.RenameField(model_name="score", old_name="speed_points", new_name="points"),
        migrations.RunPython(winner_points, migrations.RunPython.noop),
        migrations.AlterField(model_name="score", name="points",
                              field=models.PositiveSmallIntegerField(default=0)),
    ]
