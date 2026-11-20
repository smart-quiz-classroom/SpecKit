from django.db import transaction

from apps.scoring.models import Score
from apps.submissions.models import Answer


@transaction.atomic
def recompute_question_scores(question_id):
    answers = list(
        Answer.objects.filter(question_id=question_id)
        .select_related("receipt_time")
        .order_by("receipt_time__submitted_at", "pk")
    )
    scores = {score.answer_id: score for score in Score.objects.filter(answer__question_id=question_id)}
    rank_points = {1: 3, 2: 2, 3: 1}
    correct = [answer for answer in answers if answer.is_correct]

    # Speed ranks use millisecond receipt buckets and competition ranking.
    speed_rank_by_answer = {}
    position = 1
    prior_bucket = None
    for index, answer in enumerate(correct):
        bucket = int(answer.receipt_time.submitted_at.timestamp() * 1000)
        if prior_bucket is not None and bucket != prior_bucket:
            position = index + 1
        speed_rank_by_answer[answer.pk] = position
        prior_bucket = bucket

    for answer in answers:
        score = scores.get(answer.pk) or Score(answer=answer)
        speed_rank = speed_rank_by_answer.get(answer.pk)
        score.speed_rank = speed_rank
        score.speed_points = rank_points.get(speed_rank)
        score.correctness_rank = 1 if answer.is_correct else None
        score.correctness_points = 3 if answer.is_correct else None
        score.save()
    return list(Score.objects.filter(answer__question_id=question_id).select_related("answer"))
