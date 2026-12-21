from datetime import date
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.security import current_user, limiter
from app.core.time_utils import iso_utc, now_utc, week_start_ist
from app.models import WeeklyReview
from app.schemas import text
from app.services import llm, weekly as weekly_svc

router = APIRouter(prefix="/weekly", tags=["weekly"])
limited = [Depends(limiter(10))]


class AcceptPlan(BaseModel):
    accepted_plan: list[text(120)] = Field(min_length=1, max_length=5)


def _out(r: WeeklyReview) -> dict:
    return {
        "id": r.id,
        "user_id": r.user_id,
        "week_start": r.week_start.isoformat(),
        "stats": r.stats,
        "generated_text": r.generated_text,
        "suggested_plan": r.suggested_plan,
        "accepted_plan": r.accepted_plan,
        "accepted_at": iso_utc(r.accepted_at),
        "created_at": iso_utc(r.created_at),
        "updated_at": iso_utc(r.updated_at),
    }


def _build_or_load(db: Session, uid: int, monday: date, replace: bool = False) -> WeeklyReview:
    existing = db.scalar(
        select(WeeklyReview).where(WeeklyReview.user_id == uid, WeeklyReview.week_start == monday)
    )
    if existing and not replace:
        return existing
    stats = weekly_svc.compute_weekly_stats(db, uid, monday)
    narrative, suggested = weekly_svc.generate_review_text(llm.get_llm(), stats)
    row = existing or WeeklyReview(user_id=uid, week_start=monday, stats={}, generated_text="", suggested_plan=[])
    row.stats = stats
    row.generated_text = narrative
    row.suggested_plan = suggested
    db.add(row)
    db.commit()
    return row


@router.get("/review")
def get_review(
    week_start: date | None = Query(None),
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    monday = week_start_ist(week_start)
    return _out(_build_or_load(db, uid, monday, replace=False))


@router.post("/review/regenerate", dependencies=limited)
def regenerate_review(
    week_start: date | None = Query(None),
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    monday = week_start_ist(week_start)
    return _out(_build_or_load(db, uid, monday, replace=True))


@router.put("/review/accept")
def accept_plan(
    body: AcceptPlan,
    week_start: date | None = Query(None),
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    monday = week_start_ist(week_start)
    row = _build_or_load(db, uid, monday, replace=False)
    row.accepted_plan = body.accepted_plan
    row.accepted_at = now_utc()
    db.commit()
    return _out(row)
