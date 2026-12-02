// The STOCKSENTRY stock bar: where the units the system believes in actually are.
//
//   [ shelf ][ backroom ][- - not located - -]      | = what transactions say
//
// Solid = counted on the shelf, tinted = counted in the backroom, dashed red
// outline = on record but nobody could find it (the "phantom" part).
import type { Item } from "../types";

interface Props {
  item: Pick<Item, "recorded_stock" | "expected_stock" | "shelf_count" | "backroom_count" | "physical_stock">;
  /** Shared scale so bars in one table are comparable. */
  scaleMax?: number;
  size?: "sm" | "lg";
}

export function StockBar({ item, scaleMax, size = "sm" }: Props) {
  const { recorded_stock: R, expected_stock: E, shelf_count: S, backroom_count: B, physical_stock: P } = item;
  const max = Math.max(scaleMax ?? 0, R, E, P, 1);
  const pct = (n: number) => `${(Math.max(n, 0) / max) * 100}%`;
  const missing = Math.max(R - P, 0);
  const h = size === "lg" ? "h-5" : "h-2.5";
  const label =
    `Recorded ${R}, counted ${P} (${S} shelf, ${B} backroom)` +
    (missing ? `, ${missing} not located` : "") +
    `, transactions expect ${E}.`;

  return (
    <div className={`relative w-full ${h}`} role="img" aria-label={label}>
      <div className="absolute inset-0 rounded-sm bg-paper" />
      <div className="absolute inset-y-0 left-0 flex" style={{ width: pct(Math.max(P, R)) }}>
        {S > 0 && <div className="h-full bg-forest" style={{ width: `${(S / Math.max(P, R)) * 100}%` }} />}
        {B > 0 && (
          <div
            className="h-full border-y border-r border-forest/60 bg-forest-tint"
            style={{ width: `${(B / Math.max(P, R)) * 100}%` }}
          />
        )}
        {missing > 0 && (
          <div
            className="h-full border border-dashed border-critical bg-critical-tint/60"
            style={{ width: `${(missing / Math.max(P, R)) * 100}%` }}
          />
        )}
      </div>
      {E >= 0 && (
        <div
          aria-hidden
          className={`absolute w-0.5 bg-ink ${size === "lg" ? "-inset-y-1.5" : "-inset-y-1"}`}
          style={{ left: `calc(${pct(E)} - 1px)` }}
        />
      )}
    </div>
  );
}

export function StockBarLegend() {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-ink-soft">
      <li className="flex items-center gap-1.5">
        <span aria-hidden className="h-3 w-3 rounded-sm bg-forest" /> Shelf
      </li>
      <li className="flex items-center gap-1.5">
        <span aria-hidden className="h-3 w-3 rounded-sm border border-forest/60 bg-forest-tint" /> Backroom
      </li>
      <li className="flex items-center gap-1.5">
        <span aria-hidden className="h-3 w-3 rounded-sm border border-dashed border-critical bg-critical-tint" /> On
        record, not located
      </li>
      <li className="flex items-center gap-1.5">
        <span aria-hidden className="h-3.5 w-0.5 bg-ink" /> Expected from transactions
      </li>
    </ul>
  );
}
