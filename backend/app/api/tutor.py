import base64
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.security import current_user, limiter
from app.models import Conversation, Mistake, Turn
from app.schemas import text
from app.services import llm, speech, tutor

router = APIRouter(prefix="/tutor", tags=["tutor"])
limited = [Depends(limiter(20))]
MAX_AUDIO = 10 * 1024 * 1024

class Said(BaseModel):
    text: text(2000)

def owned(cid: int, uid: int = Depends(current_user), db: Session = Depends(get_db)) -> Conversation:
    c = db.get(Conversation, cid)
    if not c or c.user_id != uid:
        raise HTTPException(404, "No such conversation")
    return c

def turns(db: Session, cid: int, last: int = 100):
    rows = db.scalars(select(Turn).where(Turn.conversation_id == cid).order_by(Turn.id.desc()).limit(last))
    return [{"said": t.said, "reply": t.reply, "feedback": t.feedback} for t in reversed(rows.all())]

def top_mistakes(db: Session, uid: int):
    q = select(Mistake).where(Mistake.user_id == uid).order_by(Mistake.count.desc()).limit(10)
    return db.scalars(q).all()

def confirm(heard: str) -> dict:
    return {"needs_confirmation": True, "heard": heard}

def respond(db: Session, c: Conversation, said: str, typed: bool) -> dict:
    history = [{"said": t["said"], "reply": t["reply"]} for t in turns(db, c.id, 6)]
    repeated = [m.category for m in top_mistakes(db, c.user_id) if m.count > 1]
    try:
        a = tutor.ask(llm.get_llm(), said, history, repeated)
    except (llm.ProviderError, ValidationError):
        raise HTTPException(502, "The tutor is unavailable, please try again")
    if a.unclear and not typed:  # typed or confirmed text is never bounced back
        return confirm(said)
    fb = a.feedback.model_dump() if a.feedback and not a.unclear else None
    db.add(Turn(conversation_id=c.id, said=said, reply=a.reply, feedback=fb))
    if fb:
        category = fb["category"].strip().lower()
        m = db.scalar(select(Mistake).where(Mistake.user_id == c.user_id, Mistake.category == category))
        m = m or Mistake(user_id=c.user_id, category=category, count=0)
        m.count, m.example = m.count + 1, said
        db.add(m)
    db.commit()
    audio = speech.try_speak(a.reply)
    return {"needs_confirmation": False, "said": said, "reply": a.reply, "feedback": fb,
            "audio_wav_base64": base64.b64encode(audio).decode() if audio else None}

@router.post("/conversations", status_code=201, dependencies=limited)
def start(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    c = Conversation(user_id=uid)
    db.add(c)
    db.commit()
    return {"id": c.id}

@router.post("/conversations/{cid}/text", dependencies=limited)
def text_turn(body: Said, c=Depends(owned), db: Session = Depends(get_db)):
    return respond(db, c, body.text, typed=True)

@router.post("/conversations/{cid}/audio", dependencies=limited)
def audio_turn(file: UploadFile = File(), review: bool = Form(False), c=Depends(owned), db: Session = Depends(get_db)):
    data = file.file.read(MAX_AUDIO + 1)
    if not data or len(data) > MAX_AUDIO:
        raise HTTPException(422, "Audio is empty or larger than 10 MB")
    try:
        heard = speech.get_stt().transcribe(data, file.filename or "turn.m4a")
    except llm.ProviderError:
        raise HTTPException(502, "Could not transcribe, please try again")
    if not heard.text:
        raise HTTPException(422, "I didn't hear any speech")
    said = heard.text[:2000]
    if review or not heard.confident:
        return confirm(said)
    return respond(db, c, said, typed=False)

@router.get("/conversations/{cid}")
def history(c=Depends(owned), db: Session = Depends(get_db)):
    return turns(db, c.id)

@router.get("/mistakes")
def mistakes(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    return [{"category": m.category, "count": m.count, "example": m.example} for m in top_mistakes(db, uid)]
