from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.security import (
    AppError,
    current_user,
    decode_token,
    ensure_refresh_active,
    hash_password,
    make_token,
    rate_limit,
    verify_password,
)
from app.models import RefreshToken, User
from app.schemas import Credentials, Refresh
from app.services.defaults import ensure_user_defaults

router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_tokens(db: Session, user_id: int) -> dict:
    access, _, _ = make_token(user_id, "access")
    refresh_jwt, jti, exp = make_token(user_id, "refresh")
    db.add(RefreshToken(user_id=user_id, jti=jti, revoked=False, expires_at=exp))
    db.commit()
    return {"access_token": access, "refresh_token": refresh_jwt}


@router.post("/register", status_code=201, dependencies=[Depends(rate_limit)])
def register(body: Credentials, db: Session = Depends(get_db)):
    user = User(email=body.email.lower(), password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "email_exists", "Email already registered")
    ensure_user_defaults(db, user.id)
    return _issue_tokens(db, user.id)


@router.post("/login", dependencies=[Depends(rate_limit)])
def login(body: Credentials, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not verify_password(body.password, user.password_hash):
        raise AppError(401, "invalid_credentials", "Wrong email or password")
    ensure_user_defaults(db, user.id)
    return _issue_tokens(db, user.id)


@router.post("/refresh")
def refresh(body: Refresh, db: Session = Depends(get_db)):
    claims = decode_token(body.refresh_token, "refresh")
    uid = int(claims["sub"])
    row = ensure_refresh_active(db, claims["jti"], uid)
    row.revoked = True
    return _issue_tokens(db, uid)


@router.post("/logout")
def logout(body: Refresh, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    claims = decode_token(body.refresh_token, "refresh")
    if int(claims["sub"]) != uid:
        raise AppError(401, "invalid_token", "Token does not belong to current user")
    row = db.scalar(select(RefreshToken).where(RefreshToken.jti == claims["jti"], RefreshToken.user_id == uid))
    if row:
        row.revoked = True
        db.commit()
    return {"logged_out": True}
