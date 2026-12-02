"""Inventory reconciliation: pure arithmetic, no database, no guessing.

Expected Stock = Opening Stock
               + Stock Received
               + Valid Returns
               - Units Sold
               - Transfers Out
               - Recorded Adjustments   (write-offs / damages, entered as positive units)

The expected stock is what the store *should* hold if every transaction was
posted correctly. It is compared with two other numbers:

* recorded_stock  what the inventory system currently believes
* physical_stock  what staff actually counted (shelf + backroom)
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class InventoryInput:
    """One validated product row from the uploaded CSV."""

    product_id: str
    product_name: str
    opening_stock: int
    stock_received: int
    units_sold: int
    returns: int
    transfers_out: int
    recorded_stock: int
    shelf_count: int
    backroom_count: int
    adjustments: int = 0
    category: str = "Uncategorised"
    unit_price: float = 0.0
    period_days: int = 7
    scenario: str = ""


@dataclass(frozen=True)
class Reconciliation:
    expected_stock: int
    record_gap: int  # recorded - expected  (positive = record overstates the ledger)
    physical_stock: int  # shelf + backroom
    physical_gap: int  # recorded - physical (positive = units on record not found)
    ledger_physical_gap: int  # expected - physical
    sales_velocity: float  # average units sold per day over the period


def expected_stock(row: InventoryInput) -> int:
    return (
        row.opening_stock
        + row.stock_received
        + row.returns
        - row.units_sold
        - row.transfers_out
        - row.adjustments
    )


def reconcile(row: InventoryInput) -> Reconciliation:
    expected = expected_stock(row)
    physical = row.shelf_count + row.backroom_count
    period = row.period_days if row.period_days > 0 else 1
    return Reconciliation(
        expected_stock=expected,
        record_gap=row.recorded_stock - expected,
        physical_stock=physical,
        physical_gap=row.recorded_stock - physical,
        ledger_physical_gap=expected - physical,
        sales_velocity=round(row.units_sold / period, 2),
    )
