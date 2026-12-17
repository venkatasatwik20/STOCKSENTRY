"""SQLAlchemy ORM models.

AnalysisRun   one uploaded inventory snapshot (the newest run is "current").
InventoryItem one product row of a run, with every computed result stored
              next to the raw counts so the dashboard, alerts and reports all
              read from the same source of truth.
Alert         one investigation ticket for a flagged item.
Setting       simple key/value store for detection thresholds.
"""
from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False)
    source_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    rows_received: Mapped[int] = mapped_column(Integer, default=0)
    rows_rejected: Mapped[int] = mapped_column(Integer, default=0)

    items: Mapped[list["InventoryItem"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class InventoryItem(Base):
    __tablename__ = "inventory_items"
    # One row per product per snapshot. The importer already rejects duplicates;
    # this makes the database enforce it too.
    __table_args__ = (Index("ux_items_run_product", "run_id", "product_id", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)

    # ---- raw input (exactly what the CSV said) ----
    product_id: Mapped[str] = mapped_column(String(64), index=True)
    product_name: Mapped[str] = mapped_column(String(255))
    category: Mapped[str] = mapped_column(String(100), default="Uncategorised")
    unit_price: Mapped[float] = mapped_column(Float, default=0.0)
    opening_stock: Mapped[int] = mapped_column(Integer)
    stock_received: Mapped[int] = mapped_column(Integer)
    units_sold: Mapped[int] = mapped_column(Integer)
    returns: Mapped[int] = mapped_column(Integer)
    transfers_out: Mapped[int] = mapped_column(Integer)
    adjustments: Mapped[int] = mapped_column(Integer, default=0)
    recorded_stock: Mapped[int] = mapped_column(Integer)
    shelf_count: Mapped[int] = mapped_column(Integer)
    backroom_count: Mapped[int] = mapped_column(Integer)
    period_days: Mapped[int] = mapped_column(Integer, default=7)
    scenario: Mapped[str] = mapped_column(String(255), default="")

    # ---- computed by the reconciliation + detection engine ----
    expected_stock: Mapped[int] = mapped_column(Integer)
    record_gap: Mapped[int] = mapped_column(Integer)
    physical_stock: Mapped[int] = mapped_column(Integer)
    unaccounted_units: Mapped[int] = mapped_column(Integer)
    sales_velocity: Mapped[float] = mapped_column(Float)
    value_at_risk: Mapped[float] = mapped_column(Float)
    finding: Mapped[str] = mapped_column(String(40), index=True)
    flags: Mapped[str] = mapped_column(Text, default="[]")  # JSON list of flag codes
    score: Mapped[int] = mapped_column(Integer, default=0)
    priority: Mapped[str] = mapped_column(String(10), default="None")
    score_breakdown: Mapped[str] = mapped_column(Text, default="[]")  # JSON list
    reasons: Mapped[str] = mapped_column(Text, default="[]")  # JSON list of sentences
    recommended_action: Mapped[str] = mapped_column(Text, default="")

    run: Mapped[AnalysisRun] = relationship(back_populates="items")
    alert: Mapped["Alert | None"] = relationship(
        back_populates="item", uselist=False, cascade="all, delete-orphan"
    )


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("inventory_items.id", ondelete="CASCADE"), unique=True, index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="open")  # open | investigating | resolved
    resolution: Mapped[str | None] = mapped_column(String(40), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    item: Mapped[InventoryItem] = relationship(back_populates="alert")


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(255))
