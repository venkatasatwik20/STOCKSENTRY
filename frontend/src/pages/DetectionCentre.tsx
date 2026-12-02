import { useState } from "react";
import { Check, X } from "lucide-react";
import { useInventoryData } from "../hooks/useInventoryData";
import { useToast } from "../hooks/useToast";
import { api, ApiError } from "../services/api";
import { PageSkeleton, Panel } from "../components/Common";
import { FindingTag } from "../components/Badges";
import { EmptyState, LoadError } from "./EmptyState";
import type { Finding } from "../types";
import { formatDate, formatMoney, formatNumber } from "../utils/format";

// What each labelled synthetic scenario is designed to produce.
const SCENARIO_EXPECTATIONS: Record<string, Finding> = {
  "TS-01": "healthy",
  "TS-02": "phantom_stock_out",
  "TS-03": "replenish_shelf",
  "TS-04": "record_error",
  "TS-05": "unaccounted_stock",
  "TS-06": "true_stock_out",
  "TS-07": "low_shelf",
  "TS-08": "ledger_anomaly",
  "TS-09": "phantom_stock_out",
  "TS-10": "phantom_stock_out",
};

const RULES: { condition: string; finding: Finding }[] = [
  { condition: "Shelf and backroom both empty, system record above zero", finding: "phantom_stock_out" },
  { condition: "Record, transactions and count are all zero", finding: "true_stock_out" },
  { condition: "Count differs from the record but matches the transactions", finding: "record_error" },
  { condition: "Count below the record and the transactions do not explain it", finding: "unaccounted_stock" },
  { condition: "Transactions do not add up to the record and count (unexplained surplus, or more units out than in)", finding: "ledger_anomaly" },
  { condition: "Shelf empty, units waiting in the backroom", finding: "replenish_shelf" },
  { condition: "Shelf holds less than one day of sales, backroom has stock", finding: "low_shelf" },
  { condition: "None of the above", finding: "healthy" },
];

const FACTORS: [string, number, string][] = [
  ["Shelf availability", 35, "Shelf empty while the record is positive (15 if under one day of cover)"],
  ["Stock not located", 15, "Nothing found in the backroom either"],
  ["Discrepancy size", 25, "Largest gap between record, transactions and count, relative to stock size"],
  ["Sales velocity", 15, "Full points at 10 or more units sold per day"],
  ["Value at risk", 10, "Full points at 5,000 or more of stock on record but not located"],
];

export function DetectionCentre() {
  const { items, runs, summary, settings, loading, error, refresh, openItem } = useInventoryData();
  const { notify } = useToast();
  const [pending, setPending] = useState(false);

  if (loading) return <PageSkeleton />;
  if (error && !summary) return <LoadError message={error} />;
  if (!summary?.has_data) return <EmptyState />;

  const currency = settings?.currency ?? "INR";
  const scenarios = items
    .filter((i) => /^TS-\d+/.test(i.scenario))
    .map((i) => {
      const code = i.scenario.slice(0, 5);
      return { item: i, code, expected: SCENARIO_EXPECTATIONS[code] };
    })
    .sort((a, b) => a.code.localeCompare(b.code));
  const passed = scenarios.filter((s) => s.expected === s.item.finding).length;

  async function rerun() {
    if (pending) return;
    setPending(true);
    try {
      const res = await api.rerun();
      await refresh();
      notify("success", "Analysis complete", res.message);
    } catch (err) {
      notify("error", "Analysis failed", err instanceof ApiError ? err.message : undefined);
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="space-y-4 sm:space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="max-w-3xl text-ink-soft">
          How STOCKSENTRY reaches each finding. Every result can be traced back to these rules and the numbers in the
          uploaded file.
        </p>
        <button type="button" className="btn-secondary" onClick={rerun} disabled={pending}>
          {pending ? "Re-running analysis…" : "Re-run analysis"}
        </button>
      </div>

      <div className="grid items-start gap-4 sm:gap-5 lg:grid-cols-2">
        <Panel title="1. Reconcile" description="What the store should hold if every transaction was posted">
          <p className="rounded border border-line bg-paper/60 px-4 py-3 font-medium leading-relaxed">
            Expected stock = opening + received + valid returns − sold − transferred out − recorded adjustments
          </p>
          <p className="mt-3 text-ink-soft">
            Expected stock is compared with the <strong className="font-medium text-ink">system record</strong> and the{" "}
            <strong className="font-medium text-ink">physical count</strong> (shelf + backroom). An empty shelf alone is
            never treated as missing stock.
          </p>
          <p className="mt-2 text-sm text-ink-faint">
            Tolerance: differences of {settings?.tolerance_units ?? 0} unit(s) or fewer are ignored. Change it in Settings.
          </p>
        </Panel>

        <Panel title="2. Classify" description="Checked in this order; the first match is the finding">
          <ol className="list-decimal space-y-2 pl-5">
            {RULES.map((r) => (
              <li key={r.finding} className="pl-1">
                <span className="block text-ink-soft">{r.condition}</span>
                <FindingTag finding={r.finding} />
              </li>
            ))}
          </ol>
        </Panel>

        <Panel title="3. Score" description="Five capped factors add up to a 0–100 ranking" className="lg:col-span-2" bodyClassName="">
          <table className="w-full text-left">
            <thead className="border-b border-line bg-paper/60 text-sm text-ink-soft">
              <tr>
                <th className="px-4 py-2 font-medium sm:px-5">Factor</th>
                <th className="px-3 py-2 text-right font-medium">Max points</th>
                <th className="hidden px-4 py-2 font-medium sm:table-cell">Awarded when</th>
              </tr>
            </thead>
            <tbody>
              {FACTORS.map(([f, max, when]) => (
                <tr key={f} className="border-b border-line">
                  <td className="px-4 py-2 font-medium sm:px-5">
                    {f}
                    <span className="mt-0.5 block text-sm font-normal text-ink-soft sm:hidden">{when}</span>
                  </td>
                  <td className="px-3 py-2 text-right">{max}</td>
                  <td className="hidden px-4 py-2 text-ink-soft sm:table-cell">{when}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="px-4 py-3 text-sm text-ink-soft sm:px-5">
            High from {settings?.high_threshold ?? 70}, Medium from {settings?.medium_threshold ?? 40}, Low above 0. The score
            ranks what to count first; it is not a measured probability of loss.
          </p>
        </Panel>
      </div>

      {scenarios.length > 0 && (
        <Panel
          title="Labelled test scenarios"
          description={`${passed} of ${scenarios.length} synthetic scenarios produce the finding they were designed for`}
          bodyClassName=""
        >
          <ul className="divide-y divide-line">
            {scenarios.map(({ item, code, expected }) => {
              const ok = expected === item.finding;
              return (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => openItem(item.id)}
                    className="grid w-full gap-x-4 gap-y-1 px-4 py-2.5 text-left hover:bg-paper/70 sm:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_auto] sm:items-center sm:px-5"
                  >
                    <span className="min-w-0">
                      <span className="block font-medium">{item.scenario}</span>
                      <span className="text-sm text-ink-soft">
                        {item.product_name} <span className="sku">{item.product_id}</span>
                      </span>
                    </span>
                    <FindingTag finding={item.finding} />
                    <span className={`flex items-center gap-1.5 text-sm font-medium ${ok ? "text-forest" : "text-critical"}`}>
                      {ok ? <Check className="h-4 w-4" aria-hidden /> : <X className="h-4 w-4" aria-hidden />}
                      {ok ? "As designed" : "Unexpected"}
                      <span className="sr-only"> for {code}</span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </Panel>
      )}

      <Panel title="Snapshot history" description="Every uploaded count, newest first" bodyClassName="overflow-x-auto">
        <table className="w-full min-w-[640px] text-left">
          <thead className="border-b border-line bg-paper/60 text-sm text-ink-soft">
            <tr>
              <th className="px-4 py-2 font-medium sm:px-5">Count date</th>
              <th className="px-3 py-2 font-medium">File</th>
              <th className="px-3 py-2 text-right font-medium">Rows imported</th>
              <th className="px-3 py-2 text-right font-medium">Rejected</th>
              <th className="px-3 py-2 text-right font-medium">Flagged</th>
              <th className="px-3 py-2 text-right font-medium">Phantom suspects</th>
              <th className="px-4 py-2 text-right font-medium sm:px-5">Value at risk</th>
            </tr>
          </thead>
          <tbody>
            {[...runs].reverse().map((r, idx) => (
              <tr key={r.id} className="border-b border-line last:border-0">
                <td className="px-4 py-2 sm:px-5">
                  {formatDate(r.snapshot_date)}
                  {idx === 0 && <span className="ml-2 text-sm text-forest">current</span>}
                </td>
                <td className="max-w-[240px] truncate px-3 py-2 text-ink-soft" title={r.source_filename}>{r.source_filename}</td>
                <td className="px-3 py-2 text-right">{formatNumber(r.total_products)}</td>
                <td className={`px-3 py-2 text-right ${r.rows_rejected ? "text-critical" : ""}`}>{r.rows_rejected}</td>
                <td className="px-3 py-2 text-right">{r.flagged_products}</td>
                <td className="px-3 py-2 text-right">{r.phantom_suspects}</td>
                <td className="px-4 py-2 text-right sm:px-5">{formatMoney(r.value_at_risk, currency)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>
    </div>
  );
}
