import base64
import uuid
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.db import get_db
from app.core.security import AppError, current_user, limiter
from app.core.time_utils import iso_utc, now_utc
from app.models import Conversation, Correction, Mistake, Turn, User
from app.schemas import text
from app.services import llm, speech, tutor

router = APIRouter(prefix="/tutor", tags=["tutor"])
limited = [Depends(limiter(20))]
MAX_AUDIO = 10 * 1024 * 1024
TopicLiteral = Literal["casual_chat", "interview_practice", "daily_life", "business_english"]


class StartConversation(BaseModel):
    topic: TopicLiteral = "casual_chat"


class Said(BaseModel):
    text: text(2000)


class ConfirmTranscript(BaseModel):
    transcript: text(2000)
    confidence: float | None = Field(None, ge=0.0, le=1.0)


class TutorSettingsUpdate(BaseModel):
    save_audio: bool


def _owned(cid: int, uid: int = Depends(current_user), db: Session = Depends(get_db)) -> Conversation:
    c = db.get(Conversation, cid)
    if not c or c.user_id != uid:
        raise AppError(404, "conversation_not_found", "No such conversation")
    return c


def _turns_with_corrections(db: Session, cid: int, last: int = 100) -> list[dict]:
    rows = list(
        reversed(
            db.scalars(select(Turn).where(Turn.conversation_id == cid).order_by(Turn.id.desc()).limit(last)).all()
        )
    )
    corr_rows = db.scalars(
        select(Correction).where(Correction.turn_id.in_([t.id for t in rows]))
    ).all() if rows else []
    corr_by_turn = {c.turn_id: c for c in corr_rows}
    out = []
    for t in rows:
        c = corr_by_turn.get(t.id)
        out.append(
            {
                "id": t.id,
                "user_id": t.user_id,
                "role": t.role,
                "transcript": t.transcript,
                "audio_reference": t.audio_reference,
                "confidence": t.confidence,
                "created_at": iso_utc(t.created_at),
                "correction": {
                    "original_sentence": c.original_sentence,
                    "corrected_sentence": c.corrected_sentence,
                    "reason": c.reason,
                    "better_phrasing": c.better_phrasing,
                    "error_category": c.error_category,
                }
                if c
                else None,
            }
        )
    return out


def _recent_pairs(db: Session, cid: int, limit_pairs: int = 6) -> list[dict]:
    turns = _turns_with_corrections(db, cid, last=limit_pairs * 2)
    pairs = []
    i = 0
    while i + 1 < len(turns):
        if turns[i]["role"] == "user" and turns[i + 1]["role"] == "tutor":
            pairs.append({"said": turns[i]["transcript"], "reply": turns[i + 1]["transcript"]})
            i += 2
        else:
            i += 1
    return pairs[-limit_pairs:]


def _top_mistakes(db: Session, uid: int) -> list[Mistake]:
    q = select(Mistake).where(Mistake.user_id == uid).order_by(Mistake.count.desc(), Mistake.last_seen_at.desc()).limit(20)
    return list(db.scalars(q).all())


def _save_audio_if_enabled(user: User, data: bytes, filename: str) -> str | None:
    if not user.save_tutor_audio:
        return None
    ext = Path(filename).suffix[:10] or ".m4a"
    safe_name = f"{uuid.uuid4().hex}{ext}"
    user_dir = Path(settings.audio_dir) / str(user.id)
    user_dir.mkdir(parents=True, exist_ok=True)
    (user_dir / safe_name).write_bytes(data)
    return safe_name


def _respond(
    db: Session,
    c: Conversation,
    said: str,
    typed: bool,
    confidence: float | None = None,
    audio_ref: str | None = None,
) -> dict:
    history = _recent_pairs(db, c.id, 6)
    repeated = [m.category for m in _top_mistakes(db, c.user_id) if m.count > 1]
    try:
        a = tutor.ask(llm.get_llm(), said, history, repeated, topic=c.topic)
    except (llm.ProviderError, ValidationError):
        raise AppError(502, "tutor_unavailable", "The tutor is unavailable, please try again")
    if a.unclear and not typed:
        return {"needs_confirmation": True, "heard": said, "confidence": confidence}

    user_turn = Turn(
        user_id=c.user_id,
        conversation_id=c.id,
        role="user",
        transcript=said,
        audio_reference=audio_ref,
        confidence=confidence,
    )
    db.add(user_turn)
    db.flush()

    fb_dict = None
    if a.feedback and not a.unclear:
        corr = Correction(
            user_id=c.user_id,
            turn_id=user_turn.id,
            original_sentence=a.feedback.original,
            corrected_sentence=a.feedback.corrected,
            reason=a.feedback.reason,
            better_phrasing=a.feedback.better,
            error_category=a.feedback.category.strip().lower(),
        )
        db.add(corr)
        fb_dict = {
            "original": corr.original_sentence,
            "corrected": corr.corrected_sentence,
            "reason": corr.reason,
            "better": corr.better_phrasing,
            "category": corr.error_category,
        }
        m = db.scalar(
            select(Mistake).where(Mistake.user_id == c.user_id, Mistake.category == corr.error_category)
        )
        m = m or Mistake(user_id=c.user_id, category=corr.error_category, example=said, count=0)
        m.count += 1
        m.example = said
        m.last_seen_at = now_utc()
        db.add(m)

    tutor_turn = Turn(
        user_id=c.user_id,
        conversation_id=c.id,
        role="tutor",
        transcript=a.reply,
    )
    db.add(tutor_turn)
    db.commit()

    audio = speech.try_speak(a.reply)
    return {
        "needs_confirmation": False,
        "said": said,
        "reply": a.reply,
        "feedback": fb_dict,
        "confidence": confidence,
        "audio_reference": audio_ref,
        "audio_wav_base64": base64.b64encode(audio).decode() if audio else None,
    }


@router.get("/settings")
def get_settings(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    user = db.get(User, uid)
    return {"save_audio": bool(user and user.save_tutor_audio)}


@router.put("/settings")
def update_settings(body: TutorSettingsUpdate, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    user = db.get(User, uid)
    user.save_tutor_audio = body.save_audio
    db.commit()
    return {"save_audio": user.save_tutor_audio}


@router.post("/conversations", status_code=201, dependencies=limited)
def start(
    body: StartConversation | None = None,
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    topic = body.topic if body else "casual_chat"
    c = Conversation(user_id=uid, topic=topic, started_at=now_utc())
    db.add(c)
    db.commit()
    return {
        "id": c.id,
        "user_id": c.user_id,
        "topic": c.topic,
        "started_at": iso_utc(c.started_at),
        "ended_at": iso_utc(c.ended_at),
        "created_at": iso_utc(c.created_at),
        "updated_at": iso_utc(c.updated_at),
    }


@router.get("/conversations")
def list_conversations(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    convs = db.scalars(select(Conversation).where(Conversation.user_id == uid).order_by(Conversation.id.desc())).all()
    out = []
    for c in convs:
        turns = db.scalars(select(Turn).where(Turn.conversation_id == c.id)).all()
        out.append(
            {
                "id": c.id,
                "user_id": c.user_id,
                "topic": c.topic,
                "started_at": iso_utc(c.started_at),
                "ended_at": iso_utc(c.ended_at),
                "turn_count": sum(1 for t in turns if t.role == "user"),
                "created_at": iso_utc(c.created_at),
                "updated_at": iso_utc(c.updated_at),
            }
        )
    return out


@router.post("/conversations/{cid}/end")
def end_conversation(c: Conversation = Depends(_owned), db: Session = Depends(get_db)):
    if not c.ended_at:
        c.ended_at = now_utc()
        db.commit()
    return {"id": c.id, "ended_at": iso_utc(c.ended_at)}


@router.post("/conversations/{cid}/text", dependencies=limited)
def text_turn(body: Said, c: Conversation = Depends(_owned), db: Session = Depends(get_db)):
    return _respond(db, c, body.text, typed=True, confidence=1.0)


@router.post("/conversations/{cid}/confirm", dependencies=limited)
def confirm_turn(body: ConfirmTranscript, c: Conversation = Depends(_owned), db: Session = Depends(get_db)):
    return _respond(db, c, body.transcript, typed=True, confidence=body.confidence)


@router.post("/conversations/{cid}/audio", dependencies=limited)
def audio_turn(
    file: UploadFile = File(),
    review: bool = Form(False),
    c: Conversation = Depends(_owned),
    db: Session = Depends(get_db),
):
    data = file.file.read(MAX_AUDIO + 1)
    if not data or len(data) > MAX_AUDIO:
        raise AppError(422, "invalid_audio", "Audio is empty or larger than 10 MB")
    try:
        heard = speech.get_stt().transcribe(data, file.filename or "turn.m4a")
    except llm.ProviderError:
        raise AppError(502, "stt_failed", "Could not transcribe, please try again")
    if not heard.text:
        raise AppError(422, "no_speech", "I didn't hear any speech")
    said = heard.text[:2000]
    user = db.get(User, c.user_id)
    audio_ref = _save_audio_if_enabled(user, data, file.filename or "turn.m4a")
    conf_score = 0.85 if heard.confident else 0.45
    if review or not heard.confident:
        return {"needs_confirmation": True, "heard": said, "confidence": conf_score}
    return _respond(db, c, said, typed=False, confidence=conf_score, audio_ref=audio_ref)


@router.get("/conversations/{cid}")
def history(c: Conversation = Depends(_owned), db: Session = Depends(get_db)):
    return {
        "id": c.id,
        "topic": c.topic,
        "started_at": iso_utc(c.started_at),
        "ended_at": iso_utc(c.ended_at),
        "turns": _turns_with_corrections(db, c.id),
    }


@router.get("/mistakes")
def mistakes(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    return [
        {
            "id": m.id,
            "user_id": m.user_id,
            "category": m.category,
            "count": m.count,
            "example": m.example,
            "last_seen_at": iso_utc(m.last_seen_at),
            "created_at": iso_utc(m.created_at),
            "updated_at": iso_utc(m.updated_at),
        }
        for m in _top_mistakes(db, uid)
    ]


@router.get("/audio/{filename}")
def get_saved_audio(filename: str, uid: int = Depends(current_user)):
    safe = Path(filename).name
    path = Path(settings.audio_dir) / str(uid) / safe
    if not path.is_file():
        raise AppError(404, "audio_not_found", "Audio file not found")
    return FileResponse(path)
