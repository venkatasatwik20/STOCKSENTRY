// Mirrors backend/app/schemas.py. Keep both files in sync.

export type AlertStatus = "open" | "investigating" | "resolved";
export type Resolution = "stock_found" | "record_corrected" | "confirmed_loss" | "false_alarm";
export type Priority = "High" | "Medium" | "Low" | "None";
export type Finding =
  | "phantom_stock_out"
  | "unaccounted_stock"
  | "record_error"
  | "ledger_anomaly"
  | "replenish_shelf"
  | "low_shelf"
  | "true_stock_out"
  | "healthy";

export interface ScoreFactor {
  factor: string;
  points: number;
  max_points: number;
  detail: string;
}

export interface AlertBrief {
  id: number;
  status: AlertStatus;
  resolution: Resolution | null;
  note: string;
  updated_at: string;
}

export interface Item {
  id: number;
  run_id: number;
  product_id: string;
  product_name: string;
  category: string;
  unit_price: number;
  opening_stock: number;
  stock_received: number;
  units_sold: number;
  returns: number;
  transfers_out: number;
  adjustments: number;
  recorded_stock: number;
  shelf_count: number;
  backroom_count: number;
  period_days: number;
  scenario: string;
  expected_stock: number;
  record_gap: number;
  physical_stock: number;
  unaccounted_units: number;
  sales_velocity: number;
  value_at_risk: number;
  finding: Finding;
  finding_label: string;
  flags: string[];
  flag_labels: string[];
  score: number;
  priority: Priority;
  score_breakdown: ScoreFactor[];
  reasons: string[];
  recommended_action: string;
  /** Flagged in how many of the last `recent_window` snapshots (up to 4, including this one). */
  recent_flags: number;
  recent_window: number;
  /** Flagged in at least 3 of the last 4 snapshots. */
  recurring: boolean;
  /** Flagged now but not in the previous snapshot. */
  new_this_snapshot: boolean;
  alert: AlertBrief | null;
}

export interface Run {
  id: number;
  snapshot_date: string;
  source_filename: string;
  created_at: string;
  rows_received: number;
  rows_rejected: number;
  total_products: number;
  flagged_products: number;
  high: number;
  medium: number;
  low: number;
  phantom_suspects: number;
  discrepancy_units: number;
  value_at_risk: number;
}

export interface CountBucket {
  key: string;
  label: string;
  count: number;
}

export interface Summary {
  has_data: boolean;
  run: Run | null;
  total_products: number;
  requiring_verification: number;
  high_priority: number;
  open_high_priority: number;
  value_at_risk: number;
  recorded_total: number;
  expected_total: number;
  physical_total: number;
  findings: CountBucket[];
  priorities: CountBucket[];
  statuses: CountBucket[];
  previous_run: Run | null;
  recurring_products: number;
  new_this_snapshot: number;
}

export interface RowError {
  row: number | null;
  product_id: string | null;
  field: string | null;
  message: string;
}

export interface UploadResult {
  run: Run;
  rows_received: number;
  rows_imported: number;
  rows_rejected: number;
  errors: RowError[];
  flagged_products: number;
  high_priority: number;
}

export interface Settings {
  tolerance_units: number;
  high_threshold: number;
  medium_threshold: number;
  currency: string;
}

export interface AlertUpdate {
  status: AlertStatus;
  resolution?: Resolution | null;
  note: string;
}

/** Body for POST /api/analyse (landing-page demo; nothing is stored). */
export interface AnalyseInput {
  product_name: string;
  unit_price: number;
  opening_stock: number;
  stock_received: number;
  units_sold: number;
  returns: number;
  transfers_out: number;
  adjustments: number;
  recorded_stock: number;
  shelf_count: number;
  backroom_count: number;
  period_days: number;
}

export interface AnalyseResult {
  expected_stock: number;
  record_gap: number;
  physical_stock: number;
  unaccounted_units: number;
  sales_velocity: number;
  value_at_risk: number;
  finding: Finding;
  finding_label: string;
  flags: string[];
  flag_labels: string[];
  score: number;
  priority: Priority;
  score_breakdown: ScoreFactor[];
  reasons: string[];
  recommended_action: string;
}

export interface HistoryPoint {
  run_id: number;
  snapshot_date: string;
  recorded_stock: number;
  expected_stock: number;
  physical_stock: number;
  shelf_count: number;
  backroom_count: number;
  finding: string;
  finding_label: string;
  score: number;
  priority: Priority;
}
