import hashlib
import hmac
import os
import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config import settings
from .db import get_db


class AppError(HTTPException):
    """HTTP error carrying both machine-readable code and user-facing message."""

    def __init__(self, status_code: int, code: str, message: str):
        self.code = code
        super().__init__(status_code=status_code, detail=message)


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)).hex(), digest)


def make_token(user_id: int, kind: str, jti: str | None = None) -> tuple[str, str, datetime]:
    life = timedelta(minutes=settings.access_minutes) if kind == "access" else timedelta(days=settings.refresh_days)
    exp = datetime.now(timezone.utc) + life
    token_id = jti or uuid.uuid4().hex
    claims = {"sub": str(user_id), "kind": kind, "jti": token_id, "exp": exp}
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256"), token_id, exp.replace(tzinfo=None)


def decode_token(token: str, kind: str) -> dict:
    try:
        claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        if claims.get("kind") == kind and claims.get("sub"):
            return claims
    except jwt.PyJWTError:
        pass
    raise AppError(401, "invalid_token", "Invalid or expired token")


def read_token(token: str, kind: str) -> int:
    return int(decode_token(token, kind)["sub"])


bearer = HTTPBearer(auto_error=False)


def current_user(
    cred: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> int:
    from app.models import User

    uid = read_token(cred.credentials if cred else "", "access")
    if not db.get(User, uid):
        raise AppError(401, "invalid_token", "Invalid or expired token")
    return uid


_hits: dict[str, list[float]] = defaultdict(list)


def limiter(limit: int):
    """Attempts per minute per client and route. In memory: one server process only."""

    def check(request: Request):
        host = request.client.host if request.client else "unknown"
        route = request.scope.get("route")
        path = route.path if route else request.url.path
        key, now = f"{host}:{path}", time.monotonic()
        _hits[key] = [t for t in _hits[key] if now - t < 60]
        if len(_hits[key]) >= limit:
            raise AppError(429, "rate_limited", "Too many attempts, try again in a minute")
        _hits[key].append(now)

    return check


rate_limit = limiter(5)


def ensure_refresh_active(db: Session, jti: str, user_id: int):
    from app.models import RefreshToken

    row = db.scalar(select(RefreshToken).where(RefreshToken.jti == jti, RefreshToken.user_id == user_id))
    if not row or row.revoked:
        raise AppError(401, "token_revoked", "Refresh token is revoked or unknown")
    return row
