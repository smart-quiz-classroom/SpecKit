from apps.accounts.models import Team
from apps.activities.models import Activity
from apps.submissions.models import Answer


def unit_rows(unit):
    """One row per team that submitted this answer unit, fastest correct first.

    Each row carries the team's answers in question order. For a group the
    row is correct only when every sub-item is correct. ``rank`` is the order
    among correct teams; ``points`` is 3 / 2 / 1 for ranks 1 / 2 / 3, else 0.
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
            "first_answer_id": min(a.pk for a in team_answers),
            "rank": score.rank if score else None,
            "points": score.points if score else 0,
        })
    rows.sort(key=lambda row: (row["rank"] is None, row["rank"] or 0, row["submitted_at"]))
    return rows


def winners(rows):
    """Teams holding rank 1: the fastest teams among those answering correctly."""
    return [row["team"] for row in rows if row["rank"] == 1]


def fastest_row(rows):
    """The fastest submission of the unit, correct or not (None if nobody answered).

    Same-millisecond submissions are ordered by arrival (answer id).
    """
    return min(rows, key=lambda row: (row["submitted_at"], row["first_answer_id"]), default=None)


def activity_results(activity):
    if activity.state != Activity.State.ENDED:
        return None
    results = []
    for unit in activity.answer_units():
        rows = unit_rows(unit)
        fastest = fastest_row(rows)
        results.append({"unit": unit, "answers": rows, "winners": winners(rows),
                        "fastest": fastest["team"] if fastest else None})
    return results


def team_totals(results):
    """Per-team totals across the activity, counting each answer unit once."""
    def blank(name):
        return {"team": name, "points": 0, "wins": 0, "correct": 0}

    totals = {team.name: blank(team.name) for team in Team.objects.order_by("pk")}
    for item in results:
        for row in item["answers"]:
            entry = totals.setdefault(row["team"], blank(row["team"]))
            entry["points"] += row["points"]
            entry["wins"] += 1 if row["rank"] == 1 else 0
            entry["correct"] += 1 if row["correct"] else 0
    return sorted(totals.values(), key=lambda e: (-e["points"], -e["wins"], e["team"]))
