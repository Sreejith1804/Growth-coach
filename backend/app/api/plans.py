from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.time import today
from app.core.db import get_db
from app.core.security import current_user
from app.models import DailyPlan as P
from app.schemas import Done, Priorities, Score
from app.services.scoring import score_for, streak

router = APIRouter(prefix="/plans", tags=["plans"])

def find(db: Session, uid: int, day: date):
    return db.scalar(select(P).where(P.user_id == uid, P.day == day))

def load(day: date, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    plan = find(db, uid, day)
    if not plan:
        raise HTTPException(404, "No plan for this date")
    return plan, db

def out(p: P) -> dict:
    return {"day": p.day, "priorities": p.priorities, "score": p.score, "note": p.note}

@router.get("/streak")
def get_streak(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    plans = db.scalars(select(P).where(P.user_id == uid))
    active = {p.day for p in plans if any(i["done"] for i in p.priorities)}
    return {"streak": streak(active, today())}

@router.put("/{day}")
def save(day: date, body: Priorities, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    plan = find(db, uid, day) or P(user_id=uid, day=day)
    plan.priorities = [{"text": t, "done": False} for t in body.priorities]
    plan.score = plan.note = None
    db.add(plan)
    db.commit()
    return out(plan)

@router.get("/{day}")
def get(found=Depends(load)):
    return out(found[0])

@router.patch("/{day}/priorities/{index}")
def mark(body: Done, index: int = Path(ge=0, le=2), found=Depends(load)):
    plan, db = found
    items = [dict(i) for i in plan.priorities]  # new list so SQLAlchemy sees the change
    items[index]["done"] = body.done
    plan.priorities = items
    db.commit()
    return out(plan)

@router.put("/{day}/score")
def set_score(body: Score, found=Depends(load)):
    plan, db = found
    plan.score = score_for(plan.priorities) if body.score is None else body.score
    plan.note = body.note
    db.commit()
    return out(plan)
