from datetime import date, timedelta

def score_for(priorities: list[dict]) -> int:
    return round(100 * sum(p["done"] for p in priorities) / len(priorities)) if priorities else 0

def streak(active_days: set[date], today: date) -> int:
    """Consecutive active days. An unfinished today does not break the streak."""
    day = today if today in active_days else today - timedelta(days=1)
    count = 0
    while day in active_days:
        count, day = count + 1, day - timedelta(days=1)
    return count
