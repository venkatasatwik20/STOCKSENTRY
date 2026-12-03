// Dashboard charts. One y-axis per chart, recessive grid, tooltips on hover,
// text labels beside every colour, and clicks that lead to the filtered list.
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { CountBucket, Finding, Run, Summary } from "../types";
import { formatMoney, formatNumber, formatShortDate } from "../utils/format";
import { FINDING_COLORS, FINDING_HELP, PRIORITY_COLORS } from "../utils/labels";

const AXIS = { fontSize: 12, fill: "#6E7872" };

function TooltipBox({ title, rows }: { title: string; rows: [string, string, string?][] }) {
  return (
    <div className="rounded border border-line bg-surface px-3 py-2 text-sm shadow-pop">
      <p className="mb-1 font-medium text-ink">{title}</p>
      {rows.map(([label, value, color]) => (
        <p key={label} className="flex items-center justify-between gap-4 text-ink-soft">
          <span className="flex items-center gap-1.5">
            {color && <span aria-hidden className="h-2 w-2 rounded-sm" style={{ background: color }} />}
            {label}
          </span>
          <span className="num font-medium text-ink">{value}</span>
        </p>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Discrepancy trend across snapshots
// ---------------------------------------------------------------------------
type TrendMetric = "flagged" | "units" | "value";
const METRICS: { key: TrendMetric; label: string; short: string }[] = [
  { key: "flagged", label: "Products flagged", short: "Flagged" },
  { key: "units", label: "Units not located", short: "Units" },
  { key: "value", label: "Value at risk", short: "Value" },
];

export function TrendChart({ runs, currency, compact = false }: { runs: Run[]; currency: string; compact?: boolean }) {
  const [metric, setMetric] = useState<TrendMetric>("flagged");
  const [showTable, setShowTable] = useState(false);
  const data = runs.map((r) => ({
    date: formatShortDate(r.snapshot_date),
    High: r.high,
    Medium: r.medium,
    Low: r.low,
    units: r.discrepancy_units,
    value: r.value_at_risk,
  }));

  return (
    <div>
      <div className={`flex flex-wrap items-center justify-between gap-2 ${compact ? "mb-1" : "mb-3"}`}>
        <div role="radiogroup" aria-label="Trend measure" className="inline-flex rounded border border-line-strong p-0.5">
          {METRICS.map((m) => (
            <button
              key={m.key}
              type="button"
              role="radio"
              aria-checked={metric === m.key}
              onClick={() => setMetric(m.key)}
              className={`rounded-sm px-3 text-sm font-medium ${compact ? "min-h-[30px]" : "min-h-[36px]"} ${
                metric === m.key ? "bg-ledger text-white" : "text-ink-soft hover:bg-paper hover:text-ink"
              }`}
            >
              {compact ? m.short : m.label}
            </button>
          ))}
        </div>
        <button type="button" className="link inline-flex min-h-[28px] items-center text-sm" onClick={() => setShowTable((v) => !v)}>
          {showTable ? "Show chart" : "Show as table"}
        </button>
      </div>

      {runs.length < 2 && !showTable && (
        <p className="mb-2 text-sm text-ink-faint">Upload more weekly snapshots to see a trend.</p>
      )}

      {showTable ? (
        <table className="w-full text-left text-sm">
          <thead className="border-b border-line text-ink-soft">
            <tr>
              <th className="py-1.5 font-medium">Snapshot</th>
              <th className="py-1.5 text-right font-medium">High</th>
              <th className="py-1.5 text-right font-medium">Medium</th>
              <th className="py-1.5 text-right font-medium">Low</th>
              <th className="py-1.5 text-right font-medium">Units not located</th>
              <th className="py-1.5 text-right font-medium">Value at risk</th>
            </tr>
          </thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.id} className="border-b border-line last:border-0">
                <td className="py-1.5">{formatShortDate(r.snapshot_date)}</td>
                <td className="py-1.5 text-right">{r.high}</td>
                <td className="py-1.5 text-right">{r.medium}</td>
                <td className="py-1.5 text-right">{r.low}</td>
                <td className="py-1.5 text-right">{formatNumber(r.discrepancy_units)}</td>
                <td className="py-1.5 text-right">{formatMoney(r.value_at_risk, currency)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <>
          <div className={compact ? "h-[132px]" : "h-56"} role="img" aria-label={`${METRICS.find((m) => m.key === metric)!.label} per weekly snapshot`}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data} margin={{ top: 18, right: 8, left: 0, bottom: 0 }} barCategoryGap="28%">
                <CartesianGrid vertical={false} stroke="#E6E8E3" />
                <XAxis dataKey="date" tick={AXIS} axisLine={{ stroke: "#C5CAC1" }} tickLine={false} />
                <YAxis
                  tick={AXIS}
                  axisLine={false}
                  tickLine={false}
                  width={metric === "value" ? 64 : 36}
                  allowDecimals={false}
                  tickFormatter={(v: number) => (metric === "value" ? formatMoney(v, currency, true) : formatNumber(v))}
                />
                <Tooltip
                  cursor={{ fill: "rgba(30,37,33,0.05)" }}
                  content={({ active, payload, label }) => {
                    if (!active || !payload?.length) return null;
                    const p = payload[0].payload as (typeof data)[number];
                    return (
                      <TooltipBox
                        title={`Snapshot ${label}`}
                        rows={
                          metric === "flagged"
                            ? [
                                ["High", String(p.High), PRIORITY_COLORS.High],
                                ["Medium", String(p.Medium), PRIORITY_COLORS.Medium],
                                ["Low", String(p.Low), PRIORITY_COLORS.Low],
                              ]
                            : metric === "units"
                              ? [["Units not located", formatNumber(p.units)]]
                              : [["Value at risk (estimate)", formatMoney(p.value, currency)]]
                        }
                      />
                    );
                  }}
                />
                {metric === "flagged" ? (
                  (["Low", "Medium", "High"] as const).map((k, idx) => (
                    <Bar
                      key={k}
                      dataKey={k}
                      stackId="p"
                      fill={PRIORITY_COLORS[k]}
                      stroke="#FFFFFF"
                      strokeWidth={2}
                      maxBarSize={44}
                      isAnimationActive={false}
                      radius={idx === 2 ? [3, 3, 0, 0] : 0}
                    />
                  ))
                ) : (
                  <Bar dataKey={metric} fill="#36413B" maxBarSize={44} radius={[3, 3, 0, 0]} isAnimationActive={false}>
                    <LabelList
                      dataKey={metric}
                      position="top"
                      style={{ fontSize: 12, fill: "#4F5A54" }}
                      formatter={(v: number) => (metric === "value" ? formatMoney(v, currency, true) : formatNumber(v))}
                    />
                  </Bar>
                )}
              </BarChart>
            </ResponsiveContainer>
          </div>
          {metric === "flagged" && (
            <ul className={`mt-2 flex text-sm text-ink-soft ${compact ? "gap-3" : "gap-4"}`} aria-label="Legend">
              {(["High", "Medium", "Low"] as const).map((k) => (
                <li key={k} className="flex items-center gap-1.5">
                  <span aria-hidden className="h-3 w-3 rounded-sm" style={{ background: PRIORITY_COLORS[k] }} />
                  {compact ? k : `${k} priority`}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Priority distribution (click a bar to open the filtered alert list)
// ---------------------------------------------------------------------------
export function PriorityChart({ priorities, compact = false }: { priorities: CountBucket[]; compact?: boolean }) {
  const navigate = useNavigate();
  const data = priorities.map((p) => ({ ...p, fill: PRIORITY_COLORS[p.key as "High" | "Medium" | "Low"] }));
  const total = data.reduce((s, d) => s + d.count, 0);
  return (
    <div>
      <div className={compact ? "h-28" : "h-40"}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ top: 0, right: 36, left: 0, bottom: 0 }} barCategoryGap="22%">
            <XAxis type="number" hide allowDecimals={false} />
            <YAxis type="category" dataKey="label" tick={{ ...AXIS, fill: "#1C2420", fontSize: 13 }} axisLine={false} tickLine={false} width={64} />
            <Tooltip
              cursor={{ fill: "rgba(30,37,33,0.05)" }}
              content={({ active, payload }) =>
                active && payload?.length ? (
                  <TooltipBox
                    title={`${payload[0].payload.label} priority`}
                    rows={[["Products", String(payload[0].payload.count)], ["Click to view", "alerts"]]}
                  />
                ) : null
              }
            />
            <Bar
              dataKey="count"
              radius={[0, 3, 3, 0]}
              maxBarSize={30}
              isAnimationActive={false}
              className="cursor-pointer"
              onClick={(d: { key?: string }) => d.key && navigate(`/alerts?priority=${d.key}`)}
            >
              {data.map((d) => (
                <Cell key={d.key} fill={d.fill} />
              ))}
              <LabelList dataKey="count" position="right" style={{ fontSize: 13, fill: "#1C2420", fontWeight: 500 }} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-2 flex flex-wrap gap-2">
        {data.map((d) => (
          <button key={d.key} type="button" className="btn-secondary min-h-[36px] px-2.5 text-sm" onClick={() => navigate(`/alerts?priority=${d.key}`)}>
            View {d.count} {d.label.toLowerCase()}
          </button>
        ))}
      </div>
      {!compact && <p className="mt-2 text-sm text-ink-faint">{total} products ranked for verification.</p>}
    </div>
  );
}

// Shorter names for the compact one-screen layout (the colour key is unchanged).
const SHORT_FINDING: Record<string, string> = {
  phantom_stock_out: "Phantom (suspected)",
  replenish_shelf: "Replenish shelf",
};

// ---------------------------------------------------------------------------
// Inventory health: what kind of problem each product has
// ---------------------------------------------------------------------------
export function HealthBreakdown({ summary, compact = false }: { summary: Summary; compact?: boolean }) {
  const navigate = useNavigate();
  const total = summary.total_products || 1;
  const rows = summary.findings.filter((f) => f.count > 0);
  return (
    <div className={compact ? "space-y-3" : "space-y-4"}>
      <div className="flex h-3 w-full gap-0.5 overflow-hidden rounded-sm" aria-hidden>
        {rows.map((f) => (
          <div key={f.key} style={{ width: `${(f.count / total) * 100}%`, background: FINDING_COLORS[f.key as Finding] }} />
        ))}
      </div>
      <ul className={compact ? "grid grid-cols-2 gap-x-3" : "divide-y divide-line"}>
        {rows.map((f) => (
          <li key={f.key}>
            <button
              type="button"
              onClick={() => navigate(`/inventory?finding=${f.key}`)}
              className={`flex w-full items-center text-left hover:bg-paper/70 ${compact ? "min-h-[24px] gap-2 py-0" : "min-h-[44px] gap-3 py-1.5"}`}
            >
              <span aria-hidden className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: FINDING_COLORS[f.key as Finding] }} />
              <span className="min-w-0 flex-1 break-words">
                <span className={`block font-medium text-ink ${compact ? "text-sm" : ""}`}>{compact ? (SHORT_FINDING[f.key] ?? f.label) : f.label}</span>
                {!compact && <span className="block text-sm text-ink-faint">{FINDING_HELP[f.key as Finding]}</span>}
              </span>
              <span className={`num text-right font-semibold ${compact ? "w-6 text-sm" : "w-10"}`}>{f.count}</span>
            </button>
          </li>
        ))}
      </ul>
      <dl className={`grid grid-cols-3 gap-2 border-t border-line text-sm ${compact ? "pt-2" : "pt-3"}`}>
        <div>
          <dt className="text-ink-faint">System record</dt>
          <dd className="num text-md font-semibold">{formatNumber(summary.recorded_total)}</dd>
        </div>
        <div>
          <dt className="text-ink-faint">Expected</dt>
          <dd className="num text-md font-semibold">{formatNumber(summary.expected_total)}</dd>
        </div>
        <div>
          <dt className="text-ink-faint">Counted</dt>
          <dd className="num text-md font-semibold">{formatNumber(summary.physical_total)}</dd>
        </div>
      </dl>
      {!compact && <p className="text-sm text-ink-faint">Total units across all products in this snapshot.</p>}
    </div>
  );
}
