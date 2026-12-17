"""Sign-in and user management."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models_r1 as m
from app.auth import (authenticate, create_token, current_user, hash_password, require_roles, revoke_tokens,
                      verify_password)
from app.database import get_db
from app.schemas_r1 import LoginIn, PasswordChangeIn, UserIn, UserPatch

router = APIRouter(prefix="/api/auth", tags=["auth"])
audit = logging.getLogger("stocksentry.audit")


def _user_out(u: m.User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "store_id": u.store_id,
            "is_active": u.is_active}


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


@router.patch("/users/{user_id}")
def update_user(user_id: int, body: UserPatch, admin: m.User = Depends(require_roles("admin")),
                db: Session = Depends(get_db)):
    """Change a role or store, reset a password, or switch an account off. Any change to the role,
    store, password or active state signs that user out everywhere."""
    u = db.get(m.User, user_id)
    if u is None:
        raise HTTPException(status_code=404, detail="Unknown user.")
    changes = body.model_dump(exclude_unset=True)
    role = changes.get("role", u.role)
    store_id = changes["store_id"] if "store_id" in changes else u.store_id
    if role == "store_manager" and not store_id:
        raise HTTPException(status_code=422, detail="A store manager needs a store.")
    if store_id and db.get(m.Store, store_id) is None:
        raise HTTPException(status_code=422, detail="Unknown store.")
    if u.id == admin.id and (changes.get("is_active") is False or role != "admin"):
        raise HTTPException(status_code=422, detail="You cannot remove your own admin access.")
    if u.role == "admin" and (role != "admin" or changes.get("is_active") is False):
        others = db.scalar(select(func.count()).select_from(m.User).where(
            m.User.role == "admin", m.User.is_active.is_(True), m.User.id != u.id))
        if not others:
            raise HTTPException(status_code=422, detail="Keep at least one active admin.")
    sensitive = any(k in changes for k in ("role", "store_id", "password", "is_active"))
    if "full_name" in changes and changes["full_name"] is not None:
        u.full_name = changes["full_name"]
    u.role = role
    u.store_id = store_id if role == "store_manager" else None
    if changes.get("is_active") is not None:
        u.is_active = changes["is_active"]
    if changes.get("password"):
        u.password_hash = hash_password(changes["password"])
    if sensitive:
        revoke_tokens(u)
    db.commit()
    audit.info("Admin %s updated user %s (%s)", admin.id, u.id, ", ".join(sorted(changes)) or "no change")
    return _user_out(u)


@router.post("/password")
def change_password(body: PasswordChangeIn, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    """Change your own password. Every other sign-in ends; a fresh token is returned."""
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=401, detail="The current password is wrong.")
    if body.new_password == body.current_password:
        raise HTTPException(status_code=422, detail="Choose a password you have not used just now.")
    user.password_hash = hash_password(body.new_password)
    revoke_tokens(user)
    db.commit()
    token, ttl = create_token(user)
    audit.info("User %s changed their password", user.id)
    return {"access_token": token, "token_type": "bearer", "expires_in": ttl, "user": _user_out(user)}


@router.post("/logout-all", status_code=204)
def logout_everywhere(user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    """End every token of this account (a lost phone, a shared computer)."""
    revoke_tokens(user)
    db.commit()
    audit.info("User %s signed out everywhere", user.id)
