"""CSV parsing and validation.

Forgiving about harmless formatting (header case, spaces, a UTF-8 BOM,
thousands separators, "12.0"), strict about anything that would corrupt an
inventory calculation (missing values, negative counts, non-numbers,
duplicate product IDs). Rejected rows are reported back, never silently
dropped.
"""
import io
import re
from dataclasses import dataclass, field

import pandas as pd

from app.reconciliation import InventoryInput

MAX_FILE_BYTES = 2 * 1024 * 1024  # 2 MB is plenty for a store snapshot
MAX_ROWS = 5000
# Upper bound for any single quantity. Keeps values well inside SQLite's 64-bit
# integer range (larger numbers used to pass validation and then fail on save).
MAX_QUANTITY = 10_000_000
MAX_PRICE = 10_000_000.0
# Text limits match the database columns. Longer values are rejected, not cut.
TEXT_LIMITS = {"product_id": 64, "product_name": 255, "category": 100, "scenario": 255}
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

REQUIRED_COLUMNS = [
    "product_id",
    "product_name",
    "opening_stock",
    "stock_received",
    "units_sold",
    "returns",
    "transfers_out",
    "recorded_stock",
    "shelf_count",
    "backroom_count",
]
OPTIONAL_COLUMNS = ["category", "unit_price", "adjustments", "period_days", "scenario"]

# Count columns that may never be negative.
NON_NEGATIVE_INT_COLUMNS = [c for c in REQUIRED_COLUMNS if c not in ("product_id", "product_name")]

# Header aliases accepted on import (after normalisation to snake_case).
HEADER_ALIASES = {
    "sku": "product_id",
    "id": "product_id",
    "productid": "product_id",
    "name": "product_name",
    "product": "product_name",
    "opening": "opening_stock",
    "received": "stock_received",
    "receipts": "stock_received",
    "sold": "units_sold",
    "sales": "units_sold",
    "valid_returns": "returns",
    "transfers": "transfers_out",
    "recorded": "recorded_stock",
    "system_stock": "recorded_stock",
    "shelf": "shelf_count",
    "shelf_stock": "shelf_count",
    "backroom": "backroom_count",
    "backroom_stock": "backroom_count",
    "recorded_adjustments": "adjustments",
    "price": "unit_price",
}


class CsvFormatError(ValueError):
    """The file as a whole cannot be used (wrong type, missing columns...)."""


@dataclass
class RowIssue:
    row: int | None  # 1-based data row number as seen in a spreadsheet (header = row 1)
    product_id: str | None
    field: str | None
    message: str


@dataclass
class ParseResult:
    rows: list[InventoryInput] = field(default_factory=list)
    errors: list[RowIssue] = field(default_factory=list)
    rows_received: int = 0


def normalise_header(name: str) -> str:
    key = re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")
    return HEADER_ALIASES.get(key, key)


class TooLargeError(ValueError):
    pass


def _parse_int(raw: str) -> int:
    cleaned = raw.replace(",", "").replace(" ", "")
    value = float(cleaned)  # raises ValueError for text
    if not value.is_integer():  # also False for inf and nan
        raise ValueError("not a whole number")
    if abs(value) > MAX_QUANTITY:
        raise TooLargeError
    return int(value)


def _parse_float(raw: str) -> float:
    return float(raw.replace(",", "").replace(" ", ""))


def decode(content: bytes) -> str:
    # Excel's "Unicode Text" export is UTF-16 with a byte-order mark.
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return content.decode("utf-16")
        except UnicodeDecodeError:
            raise CsvFormatError("The file is not readable text. Save it as a UTF-8 CSV and try again.")
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise CsvFormatError("The file is not readable text. Save it as a UTF-8 CSV and try again.")


def parse_inventory_csv(content: bytes) -> ParseResult:
    if not content or not content.strip():
        raise CsvFormatError("The file is empty.")
    if len(content) > MAX_FILE_BYTES:
        raise CsvFormatError("The file is larger than 2 MB. Split it into smaller snapshots.")

    # A real CSV never contains NUL bytes outside UTF-16 (handled in decode()).
    if b"\x00" in content and not content.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise CsvFormatError("The file is not a text CSV. Save it as a UTF-8 CSV and try again.")
    text = decode(content)
    first_line = text.lstrip().split("\n", 1)[0]
    # Many European/Indian Excel locales save "CSV" with semicolons; some tools use tabs.
    delimiter = max((",", ";", "\t"), key=first_line.count)
    try:
        df = pd.read_csv(io.StringIO(text), sep=delimiter, dtype=str, keep_default_na=False, skip_blank_lines=True)
    except (pd.errors.ParserError, pd.errors.EmptyDataError):
        raise CsvFormatError("The file could not be read as a CSV. Check that values are comma-separated.")

    df.columns = [normalise_header(c) for c in df.columns]
    if len(set(df.columns)) != len(df.columns):
        raise CsvFormatError("Two columns map to the same field. Remove the duplicate column.")

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise CsvFormatError("Missing required column(s): " + ", ".join(missing) + ".")
    if len(df) > MAX_ROWS:
        raise CsvFormatError(f"The file has more than {MAX_ROWS} rows.")

    result = ParseResult()
    candidates: list[tuple[int, InventoryInput]] = []

    for index, raw in df.iterrows():
        row_no = int(index) + 2  # +1 for header, +1 for 1-based numbering
        values = {k: str(v).strip() for k, v in raw.items()}
        if not any(values.values()):
            continue  # fully blank line: harmless, skip
        result.rows_received += 1
        pid = values.get("product_id") or None
        row_errors: list[RowIssue] = []

        for col in ("product_id", "product_name"):
            if not values.get(col):
                row_errors.append(RowIssue(row_no, pid, col, f"{col} is missing."))

        for col, max_len in TEXT_LIMITS.items():
            value = values.get(col, "")
            if len(value) > max_len:
                row_errors.append(RowIssue(row_no, (pid or "")[:64] or None, col, f"{col} is longer than {max_len} characters."))
            elif CONTROL_CHARS.search(value):
                row_errors.append(RowIssue(row_no, None, col, f"{col} contains control characters."))
        if pid and (len(pid) > TEXT_LIMITS["product_id"] or CONTROL_CHARS.search(pid)):
            pid = None  # never echo an invalid ID back

        ints: dict[str, int] = {}
        for col in NON_NEGATIVE_INT_COLUMNS:
            raw_value = values.get(col, "")
            if raw_value == "":
                row_errors.append(RowIssue(row_no, pid, col, f"{col} is missing."))
                continue
            try:
                number = _parse_int(raw_value)
            except TooLargeError:
                row_errors.append(RowIssue(row_no, pid, col, f"{col} is too large (maximum {MAX_QUANTITY:,})."))
                continue
            except ValueError:
                row_errors.append(RowIssue(row_no, pid, col, f"{col} must be a whole number, got '{raw_value[:30]}'."))
                continue
            if number < 0:
                row_errors.append(RowIssue(row_no, pid, col, f"{col} cannot be negative ({number})."))
                continue
            ints[col] = number

        adjustments = 0
        if values.get("adjustments"):
            try:
                adjustments = _parse_int(values["adjustments"])
            except TooLargeError:
                row_errors.append(RowIssue(row_no, pid, "adjustments", f"adjustments is too large (maximum {MAX_QUANTITY:,})."))
            except ValueError:
                row_errors.append(RowIssue(row_no, pid, "adjustments", "adjustments must be a whole number."))

        unit_price = 0.0
        if values.get("unit_price"):
            try:
                unit_price = _parse_float(values["unit_price"])
                if not (0 <= unit_price <= MAX_PRICE):  # also rejects nan and inf
                    raise ValueError
            except ValueError:
                row_errors.append(RowIssue(row_no, pid, "unit_price", f"unit_price must be a number from 0 to {MAX_PRICE:,.0f}."))

        period_days = 7
        if values.get("period_days"):
            try:
                period_days = _parse_int(values["period_days"])
                if not (1 <= period_days <= 366):
                    raise ValueError
            except ValueError:
                row_errors.append(RowIssue(row_no, pid, "period_days", "period_days must be a whole number from 1 to 366."))

        if row_errors:
            result.errors.extend(row_errors)
            continue

        candidates.append(
            (
                row_no,
                InventoryInput(
                    product_id=values["product_id"],
                    product_name=values["product_name"],
                    category=values.get("category") or "Uncategorised",
                    unit_price=unit_price,
                    adjustments=adjustments,
                    period_days=period_days,
                    scenario=values.get("scenario") or "",
                    **ints,
                ),
            )
        )

    # Duplicate product IDs: we cannot know which row is correct, so reject all copies.
    seen: dict[str, list[int]] = {}
    for row_no, item in candidates:
        seen.setdefault(item.product_id.upper(), []).append(row_no)
    for row_no, item in candidates:
        rows_for_id = seen[item.product_id.upper()]
        if len(rows_for_id) > 1:
            others = ", ".join(str(r) for r in rows_for_id)
            result.errors.append(
                RowIssue(row_no, item.product_id, "product_id",
                         f"Duplicate product_id (rows {others}). Keep one row per product.")
            )
        else:
            result.rows.append(item)

    result.errors.sort(key=lambda e: (e.row or 0))
    return result
