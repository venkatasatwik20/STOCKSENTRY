"""Explainable phantom stock-out detection and priority scoring.

Every product is put into exactly one *finding* (the main thing a manager
needs to know) and may carry several *flags* (supporting observations).

The engine never claims stock is missing just because the shelf is empty:

* shelf empty, backroom has stock      -> replenish, not a phantom
* shelf and backroom empty, record > 0 -> SUSPECTED phantom stock-out
* physical count matches the ledger    -> the system record is wrong (record error)
* everything agrees at zero            -> genuine stock-out, reorder

All findings are *possible* discrepancies until a person verifies them. The
alert workflow (open -> investigating -> resolved with an outcome) is where a
discrepancy becomes "confirmed".

The priority score (0-100) is a transparent sum of five capped factors. It is
a ranking aid for deciding what to count first, not a probability.
"""
from dataclasses import dataclass, field

from app.reconciliation import InventoryInput, Reconciliation, reconcile

# ---------------------------------------------------------------------------
# Labels shown in the UI and reports
# ---------------------------------------------------------------------------
FINDING_LABELS: dict[str, str] = {
    "phantom_stock_out": "Suspected phantom stock-out",
    "unaccounted_stock": "Unaccounted stock",
    "record_error": "Record error",
    "ledger_anomaly": "Ledger anomaly",
    "replenish_shelf": "Replenish from backroom",
    "low_shelf": "Low shelf cover",
    "true_stock_out": "Genuine stock-out",
    "healthy": "No discrepancy",
}

FLAG_LABELS: dict[str, str] = {
    "SHELF_EMPTY_RECORD_POSITIVE": "Shelf empty while system shows stock",
    "NOTHING_FOUND": "No units found on shelf or in backroom",
    "BACKROOM_AVAILABLE": "Backroom stock available for the shelf",
    "LOW_SHELF_COVER": "Less than one day of sales on the shelf",
    "PHYSICAL_SHORTFALL": "Counted stock is below the system record",
    "PHYSICAL_SURPLUS": "Counted stock is above the system record",
    "RECORD_MISMATCH": "System record differs from the transaction ledger",
    "NEGATIVE_EXPECTED": "Transactions remove more units than were available",
    "ZERO_STOCK": "Record and count both at zero",
}

# Maximum points for each factor. They add up to 100.
MAX_AVAILABILITY = 35
MAX_NOTHING_FOUND = 15
MAX_MAGNITUDE = 25
MAX_VELOCITY = 15
MAX_VALUE = 10

# Reference points used to scale factors (documented in the README).
VELOCITY_FOR_FULL_POINTS = 10.0  # units sold per day
VALUE_FOR_FULL_POINTS = 5000.0  # currency units of stock on record but not found


@dataclass(frozen=True)
class DetectionSettings:
    tolerance_units: int = 0
    high_threshold: int = 70
    medium_threshold: int = 40


@dataclass
class ScoreFactor:
    factor: str
    points: int
    max_points: int
    detail: str


@dataclass
class Analysis:
    reconciliation: Reconciliation
    finding: str
    finding_label: str
    flags: list[str] = field(default_factory=list)
    score: int = 0
    priority: str = "None"
    breakdown: list[ScoreFactor] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    recommended_action: str = ""
    unaccounted_units: int = 0
    value_at_risk: float = 0.0

    @property
    def needs_alert(self) -> bool:
        return self.score > 0


def priority_for(score: int, settings: DetectionSettings) -> str:
    if score <= 0:
        return "None"
    if score >= settings.high_threshold:
        return "High"
    if score >= settings.medium_threshold:
        return "Medium"
    return "Low"


def _units(n: int) -> str:
    return f"{n} unit" if abs(n) == 1 else f"{n} units"


# ---------------------------------------------------------------------------
# Step 1: classify
# ---------------------------------------------------------------------------
def classify(row: InventoryInput, rec: Reconciliation, tol: int) -> tuple[str, list[str]]:
    """Return (finding, flags). Order of checks = order of severity."""
    flags: list[str] = []
    R, E, P = row.recorded_stock, rec.expected_stock, rec.physical_stock
    S, B = row.shelf_count, row.backroom_count

    if S == 0 and R > 0:
        flags.append("SHELF_EMPTY_RECORD_POSITIVE")
    if S == 0 and B == 0 and R > 0:
        flags.append("NOTHING_FOUND")
    if S == 0 and B > 0:
        flags.append("BACKROOM_AVAILABLE")
    if S > 0 and B > 0 and rec.sales_velocity > 0 and S < rec.sales_velocity:
        flags.append("LOW_SHELF_COVER")
    if R - P > tol:
        flags.append("PHYSICAL_SHORTFALL")
    if P - R > tol:
        flags.append("PHYSICAL_SURPLUS")
    if abs(rec.record_gap) > tol:
        flags.append("RECORD_MISMATCH")
    if E < 0:
        flags.append("NEGATIVE_EXPECTED")
    if R == 0 and P == 0:
        flags.append("ZERO_STOCK")

    physical_matches_ledger = abs(E - P) <= tol and E >= 0

    if "NOTHING_FOUND" in flags:
        finding = "phantom_stock_out"
    elif R == 0 and P == 0:
        finding = "true_stock_out"
    elif "PHYSICAL_SHORTFALL" in flags or "PHYSICAL_SURPLUS" in flags:
        if physical_matches_ledger:
            finding = "record_error"
        elif "PHYSICAL_SHORTFALL" in flags:
            finding = "unaccounted_stock"
        else:
            finding = "ledger_anomaly"
    elif "RECORD_MISMATCH" in flags or "NEGATIVE_EXPECTED" in flags:
        finding = "ledger_anomaly"
    elif "BACKROOM_AVAILABLE" in flags:
        finding = "replenish_shelf"
    elif "LOW_SHELF_COVER" in flags:
        finding = "low_shelf"
    else:
        finding = "healthy"
    return finding, flags


# ---------------------------------------------------------------------------
# Step 2: score
# ---------------------------------------------------------------------------
def score(
    row: InventoryInput, rec: Reconciliation, finding: str, flags: list[str], tol: int
) -> tuple[int, list[ScoreFactor], int, float]:
    """Return (score, breakdown, unaccounted_units, value_at_risk)."""
    R, E, P = row.recorded_stock, rec.expected_stock, rec.physical_stock

    # Units the system believes exist but nobody could find.
    unaccounted = max(R - P, 0) if R - P > tol else 0
    value_at_risk = round(unaccounted * max(row.unit_price, 0.0), 2)

    breakdown: list[ScoreFactor] = []

    # A. Availability: is the customer-facing shelf failing while the system says "in stock"?
    if "SHELF_EMPTY_RECORD_POSITIVE" in flags:
        a, a_detail = MAX_AVAILABILITY, f"Shelf is empty but the system records {_units(R)}."
    elif "LOW_SHELF_COVER" in flags:
        a, a_detail = 15, (
            f"Shelf holds {_units(row.shelf_count)}, less than one day of sales "
            f"({rec.sales_velocity:g}/day)."
        )
    else:
        a, a_detail = 0, "Shelf has stock."
    breakdown.append(ScoreFactor("Shelf availability", a, MAX_AVAILABILITY, a_detail))

    # B. Nothing found anywhere in the store.
    if "NOTHING_FOUND" in flags:
        b, b_detail = MAX_NOTHING_FOUND, "No units were counted in the backroom either."
    else:
        b, b_detail = 0, "Some stock was located on the shelf or in the backroom."
    breakdown.append(ScoreFactor("Stock not located", b, MAX_NOTHING_FOUND, b_detail))

    # C. Magnitude of the largest disagreement between record, ledger and count.
    gap = max(abs(R - P), abs(R - E))
    if gap <= tol:
        gap = 0
    base = max(R, E, P, 1)
    c = round(MAX_MAGNITUDE * min(gap / base, 1.0))
    c_detail = (
        f"Largest gap is {_units(gap)} against a base of {_units(base)}."
        if gap
        else "Record, transactions and count agree."
    )
    breakdown.append(ScoreFactor("Discrepancy size", c, MAX_MAGNITUDE, c_detail))

    has_issue = (a + b + c) > 0

    # D. Sales velocity: a fast seller loses more sales per day of delay.
    v = rec.sales_velocity
    d = round(MAX_VELOCITY * min(v / VELOCITY_FOR_FULL_POINTS, 1.0)) if has_issue else 0
    d_detail = f"Sells about {v:g} units/day." if has_issue else "Not scored: no discrepancy."
    breakdown.append(ScoreFactor("Sales velocity", d, MAX_VELOCITY, d_detail))

    # E. Value of stock on record that could not be located (estimate).
    e = round(MAX_VALUE * min(value_at_risk / VALUE_FOR_FULL_POINTS, 1.0)) if has_issue else 0
    e_detail = (
        f"Estimated {value_at_risk:,.2f} of stock on record not located."
        if value_at_risk > 0
        else "No unlocated stock value."
    )
    breakdown.append(ScoreFactor("Value at risk", e, MAX_VALUE, e_detail))

    total = min(100, a + b + c + d + e)
    if finding == "healthy":
        total = 0
    return total, breakdown, unaccounted, value_at_risk


# ---------------------------------------------------------------------------
# Step 3: explain and recommend
# ---------------------------------------------------------------------------
def explain(row: InventoryInput, rec: Reconciliation, finding: str, flags: list[str]) -> list[str]:
    R, E, P = row.recorded_stock, rec.expected_stock, rec.physical_stock
    reasons = [
        f"Transactions imply {_units(E)} should be in store "
        f"({row.opening_stock} opening + {row.stock_received} received + {row.returns} returns "
        f"- {row.units_sold} sold - {row.transfers_out} transferred - {row.adjustments} adjusted).",
        f"The system records {_units(R)}; staff counted {_units(P)} "
        f"({row.shelf_count} shelf, {row.backroom_count} backroom).",
    ]
    if finding == "phantom_stock_out":
        reasons.append(
            "Customers cannot buy this item, yet the system reports it as available, so "
            "automatic replenishment will not trigger."
        )
        if abs(E - P) == 0:
            reasons.append(
                "The ledger also says none should remain, which points to a record error "
                "rather than physical loss."
            )
    elif finding == "unaccounted_stock":
        reasons.append(
            f"{_units(R - P)} on record could not be located and the ledger does not explain the gap."
        )
    elif finding == "record_error":
        reasons.append(
            "The physical count matches the transaction ledger, so the stock is not lost: "
            "the system record is wrong."
        )
    elif finding == "ledger_anomaly":
        if "NEGATIVE_EXPECTED" in flags:
            reasons.append(
                "More units left the store than arrived, which suggests a missing receipt or return."
            )
        else:
            reasons.append(
                "The count agrees with the system record, but the transactions do not add up "
                "to it, which suggests a missing or duplicated transaction."
            )
    elif finding == "replenish_shelf":
        reasons.append(
            f"The shelf is empty but {_units(row.backroom_count)} are in the backroom: "
            "a replenishment gap, not missing stock."
        )
    elif finding == "low_shelf":
        reasons.append("The shelf will likely run out before the next routine fill.")
    elif finding == "true_stock_out":
        reasons.append("Record and count agree at zero: a genuine stock-out, not a phantom.")
    else:
        reasons.append("Record, transactions and count agree within tolerance.")
    return reasons


def recommend(row: InventoryInput, rec: Reconciliation, finding: str, flags: list[str]) -> str:
    R, E, P = row.recorded_stock, rec.expected_stock, rec.physical_stock
    if finding == "phantom_stock_out":
        action = (
            "Count every location (shelf, backroom, receiving, returns area). If nothing is found, "
            f"set the system record from {R} to 0 so replenishment triggers, then raise a reorder."
        )
        if E == 0:
            action += " Check for an unposted sale or transfer."
        return action
    if finding == "unaccounted_stock":
        action = (
            f"Recount shelf and backroom, check for misplaced or damaged units, and write off the "
            f"{_units(R - P)} that remain unaccounted."
        )
        if "BACKROOM_AVAILABLE" in flags:
            action = f"Move {_units(row.backroom_count)} from backroom to shelf now. " + action
        return action
    if finding == "record_error":
        action = (
            f"Correct the system record from {R} to {P}; the count matches the ledger. "
            "Look for a duplicated or unposted transaction."
        )
        if "BACKROOM_AVAILABLE" in flags:
            action += f" Move {_units(row.backroom_count)} from backroom to shelf."
        return action
    if finding == "ledger_anomaly":
        return (
            f"Review receipts, returns and transfers for this item: the ledger expects {E} "
            f"but the record and count show {R} and {P}."
        )
    if finding == "replenish_shelf":
        return f"Move stock from the backroom to the shelf ({_units(row.backroom_count)} available)."
    if finding == "low_shelf":
        return f"Top up the shelf from the backroom ({_units(row.backroom_count)} available)."
    if finding == "true_stock_out":
        return "Raise a reorder. No record correction is needed."
    return "No action needed."


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def analyse(row: InventoryInput, settings: DetectionSettings | None = None) -> Analysis:
    settings = settings or DetectionSettings()
    tol = max(settings.tolerance_units, 0)
    rec = reconcile(row)
    finding, flags = classify(row, rec, tol)
    total, breakdown, unaccounted, value = score(row, rec, finding, flags, tol)
    return Analysis(
        reconciliation=rec,
        finding=finding,
        finding_label=FINDING_LABELS[finding],
        flags=flags,
        score=total,
        priority=priority_for(total, settings),
        breakdown=breakdown,
        reasons=explain(row, rec, finding, flags),
        recommended_action=recommend(row, rec, finding, flags),
        unaccounted_units=unaccounted,
        value_at_risk=value,
    )
