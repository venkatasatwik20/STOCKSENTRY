import type { AlertStatus, Finding, Priority, Resolution } from "../types";

export const FINDING_ORDER: Finding[] = [
  "phantom_stock_out",
  "unaccounted_stock",
  "record_error",
  "ledger_anomaly",
  "replenish_shelf",
  "low_shelf",
  "true_stock_out",
  "healthy",
];

export const FINDING_LABELS: Record<Finding, string> = {
  phantom_stock_out: "Suspected phantom stock-out",
  unaccounted_stock: "Unaccounted stock",
  record_error: "Record error",
  ledger_anomaly: "Ledger anomaly",
  replenish_shelf: "Replenish from backroom",
  low_shelf: "Low shelf cover",
  true_stock_out: "Genuine stock-out",
  healthy: "No discrepancy",
};

/** One-line meaning of each finding, shown in legends and filters. */
export const FINDING_HELP: Record<Finding, string> = {
  phantom_stock_out: "System shows stock, none found on shelf or in backroom",
  unaccounted_stock: "Fewer units counted than the record, not explained by transactions",
  record_error: "Count matches transactions; the system record is wrong",
  ledger_anomaly: "Transactions do not add up to the record and count",
  replenish_shelf: "Shelf empty, stock waiting in the backroom",
  low_shelf: "Less than a day of sales on the shelf",
  true_stock_out: "Record and count agree at zero; reorder",
  healthy: "Record, transactions and count agree",
};

// Findings are coloured by what kind of action they need (status colours),
// and are always shown next to their text label, never by colour alone.
//   critical: stock may be physically missing    warning: records disagree
//   action:   stock exists, move it               neutral / healthy
export const FINDING_COLORS: Record<Finding, string> = {
  phantom_stock_out: "#A94740",
  unaccounted_stock: "#A94740",
  record_error: "#9A5F0E",
  ledger_anomaly: "#9A5F0E",
  replenish_shelf: "#35607F",
  low_shelf: "#35607F",
  true_stock_out: "#6E7872",
  healthy: "#28634E",
};

// Priority is ordinal, so it uses one warm ramp, darkest = most urgent.
// Values checked with the dataviz palette validator (adjacent CVD dE >= 16).
export const PRIORITY_COLORS: Record<Exclude<Priority, "None">, string> = {
  High: "#8E2F25",
  Medium: "#C9703F",
  Low: "#E3B57A",
};

export const STATUS_LABELS: Record<AlertStatus, string> = {
  open: "Open",
  investigating: "Under investigation",
  resolved: "Resolved",
};

export const RESOLUTION_LABELS: Record<Resolution, string> = {
  stock_found: "Stock found in store",
  record_corrected: "System record corrected",
  confirmed_loss: "Loss confirmed and written off",
  false_alarm: "No discrepancy on recount",
};

export const RESOLUTION_HELP: Record<Resolution, string> = {
  stock_found: "Units were misplaced and are now on the shelf",
  record_corrected: "The count was right; the record has been fixed",
  confirmed_loss: "Units are physically missing (note required)",
  false_alarm: "A recount matched the system record",
};
