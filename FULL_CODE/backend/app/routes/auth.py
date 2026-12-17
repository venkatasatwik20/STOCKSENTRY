"""Sign-in and user management."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models_r1 as m
from app.auth import authenticate, create_token, current_user, hash_password, require_roles
from app.database import get_db
from app.schemas_r1 import LoginIn, UserIn

router = APIRouter(prefix="/api/auth", tags=["auth"])
audit = logging.getLogger("stocksentry.audit")


def _user_out(u: m.User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "store_id": u.store_id}


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = authenticate(db, body.email, body.password)
    if user is None:
        audit.info("Failed sign-in")
        raise HTTPException(status_code=401, detail="Wrong email or password.")
    token, ttl = create_token(user)
    audit.info("User %s signed in", user.id)
    return {"access_token": token, "token_type": "bearer", "expires_in": ttl, "user": _user_out(user)}


@router.get("/me")
def me(user: m.User = Depends(current_user)):
    return _user_out(user)


@router.get("/users")
def list_users(_: m.User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    return [_user_out(u) for u in db.scalars(select(m.User).order_by(m.User.id))]


@router.post("/users", status_code=201)
def create_user(body: UserIn, admin: m.User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    if body.role == "store_manager" and not body.store_id:
        raise HTTPException(status_code=422, detail="A store manager needs a store.")
    if body.store_id and db.get(m.Store, body.store_id) is None:
        raise HTTPException(status_code=422, detail="Unknown store.")
    if db.scalar(select(func.count()).select_from(m.User).where(func.lower(m.User.email) == body.email.lower())):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    u = m.User(email=body.email.lower(), full_name=body.full_name, role=body.role,
               store_id=body.store_id if body.role == "store_manager" else None,
               password_hash=hash_password(body.password))
    db.add(u)
    db.commit()
    audit.info("Admin %s created user %s (%s)", admin.id, u.id, u.role)
    return _user_out(u)
