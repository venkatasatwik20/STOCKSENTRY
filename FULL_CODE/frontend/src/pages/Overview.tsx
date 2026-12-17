import { Link, useNavigate } from "react-router-dom";
import { useInventoryData } from "../hooks/useInventoryData";
import { HealthBreakdown, PriorityChart, TrendChart } from "../components/Charts";
import { PageSkeleton, Panel, SyntheticNote, ProductId } from "../components/Common";
import { InventoryTable } from "../components/InventoryTable";
import { FindingTag, PriorityBadge, StatusBadge, ChangeTag } from "../components/Badges";
import { EmptyState, LoadError } from "./EmptyState";
import { formatDate, formatMoney, formatNumber, formatShortDate } from "../utils/format";
import { usePersistentState } from "../hooks/usePersistentState";

export function Overview() {
  const { summary, items, runs, settings, loading, error, openItem } = useInventoryData();
  const navigate = useNavigate();
  // Compact fits the whole overview on one wide screen (store office monitor, projector).
  const [density, setDensity] = usePersistentState<"comfortable" | "compact">("overview.density", "comfortable");
  const compact = density === "compact";
  if (loading) return <PageSkeleton />;
  if (error && !summary) return <LoadError message={error} />;
  if (!summary?.has_data) return <EmptyState />;

  const currency = settings?.currency ?? "INR";
  const run = summary.run!;
  const queue = items.filter((i) => i.alert && i.alert.status !== "resolved").slice(0, compact ? 3 : 6);
  const flagged = items.filter((i) => i.score > 0);
  const unresolvedHigh = summary.open_high_priority;
  const prev = summary.previous_run;
  const since = prev ? ` since ${formatShortDate(prev.snapshot_date)}` : "";
  const changeNote =
    summary.recurring_products || summary.new_this_snapshot
      ? `${summary.new_this_snapshot} newly flagged and ${summary.recurring_products} recurring${since}.`
      : "";

  return (
    <div className={compact ? "space-y-4" : "space-y-4 sm:space-y-5"}>
      <div className="flex flex-wrap items-end justify-between gap-2">
        <p className="text-ink-soft">
          Snapshot counted <span className="font-medium text-ink">{formatDate(run.snapshot_date)}</span>, from{" "}
          <span className="font-medium text-ink">{run.source_filename.replace(" (synthetic demo)", "")}</span>
          {compact && items.some((i) => i.product_id.startsWith("SYN-")) && (
            <span className="ml-3 inline-block border-l-2 border-amber bg-amber-tint px-2 py-0.5 text-sm text-ink">
              Synthetic demo data, not from a real store
            </span>
          )}
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <div role="radiogroup" aria-label="Layout density" className="hidden rounded border border-line-strong bg-surface p-0.5 lg:inline-flex">
            {(["comfortable", "compact"] as const).map((d) => (
              <button
                key={d}
                type="button"
                role="radio"
                aria-checked={density === d}
                onClick={() => setDensity(d)}
                className={`min-h-[34px] rounded-sm px-3 text-sm font-medium ${density === d ? "bg-ledger text-white" : "text-ink-soft hover:bg-paper hover:text-ink"}`}
              >
                {d === "comfortable" ? "Comfortable" : "Compact"}
              </button>
            ))}
          </div>
          <button type="button" className="btn-primary" onClick={() => navigate("/inventory?import=1")}>
            Import new count
          </button>
        </div>
      </div>
      {!compact && <SyntheticNote filename={run.source_filename} />}

      {/* KPI strip: one region, four related numbers */}
      <section aria-label="Key figures" className="panel grid grid-cols-2 lg:grid-cols-4">
        <Kpi label="Products analysed" value={formatNumber(summary.total_products)} note={`${run.rows_rejected} rows rejected on import`} />
        <Kpi
          label="Need verification"
          value={formatNumber(summary.requiring_verification)}
          note={`${Math.round((summary.requiring_verification / summary.total_products) * 100)}% of products, unresolved`}
          delta={prev ? change(run.flagged_products, prev.flagged_products, (n) => `${formatNumber(n)} flagged`, since) : undefined}
          className="border-l border-line"
        />
        <Kpi
          label="High-priority alerts"
          value={formatNumber(summary.high_priority)}
          note={unresolvedHigh ? `${unresolvedHigh} still unresolved` : "All resolved"}
          emphasis={unresolvedHigh > 0}
          delta={prev ? change(run.high, prev.high, (n) => `${formatNumber(n)} high`, since) : undefined}
          className="border-t border-line lg:border-l lg:border-t-0"
          onClick={() => navigate("/alerts?priority=High")}
        />
        <Kpi
          label="Inventory at risk (estimate)"
          value={formatMoney(summary.value_at_risk, currency)}
          note={`${formatNumber(run.discrepancy_units)} units on record not located`}
          delta={prev ? change(run.value_at_risk, prev.value_at_risk, (n) => formatMoney(n, currency), since) : undefined}
          className="border-l border-t border-line lg:border-t-0"
        />
      </section>

      {compact ? (
        /* Compact: the whole overview on one wide screen (office monitor, projector) */
        <>
          <div className="grid items-start gap-4 lg:grid-cols-2 xl:grid-cols-3">
        <Panel title="Priority distribution" >
          <PriorityChart priorities={summary.priorities} compact={compact} />
        </Panel>

        <Panel title="Discrepancy trend" description={undefined}>
          <TrendChart runs={runs} currency={currency} compact={compact} />
        </Panel>

        <Panel title="Inventory health"  className="lg:col-span-2 xl:col-span-1">
          <HealthBreakdown summary={summary} compact={compact} />
        </Panel>
          </div>
          <div className="grid items-start gap-4 lg:grid-cols-12">
        <Panel
          title="Verify first"
          className="lg:col-span-4"
          
         
          bodyClassName=""
          actions={
            <Link to="/alerts" className="link inline-flex min-h-[28px] items-center text-sm">
              All {summary.requiring_verification} alerts
            </Link>
          }
        >
          {queue.length === 0 ? (
            <p className="px-5 py-8 text-ink-soft">Every alert in this snapshot is resolved.</p>
          ) : (
            <ol className="divide-y divide-line">
              {queue.map((i) => (
                <li key={i.id}>
                  <button
                    type="button"
                    onClick={() => openItem(i.id)}
                    className={`grid w-full gap-x-4 gap-y-1 px-4 text-left ${compact ? "py-2" : "py-3"} hover:bg-paper/70 sm:grid-cols-[1fr_auto] sm:px-5 ${
                      i.priority === "High" ? "shadow-[inset_3px_0_0_#A94740]" : ""
                    }`}
                  >
                    <span className="min-w-0">
                      <span className="flex flex-wrap items-baseline gap-x-2">
                        <span className="font-medium">{i.product_name}</span>
                        <ProductId id={i.product_id} />
                        <ChangeTag item={i} />
                      </span>
                      <span className="mt-0.5 block">
                        <FindingTag finding={i.finding} />
                      </span>
                      {!compact && <span className="mt-1 block text-sm text-ink-soft">{i.recommended_action}</span>}
                    </span>
                    <span className="flex items-center gap-3 sm:flex-col sm:items-end">
                      <PriorityBadge priority={i.priority} score={i.score} />
                      <StatusBadge status={i.alert!.status} />
                    </span>
                  </button>
                </li>
              ))}
            </ol>
          )}
        </Panel>

        <Panel
          title="Flagged products"
          
          bodyClassName=""
          className="lg:col-span-8"
          actions={
            <Link to="/inventory" className="btn-secondary min-h-[36px]">
              View all {items.length} products
            </Link>
          }
        >
          <InventoryTable items={flagged.slice(0, 3)} caption="Flagged products, highest priority first" showFinding={false} showStockBar={false} />
        </Panel>
          </div>
        </>
      ) : (
        <div className="grid items-start gap-4 sm:gap-5 lg:grid-cols-12">
          <div className="space-y-4 sm:space-y-5 lg:col-span-7">
        <Panel
          title="Verify first"
          description={changeNote ? `Highest priority score first. ${changeNote}` : "Unresolved alerts, highest priority score first"}
         
          bodyClassName=""
          actions={
            <Link to="/alerts" className="link inline-flex min-h-[28px] items-center text-sm">
              All {summary.requiring_verification} alerts
            </Link>
          }
        >
          {queue.length === 0 ? (
            <p className="px-5 py-8 text-ink-soft">Every alert in this snapshot is resolved.</p>
          ) : (
            <ol className="divide-y divide-line">
              {queue.map((i) => (
                <li key={i.id}>
                  <button
                    type="button"
                    onClick={() => openItem(i.id)}
                    className={`grid w-full gap-x-4 gap-y-1 px-4 text-left ${compact ? "py-2" : "py-3"} hover:bg-paper/70 sm:grid-cols-[1fr_auto] sm:px-5 ${
                      i.priority === "High" ? "shadow-[inset_3px_0_0_#A94740]" : ""
                    }`}
                  >
                    <span className="min-w-0">
                      <span className="flex flex-wrap items-baseline gap-x-2">
                        <span className="font-medium">{i.product_name}</span>
                        <ProductId id={i.product_id} />
                        <ChangeTag item={i} />
                      </span>
                      <span className="mt-0.5 block">
                        <FindingTag finding={i.finding} />
                      </span>
                      {!compact && <span className="mt-1 block text-sm text-ink-soft">{i.recommended_action}</span>}
                    </span>
                    <span className="flex items-center gap-3 sm:flex-col sm:items-end">
                      <PriorityBadge priority={i.priority} score={i.score} />
                      <StatusBadge status={i.alert!.status} />
                    </span>
                  </button>
                </li>
              ))}
            </ol>
          )}
        </Panel>

        <Panel title="Discrepancy trend" description={`Last ${runs.length} weekly snapshots`}>
          <TrendChart runs={runs} currency={currency} compact={compact} />
        </Panel>

          </div>
          <div className="space-y-4 sm:space-y-5 lg:col-span-5">
        <Panel title="Priority distribution" description="Flagged products by priority level">
          <PriorityChart priorities={summary.priorities} compact={compact} />
        </Panel>

        <Panel title="Inventory health" description="Every product, by finding">
          <HealthBreakdown summary={summary} compact={compact} />
        </Panel>
          </div>
        </div>
      )}

      {!compact && (
      <Panel
        title="Flagged products"
        description={`${flagged.length} of ${items.length} products need attention`}
        bodyClassName=""
        actions={
          <Link to="/inventory" className="btn-secondary min-h-[36px]">
            View all {items.length} products
          </Link>
        }
      >
        <InventoryTable items={flagged.slice(0, 10)} caption="Flagged products, highest priority first" />
      </Panel>
      )}
    </div>
  );
}

interface Delta {
  text: string;
  /** For every figure here, more is worse. */
  direction: "up" | "down" | "same";
}

/** "↑ 7 flagged since 23 Nov": the change from the previous snapshot. */
function change(now: number, before: number, unit: (n: number) => string, since: string): Delta {
  const diff = Math.round((now - before) * 100) / 100;
  if (diff === 0) return { text: `No change${since}`, direction: "same" };
  return { text: `${diff > 0 ? "Up" : "Down"} ${unit(Math.abs(diff))}${since}`, direction: diff > 0 ? "up" : "down" };
}

function Kpi({
  label,
  value,
  note,
  emphasis,
  delta,
  className = "",
  onClick,
}: {
  label: string;
  value: string;
  note: string;
  emphasis?: boolean;
  delta?: Delta;
  className?: string;
  onClick?: () => void;
}) {
  const tone = delta?.direction === "up" ? "text-critical" : delta?.direction === "down" ? "text-forest" : "text-ink-faint";
  const body = (
    <>
      <span className="block text-sm text-ink-soft">{label}</span>
      <span className={`num mt-1 block text-2xl font-semibold ${emphasis ? "text-critical" : "text-ink"}`}>{value}</span>
      <span className="mt-0.5 block text-sm text-ink-faint">{note}</span>
      {delta && (
        <span className={`num mt-1 inline-flex items-center gap-1 text-sm font-medium ${tone}`}>
          <span aria-hidden>{delta.direction === "up" ? "↑" : delta.direction === "down" ? "↓" : "→"}</span>
          {delta.text}
        </span>
      )}
    </>
  );
  return onClick ? (
    <button type="button" onClick={onClick} className={`flex flex-col items-start justify-start px-4 py-4 text-left hover:bg-paper/70 sm:px-5 ${className}`}>
      {body}
    </button>
  ) : (
    <div className={`px-4 py-4 sm:px-5 ${className}`}>{body}</div>
  );
}
