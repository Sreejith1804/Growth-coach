import json
import re
from datetime import date, timedelta
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.time import close_forgotten_if_needed, overlapping_sessions
from app.core.time_utils import midnight_utc, now_utc, today_ist
from app.models import DailyPlan, FocusCheck, TimeSession
from app.services import llm
from app.services.scoring import streak


def _week_activity_hours(db: Session, uid: int, monday: date) -> dict[str, float]:
    lo, hi = midnight_utc(monday), midnight_utc(monday + timedelta(days=7))
    ref = now_utc()
    secs: dict[str, float] = {}
    for s in overlapping_sessions(db, uid, lo, hi):
        dur = max(0.0, (min(s.ended_at or ref, hi) - max(s.started_at, lo)).total_seconds())
        secs[s.activity] = secs.get(s.activity, 0.0) + dur
    return {k: round(v / 3600, 2) for k, v in secs.items()}


def compute_weekly_stats(db: Session, uid: int, monday: date) -> dict:
    close_forgotten_if_needed(db, uid)
    this_hours = _week_activity_hours(db, uid, monday)
    last_hours = _week_activity_hours(db, uid, monday - timedelta(days=7))
    all_activities = sorted(set(this_hours) | set(last_hours))
    comparison = [
        {
            "activity": name,
            "this_week_hours": this_hours.get(name, 0.0),
            "last_week_hours": last_hours.get(name, 0.0),
            "delta_hours": round(this_hours.get(name, 0.0) - last_hours.get(name, 0.0), 2),
        }
        for name in all_activities
    ]
    comparison.sort(key=lambda x: x["this_week_hours"], reverse=True)

    week_end = monday + timedelta(days=6)
    plans = db.scalars(
        select(DailyPlan).where(DailyPlan.user_id == uid, DailyPlan.day >= monday, DailyPlan.day <= week_end)
    ).all()
    all_plans = db.scalars(select(DailyPlan).where(DailyPlan.user_id == uid)).all()
    active_days = {p.day for p in all_plans if any(i.get("done") for i in p.priorities)}
    current_streak = streak(active_days, today_ist())

    scores = [p.score for p in plans if p.score is not None]
    avg_score = round(sum(scores) / len(scores), 1) if scores else None

    lo, hi = midnight_utc(monday), midnight_utc(monday + timedelta(days=7))
    checks = db.execute(
        select(FocusCheck, TimeSession)
        .join(TimeSession, FocusCheck.session_id == TimeSession.id)
        .where(FocusCheck.user_id == uid, TimeSession.started_at >= lo, TimeSession.started_at < hi)
    ).all()
    total_checks = len(checks)
    focused_count = sum(1 for c, _ in checks if c.rating == "focused")
    focused_share = round(focused_count / total_checks, 2) if total_checks else None

    done_counts: dict[str, int] = {}
    skip_counts: dict[str, int] = {}
    for p in plans:
        for item in p.priorities:
            label = str(item.get("text", "")).strip()
            if not label:
                continue
            if item.get("done"):
                done_counts[label] = done_counts.get(label, 0) + 1
            else:
                skip_counts[label] = skip_counts.get(label, 0) + 1

    kept_doing = [
        f"{row['activity']} ({row['this_week_hours']}h)"
        for row in comparison[:3]
        if row["this_week_hours"] > 0
    ]
    if len(kept_doing) < 3:
        for text, _ in sorted(done_counts.items(), key=lambda x: x[1], reverse=True):
            if len(kept_doing) >= 3:
                break
            kept_doing.append(text)

    kept_skipping = [text for text, _ in sorted(skip_counts.items(), key=lambda x: x[1], reverse=True)[:3]]

    session_count = len(overlapping_sessions(db, uid, lo, hi))
    has_enough_data = session_count >= 1 or len(plans) >= 2

    return {
        "week_start": monday.isoformat(),
        "has_enough_data": has_enough_data,
        "total_hours_this_week": round(sum(this_hours.values()), 2),
        "total_hours_last_week": round(sum(last_hours.values()), 2),
        "hours_by_activity": comparison,
        "average_score": avg_score,
        "streak": current_streak,
        "focused_share": focused_share,
        "kept_doing": kept_doing,
        "kept_skipping": kept_skipping,
    }


SYSTEM = """You are a grounded personal growth coach writing a Sunday weekly review.
Use ONLY the numbers and items supplied in the stats JSON. NEVER invent any figure, hour count, or percentage.
Return JSON only:
{"narrative": "2-4 clear sentences summarizing the week strictly from stats",
"suggested_plan": ["Priority 1 for next week", "Priority 2", "Priority 3"]}"""


def _deterministic_narrative(stats: dict) -> tuple[str, list[str]]:
    if not stats["has_enough_data"]:
        return (
            "There is not enough logged data for this week yet. Log at least one work session or two daily plans to generate a review.",
            [],
        )
    parts = [
        f"You logged {stats['total_hours_this_week']}h this week compared to {stats['total_hours_last_week']}h last week.",
        f"Your current streak is {stats['streak']} days.",
    ]
    if stats["average_score"] is not None:
        parts.append(f"Your average daily score was {stats['average_score']}/100.")
    if stats["focused_share"] is not None:
        parts.append(f"Focused sessions accounted for {round(stats['focused_share'] * 100)}% of checked blocks.")
    suggestions = []
    if stats["kept_skipping"]:
        suggestions.append(f"Break down skipped task: {stats['kept_skipping'][0]}")
    if stats["hours_by_activity"]:
        top = stats["hours_by_activity"][0]
        suggestions.append(f"Protect time for {top['activity']} ({top['this_week_hours']}h logged)")
    while len(suggestions) < 3:
        suggestions.append("Review today's 3 priorities every morning")
    return " ".join(parts), suggestions[:3]


def generate_review_text(provider: llm.LLMProvider, stats: dict) -> tuple[str, list[str]]:
    if not stats["has_enough_data"]:
        return _deterministic_narrative(stats)
    fallback_text, fallback_plan = _deterministic_narrative(stats)
    try:
        raw = provider.complete(SYSTEM, json.dumps(stats))
        match = re.search(r"\{.*\}", raw, re.S)
        data = json.loads(match.group() if match else raw)
        narrative = str(data.get("narrative") or "").strip()
        plan = [str(x).strip() for x in data.get("suggested_plan", []) if str(x).strip()][:3]
        if not narrative or "stub" in narrative.lower():
            return fallback_text, fallback_plan
        return narrative, plan or fallback_plan
    except (llm.ProviderError, ValueError, TypeError):
        return fallback_text, fallback_plan
