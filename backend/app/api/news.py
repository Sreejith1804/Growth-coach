import base64
from datetime import date
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.security import AppError, current_user, limiter
from app.core.time_utils import iso_utc, today_ist
from app.models import Briefing, NewsItem, NewsSource
from app.services import llm, news as news_svc, speech
from app.services.defaults import ensure_user_defaults

router = APIRouter(prefix="/news", tags=["news"])
limited = [Depends(limiter(10))]


class ToggleFlag(BaseModel):
    value: bool


def _source_out(s: NewsSource) -> dict:
    return {
        "id": s.id,
        "user_id": s.user_id,
        "name": s.name,
        "feed_url": s.feed_url,
        "category": s.category,
        "enabled": s.enabled,
        "created_at": iso_utc(s.created_at),
        "updated_at": iso_utc(s.updated_at),
    }


def _item_out(i: NewsItem) -> dict:
    return {
        "id": i.id,
        "user_id": i.user_id,
        "title": i.title,
        "link": i.link,
        "source": i.source,
        "category": i.category,
        "published_at": iso_utc(i.published_at),
        "summary": i.summary,
        "saved": i.saved,
        "read": i.read,
        "created_at": iso_utc(i.created_at),
        "updated_at": iso_utc(i.updated_at),
    }


def _briefing_out(db: Session, b: Briefing) -> dict:
    items_map = {
        i.id: i
        for i in db.scalars(select(NewsItem).where(NewsItem.id.in_(b.item_ids))).all()
    } if b.item_ids else {}
    ordered = [_item_out(items_map[iid]) for iid in b.item_ids if iid in items_map]
    return {
        "id": b.id,
        "user_id": b.user_id,
        "day": b.day.isoformat(),
        "generated_text": b.generated_text,
        "used_fallback": b.used_fallback,
        "items": ordered,
        "created_at": iso_utc(b.created_at),
        "updated_at": iso_utc(b.updated_at),
    }


def generate_briefing_for_user(db: Session, uid: int, target_day: date, replace: bool = False) -> Briefing:
    ensure_user_defaults(db, uid)
    existing = db.scalar(select(Briefing).where(Briefing.user_id == uid, Briefing.day == target_day))
    if existing and not replace:
        return existing
    sources = db.scalars(
        select(NewsSource).where(NewsSource.user_id == uid, NewsSource.enabled.is_(True))
    ).all()
    fetcher = news_svc.get_fetcher()
    raw_entries: list[news_svc.RawNewsEntry] = []
    for src in sources:
        try:
            raw_entries.extend(fetcher.fetch(src.feed_url, src.name, src.category))
        except Exception:
            continue
    deduped = news_svc.deduplicate_entries(raw_entries)
    picked = news_svc.pick_top_items(deduped, limit=5)

    if not picked:
        # Fall back to the latest prior briefing if feeds failed
        prior = db.scalar(
            select(Briefing)
            .where(Briefing.user_id == uid, Briefing.day < target_day)
            .order_by(Briefing.day.desc())
            .limit(1)
        )
        if not prior:
            raise AppError(502, "feeds_unavailable", "Could not fetch news feeds and no prior briefing exists")
        b = existing or Briefing(user_id=uid, day=target_day, item_ids=[], generated_text="")
        b.item_ids = list(prior.item_ids)
        b.generated_text = prior.generated_text
        b.used_fallback = True
        db.add(b)
        db.commit()
        return b

    summaries, generated_text = news_svc.summarize_entries(llm.get_llm(), picked)
    item_ids: list[int] = []
    for entry, summary in zip(picked, summaries):
        item = NewsItem(
            user_id=uid,
            title=entry.title[:400],
            link=entry.link[:600],
            source=entry.source[:100],
            category=entry.category,
            published_at=entry.published_at,
            raw_summary=entry.raw_summary,
            summary=summary,
        )
        db.add(item)
        db.flush()
        item_ids.append(item.id)

    b = existing or Briefing(user_id=uid, day=target_day, item_ids=[], generated_text="")
    b.item_ids = item_ids
    b.generated_text = generated_text
    b.used_fallback = False
    db.add(b)
    db.commit()
    return b


@router.get("/sources")
def list_sources(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    ensure_user_defaults(db, uid)
    db.commit()
    rows = db.scalars(select(NewsSource).where(NewsSource.user_id == uid).order_by(NewsSource.id)).all()
    return [_source_out(s) for s in rows]


@router.patch("/sources/{source_id}")
def toggle_source(source_id: int, body: ToggleFlag, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(NewsSource, source_id)
    if not s or s.user_id != uid:
        raise AppError(404, "source_not_found", "News source not found")
    s.enabled = body.value
    db.commit()
    return _source_out(s)


@router.get("/briefing")
def get_briefing(
    day: date | None = Query(None),
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    b = generate_briefing_for_user(db, uid, day or today_ist(), replace=False)
    return _briefing_out(db, b)


@router.post("/briefing/regenerate", dependencies=limited)
def regenerate_briefing(
    day: date | None = Query(None),
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    b = generate_briefing_for_user(db, uid, day or today_ist(), replace=True)
    return _briefing_out(db, b)


@router.post("/briefing/audio")
def briefing_audio(
    day: date | None = Query(None),
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    b = generate_briefing_for_user(db, uid, day or today_ist(), replace=False)
    audio = speech.try_speak(b.generated_text)
    return {
        "text": b.generated_text,
        "audio_wav_base64": base64.b64encode(audio).decode() if audio else None,
    }


@router.patch("/items/{item_id}/save")
def save_item(item_id: int, body: ToggleFlag, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    item = db.get(NewsItem, item_id)
    if not item or item.user_id != uid:
        raise AppError(404, "news_item_not_found", "News item not found")
    item.saved = body.value
    db.commit()
    return _item_out(item)


@router.patch("/items/{item_id}/read")
def read_item(item_id: int, body: ToggleFlag, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    item = db.get(NewsItem, item_id)
    if not item or item.user_id != uid:
        raise AppError(404, "news_item_not_found", "News item not found")
    item.read = body.value
    db.commit()
    return _item_out(item)


@router.get("/saved")
def saved_items(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(NewsItem).where(NewsItem.user_id == uid, NewsItem.saved.is_(True)).order_by(NewsItem.id.desc())
    ).all()
    return [_item_out(i) for i in rows]
