import { useMemo, useState } from "react";
import { useInventoryData } from "../hooks/useInventoryData";
import { usePersistentState } from "../hooks/usePersistentState";
import { useToast } from "../hooks/useToast";
import { ApiError, downloadFile } from "../services/api";
import { PageSkeleton, Panel } from "../components/Common";
import { EmptyState, LoadError } from "./EmptyState";
import type { AlertStatus, Priority } from "../types";
import { formatDate } from "../utils/format";
import { STATUS_LABELS } from "../utils/labels";

const PRIORITIES: Priority[] = ["High", "Medium", "Low"];
const STATUSES: AlertStatus[] = ["open", "investigating", "resolved"];

export function Reports() {
  const { items, runs, summary, loading, error } = useInventoryData();
  const { notify } = useToast();
  const [priorities, setPriorities] = usePersistentState<Priority[]>("reports.priorities", ["High", "Medium", "Low"]);
  const [statuses, setStatuses] = usePersistentState<AlertStatus[]>("reports.statuses", ["open", "investigating", "resolved"]);
  const [busy, setBusy] = useState<string | null>(null);

  const matching = useMemo(
    () => items.filter((i) => i.score > 0 && priorities.includes(i.priority) && i.alert && statuses.includes(i.alert.status)),
    [items, priorities, statuses],
  );

  if (loading) return <PageSkeleton />;
  if (error && !summary) return <LoadError message={error} />;
  if (!summary?.has_data) return <EmptyState />;

  const togglePriority = (p: Priority) =>
    setPriorities((cur) => (cur.includes(p) ? cur.filter((x) => x !== p) : [...cur, p]));
  const toggleStatus = (s: AlertStatus) =>
    setStatuses((cur) => (cur.includes(s) ? cur.filter((x) => x !== s) : [...cur, s]));

  async function download(key: string, path: string, fallback: string) {
    if (busy) return;
    setBusy(key);
    try {
      const name = await downloadFile(path, fallback);
      notify("success", "Report exported", name);
    } catch (err) {
      notify("error", "Export failed", err instanceof ApiError ? err.message : undefined);
    } finally {
      setBusy(null);
    }
  }

  const qs = new URLSearchParams();
  priorities.forEach((p) => qs.append("priority", p));
  statuses.forEach((s) => qs.append("status", s));

  return (
    <div className="space-y-4 sm:space-y-5">
      <p className="text-ink-soft">
        Exports for the snapshot counted {formatDate(summary.run!.snapshot_date)}. Files open in Excel or Google Sheets.
      </p>

      <Panel title="Discrepancy report" description="Flagged products with the reason for each alert and the recommended action">
        <div className="grid gap-5 md:grid-cols-2">
          <fieldset>
            <legend className="label">Priority</legend>
            <div className="flex flex-wrap gap-2">
              {PRIORITIES.map((p) => (
                <Check key={p} label={p} checked={priorities.includes(p)} onChange={() => togglePriority(p)} />
              ))}
            </div>
          </fieldset>
          <fieldset>
            <legend className="label">Alert status</legend>
            <div className="flex flex-wrap gap-2">
              {STATUSES.map((s) => (
                <Check key={s} label={STATUS_LABELS[s]} checked={statuses.includes(s)} onChange={() => toggleStatus(s)} />
              ))}
            </div>
          </fieldset>
        </div>
        <div className="mt-5 flex flex-wrap items-center gap-3 border-t border-line pt-4">
          <button
            type="button"
            className="btn-primary"
            disabled={matching.length === 0 || busy !== null}
            onClick={() => download("disc", `/api/reports/discrepancies.csv?${qs.toString()}`, "stocksentry_discrepancies.csv")}
          >
            {busy === "disc" ? "Exporting…" : `Export ${matching.length} products`}
          </button>
          <p className="text-sm text-ink-soft">
            {matching.length === 0
              ? "No products match. Select at least one priority and one status."
              : "Columns: product, counts, finding, priority score, status, reason for alert, recommended action, note."}
          </p>
        </div>
      </Panel>

      <div className="grid gap-4 sm:gap-5 md:grid-cols-2">
        <Panel title="Full product analysis" description={`All ${items.length} products, including those without a discrepancy`}>
          <button
            type="button"
            className="btn-secondary"
            disabled={busy !== null}
            onClick={() => download("all", "/api/reports/discrepancies.csv?include_all=true", "stocksentry_all_products.csv")}
          >
            {busy === "all" ? "Exporting…" : "Export all products"}
          </button>
        </Panel>
        <Panel title="Snapshot history" description={`${runs.length} counts with flagged totals and value at risk`}>
          <button
            type="button"
            className="btn-secondary"
            disabled={busy !== null}
            onClick={() => download("runs", "/api/reports/runs.csv", "stocksentry_snapshot_history.csv")}
          >
            {busy === "runs" ? "Exporting…" : "Export history"}
          </button>
        </Panel>
      </div>
    </div>
  );
}

function Check({ label, checked, onChange }: { label: string; checked: boolean; onChange: () => void }) {
  return (
    <label className={`flex min-h-[40px] cursor-pointer items-center gap-2 rounded border px-3 ${checked ? "border-forest bg-forest-tint" : "border-line-strong bg-surface hover:bg-paper"}`}>
      <input type="checkbox" className="h-4 w-4 accent-forest" checked={checked} onChange={onChange} />
      {label}
    </label>
  );
}
