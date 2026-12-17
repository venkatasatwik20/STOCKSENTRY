import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Search } from "lucide-react";
import { useInventoryData } from "../hooks/useInventoryData";
import { usePersistentState } from "../hooks/usePersistentState";
import { useToast } from "../hooks/useToast";
import { ApiError, downloadFile } from "../services/api";
import { InventoryTable } from "../components/InventoryTable";
import { PageSkeleton, Panel, SyntheticNote } from "../components/Common";
import { UploadPanel } from "../components/UploadPanel";
import { StockBarLegend } from "../components/StockBar";
import { LoadError } from "./EmptyState";
import { FINDING_LABELS, FINDING_ORDER } from "../utils/labels";
import type { Finding, Priority } from "../types";

export function Inventory() {
  const { items, summary, loading, error } = useInventoryData();
  const { notify } = useToast();
  const [params, setParams] = useSearchParams();
  const [query, setQuery] = usePersistentState("inventory.q", "");
  const [finding, setFinding] = usePersistentState<Finding | "all" | "flagged">("inventory.finding", "all");
  const [priority, setPriority] = usePersistentState<Priority | "all">("inventory.priority", "all");
  const [showImport, setShowImport] = useState(false);
  const [exporting, setExporting] = useState(false);

  // Links from other screens (search box, health chart, "Import new count") arrive as URL params.
  useEffect(() => {
    const q = params.get("q");
    const f = params.get("finding") as Finding | null;
    if (q !== null) setQuery(q);
    if (f && FINDING_ORDER.includes(f)) {
      setFinding(f);
      setPriority("all");
    }
    if (params.get("import") === "1") setShowImport(true);
    if (q !== null || f || params.get("import")) setParams({}, { replace: true });
  }, [params, setParams, setQuery, setFinding, setPriority]);

  useEffect(() => {
    if (!loading && summary && !summary.has_data) setShowImport(true);
  }, [loading, summary]);

  const filtered = useMemo(() => {
    const t = query.trim().toLowerCase();
    return items.filter(
      (i) =>
        (!t || i.product_name.toLowerCase().includes(t) || i.product_id.toLowerCase().includes(t) || i.category.toLowerCase().includes(t)) &&
        (finding === "all" || (finding === "flagged" ? i.score > 0 : i.finding === finding)) &&
        (priority === "all" || i.priority === priority),
    );
  }, [items, query, finding, priority]);

  const filtersActive = query.trim() !== "" || finding !== "all" || priority !== "all";

  async function exportAll() {
    if (exporting) return;
    setExporting(true);
    try {
      const name = await downloadFile("/api/reports/discrepancies.csv?include_all=true", "stocksentry_all_products.csv");
      notify("success", "Export downloaded", name);
    } catch (err) {
      notify("error", "Export failed", err instanceof ApiError ? err.message : undefined);
    } finally {
      setExporting(false);
    }
  }

  if (loading) return <PageSkeleton />;
  if (error && !summary) return <LoadError message={error} />;

  return (
    <div className="space-y-4 sm:space-y-5">
      {showImport ? (
        <Panel title="Import inventory count" description="CSV with one row per product" actions={null}>
          <UploadPanel onClose={summary?.has_data ? () => setShowImport(false) : undefined} />
        </Panel>
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-ink-soft">Every product in the current snapshot with its reconciliation result.</p>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn-secondary" onClick={exportAll} disabled={exporting || !items.length}>
              {exporting ? "Exporting…" : "Export CSV"}
            </button>
            <button type="button" className="btn-primary" onClick={() => setShowImport(true)}>
              Import new count
            </button>
          </div>
        </div>
      )}
      <SyntheticNote filename={summary?.run?.source_filename} />

      {summary?.has_data && (
        <Panel
          title="Products"
          description={`${filtered.length} of ${items.length} shown`}
          bodyClassName=""
          actions={filtersActive ? (
            <button
              type="button"
              className="btn-ghost min-h-[36px] text-sm"
              onClick={() => {
                setQuery("");
                setFinding("all");
                setPriority("all");
              }}
            >
              Clear filters
            </button>
          ) : null}
        >
          <div className="grid gap-3 border-b border-line px-4 py-3 sm:grid-cols-[1fr_220px_160px] sm:px-5">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" aria-hidden />
              <label htmlFor="inv-search" className="sr-only">Filter by name, SKU or category</label>
              <input id="inv-search" type="search" className="field pl-9" placeholder="Filter by name, SKU or category" value={query} onChange={(e) => setQuery(e.target.value)} />
            </div>
            <div>
              <label htmlFor="inv-finding" className="sr-only">Finding</label>
              <select id="inv-finding" className="field" value={finding} onChange={(e) => setFinding(e.target.value as Finding | "all" | "flagged")}>
                <option value="all">All findings</option>
                <option value="flagged">Any discrepancy</option>
                {FINDING_ORDER.map((f) => (
                  <option key={f} value={f}>{FINDING_LABELS[f]}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="inv-priority" className="sr-only">Priority</label>
              <select id="inv-priority" className="field" value={priority} onChange={(e) => setPriority(e.target.value as Priority | "all")}>
                <option value="all">All priorities</option>
                <option value="High">High</option>
                <option value="Medium">Medium</option>
                <option value="Low">Low</option>
                <option value="None">None</option>
              </select>
            </div>
          </div>
          <div className="border-b border-line px-4 py-2 sm:px-5">
            <StockBarLegend />
          </div>
          <InventoryTable items={filtered} caption="Products in the current snapshot" />
        </Panel>
      )}
    </div>
  );
}
