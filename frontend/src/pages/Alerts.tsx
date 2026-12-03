import { useEffect, useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import { Search } from "lucide-react";
import { useInventoryData } from "../hooks/useInventoryData";
import { usePersistentState } from "../hooks/usePersistentState";
import { PageSkeleton, Panel, ProductId } from "../components/Common";
import { FindingTag, PriorityBadge, StatusBadge, ChangeTag } from "../components/Badges";
import { EmptyState, LoadError } from "./EmptyState";
import type { AlertStatus, Priority } from "../types";
import { formatDateTime } from "../utils/format";
import { RESOLUTION_LABELS, STATUS_LABELS } from "../utils/labels";

type StatusFilter = AlertStatus | "unresolved" | "all";
const STATUS_TABS: { key: StatusFilter; label: string }[] = [
  { key: "unresolved", label: "Unresolved" },
  { key: "open", label: STATUS_LABELS.open },
  { key: "investigating", label: STATUS_LABELS.investigating },
  { key: "resolved", label: STATUS_LABELS.resolved },
  { key: "all", label: "All" },
];
const PRIORITIES: Exclude<Priority, "None">[] = ["High", "Medium", "Low"];

export function Alerts() {
  const { items, summary, loading, error, openItem } = useInventoryData();
  const [params, setParams] = useSearchParams();
  const [status, setStatus] = usePersistentState<StatusFilter>("alerts.status", "unresolved");
  const [priorities, setPriorities] = usePersistentState<Priority[]>("alerts.priorities", []);
  const [query, setQuery] = usePersistentState("alerts.q", "");

  useEffect(() => {
    const p = params.get("priority") as Priority | null;
    if (p && PRIORITIES.includes(p as Exclude<Priority, "None">)) {
      setPriorities([p]);
      setStatus("unresolved");
      setParams({}, { replace: true });
    }
  }, [params, setParams, setPriorities, setStatus]);

  const alerts = useMemo(() => items.filter((i) => i.alert), [items]);
  const counts = useMemo(() => {
    const c: Record<StatusFilter, number> = { unresolved: 0, open: 0, investigating: 0, resolved: 0, all: alerts.length };
    alerts.forEach((a) => {
      c[a.alert!.status] += 1;
      if (a.alert!.status !== "resolved") c.unresolved += 1;
    });
    return c;
  }, [alerts]);

  const shown = useMemo(() => {
    const t = query.trim().toLowerCase();
    return alerts.filter((i) => {
      const s = i.alert!.status;
      const statusOk = status === "all" || (status === "unresolved" ? s !== "resolved" : s === status);
      const prioOk = priorities.length === 0 || priorities.includes(i.priority);
      const textOk = !t || i.product_name.toLowerCase().includes(t) || i.product_id.toLowerCase().includes(t);
      return statusOk && prioOk && textOk;
    });
  }, [alerts, status, priorities, query]);

  if (loading) return <PageSkeleton />;
  if (error && !summary) return <LoadError message={error} />;
  if (!summary?.has_data) return <EmptyState />;

  const togglePriority = (p: Priority) =>
    setPriorities((cur) => (cur.includes(p) ? cur.filter((x) => x !== p) : [...cur, p]));

  return (
    <div className="space-y-4 sm:space-y-5">
      <p className="max-w-3xl text-ink-soft">
        Each alert is a possible discrepancy until someone checks the store. Start an investigation, count the locations,
        then resolve it with what the count showed.
      </p>

      <Panel title="Alerts" description={`${shown.length} shown`} bodyClassName="">
        <div className="space-y-3 border-b border-line px-4 py-3 sm:px-5">
          <div role="tablist" aria-label="Alert status" className="-mx-1 flex gap-1 overflow-x-auto">
            {STATUS_TABS.map((t) => (
              <button
                key={t.key}
                type="button"
                role="tab"
                aria-selected={status === t.key}
                onClick={() => setStatus(t.key)}
                className={`flex min-h-[40px] shrink-0 items-center gap-1.5 rounded px-3 text-base font-medium ${
                  status === t.key ? "bg-ledger text-white" : "text-ink-soft hover:bg-paper hover:text-ink"
                }`}
              >
                {t.label}
                <span className={`num rounded-sm px-1 text-sm ${status === t.key ? "bg-ledger-600" : "bg-paper"}`}>{counts[t.key]}</span>
              </button>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <div className="relative min-w-[220px] flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" aria-hidden />
              <label htmlFor="alert-search" className="sr-only">Search alerts by product</label>
              <input id="alert-search" type="search" className="field pl-9" placeholder="Search product or SKU" value={query} onChange={(e) => setQuery(e.target.value)} />
            </div>
            <fieldset className="flex flex-wrap items-center gap-2">
              <legend className="sr-only">Priority</legend>
              <span className="text-sm text-ink-soft" aria-hidden>Priority</span>
              {PRIORITIES.map((p) => (
                <label
                  key={p}
                  className={`flex min-h-[40px] cursor-pointer items-center gap-2 rounded border px-3 text-base ${
                    priorities.includes(p) ? "border-ledger bg-ledger text-white" : "border-line-strong bg-surface text-ink hover:bg-paper"
                  }`}
                >
                  <input type="checkbox" className="sr-only" checked={priorities.includes(p)} onChange={() => togglePriority(p)} />
                  {p}
                </label>
              ))}
              {priorities.length > 0 && (
                <button type="button" className="link text-sm" onClick={() => setPriorities([])}>
                  Any priority
                </button>
              )}
            </fieldset>
          </div>
        </div>

        {shown.length === 0 ? (
          <div className="px-5 py-10 text-center">
            <p className="text-ink">No alerts match these filters.</p>
            {status !== "all" && (
              <button type="button" className="link mt-1 text-sm" onClick={() => { setStatus("all"); setPriorities([]); setQuery(""); }}>
                Show all {alerts.length} alerts
              </button>
            )}
          </div>
        ) : (
          <ul className="divide-y divide-line">
            {shown.map((i) => (
              <li
                key={i.id}
                className={`grid gap-x-6 gap-y-2 px-4 py-3 sm:px-5 md:grid-cols-[minmax(0,1.3fr)_minmax(0,1.6fr)_auto] md:items-center ${
                  i.priority === "High" && i.alert!.status !== "resolved" ? "shadow-[inset_3px_0_0_#A94740]" : ""
                }`}
              >
                <div className="min-w-0">
                  <p className="flex flex-wrap items-baseline gap-x-2">
                    <span className="font-medium">{i.product_name}</span>
                    <ProductId id={i.product_id} />
                    <ChangeTag item={i} />
                  </p>
                  <p className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1">
                    <FindingTag finding={i.finding} />
                  </p>
                </div>
                <div className="min-w-0 text-sm text-ink-soft">
                  {i.alert!.status === "resolved" && i.alert!.resolution ? (
                    <p>
                      <span className="font-medium text-ink">{RESOLUTION_LABELS[i.alert!.resolution]}.</span>{" "}
                      {i.alert!.note}
                    </p>
                  ) : (
                    <p>{i.recommended_action}</p>
                  )}
                  {i.alert!.status !== "open" && <p className="mt-0.5 text-ink-faint">Updated {formatDateTime(i.alert!.updated_at)}</p>}
                </div>
                <div className="flex flex-wrap items-center gap-3 md:justify-end">
                  <PriorityBadge priority={i.priority} score={i.score} />
                  <StatusBadge status={i.alert!.status} />
                  <button type="button" className="btn-secondary min-h-[36px]" onClick={() => openItem(i.id)}>
                    {i.alert!.status === "open" ? "Investigate" : i.alert!.status === "investigating" ? "Resolve" : "View"}
                    <span className="sr-only"> {i.product_name}</span>
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </div>
  );
}
