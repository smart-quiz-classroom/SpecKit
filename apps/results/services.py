from apps.accounts.models import Team
from apps.activities.models import Activity
from apps.submissions.models import Answer


def unit_rows(unit):
    """One row per team that submitted this answer unit, fastest correct first.

    Each row carries the team's answers in question order. For a group the
    row is correct only when every sub-item is correct; ranks and points are
    the unit's (stored identically on every answer row of the submission).
    """
    answers = (Answer.objects.filter(question_id__in=unit.question_ids)
               .select_related("team", "receipt_time", "score").order_by("pk"))
    by_team = {}
    for answer in answers:
        by_team.setdefault(answer.team_id, []).append(answer)
    order = {question_id: index for index, question_id in enumerate(unit.question_ids)}
    rows = []
    for team_answers in by_team.values():
        team_answers.sort(key=lambda answer: order[answer.question_id])
        first = team_answers[0]
        score = getattr(first, "score", None)
        rows.append({
            "team": first.team.name,
            "team_id": first.team_id,
            "answers": [{"question_id": a.question_id, "text": a.text, "correct": a.is_correct}
                        for a in team_answers],
            "correct": (len(team_answers) == len(unit.question_ids)
                        and all(a.is_correct for a in team_answers)),
            "submitted_at": first.receipt_time.submitted_at,
            "speed_rank": score.speed_rank if score else None,
            "speed_points": score.speed_points if score else None,
            "correctness_rank": score.correctness_rank if score else None,
            "correctness_points": score.correctness_points if score else None,
        })
    rows.sort(key=lambda row: (row["speed_rank"] is None, row["speed_rank"] or 0, row["submitted_at"]))
    return rows


def winners(rows):
    """Teams holding speed rank 1: the fastest teams among those answering correctly."""
    return [row["team"] for row in rows if row["speed_rank"] == 1]


def activity_results(activity):
    if activity.state != Activity.State.ENDED:
        return None
    results = []
    for unit in activity.answer_units():
        rows = unit_rows(unit)
        results.append({"unit": unit, "answers": rows, "winners": winners(rows)})
    return results


def team_totals(results):
    """Per-team totals across the activity, counting each answer unit once."""
    totals = {team.name: {"team": team.name, "speed": 0, "correctness": 0, "wins": 0}
              for team in Team.objects.order_by("pk")}
    for item in results:
        for row in item["answers"]:
            entry = totals.setdefault(row["team"], {"team": row["team"], "speed": 0, "correctness": 0, "wins": 0})
            entry["speed"] += row["speed_points"] or 0
            entry["correctness"] += row["correctness_points"] or 0
            entry["wins"] += 1 if row["speed_rank"] == 1 else 0
    # Speed and correctness stay separate scores (never summed into one).
    return sorted(totals.values(), key=lambda e: (-e["speed"], -e["correctness"], e["team"]))
