"""Request bodies for the R1 and sign-in endpoints (validated, size-capped, no control characters)."""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas import reject_control_chars

ID = r"^[A-Z0-9-]{3,16}$"


class _Text(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def _no_controls(cls, v):
        return reject_control_chars(v) if isinstance(v, str) else v


class LoginIn(_Text):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class UserIn(_Text):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    full_name: str = Field(default="", max_length=120)
    password: str = Field(min_length=12, max_length=256)
    role: Literal["admin", "area_manager", "store_manager"]
    store_id: str | None = Field(default=None, pattern=ID)


class UserPatch(_Text):
    """Admin changes to an account. Leave a field out to keep it."""
    full_name: str | None = Field(default=None, max_length=120)
    role: Literal["admin", "area_manager", "store_manager"] | None = None
    store_id: str | None = Field(default=None, pattern=ID)
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=12, max_length=256)


class PasswordChangeIn(_Text):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=12, max_length=256)


class ShelfCheckIn(_Text):
    store_id: str = Field(pattern=ID)
    sku_id: str = Field(pattern=ID)
    business_date: date
    outcome: Literal["phantom", "misplaced", "on_shelf", "delisted"] | None = None
    shelf_count: int | None = Field(default=None, ge=0, le=100_000)
    backroom_count: int | None = Field(default=None, ge=0, le=100_000)
    flag_id: int | None = Field(default=None, ge=1, le=2**31 - 1)
    note: str | None = Field(default=None, max_length=500)


class StockEntryIn(_Text):
    store_id: str = Field(pattern=ID)
    sku_id: str = Field(pattern=ID)
    business_date: date
    entry_type: Literal["delivery", "count", "adjustment", "write_off", "relocation"]
    quantity: int = Field(ge=-100_000, le=100_000,
                          description="signed change in units; for a count, the units physically found")
    reason_code: str | None = Field(default=None, max_length=30)
    note: str | None = Field(default=None, max_length=500)
