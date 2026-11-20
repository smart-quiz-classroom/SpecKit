from apps.activities.models import Activity
from apps.submissions.models import Answer
from apps.scoring.models import Score


def activity_results(activity):
    if activity.state != Activity.State.ENDED:
        return None
    questions = []
    for question in activity.questions.all():
        answers = Answer.objects.filter(question=question).select_related("team", "receipt_time", "score")
        rows = [{"team": answer.team.name, "answer": answer.text,
                 "correct": answer.is_correct, "submitted_at": answer.receipt_time.submitted_at,
                 "speed_rank": answer.score.speed_rank, "speed_points": answer.score.speed_points,
                 "correctness_rank": answer.score.correctness_rank,
                 "correctness_points": answer.score.correctness_points}
                for answer in answers]
        rows.sort(key=lambda row: (row["speed_rank"] is None, row["speed_rank"] or 999, row["submitted_at"]))
        questions.append({"question": question, "answers": rows,
                          "winner": next((row["team"] for row in rows if row["speed_rank"] == 1), None)})
    return questions
