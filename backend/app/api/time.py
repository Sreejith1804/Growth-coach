from datetime import date, datetime, timedelta
from fastapi import APIRouter, Depends, Query
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.security import AppError, current_user
from app.core.time_utils import day_in_ist, iso_utc, midnight_utc, now_utc, today_ist, week_start_ist
from app.models import Activity, FocusCheck, TimeSession
from app.schemas import ActivityCreate, ActivityUpdate, StartSession, StopSession, UpdateSession
from app.services.defaults import ensure_user_defaults

router = APIRouter(prefix="/time", tags=["time"])
FORGOTTEN_HOURS = 12


def _activity_out(a: Activity) -> dict:
    return {
        "id": a.id,
        "user_id": a.user_id,
        "name": a.name,
        "colour": a.colour,
        "archived": a.archived,
        "created_at": iso_utc(a.created_at),
        "updated_at": iso_utc(a.updated_at),
    }


def _session_out(s: TimeSession, colour: str | None = None, focus_rating: str | None = None) -> dict:
    end = s.ended_at or now_utc()
    dur = max(0, int((end - s.started_at).total_seconds()))
    return {
        "id": s.id,
        "user_id": s.user_id,
        "activity_id": s.activity_id,
        "activity": s.activity,
        "activity_colour": colour or "#4FD1B5",
        "started_at": iso_utc(s.started_at),
        "ended_at": iso_utc(s.ended_at),
        "day_ist": day_in_ist(s.started_at).isoformat(),
        "duration_seconds": dur,
        "note": s.note,
        "forgotten": s.forgotten,
        "focus_rating": focus_rating,
        "created_at": iso_utc(s.created_at),
        "updated_at": iso_utc(s.updated_at),
    }


def running_session(db: Session, uid: int) -> TimeSession | None:
    return db.scalar(select(TimeSession).where(TimeSession.user_id == uid, TimeSession.ended_at.is_(None)))


def close_forgotten_if_needed(db: Session, uid: int, ref_now: datetime | None = None) -> TimeSession | None:
    """Close any running session exceeding 12 hours at started_at + 12h and flag forgotten."""
    ref = ref_now or now_utc()
    s = running_session(db, uid)
    if s and (ref - s.started_at) > timedelta(hours=FORGOTTEN_HOURS):
        s.ended_at = s.started_at + timedelta(hours=FORGOTTEN_HOURS)
        s.forgotten = True
        db.commit()
        return s
    return None


def overlapping_sessions(db: Session, uid: int, lo: datetime, hi: datetime) -> list[TimeSession]:
    q = select(TimeSession).where(
        TimeSession.user_id == uid,
        TimeSession.started_at < hi,
        or_(TimeSession.ended_at.is_(None), TimeSession.ended_at > lo),
    )
    return list(db.scalars(q.order_by(TimeSession.started_at.desc())))


def _activity_colours(db: Session, uid: int) -> dict[int, str]:
    return {a.id: a.colour for a in db.scalars(select(Activity).where(Activity.user_id == uid))}


def _resolve_activity(db: Session, uid: int, body: StartSession) -> Activity:
    ensure_user_defaults(db, uid)
    if body.activity_id is not None:
        act = db.get(Activity, body.activity_id)
        if not act or act.user_id != uid:
            raise AppError(404, "activity_not_found", "Activity not found")
        if act.archived:
            raise AppError(422, "activity_archived", "Cannot start a session with an archived activity")
        return act
    if body.activity:
        rows = db.scalars(select(Activity).where(Activity.user_id == uid)).all()
        for a in rows:
            if a.name.lower() == body.activity.lower():
                if a.archived:
                    a.archived = False
                return a
        act = Activity(user_id=uid, name=body.activity, colour="#4FD1B5")
        db.add(act)
        db.flush()
        return act
    raise AppError(422, "activity_required", "Provide either activity_id or activity")


@router.get("/activities")
def list_activities(
    include_archived: bool = False,
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    ensure_user_defaults(db, uid)
    db.commit()
    q = select(Activity).where(Activity.user_id == uid)
    if not include_archived:
        q = q.where(Activity.archived.is_(False))
    rows = db.scalars(q.order_by(Activity.id)).all()
    return [_activity_out(a) for a in rows]


@router.post("/activities", status_code=201)
def create_activity(body: ActivityCreate, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    ensure_user_defaults(db, uid)
    existing = db.scalars(select(Activity).where(Activity.user_id == uid)).all()
    if any(a.name.lower() == body.name.lower() for a in existing):
        raise AppError(409, "activity_exists", "An activity with this name already exists")
    act = Activity(user_id=uid, name=body.name, colour=body.colour)
    db.add(act)
    db.commit()
    return _activity_out(act)


@router.patch("/activities/{activity_id}")
def update_activity(
    activity_id: int,
    body: ActivityUpdate,
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    act = db.get(Activity, activity_id)
    if not act or act.user_id != uid:
        raise AppError(404, "activity_not_found", "Activity not found")
    if body.name is not None:
        act.name = body.name
    if body.colour is not None:
        act.colour = body.colour
    if body.archived is not None:
        act.archived = body.archived
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "activity_exists", "An activity with this name already exists")
    return _activity_out(act)


@router.post("/start", status_code=201)
def start(body: StartSession, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    ref = now_utc()
    forgotten = close_forgotten_if_needed(db, uid, ref)
    previous = running_session(db, uid)
    stopped_prev = forgotten
    msg: str | None = None
    if forgotten:
        msg = f"Previous session ({forgotten.activity}) exceeded 12 hours and was closed as forgotten."
    if previous:
        previous.ended_at = ref
        stopped_prev = previous
        msg = f"Stopped previous session ({previous.activity}) and started new session."
    act = _resolve_activity(db, uid, body)
    s = TimeSession(user_id=uid, activity_id=act.id, activity=act.name, started_at=ref, note=body.note)
    db.add(s)
    db.commit()
    return {
        "session": _session_out(s, act.colour),
        "stopped_previous": _session_out(stopped_prev) if stopped_prev else None,
        "message": msg,
    }


@router.post("/stop")
def stop(body: StopSession | None = None, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    ref = now_utc()
    forgotten = close_forgotten_if_needed(db, uid, ref)
    if forgotten:
        colours = _activity_colours(db, uid)
        return {
            "session": _session_out(forgotten, colours.get(forgotten.activity_id or -1)),
            "auto_closed_forgotten": True,
            "message": "Session exceeded 12 hours and was closed at 12 hours as forgotten.",
        }
    s = running_session(db, uid)
    if not s:
        raise AppError(409, "no_running_timer", "No timer is running")
    s.ended_at = ref
    if body and body.note is not None:
        s.note = body.note
    db.commit()
    colours = _activity_colours(db, uid)
    return {
        "session": _session_out(s, colours.get(s.activity_id or -1)),
        "auto_closed_forgotten": False,
        "message": None,
    }


@router.get("/current")
def current(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    forgotten = close_forgotten_if_needed(db, uid)
    s = running_session(db, uid)
    colours = _activity_colours(db, uid)
    return {
        "session": _session_out(s, colours.get(s.activity_id or -1)) if s else None,
        "auto_closed_forgotten": _session_out(forgotten, colours.get(forgotten.activity_id or -1)) if forgotten else None,
    }


@router.get("/sessions")
def sessions(
    day: date | None = None,
    start: date | None = None,
    end: date | None = None,
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    close_forgotten_if_needed(db, uid)
    if day is not None:
        lo_day, hi_day = day, day + timedelta(days=1)
    else:
        end_d = end or today_ist()
        start_d = start or (end_d - timedelta(days=6))
        if end_d < start_d:
            raise AppError(422, "invalid_range", "end date must be on or after start date")
        lo_day, hi_day = start_d, end_d + timedelta(days=1)
    rows = overlapping_sessions(db, uid, midnight_utc(lo_day), midnight_utc(hi_day))
    colours = _activity_colours(db, uid)
    checks = {
        c.session_id: c.rating
        for c in db.scalars(select(FocusCheck).where(FocusCheck.user_id == uid))
    }
    return [_session_out(s, colours.get(s.activity_id or -1), checks.get(s.id)) for s in rows]


@router.patch("/sessions/{session_id}")
def update_session(
    session_id: int,
    body: UpdateSession,
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    s = db.get(TimeSession, session_id)
    if not s or s.user_id != uid:
        raise AppError(404, "session_not_found", "Session not found")
    if body.activity_id is not None:
        act = db.get(Activity, body.activity_id)
        if not act or act.user_id != uid:
            raise AppError(404, "activity_not_found", "Activity not found")
        s.activity_id = act.id
        s.activity = act.name
    if body.started_at is not None:
        s.started_at = body.started_at.replace(tzinfo=None)
    if body.ended_at is not None:
        s.ended_at = body.ended_at.replace(tzinfo=None)
    if s.ended_at is not None and s.ended_at <= s.started_at:
        raise AppError(422, "invalid_times", "ended_at must be after started_at")
    if body.note is not None:
        s.note = body.note
    db.commit()
    colours = _activity_colours(db, uid)
    return _session_out(s, colours.get(s.activity_id or -1))


@router.delete("/sessions/{session_id}")
def delete_session(session_id: int, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(TimeSession, session_id)
    if not s or s.user_id != uid:
        raise AppError(404, "session_not_found", "Session not found")
    db.execute(delete(FocusCheck).where(FocusCheck.session_id == session_id, FocusCheck.user_id == uid))
    db.delete(s)
    db.commit()
    return {"deleted": True, "id": session_id}


@router.get("/weekly")
def weekly(
    day: date | None = Query(None),
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    close_forgotten_if_needed(db, uid)
    monday = week_start_ist(day)
    lo, hi = midnight_utc(monday), midnight_utc(monday + timedelta(days=7))
    ref = now_utc()
    acts = {a.id: a for a in db.scalars(select(Activity).where(Activity.user_id == uid))}
    by_name: dict[str, dict] = {}
    for s in overlapping_sessions(db, uid, lo, hi):
        secs = max(0.0, (min(s.ended_at or ref, hi) - max(s.started_at, lo)).total_seconds())
        act = acts.get(s.activity_id) if s.activity_id else None
        key = s.activity
        entry = by_name.setdefault(
            key,
            {"activity_id": s.activity_id, "name": key, "colour": act.colour if act else "#4FD1B5", "seconds": 0.0},
        )
        entry["seconds"] += secs
    items = [
        {**v, "seconds": int(v["seconds"]), "hours": round(v["seconds"] / 3600, 2)}
        for v in sorted(by_name.values(), key=lambda x: x["seconds"], reverse=True)
    ]
    total_seconds = sum(i["seconds"] for i in items)
    return {
        "week_start": monday,
        "total_seconds": total_seconds,
        "activities": items,
        "seconds_by_activity": {i["name"].lower(): i["seconds"] for i in items},
    }
