// The same product across recent snapshots: system record vs physical count.
// A gap that appears once may be a miscount; a gap that persists is a real problem.
import { useEffect, useState } from "react";
import { api, ApiError } from "../services/api";
import type { HistoryPoint, Item } from "../types";
import { formatNumber, formatShortDate } from "../utils/format";

const W = 360;
const H = 150;
const PAD = { top: 12, right: 14, bottom: 26, left: 34 };

export function ProductHistory({ item }: { item: Item }) {
  const [points, setPoints] = useState<HistoryPoint[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const ctrl = new AbortController();
    setPoints(null);
    setError("");
    api
      .history(item.id, ctrl.signal)
      .then(setPoints)
      .catch((err) => {
        if (ctrl.signal.aborted) return;
        setError(err instanceof ApiError ? err.message : "History could not be loaded.");
      });
    return () => ctrl.abort();
  }, [item.id, item.run_id]);

  return (
    <section className="space-y-2 border-b border-line px-5 py-4" aria-labelledby="history-title">
      <h3 id="history-title" className="font-semibold">
        Recent snapshots
      </h3>
      {error ? (
        <p className="text-sm text-ink-soft">{error}</p>
      ) : points === null ? (
        <div className="h-[150px] animate-pulse rounded bg-paper" aria-label="Loading history" />
      ) : points.length < 2 ? (
        <p className="text-sm text-ink-soft">This is the first snapshot for this product. Its history builds up with each new count.</p>
      ) : (
        <HistoryChart points={points} />
      )}
    </section>
  );
}

function HistoryChart({ points }: { points: HistoryPoint[] }) {
  const max = Math.max(1, ...points.flatMap((p) => [p.recorded_stock, p.physical_stock]));
  const innerW = W - PAD.left - PAD.right;
  const innerH = H - PAD.top - PAD.bottom;
  const x = (i: number) => PAD.left + (points.length === 1 ? innerW / 2 : (i * innerW) / (points.length - 1));
  const y = (v: number) => PAD.top + innerH - (v / max) * innerH;
  const line = (key: "recorded_stock" | "physical_stock") => points.map((p, i) => `${i ? "L" : "M"}${x(i)},${y(p[key])}`).join(" ");
  // Shaded gap between the record (top) and the count (bottom): stock on record, not located.
  const gap =
    points.map((p, i) => `${i ? "L" : "M"}${x(i)},${y(Math.max(p.recorded_stock, p.physical_stock))}`).join(" ") +
    " " +
    [...points].reverse().map((p, j) => `L${x(points.length - 1 - j)},${y(Math.min(p.recorded_stock, p.physical_stock))}`).join(" ") +
    " Z";
  const short = points.filter((p) => p.physical_stock < p.recorded_stock).length;

  return (
    <>
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-ink-soft" aria-hidden>
        <span className="inline-flex items-center gap-1.5">
          <svg width="16" height="4" aria-hidden>
            <line x1="0" y1="2" x2="16" y2="2" className="stroke-ink" strokeWidth={1.75} strokeDasharray="5 4" />
          </svg>{" "}
          System record
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-0.5 w-4 bg-forest" /> Counted (shelf + backroom)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-sm border border-critical-line bg-critical-tint" /> Not located
        </span>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-labelledby="history-desc">
        <desc id="history-desc">
          {`System record and counted stock in the last ${points.length} snapshots. Counted stock was below the record in ${short} of them.`}
        </desc>
        {[0, max].map((v) => (
          <g key={v}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(v)} y2={y(v)} className="stroke-line" strokeWidth={1} />
            <text x={PAD.left - 6} y={y(v) + 4} textAnchor="end" className="fill-ink-faint text-[10px]">
              {formatNumber(v)}
            </text>
          </g>
        ))}
        <path d={gap} className="fill-critical-tint" />
        {/* Count drawn first, record dashed on top, so both stay visible where they agree. */}
        <path d={line("physical_stock")} fill="none" className="stroke-forest" strokeWidth={2.5} strokeLinejoin="round" />
        <path d={line("recorded_stock")} fill="none" className="stroke-ink" strokeWidth={1.75} strokeDasharray="5 4" strokeLinejoin="round" />
        {points.map((p, i) => (
          <g key={p.run_id}>
            <circle cx={x(i)} cy={y(p.physical_stock)} r={3.5} className="fill-forest stroke-surface" strokeWidth={1.5}>
              <title>{`${formatShortDate(p.snapshot_date)}: record ${p.recorded_stock}, counted ${p.physical_stock} (${p.finding_label})`}</title>
            </circle>
            <circle cx={x(i)} cy={y(p.recorded_stock)} r={3} className="fill-ink stroke-surface" strokeWidth={1.5}>
              <title>{`${formatShortDate(p.snapshot_date)}: record ${p.recorded_stock}, counted ${p.physical_stock} (${p.finding_label})`}</title>
            </circle>
            <text
              x={x(i)}
              y={H - 8}
              textAnchor={i === 0 ? "start" : i === points.length - 1 ? "end" : "middle"}
              className="fill-ink-soft text-[10px]"
            >
              {formatShortDate(p.snapshot_date)}
            </text>
          </g>
        ))}
      </svg>
      <p className="text-sm text-ink-soft">
        Counted stock was below the system record in{" "}
        <span className="num font-medium text-ink">
          {short} of {points.length}
        </span>{" "}
        snapshots.
      </p>
      <table className="sr-only">
        <caption>Product history by snapshot</caption>
        <thead>
          <tr>
            <th scope="col">Snapshot</th>
            <th scope="col">System record</th>
            <th scope="col">Counted</th>
            <th scope="col">Finding</th>
          </tr>
        </thead>
        <tbody>
          {points.map((p) => (
            <tr key={p.run_id}>
              <th scope="row">{formatShortDate(p.snapshot_date)}</th>
              <td>{p.recorded_stock}</td>
              <td>{p.physical_stock}</td>
              <td>{p.finding_label}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
