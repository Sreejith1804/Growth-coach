from datetime import date, timedelta
from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.time import close_forgotten_if_needed, overlapping_sessions
from app.core.db import get_db
from app.core.security import AppError, current_user
from app.core.time_utils import iso_utc, midnight_utc, now_utc, today_ist
from app.models import Activity, DailyPlan
from app.schemas import Done, Priorities, PriorityInput, Score
from app.services.scoring import score_for, streak

router = APIRouter(prefix="/plans", tags=["plans"])


def _find(db: Session, uid: int, day: date) -> DailyPlan | None:
    return db.scalar(select(DailyPlan).where(DailyPlan.user_id == uid, DailyPlan.day == day))


def _load(day: date, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    plan = _find(db, uid, day)
    if not plan:
        raise AppError(404, "plan_not_found", "No plan for this date")
    return plan, db, uid


def _out(p: DailyPlan) -> dict:
    return {
        "id": p.id,
        "user_id": p.user_id,
        "day": p.day,
        "priorities": p.priorities,
        "score": p.score,
        "note": p.note,
        "computation": p.computation,
        "created_at": iso_utc(p.created_at),
        "updated_at": iso_utc(p.updated_at),
    }


def _day_activity_seconds(db: Session, uid: int, day: date) -> dict[int, int]:
    close_forgotten_if_needed(db, uid)
    lo, hi = midnight_utc(day), midnight_utc(day + timedelta(days=1))
    ref = now_utc()
    totals: dict[int, float] = {}
    for s in overlapping_sessions(db, uid, lo, hi):
        if s.activity_id is None:
            continue
        secs = max(0.0, (min(s.ended_at or ref, hi) - max(s.started_at, lo)).total_seconds())
        totals[s.activity_id] = totals.get(s.activity_id, 0.0) + secs
    return {k: int(v) for k, v in totals.items()}


@router.get("/streak")
def get_streak(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    plans = db.scalars(select(DailyPlan).where(DailyPlan.user_id == uid)).all()
    active = {p.day for p in plans if any(i.get("done") for i in p.priorities)}
    return {"streak": streak(active, today_ist())}


@router.get("/history")
def history(days: int = Query(14, ge=1, le=90), uid: int = Depends(current_user), db: Session = Depends(get_db)):
    today = today_ist()
    since = today - timedelta(days=days - 1)
    all_plans = db.scalars(select(DailyPlan).where(DailyPlan.user_id == uid)).all()
    active = {p.day for p in all_plans if any(i.get("done") for i in p.priorities)}
    recent = sorted((p for p in all_plans if p.day >= since), key=lambda p: p.day, reverse=True)
    by_day = {p.day: p for p in all_plans}
    weekly_chart = []
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        p = by_day.get(d)
        weekly_chart.append({"day": d.isoformat(), "score": p.score if p else None})
    return {
        "streak": streak(active, today),
        "entries": [
            {
                "id": p.id,
                "day": p.day.isoformat(),
                "score": p.score,
                "note": p.note,
                "computation": p.computation,
                "done_count": sum(1 for i in p.priorities if i.get("done")),
                "total_count": len(p.priorities),
            }
            for p in recent
        ],
        "weekly_chart": weekly_chart,
    }


@router.put("/{day}")
def save(day: date, body: Priorities, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    plan = _find(db, uid, day)
    if plan and plan.score is not None and not body.confirm_clear_score:
        raise AppError(
            409,
            "score_exists_warning",
            "This day already has a saved score. Confirm to overwrite priorities and clear the score.",
        )
    normalized = []
    for item in body.priorities:
        if isinstance(item, PriorityInput):
            if item.activity_id is not None:
                act = db.get(Activity, item.activity_id)
                if not act or act.user_id != uid:
                    raise AppError(404, "activity_not_found", "Linked activity not found")
            normalized.append({"text": item.text, "done": False, "activity_id": item.activity_id})
        else:
            normalized.append({"text": item, "done": False, "activity_id": None})
    plan = plan or DailyPlan(user_id=uid, day=day)
    plan.priorities = normalized
    if body.confirm_clear_score:
        plan.score = None
        plan.note = None
        plan.computation = None
    db.add(plan)
    db.commit()
    return _out(plan)


@router.get("/{day}")
def get(found=Depends(_load)):
    return _out(found[0])


@router.patch("/{day}/priorities/{index}")
def mark(body: Done, index: int = Path(ge=0, le=2), found=Depends(_load)):
    plan, db, _ = found
    items = [dict(i) for i in plan.priorities]
    items[index]["done"] = body.done
    plan.priorities = items
    db.commit()
    return _out(plan)


@router.put("/{day}/score")
def set_score(body: Score, found=Depends(_load)):
    plan, db, uid = found
    if body.score is not None:
        if not body.note.strip():
            raise AppError(422, "override_note_required", "A note is required when overriding the score")
        plan.score = body.score
        plan.computation = f"manual_override: owner set score to {body.score}"
    else:
        secs = _day_activity_seconds(db, uid, plan.day)
        plan.score, plan.computation = score_for(plan.priorities, secs)
    plan.note = body.note
    db.commit()
    return _out(plan)
