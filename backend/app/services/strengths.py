import json
from datetime import date
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.time_utils import day_in_ist, now_utc
from app.models import Activity, DailyPlan, FocusCheck, TimeSession
from app.services import llm

MIN_DAYS = 30
PATTERN_PREFIX = "Pattern in your logged data (not a verdict about you): "


def compute_strengths(db: Session, uid: int) -> dict:
    sessions = db.scalars(
        select(TimeSession).where(TimeSession.user_id == uid, TimeSession.ended_at.is_not(None))
    ).all()
    plans = db.scalars(select(DailyPlan).where(DailyPlan.user_id == uid)).all()

    logged_days: set[date] = {day_in_ist(s.started_at) for s in sessions}
    logged_days.update(p.day for p in plans)
    days_logged = len(logged_days)
    if days_logged < MIN_DAYS:
        return {
            "ready": False,
            "days_logged": days_logged,
            "days_remaining": MIN_DAYS - days_logged,
            "period_start": min(logged_days).isoformat() if logged_days else None,
            "period_end": max(logged_days).isoformat() if logged_days else None,
            "ranked_activities": [],
        }

    acts = {a.id: a for a in db.scalars(select(Activity).where(Activity.user_id == uid)).all()}
    checks = {
        c.session_id: c.rating
        for c in db.scalars(select(FocusCheck).where(FocusCheck.user_id == uid)).all()
    }
    score_by_day = {p.day: p.score for p in plans if p.score is not None}

    agg: dict[str, dict] = {}
    for s in sessions:
        act = acts.get(s.activity_id) if s.activity_id else None
        key = s.activity
        entry = agg.setdefault(
            key,
            {
                "activity_id": s.activity_id,
                "name": key,
                "colour": act.colour if act else "#4FD1B5",
                "days": set(),
                "durations_min": [],
                "checks_total": 0,
                "checks_focused": 0,
                "day_scores": [],
            },
        )
        d = day_in_ist(s.started_at)
        entry["days"].add(d)
        dur_min = max(0.0, (s.ended_at - s.started_at).total_seconds() / 60.0)
        entry["durations_min"].append(dur_min)
        if s.id in checks:
            entry["checks_total"] += 1
            if checks[s.id] == "focused":
                entry["checks_focused"] += 1
        if d in score_by_day:
            entry["day_scores"].append(score_by_day[d])

    ranked = []
    max_days = max((len(v["days"]) for v in agg.values()), default=1) or 1
    for v in agg.values():
        days_active = len(v["days"])
        avg_min = round(sum(v["durations_min"]) / len(v["durations_min"]), 1) if v["durations_min"] else 0.0
        focused_share = round(v["checks_focused"] / v["checks_total"], 2) if v["checks_total"] else None
        avg_day_score = round(sum(v["day_scores"]) / len(v["day_scores"]), 1) if v["day_scores"] else None

        consistency_norm = days_active / max_days
        focus_norm = focused_share if focused_share is not None else 0.5
        score_norm = (avg_day_score / 100.0) if avg_day_score is not None else 0.5
        dur_norm = min(1.0, avg_min / 90.0)
        strength_score = round(
            100 * (0.35 * consistency_norm + 0.30 * focus_norm + 0.20 * score_norm + 0.15 * dur_norm),
            1,
        )
        ranked.append(
            {
                "activity_id": v["activity_id"],
                "name": v["name"],
                "colour": v["colour"],
                "days_active": days_active,
                "avg_session_minutes": avg_min,
                "focused_share": focused_share,
                "avg_day_score": avg_day_score,
                "strength_score": strength_score,
            }
        )
    ranked.sort(key=lambda x: x["strength_score"], reverse=True)
    return {
        "ready": True,
        "days_logged": days_logged,
        "days_remaining": 0,
        "period_start": min(logged_days).isoformat(),
        "period_end": max(logged_days).isoformat(),
        "ranked_activities": ranked,
    }


SYSTEM = """Summarize these activity metrics in 2-3 plain sentences.
Use ONLY the supplied numbers.
You MUST explicitly label your summary as a pattern observed in the logged data, NOT a fixed verdict about the person."""


def explain_strengths(provider: llm.LLMProvider, ranked: list[dict]) -> str:
    if not ranked:
        return PATTERN_PREFIX + "No completed sessions logged yet."
    top = ranked[0]
    fallback = (
        PATTERN_PREFIX
        + f"{top['name']} appears most consistently in your logs ({top['days_active']} active days, "
        + f"averaging {top['avg_session_minutes']} minutes per session)."
    )
    try:
        raw = provider.complete(SYSTEM, json.dumps(ranked[:5])).strip()
        if not raw or "stub" in raw.lower():
            return fallback
        if "pattern" not in raw.lower():
            return PATTERN_PREFIX + raw
        return raw
    except llm.ProviderError:
        return fallback
