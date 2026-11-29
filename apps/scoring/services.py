from django.db import transaction

from apps.activities.models import Question
from apps.scoring.models import Score
from apps.submissions.models import Answer

RANK_POINTS = {1: 3, 2: 2, 3: 1}


@transaction.atomic
def recompute_unit_scores(activity_id, unit_key):
    """Rank every team's submission for one answer unit.

    A team's unit submission is correct only when it answered every question
    in the unit and each answer is correct (a group question scores only when
    answered completely and correctly). Only correct submissions are ranked by
    speed, so when the fastest team is wrong the fastest correct team wins.
    One combined score: correct teams ranked 1 / 2 / 3 earn 3 / 2 / 1 points
    and everyone else 0. Ties share a rank (1, 1, 3 earn 3, 3, 1; two teams
    tied for third both earn 1). Every answer row of a team's unit
    submission stores the unit's rank and points.
    """
    question_ids = list(
        Question.objects.filter(activity_id=activity_id, number=unit_key).values_list("pk", flat=True)
    )
    answers = list(
        Answer.objects.filter(question_id__in=question_ids)
        .select_related("receipt_time")
        .order_by("receipt_time__submitted_at", "pk")
    )
    by_team = {}
    for answer in answers:
        by_team.setdefault(answer.team_id, []).append(answer)

    def team_correct(team_answers):
        return len(team_answers) == len(question_ids) and all(a.is_correct for a in team_answers)

    def team_bucket(team_answers):
        return min(int(a.receipt_time.submitted_at.timestamp() * 1000) for a in team_answers)

    correct_teams = sorted(
        (team_id for team_id, items in by_team.items() if team_correct(items)),
        key=lambda team_id: (team_bucket(by_team[team_id]), min(a.pk for a in by_team[team_id])),
    )
    # Competition ranking on millisecond receipt buckets (ties: 1, 1, 3).
    rank_by_team = {}
    prior_bucket = None
    position = 1
    for index, team_id in enumerate(correct_teams):
        bucket = team_bucket(by_team[team_id])
        if prior_bucket is not None and bucket != prior_bucket:
            position = index + 1
        rank_by_team[team_id] = position
        prior_bucket = bucket

    existing = {score.answer_id: score for score in Score.objects.filter(answer__in=answers)}
    for team_id, team_answers in by_team.items():
        rank = rank_by_team.get(team_id)
        for answer in team_answers:
            score = existing.get(answer.pk) or Score(answer=answer)
            score.rank = rank
            score.points = RANK_POINTS.get(rank, 0)
            score.save()
