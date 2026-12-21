from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.db import get_db
from app.core.security import current_user
from app.models import TimeSession as T
from app.schemas import Start

router = APIRouter(prefix="/time", tags=["time"])
TZ = ZoneInfo(settings.timezone)

def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)

def midnight_utc(day: date) -> datetime:
    return datetime.combine(day, time(), TZ).astimezone(timezone.utc).replace(tzinfo=None)

def today() -> date:
    return datetime.now(TZ).date()

def out(s: T) -> dict:
    iso = lambda d: d.isoformat() + "Z" if d else None
    return {"id": s.id, "activity": s.activity, "started_at": iso(s.started_at), "ended_at": iso(s.ended_at)}

def running(db: Session, uid: int):
    return db.scalar(select(T).where(T.user_id == uid, T.ended_at.is_(None)))

def overlapping(db: Session, uid: int, lo: datetime, hi: datetime):
    q = select(T).where(T.user_id == uid, T.started_at < hi, or_(T.ended_at.is_(None), T.ended_at > lo))
    return db.scalars(q.order_by(T.started_at)).all()

@router.post("/start", status_code=201)
def start(body: Start, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    s = T(user_id=uid, activity=body.activity.lower(), started_at=now())
    db.add(s)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "A timer is already running")
    return out(s)

@router.post("/stop")
def stop(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    s = running(db, uid)
    if not s:
        raise HTTPException(409, "No timer is running")
    s.ended_at = now()
    db.commit()
    return out(s)

@router.get("/current")
def current(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    s = running(db, uid)
    return {"session": out(s) if s else None}

@router.get("/sessions")
def sessions(day: date, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    return [out(s) for s in overlapping(db, uid, midnight_utc(day), midnight_utc(day + timedelta(1)))]

@router.get("/weekly")
def weekly(day: date | None = None, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    day = day or today()
    monday = day - timedelta(day.weekday())
    lo, hi = midnight_utc(monday), midnight_utc(monday + timedelta(7))
    totals: dict[str, float] = {}
    for s in overlapping(db, uid, lo, hi):  # clip sessions to the week
        secs = (min(s.ended_at or now(), hi) - max(s.started_at, lo)).total_seconds()
        totals[s.activity] = totals.get(s.activity, 0) + max(secs, 0)
    return {"week_start": monday, "seconds_by_activity": {k: int(v) for k, v in totals.items()}}
