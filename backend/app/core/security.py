import hashlib, hmac, os, time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from .config import settings

def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)

def hash_password(password: str) -> str:
    salt = os.urandom(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"

def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)).hex(), digest)

def make_token(user_id: int, kind: str) -> str:
    life = timedelta(minutes=settings.access_minutes) if kind == "access" else timedelta(days=settings.refresh_days)
    claims = {"sub": str(user_id), "kind": kind, "exp": datetime.now(timezone.utc) + life}
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")

def read_token(token: str, kind: str) -> int:
    try:
        claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        if claims["kind"] == kind:
            return int(claims["sub"])
    except jwt.PyJWTError:
        pass
    raise HTTPException(401, "Invalid or expired token")

bearer = HTTPBearer(auto_error=False)

def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> int:
    return read_token(cred.credentials if cred else "", "access")

_hits: dict[str, list[float]] = defaultdict(list)

def limiter(limit: int):
    """Attempts per minute per client and route. In memory: one server process only."""
    def check(request: Request):
        key, now = f"{request.client.host}:{request.scope['route'].path}", time.monotonic()
        _hits[key] = [t for t in _hits[key] if now - t < 60]
        if len(_hits[key]) >= limit:
            raise HTTPException(429, "Too many attempts, try again in a minute")
        _hits[key].append(now)
    return check

rate_limit = limiter(5)
