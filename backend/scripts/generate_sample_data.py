"""Generate the SYNTHETIC demonstration dataset for STOCKSENTRY.

None of this is real store data. Product IDs start with "SYN-" and every
file says so in its name/scenario column.

Outputs (deterministic, same result on every run):
  backend/sample_data/week_1.csv .. week_3.csv  earlier weekly snapshots (history for the trend chart)
  backend/sample_inventory.csv                  latest snapshot with labelled test scenarios TS-01..TS-10
  backend/sample_data/invalid_inventory.csv     deliberately broken file for the validation demo

Run:  python scripts/generate_sample_data.py   (from the backend folder)
"""
import csv
import random
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
OUT_DIR = BACKEND / "sample_data"

COLUMNS = [
    "product_id", "product_name", "category", "unit_price",
    "opening_stock", "stock_received", "units_sold", "returns", "transfers_out", "adjustments",
    "recorded_stock", "shelf_count", "backroom_count", "period_days", "scenario",
]

# (id, name, category, unit price INR, typical units sold per day)
PRODUCTS = [
    ("SYN-1001", "Toned Milk 1L", "Dairy", 58, 14),
    ("SYN-1002", "Curd Cup 400g", "Dairy", 45, 6),
    ("SYN-1003", "Paneer Block 200g", "Dairy", 95, 4),
    ("SYN-1004", "Salted Butter 100g", "Dairy", 60, 3),
    ("SYN-1005", "Cheese Slices 200g", "Dairy", 145, 2),
    ("SYN-1006", "Basmati Rice 5kg", "Staples", 690, 2),
    ("SYN-1007", "Whole Wheat Atta 5kg", "Staples", 285, 4),
    ("SYN-1008", "Toor Dal 1kg", "Staples", 165, 3),
    ("SYN-1009", "Sunflower Oil 1L", "Staples", 155, 5),
    ("SYN-1010", "Iodised Salt 1kg", "Staples", 28, 4),
    ("SYN-1011", "Sugar 1kg", "Staples", 48, 5),
    ("SYN-1012", "Besan 500g", "Staples", 62, 2),
    ("SYN-1013", "Masala Tea 250g", "Beverages", 140, 3),
    ("SYN-1014", "Instant Coffee 100g", "Beverages", 310, 2),
    ("SYN-1015", "Mango Drink 1.2L", "Beverages", 75, 6),
    ("SYN-1016", "Cola 750ml", "Beverages", 40, 9),
    ("SYN-1017", "Packaged Water 1L", "Beverages", 20, 16),
    ("SYN-1018", "Glucose Biscuits 250g", "Snacks", 30, 8),
    ("SYN-1019", "Salted Chips 90g", "Snacks", 20, 11),
    ("SYN-1020", "Namkeen Mix 400g", "Snacks", 95, 4),
    ("SYN-1021", "Dark Chocolate 80g", "Snacks", 110, 3),
    ("SYN-1022", "Instant Noodles 4-pack", "Snacks", 56, 9),
    ("SYN-1023", "Oats 1kg", "Breakfast", 199, 2),
    ("SYN-1024", "Corn Flakes 475g", "Breakfast", 185, 2),
    ("SYN-1025", "Mixed Fruit Jam 500g", "Breakfast", 160, 1),
    ("SYN-1026", "Honey 250g", "Breakfast", 150, 1),
    ("SYN-1027", "Bath Soap 4-pack", "Personal care", 160, 4),
    ("SYN-1028", "Shampoo 340ml", "Personal care", 299, 2),
    ("SYN-1029", "Toothpaste 150g", "Personal care", 105, 4),
    ("SYN-1030", "Hand Wash Refill 750ml", "Personal care", 125, 2),
    ("SYN-1031", "Face Cream 50g", "Personal care", 245, 1),
    ("SYN-1032", "Detergent Powder 2kg", "Household", 260, 3),
    ("SYN-1033", "Dishwash Liquid 750ml", "Household", 150, 3),
    ("SYN-1034", "Floor Cleaner 1L", "Household", 199, 2),
    ("SYN-1035", "Garbage Bags 30-pack", "Household", 120, 2),
    ("SYN-1036", "Tissue Roll 4-pack", "Household", 180, 2),
    ("SYN-1037", "Mosquito Repellent Refill", "Household", 85, 3),
    ("SYN-1038", "Brown Bread 400g", "Bakery", 50, 10),
    ("SYN-1039", "Rusk 300g", "Bakery", 65, 3),
    ("SYN-1040", "Eggs Tray 12", "Fresh", 96, 7),
    ("SYN-1041", "Frozen Peas 500g", "Frozen", 120, 2),
    ("SYN-1042", "Ice Cream Tub 700ml", "Frozen", 240, 2),
    ("SYN-1043", "Baby Diapers M 40", "Baby care", 699, 1),
    ("SYN-1044", "Infant Cereal 300g", "Baby care", 285, 1),
]

PERIOD = 7


def balanced_row(rng: random.Random, pid, name, cat, price, velocity, opening):
    """A normal week: every transaction posted, every unit found."""
    sold = max(0, int(round(velocity * PERIOD * rng.uniform(0.8, 1.2))))
    sold = min(sold, opening + velocity * PERIOD * 2)  # cannot sell what never arrived
    target = int(velocity * PERIOD * 1.6) + 6  # par level
    received = max(0, target - (opening - sold))
    received = int(round(received / 6.0)) * 6  # cases of 6
    returns = 1 if rng.random() < 0.2 else 0
    transfers = 2 if rng.random() < 0.1 else 0
    adjustments = 1 if rng.random() < 0.08 else 0
    expected = opening + received + returns - sold - transfers - adjustments
    if expected < 0:
        received += -expected
        expected = 0
    shelf = min(expected, max(int(velocity * 2) + 2, int(expected * 0.55)))
    backroom = expected - shelf
    return {
        "product_id": pid, "product_name": name, "category": cat, "unit_price": price,
        "opening_stock": opening, "stock_received": received, "units_sold": sold,
        "returns": returns, "transfers_out": transfers, "adjustments": adjustments,
        "recorded_stock": expected, "shelf_count": shelf, "backroom_count": backroom,
        "period_days": PERIOD, "scenario": "Normal",
    }


def apply_issue(row: dict, kind: str, rng: random.Random) -> dict:
    """Overwrite counts so a specific, arithmetically consistent issue appears."""
    r = dict(row)
    expected = (r["opening_stock"] + r["stock_received"] + r["returns"]
                - r["units_sold"] - r["transfers_out"] - r["adjustments"])
    if kind == "phantom":  # record = ledger, but nothing can be found
        r["recorded_stock"] = expected
        r["shelf_count"] = 0
        r["backroom_count"] = 0
    elif kind == "replenish":  # everything is in the backroom
        r["recorded_stock"] = expected
        r["shelf_count"] = 0
        r["backroom_count"] = expected
    elif kind == "shrink":  # some units missing
        missing = max(2, int(expected * rng.uniform(0.3, 0.5)))
        physical = max(expected - missing, 1)
        r["recorded_stock"] = expected
        r["shelf_count"] = max(1, int(physical * 0.6))
        r["backroom_count"] = physical - r["shelf_count"]
    elif kind == "record_error":  # unposted sales inflate the record
        r["recorded_stock"] = expected + max(3, int(expected * 0.4))
    return r


def week_rows(rng, openings, issues: dict[str, str]):
    rows = []
    for pid, name, cat, price, vel in PRODUCTS:
        row = balanced_row(rng, pid, name, cat, price, vel, openings[pid])
        if pid in issues:
            row = apply_issue(row, issues[pid], rng)
            row["scenario"] = f"Synthetic issue: {issues[pid]}"
        rows.append(row)
    return rows


def latest_week(rng, openings):
    """The demo snapshot: normal rows plus ten clearly labelled test scenarios."""
    rows = week_rows(rng, openings, {})
    by_id = {r["product_id"]: r for r in rows}

    def setrow(pid, scenario, **values):
        r = by_id[pid]
        r.update(values)
        r["scenario"] = scenario
        # Keep week-to-week continuity: opening must equal last week's record.
        # Shift the difference into receipts (or sales) so the ledger total is unchanged.
        delta = openings[pid] - r["opening_stock"]
        r["opening_stock"] = openings[pid]
        r["stock_received"] -= delta
        if r["stock_received"] < 0:
            r["units_sold"] += -r["stock_received"]
            r["stock_received"] = 0

    # TS-01 normal availability (counts left exactly as generated, balanced)
    by_id["SYN-1010"]["scenario"] = "TS-01 Normal availability"
    # TS-02 phantom stock-out: record says 18, nothing on shelf or in backroom
    setrow("SYN-1013", "TS-02 Phantom stock-out (empty shelf, record positive)",
           opening_stock=12, stock_received=24, units_sold=18, returns=0, transfers_out=0,
           adjustments=0, recorded_stock=18, shelf_count=0, backroom_count=0)
    # TS-03 backroom stock available but shelf empty
    setrow("SYN-1009", "TS-03 Shelf empty, stock in backroom",
           opening_stock=20, stock_received=36, units_sold=32, returns=0, transfers_out=0,
           adjustments=0, recorded_stock=24, shelf_count=0, backroom_count=24)
    # TS-04 record error: two sales batches never posted, count matches ledger
    setrow("SYN-1028", "TS-04 Record error (count matches ledger, record too high)",
           opening_stock=16, stock_received=12, units_sold=14, returns=1, transfers_out=0,
           adjustments=0, recorded_stock=21, shelf_count=9, backroom_count=6)
    # TS-05 unaccounted stock (shrinkage)
    setrow("SYN-1021", "TS-05 Unaccounted stock (count below record and ledger)",
           opening_stock=20, stock_received=24, units_sold=22, returns=0, transfers_out=0,
           adjustments=0, recorded_stock=22, shelf_count=6, backroom_count=4)
    # TS-06 genuine zero inventory
    setrow("SYN-1025", "TS-06 Genuine stock-out (all zero)",
           opening_stock=4, stock_received=0, units_sold=4, returns=0, transfers_out=0,
           adjustments=0, recorded_stock=0, shelf_count=0, backroom_count=0)
    # TS-07 low shelf cover on a fast seller
    setrow("SYN-1017", "TS-07 Low shelf cover, fast seller",
           opening_stock=60, stock_received=96, units_sold=112, returns=0, transfers_out=0,
           adjustments=0, recorded_stock=44, shelf_count=8, backroom_count=36)
    # TS-08 ledger anomaly: a receipt was never posted, so sales exceed stock
    setrow("SYN-1035", "TS-08 Ledger anomaly (receipt not posted)",
           opening_stock=6, stock_received=0, units_sold=14, returns=0, transfers_out=0,
           adjustments=0, recorded_stock=16, shelf_count=10, backroom_count=6)
    # TS-09 phantom caused by an unposted transfer (ledger says zero)
    setrow("SYN-1042", "TS-09 Phantom from unposted transfer (ledger expects zero)",
           opening_stock=14, stock_received=6, units_sold=8, returns=0, transfers_out=12,
           adjustments=0, recorded_stock=12, shelf_count=0, backroom_count=0)
    # TS-10 high-velocity, high-value phantom: should rank first
    setrow("SYN-1001", "TS-10 High-priority phantom (fast seller)",
           opening_stock=70, stock_received=120, units_sold=98, returns=2, transfers_out=0,
           adjustments=4, recorded_stock=90, shelf_count=0, backroom_count=0)

    # A few extra synthetic issues so the dashboard has a realistic spread.
    extra = {"SYN-1019": "phantom", "SYN-1038": "replenish", "SYN-1032": "shrink",
             "SYN-1006": "record_error", "SYN-1040": "replenish", "SYN-1022": "shrink"}
    for pid, kind in extra.items():
        by_id[pid].update(apply_issue(by_id[pid], kind, rng))
        by_id[pid]["scenario"] = f"Synthetic issue: {kind}"
    return rows


def write(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def write_invalid(path: Path):
    """Broken on purpose: shows every validation message the importer can raise."""
    rows = [
        ["SYN-9001", "Valid Row Example", "Test", "50", "10", "6", "8", "0", "0", "0", "8", "5", "3", "7", "valid"],
        ["", "Missing Product ID", "Test", "50", "10", "6", "8", "0", "0", "0", "8", "5", "3", "7", "missing id"],
        ["SYN-9003", "Text In Number Field", "Test", "50", "ten", "6", "8", "0", "0", "0", "8", "5", "3", "7", "bad number"],
        ["SYN-9004", "Negative Shelf Count", "Test", "50", "10", "6", "8", "0", "0", "0", "8", "-5", "3", "7", "negative"],
        ["SYN-9005", "Missing Recorded Stock", "Test", "50", "10", "6", "8", "0", "0", "0", "", "5", "3", "7", "missing value"],
        ["SYN-9006", "Duplicate A", "Test", "50", "10", "6", "8", "0", "0", "0", "8", "5", "3", "7", "duplicate"],
        ["SYN-9006", "Duplicate B", "Test", "50", "10", "6", "8", "0", "0", "0", "8", "4", "4", "7", "duplicate"],
        ["SYN-9008", "Fractional Units", "Test", "50", "10.5", "6", "8", "0", "0", "0", "8", "5", "3", "7", "fraction"],
    ]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(COLUMNS)
        writer.writerows(rows)


def main():
    rng = random.Random(2026)
    openings = {pid: int(vel * PERIOD * 1.5) + 6 for pid, _, _, _, vel in PRODUCTS}
    history_issues = [
        {"SYN-1019": "replenish", "SYN-1032": "shrink", "SYN-1013": "record_error"},
        {"SYN-1019": "phantom", "SYN-1032": "shrink", "SYN-1038": "replenish",
         "SYN-1006": "record_error", "SYN-1040": "replenish"},
        {"SYN-1019": "phantom", "SYN-1032": "shrink", "SYN-1022": "shrink",
         "SYN-1001": "replenish", "SYN-1028": "record_error", "SYN-1042": "phantom", "SYN-1009": "replenish"},
    ]
    for week, issues in enumerate(history_issues, start=1):
        rows = week_rows(rng, openings, issues)
        write(OUT_DIR / f"week_{week}.csv", rows)
        openings = {r["product_id"]: r["recorded_stock"] for r in rows}  # system rolls the record forward

    write(BACKEND / "sample_inventory.csv", latest_week(rng, openings))
    write_invalid(OUT_DIR / "invalid_inventory.csv")
    print("Synthetic sample data written to", BACKEND)


if __name__ == "__main__":
    main()
