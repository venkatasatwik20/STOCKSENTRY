"""Pydantic schemas: the exact JSON shapes the frontend receives and sends.

Keep these in sync with frontend/src/types/index.ts.
"""
from datetime import date, datetime
from typing import Literal

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Control characters (except tab and newline) have no place in inventory text and
# can break logs, terminals and spreadsheets.
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def reject_control_chars(value: str) -> str:
    if CONTROL_CHARS.search(value):
        raise ValueError("must not contain control characters")
    return value

AlertStatus = Literal["open", "investigating", "resolved"]
Resolution = Literal["stock_found", "record_corrected", "confirmed_loss", "false_alarm"]
Priority = Literal["High", "Medium", "Low", "None"]


class ScoreFactorOut(BaseModel):
    factor: str
    points: int
    max_points: int
    detail: str


class AlertBrief(BaseModel):
    id: int
    status: AlertStatus
    resolution: Resolution | None
    note: str
    updated_at: datetime


class ItemOut(BaseModel):
    id: int
    run_id: int
    product_id: str
    product_name: str
    category: str
    unit_price: float
    opening_stock: int
    stock_received: int
    units_sold: int
    returns: int
    transfers_out: int
    adjustments: int
    recorded_stock: int
    shelf_count: int
    backroom_count: int
    period_days: int
    scenario: str
    expected_stock: int
    record_gap: int
    physical_stock: int
    unaccounted_units: int
    sales_velocity: float
    value_at_risk: float
    finding: str
    finding_label: str
    flags: list[str]
    flag_labels: list[str]
    score: int
    priority: Priority
    score_breakdown: list[ScoreFactorOut]
    reasons: list[str]
    recommended_action: str
    # Across recent snapshots (up to 4, including this one)
    recent_flags: int = 0
    recent_window: int = 1
    recurring: bool = False
    new_this_snapshot: bool = False
    alert: AlertBrief | None


class HistoryPoint(BaseModel):
    run_id: int
    snapshot_date: date
    recorded_stock: int
    expected_stock: int
    physical_stock: int
    shelf_count: int
    backroom_count: int
    finding: str
    finding_label: str
    score: int
    priority: Priority


class AlertUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")  # unknown fields are a malformed request

    status: AlertStatus
    resolution: Resolution | None = None
    note: str = Field(default="", max_length=1000)

    @field_validator("note")
    @classmethod
    def strip_note(cls, v: str) -> str:
        return reject_control_chars(v.strip())


class RunOut(BaseModel):
    id: int
    snapshot_date: date
    source_filename: str
    created_at: datetime
    rows_received: int
    rows_rejected: int
    total_products: int
    flagged_products: int
    high: int
    medium: int
    low: int
    phantom_suspects: int
    discrepancy_units: int
    value_at_risk: float


class CountBucket(BaseModel):
    key: str
    label: str
    count: int


class SummaryOut(BaseModel):
    has_data: bool
    run: RunOut | None
    total_products: int
    requiring_verification: int
    high_priority: int
    open_high_priority: int
    value_at_risk: float
    recorded_total: int
    expected_total: int
    physical_total: int
    findings: list[CountBucket]
    priorities: list[CountBucket]
    statuses: list[CountBucket]
    previous_run: RunOut | None = None
    recurring_products: int = 0
    new_this_snapshot: int = 0


class RowError(BaseModel):
    row: int | None
    product_id: str | None
    field: str | None
    message: str


class UploadResult(BaseModel):
    run: RunOut
    rows_received: int
    rows_imported: int
    rows_rejected: int
    errors: list[RowError]
    flagged_products: int
    high_priority: int


class SettingsOut(BaseModel):
    tolerance_units: int
    high_threshold: int
    medium_threshold: int
    currency: str


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")  # unknown fields are a malformed request

    tolerance_units: int = Field(ge=0, le=1000)
    high_threshold: int = Field(ge=1, le=100)
    medium_threshold: int = Field(ge=1, le=100)
    # A short symbol or code such as ₹, $, INR. Markup characters are refused outright.
    currency: str = Field(min_length=1, max_length=5, pattern=r"^[^<>&\"'`\x00-\x1f\x7f]+$")


class AnalyseRequest(BaseModel):
    """One product row, analysed without saving (used by the landing-page demo)."""

    model_config = ConfigDict(extra="forbid")

    product_id: str = Field(default="DEMO-1", min_length=1, max_length=64)
    product_name: str = Field(default="Demo product", min_length=1, max_length=255)
    unit_price: float = Field(default=0, ge=0, le=1_000_000)
    opening_stock: int = Field(ge=0, le=1_000_000)
    stock_received: int = Field(ge=0, le=1_000_000)
    units_sold: int = Field(ge=0, le=1_000_000)
    returns: int = Field(default=0, ge=0, le=1_000_000)
    transfers_out: int = Field(default=0, ge=0, le=1_000_000)
    adjustments: int = Field(default=0, ge=-1_000_000, le=1_000_000)
    recorded_stock: int = Field(ge=0, le=1_000_000)
    shelf_count: int = Field(ge=0, le=1_000_000)
    backroom_count: int = Field(ge=0, le=1_000_000)
    period_days: int = Field(default=7, ge=1, le=366)

    @field_validator("product_id", "product_name")
    @classmethod
    def no_control_chars(cls, v: str) -> str:
        return reject_control_chars(v)


class AnalyseResult(BaseModel):
    expected_stock: int
    record_gap: int
    physical_stock: int
    unaccounted_units: int
    sales_velocity: float
    value_at_risk: float
    finding: str
    finding_label: str
    flags: list[str]
    flag_labels: list[str]
    score: int
    priority: Priority
    score_breakdown: list[ScoreFactorOut]
    reasons: list[str]
    recommended_action: str


class MessageOut(BaseModel):
    message: str
