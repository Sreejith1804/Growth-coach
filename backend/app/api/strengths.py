from datetime import date
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.security import current_user
from app.core.time_utils import iso_utc, today_ist
from app.models import ReflectionNote, StrengthSnapshot
from app.schemas import text
from app.services import llm, strengths as strengths_svc

router = APIRouter(prefix="/strengths", tags=["strengths"])


class ReflectionCreate(BaseModel):
    month: str | None = Field(None, pattern=r"^\d{4}-\d{2}$")
    snapshot_id: int | None = None
    note: text(2000)


def _snapshot_out(s: StrengthSnapshot) -> dict:
    return {
        "id": s.id,
        "user_id": s.user_id,
        "period_start": s.period_start.isoformat(),
        "period_end": s.period_end.isoformat(),
        "ranked_activities": s.ranked_activities,
        "explanation": s.explanation,
        "created_at": iso_utc(s.created_at),
        "updated_at": iso_utc(s.updated_at),
    }


def _reflection_out(r: ReflectionNote) -> dict:
    return {
        "id": r.id,
        "user_id": r.user_id,
        "snapshot_id": r.snapshot_id,
        "month": r.month,
        "note": r.note,
        "created_at": iso_utc(r.created_at),
        "updated_at": iso_utc(r.updated_at),
    }


@router.get("/current")
def current_strengths(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    data = strengths_svc.compute_strengths(db, uid)
    if not data["ready"]:
        return {
            "ready": False,
            "days_logged": data["days_logged"],
            "days_remaining": data["days_remaining"],
            "snapshot": None,
        }
    p_start = date.fromisoformat(data["period_start"])
    p_end = date.fromisoformat(data["period_end"])
    existing = db.scalar(
        select(StrengthSnapshot)
        .where(
            StrengthSnapshot.user_id == uid,
            StrengthSnapshot.period_start == p_start,
            StrengthSnapshot.period_end == p_end,
        )
        .order_by(StrengthSnapshot.id.desc())
    )
    if existing and existing.ranked_activities == data["ranked_activities"]:
        snap = existing
    else:
        explanation = strengths_svc.explain_strengths(llm.get_llm(), data["ranked_activities"])
        snap = StrengthSnapshot(
            user_id=uid,
            period_start=p_start,
            period_end=p_end,
            ranked_activities=data["ranked_activities"],
            explanation=explanation,
        )
        db.add(snap)
        db.commit()
    return {
        "ready": True,
        "days_logged": data["days_logged"],
        "days_remaining": 0,
        "snapshot": _snapshot_out(snap),
    }


@router.get("/snapshots")
def list_snapshots(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(StrengthSnapshot).where(StrengthSnapshot.user_id == uid).order_by(StrengthSnapshot.id.desc())
    ).all()
    return [_snapshot_out(s) for s in rows]


@router.post("/reflections", status_code=201)
def save_reflection(body: ReflectionCreate, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    today = today_ist()
    month = body.month or f"{today.year:04d}-{today.month:02d}"
    r = ReflectionNote(user_id=uid, snapshot_id=body.snapshot_id, month=month, note=body.note)
    db.add(r)
    db.commit()
    return _reflection_out(r)


@router.get("/reflections")
def list_reflections(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(ReflectionNote).where(ReflectionNote.user_id == uid).order_by(ReflectionNote.id.desc())
    ).all()
    return [_reflection_out(r) for r in rows]
