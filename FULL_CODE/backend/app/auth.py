"""Sign-in and access control.

* Passwords: scrypt (Python standard library) with a random 16-byte salt per user.
* Tokens: short-lived JWT (HS256) sent as `Authorization: Bearer <token>`. A bearer header,
  not a cookie, because the frontend (Vercel) and the API (Render) are different sites:
  no cross-site cookie and no CSRF surface.
* Roles: admin (everything), area_manager (all stores, read + write checks),
  store_manager (only their own store).
* Reads of lists and charts may be public when STOCKSENTRY_PUBLIC_READ=true (a judge demo);
  every write always needs a signed-in user.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models_r1 import ROLES, User

audit = logging.getLogger("stocksentry.audit")
ALGORITHM = "HS256"
ISSUER = "stocksentry"
AUDIENCE = "stocksentry-api"
_SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}
# A real hash of a random password: checked when the email is unknown, so a wrong
# email and a wrong password take the same time (no account discovery by timing).
_DUMMY_HASH: str | None = None


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    key = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(key).decode()


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt_b64, key_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        key = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt_b64), **_SCRYPT)
        return hmac.compare_digest(key, base64.b64decode(key_b64))
    except (ValueError, TypeError):
        return False


def _dummy_hash() -> str:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password(secrets.token_urlsafe(16))
    return _DUMMY_HASH


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))
    if user is None or not user.is_active:
        verify_password(password, _dummy_hash())
        return None
    return user if verify_password(password, user.password_hash) else None


def create_token(user: User) -> tuple[str, int]:
    ttl = settings.token_minutes * 60
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user.id), "role": user.role, "store": user.store_id, "iss": ISSUER, "aud": AUDIENCE,
               "iat": int(now.timestamp()), "exp": now + timedelta(seconds=ttl), "jti": secrets.token_hex(8)}
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM), ttl


def _bearer(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if header[:7].lower() == "bearer " and len(header) < 4096:
        return header[7:].strip() or None
    return None


def current_user_optional(request: Request, db: Session = Depends(get_db)) -> User | None:
    token = _bearer(request)
    if token is None:
        return None
    try:
        data = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM], issuer=ISSUER, audience=AUDIENCE,
                          options={"require": ["exp", "iat", "sub", "iss", "aud"]})
        user = db.get(User, int(data["sub"]))
        issued = int(data["iat"])
    except (jwt.PyJWTError, ValueError, KeyError, TypeError):
        raise HTTPException(status_code=401, detail="Your sign-in has expired. Sign in again.",
                            headers={"WWW-Authenticate": "Bearer"}) from None
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="This account is no longer active.",
                            headers={"WWW-Authenticate": "Bearer"})
    # A password change, role change or "sign out everywhere" ends every older token.
    if user.tokens_valid_after is not None and issued < _epoch(user.tokens_valid_after):
        raise HTTPException(status_code=401, detail="Your sign-in has expired. Sign in again.",
                            headers={"WWW-Authenticate": "Bearer"})
    return user


def _epoch(t: datetime) -> int:
    if t.tzinfo is None:          # SQLite returns naive datetimes; they are stored in UTC
        t = t.replace(tzinfo=timezone.utc)
    return int(t.timestamp())


def revoke_tokens(user: User) -> None:
    """End every token issued before now (whole seconds, matching the token's iat)."""
    user.tokens_valid_after = datetime.now(timezone.utc).replace(microsecond=0)


def current_user(user: User | None = Depends(current_user_optional)) -> User:
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in to do this.", headers={"WWW-Authenticate": "Bearer"})
    return user


def require_roles(*roles: str):
    unknown = set(roles) - set(ROLES)
    if unknown:
        raise ValueError(f"unknown roles {unknown}")

    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Your role does not allow this.")
        return user
    return dep


def reader(user: User | None = Depends(current_user_optional)) -> User | None:
    """For read endpoints: a signed-in user, or anyone when public reads are on."""
    if user is None and not settings.public_read:
        raise HTTPException(status_code=401, detail="Sign in to see this.", headers={"WWW-Authenticate": "Bearer"})
    return user


def check_store_access(user: User | None, store_id: str) -> None:
    """Store managers only see and change their own store."""
    if user is not None and user.role == "store_manager" and user.store_id != store_id:
        raise HTTPException(status_code=403, detail="You can only work with your own store.")


def bootstrap_admin(db: Session) -> None:
    """Create the first admin from environment variables if there are no users yet."""
    if not settings.admin_email or db.scalar(select(func.count()).select_from(User)):
        return
    db.add(User(email=settings.admin_email, full_name="Administrator", role="admin",
                password_hash=hash_password(settings.admin_password)))
    db.commit()
    audit.info("Created the first admin account from STOCKSENTRY_ADMIN_EMAIL")
