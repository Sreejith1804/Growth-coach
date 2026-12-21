from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.security import hash_password, make_token, rate_limit, read_token, verify_password
from app.models import User
from app.schemas import Credentials, Refresh

router = APIRouter(prefix="/auth", tags=["auth"])

def tokens(user_id: int) -> dict:
    return {"access_token": make_token(user_id, "access"), "refresh_token": make_token(user_id, "refresh")}

@router.post("/register", status_code=201, dependencies=[Depends(rate_limit)])
def register(body: Credentials, db: Session = Depends(get_db)):
    user = User(email=body.email.lower(), password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Email already registered")
    return tokens(user.id)

@router.post("/login", dependencies=[Depends(rate_limit)])
def login(body: Credentials, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return tokens(user.id)

@router.post("/refresh")
def refresh(body: Refresh):
    return tokens(read_token(body.refresh_token, "refresh"))
