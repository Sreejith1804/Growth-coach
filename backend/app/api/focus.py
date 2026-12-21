from datetime import date, timedelta
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.security import AppError, current_user
from app.core.time_utils import iso_utc, midnight_utc, today_ist, week_start_ist
from app.models import Activity, FocusCheck, TimeSession
from app.schemas import FocusCheckCreate

router = APIRouter(prefix="/focus", tags=["focus"])

KEYWORD_GROUPS = {
    "phone_social": ("phone", "social", "instagram", "youtube", "reels", "twitter", "scroll", "whatsapp", "shorts"),
    "fatigue": ("tired", "sleep", "sleepy", "fatigue", "exhausted", "headache", "hungry"),
    "interruptions": ("call", "family", "friend", "interrupt", "noise", "visitor", "meeting", "message"),
    "stuck_or_bored": ("stuck", "bored", "hard", "confused", "unclear", "procrastinat", "distract"),
}


def categorize_reason(reason: str | None) -> str:
    if not reason or not reason.strip():
        return "unspecified"
    low = reason.lower()
    for group, keywords in KEYWORD_GROUPS.items():
        if any(k in low for k in keywords):
            return group
    return "other"


def _out(c: FocusCheck, activity: str | None = None) -> dict:
    return {
        "id": c.id,
        "user_id": c.user_id,
        "session_id": c.session_id,
        "activity": activity,
        "rating": c.rating,
        "reason": c.reason,
        "reason_group": c.reason_group,
        "created_at": iso_utc(c.created_at),
        "updated_at": iso_utc(c.updated_at),
    }


@router.post("/checks", status_code=201)
def create_check(body: FocusCheckCreate, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    sess = db.get(TimeSession, body.session_id)
    if not sess or sess.user_id != uid:
        raise AppError(404, "session_not_found", "Time session not found")
    if sess.ended_at is None:
        raise AppError(409, "session_running", "Stop the session before saving a focus check")
    existing = db.scalar(select(FocusCheck).where(FocusCheck.session_id == sess.id, FocusCheck.user_id == uid))
    reason = body.reason.strip() if body.reason else None
    group = categorize_reason(reason)
    if existing:
        existing.rating = body.rating
        existing.reason = reason
        existing.reason_group = group
        db.commit()
        return _out(existing, sess.activity)
    chk = FocusCheck(
        user_id=uid,
        session_id=sess.id,
        rating=body.rating,
        reason=reason,
        reason_group=group,
    )
    db.add(chk)
    db.commit()
    return _out(chk, sess.activity)


@router.get("/checks")
def list_checks(
    start: date | None = None,
    end: date | None = None,
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    end_d = end or today_ist()
    start_d = start or (end_d - timedelta(days=6))
    lo, hi = midnight_utc(start_d), midnight_utc(end_d + timedelta(days=1))
    rows = db.execute(
        select(FocusCheck, TimeSession)
        .join(TimeSession, FocusCheck.session_id == TimeSession.id)
        .where(FocusCheck.user_id == uid, TimeSession.started_at >= lo, TimeSession.started_at < hi)
        .order_by(FocusCheck.id.desc())
    ).all()
    return [_out(c, s.activity) for c, s in rows]


@router.get("/summary")
def summary(
    day: date | None = Query(None),
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    monday = week_start_ist(day)
    lo, hi = midnight_utc(monday), midnight_utc(monday + timedelta(days=7))
    rows = db.execute(
        select(FocusCheck, TimeSession)
        .join(TimeSession, FocusCheck.session_id == TimeSession.id)
        .where(FocusCheck.user_id == uid, TimeSession.started_at >= lo, TimeSession.started_at < hi)
    ).all()
    acts = {a.id: a for a in db.scalars(select(Activity).where(Activity.user_id == uid))}
    by_act: dict[str, dict] = {}
    by_reason: dict[str, int] = {}
    totals = {"focused": 0, "partly_focused": 0, "distracted": 0}
    for chk, sess in rows:
        totals[chk.rating] = totals.get(chk.rating, 0) + 1
        act = acts.get(sess.activity_id) if sess.activity_id else None
        entry = by_act.setdefault(
            sess.activity,
            {
                "activity_id": sess.activity_id,
                "activity": sess.activity,
                "colour": act.colour if act else "#4FD1B5",
                "total": 0,
                "focused": 0,
                "partly_focused": 0,
                "distracted": 0,
            },
        )
        entry["total"] += 1
        entry[chk.rating] += 1
        if chk.rating != "focused":
            grp = chk.reason_group or "unspecified"
            by_reason[grp] = by_reason.get(grp, 0) + 1
    total_all = sum(totals.values())
    act_list = []
    for v in by_act.values():
        act_list.append({**v, "focused_share": round(v["focused"] / v["total"], 2) if v["total"] else 0.0})
    act_list.sort(key=lambda x: x["total"], reverse=True)
    return {
        "week_start": monday,
        "total_checks": total_all,
        "focused_share": round(totals["focused"] / total_all, 2) if total_all else 0.0,
        "ratings": totals,
        "by_activity": act_list,
        "by_reason": [
            {"reason_group": k, "count": v} for k, v in sorted(by_reason.items(), key=lambda x: x[1], reverse=True)
        ],
    }
