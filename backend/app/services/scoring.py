from datetime import date, timedelta


def score_for(priorities: list[dict], linked_seconds: dict[int, int] | None = None) -> tuple[int, str]:
    """
    Documented daily score formula (0-100):
    - priority_rate = done_count / len(priorities)
    - If no priorities are linked to an activity:
      score = round(100 * priority_rate)
    - If one or more priorities link to an activity:
      target_seconds = 3600 * count(unique linked activities)  # 1 hour per linked activity
      time_rate = min(1.0, sum(logged_seconds_on_day_for_linked_activities) / target_seconds)
      score = round(100 * (0.70 * priority_rate + 0.30 * time_rate))
    """
    if not priorities:
        return 0, "formula: no priorities"
    total = len(priorities)
    done_count = sum(1 for p in priorities if p.get("done"))
    priority_rate = done_count / total
    linked_ids = {int(p["activity_id"]) for p in priorities if p.get("activity_id") is not None}
    if not linked_ids:
        score = round(100 * priority_rate)
        return score, f"formula: {done_count}/{total} priorities done ({round(priority_rate * 100)}%)"
    secs_map = linked_seconds or {}
    logged_secs = sum(secs_map.get(aid, 0) for aid in linked_ids)
    target_secs = len(linked_ids) * 3600
    time_rate = min(1.0, logged_secs / target_secs) if target_secs else 0.0
    score = round(100 * (0.70 * priority_rate + 0.30 * time_rate))
    return (
        score,
        f"formula: 70% priorities ({done_count}/{total}) + 30% linked time ({round(logged_secs / 3600, 2)}h/{len(linked_ids)}h)",
    )


def streak(active_days: set[date], today: date) -> int:
    """Consecutive active days with >=1 priority done. Unfinished today does not break streak."""
    day = today if today in active_days else today - timedelta(days=1)
    count = 0
    while day in active_days:
        count, day = count + 1, day - timedelta(days=1)
    return count
