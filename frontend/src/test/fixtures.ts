import type { Item } from "../types";

let nextId = 1;
export function makeItem(over: Partial<Item> = {}): Item {
  const id = nextId++;
  return {
    id,
    run_id: 1,
    product_id: `T-${id}`,
    product_name: `Item ${id}`,
    category: "Test",
    unit_price: 10,
    opening_stock: 10,
    stock_received: 0,
    units_sold: 0,
    returns: 0,
    transfers_out: 0,
    adjustments: 0,
    recorded_stock: 10,
    shelf_count: 6,
    backroom_count: 4,
    period_days: 7,
    scenario: "",
    expected_stock: 10,
    record_gap: 0,
    physical_stock: 10,
    unaccounted_units: 0,
    sales_velocity: 0,
    value_at_risk: 0,
    finding: "healthy",
    finding_label: "No discrepancy",
    flags: [],
    flag_labels: [],
    score: 0,
    priority: "None",
    score_breakdown: [],
    reasons: [],
    recommended_action: "No action needed.",
    alert: null,
    ...over,
  };
}
