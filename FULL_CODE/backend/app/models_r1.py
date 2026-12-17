"""R1 tables: the Saffron chain, the detector's daily lists, and the stock-entry workflow.

Reference data (loaded from the R1 serving bundle, read-only for the app):
    stores, skus, daily_inventory, dev_labels
Detector output:
    model_runs, shelf_flags
Workflow (written by people through the app):
    stock_entries   on-hand ledger: delivery, count, adjustment, write_off, relocation
    shelf_checks    a manager's verdict on a flagged shelf; posts a stock entry when the record was wrong
Access:
    users           sign-in accounts with a role; store managers are tied to one store
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, SmallInteger, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models import utcnow

ROLES = ("admin", "area_manager", "store_manager")


class Store(Base):
    __tablename__ = "stores"
    store_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    store_name: Mapped[str] = mapped_column(String(120))
    format: Mapped[str] = mapped_column(String(16))
    size_sqft: Mapped[int] = mapped_column(Integer)
    city: Mapped[str] = mapped_column(String(60))
    state: Mapped[str] = mapped_column(String(60))
    city_tier: Mapped[int] = mapped_column(SmallInteger)
    region: Mapped[str] = mapped_column(String(16))
    opening_date: Mapped[date] = mapped_column(Date)
    label_split: Mapped[str] = mapped_column(String(16))


class Sku(Base):
    __tablename__ = "skus"
    sku_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    sku_name: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(60), index=True)
    sub_category: Mapped[str] = mapped_column(String(60))
    brand: Mapped[str] = mapped_column(String(60))
    pack_size: Mapped[str] = mapped_column(String(30))
    unit_price_inr: Mapped[float] = mapped_column(Float)
    unit_cost_inr: Mapped[float] = mapped_column(Float)
    unit_margin_inr: Mapped[float] = mapped_column(Float)
    shelf_life_class: Mapped[str] = mapped_column(String(10))
    case_pack: Mapped[int] = mapped_column(Integer)


class DailyInventory(Base):
    """One row per store x SKU x day. Primary key (store, sku, date): a shelf's history is one range read."""
    __tablename__ = "daily_inventory"
    store_id: Mapped[str] = mapped_column(String(16), ForeignKey("stores.store_id"), primary_key=True)
    sku_id: Mapped[str] = mapped_column(String(16), ForeignKey("skus.sku_id"), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    units_sold: Mapped[int] = mapped_column(Integer)
    on_hand_eod: Mapped[int | None] = mapped_column(Integer, nullable=True)
    on_promo: Mapped[bool] = mapped_column(Boolean)


class DevLabel(Base):
    """Public dev labels (dev_truth.csv). Only ever shown for dev stores; test labels are hidden by the organisers."""
    __tablename__ = "dev_labels"
    store_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    sku_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    label_type: Mapped[str] = mapped_column(String(12))
    episode_id: Mapped[str] = mapped_column(String(16))


class ModelRun(Base):
    __tablename__ = "model_runs"
    run_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    model_version: Mapped[str] = mapped_column(String(40))
    data_last_day: Mapped[date] = mapped_column(Date)
    dev_precision_at_20: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class ShelfFlag(Base):
    """One row of a daily 'go check this shelf' list. Ranks 1-20 are the official list;
    ranks 21-40 are a reserve the app rotates in when a shelf was already checked."""
    __tablename__ = "shelf_flags"
    flag_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("model_runs.run_id", ondelete="CASCADE"), index=True)
    date: Mapped[date] = mapped_column(Date)
    store_id: Mapped[str] = mapped_column(String(16), ForeignKey("stores.store_id"))
    sku_id: Mapped[str] = mapped_column(String(16), ForeignKey("skus.sku_id"))
    rank: Mapped[int] = mapped_column(SmallInteger)
    confidence: Mapped[float] = mapped_column(Float)
    reason: Mapped[str] = mapped_column(Text)
    predicted_type: Mapped[str] = mapped_column(String(12))
    p_phantom: Mapped[float] = mapped_column(Float)
    p_misplaced: Mapped[float] = mapped_column(Float)
    p_delisted: Mapped[float] = mapped_column(Float)
    days_without_sale: Mapped[int] = mapped_column(Integer)
    system_on_hand: Mapped[int] = mapped_column(Integer)
    usual_daily_sales: Mapped[float | None] = mapped_column(Float, nullable=True)
    margin_at_risk_per_day_inr: Mapped[float] = mapped_column(Float)
    window: Mapped[str] = mapped_column(String(8))
    __table_args__ = (
        UniqueConstraint("run_id", "date", "store_id", "sku_id", name="uq_flag"),
        Index("ix_flag_store_date", "store_id", "date", "rank"),
    )


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))            # admin | area_manager | store_manager
    store_id: Mapped[str | None] = mapped_column(String(16), ForeignKey("stores.store_id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Tokens issued before this moment are refused (password change, role change, sign out everywhere).
    tokens_valid_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StockEntry(Base):
    __tablename__ = "stock_entries"
    entry_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[str] = mapped_column(String(16), ForeignKey("stores.store_id"))
    sku_id: Mapped[str] = mapped_column(String(16), ForeignKey("skus.sku_id"))
    business_date: Mapped[date] = mapped_column(Date)
    entry_type: Mapped[str] = mapped_column(String(20))   # delivery | count | adjustment | write_off | relocation
    quantity: Mapped[int] = mapped_column(Integer)         # signed change in units
    on_hand_before: Mapped[int | None] = mapped_column(Integer, nullable=True)
    on_hand_after: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reason_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(20), default="app")   # app | shelf_check
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (Index("ix_entry_store_sku_date", "store_id", "sku_id", "business_date"),)


class ShelfCheck(Base):
    __tablename__ = "shelf_checks"
    check_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    flag_id: Mapped[int | None] = mapped_column(ForeignKey("shelf_flags.flag_id", ondelete="SET NULL"), nullable=True)
    store_id: Mapped[str] = mapped_column(String(16), ForeignKey("stores.store_id"))
    sku_id: Mapped[str] = mapped_column(String(16), ForeignKey("skus.sku_id"))
    business_date: Mapped[date] = mapped_column(Date)
    outcome: Mapped[str] = mapped_column(String(20))       # phantom | misplaced | on_shelf | delisted
    shelf_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    backroom_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    finding: Mapped[str | None] = mapped_column(String(40), nullable=True)   # the rule engine's finding
    stock_entry_id: Mapped[int | None] = mapped_column(ForeignKey("stock_entries.entry_id"), nullable=True)
    reorder_cases: Mapped[int | None] = mapped_column(Integer, nullable=True)
    checked_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (Index("ix_check_store_sku_date", "store_id", "sku_id", "business_date"),)
