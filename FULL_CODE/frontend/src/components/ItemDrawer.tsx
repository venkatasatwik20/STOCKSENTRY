// Product detail panel: the full explanation for one product, plus the
// alert workflow (start investigation -> resolve with outcome -> reopen).
import { ProductId } from "./Common";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { X } from "lucide-react";
import { useInventoryData } from "../hooks/useInventoryData";
import { useToast } from "../hooks/useToast";
import { ApiError } from "../services/api";
import type { Item, Resolution } from "../types";
import { formatDateTime, formatMoney, formatNumber } from "../utils/format";
import { RESOLUTION_HELP, RESOLUTION_LABELS } from "../utils/labels";
import { ChangeTag, FindingTag, PriorityBadge, StatusBadge } from "./Badges";
import { ProductHistory } from "./ProductHistory";
import { StockBar, StockBarLegend } from "./StockBar";

export function ItemDrawer() {
  const { selectedItemId, itemById, closeItem } = useInventoryData();
  const item = selectedItemId !== null ? itemById(selectedItemId) : undefined;
  const closeRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLElement>(null);
  const returnFocus = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (selectedItemId === null) return;
    returnFocus.current = document.activeElement as HTMLElement | null;
    closeRef.current?.focus();
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden"; // the page behind the panel should not scroll
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        closeItem();
        return;
      }
      if (e.key !== "Tab" || !panelRef.current) return;
      // Keep keyboard focus inside the dialog.
      const focusable = panelRef.current.querySelectorAll<HTMLElement>(
        'button:not([disabled]), [href], input:not([disabled]), textarea:not([disabled]), select:not([disabled]), summary, [tabindex]:not([tabindex="-1"])',
      );
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = previousOverflow;
      returnFocus.current?.focus?.();
    };
  }, [selectedItemId, closeItem]);

  if (selectedItemId === null) return null;

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-ledger/30" onClick={closeItem}>
      <aside
        ref={panelRef}
        data-lenis-prevent
        role="dialog"
        aria-modal="true"
        aria-labelledby="drawer-title"
        className="drawer-in flex h-[100dvh] w-full max-w-[560px] flex-col bg-surface shadow-drawer"
        onClick={(e) => e.stopPropagation()}
      >
        <header className="flex items-start justify-between gap-3 border-b border-line px-5 py-4">
          <div className="min-w-0">
            <h2 id="drawer-title" className="text-lg font-semibold">
              {item ? item.product_name : "Product not found"}
            </h2>
            {item && (
              <p className="mt-0.5 text-sm text-ink-faint">
                {item.product_id.startsWith("SYN-") ? (
                  item.category
                ) : (
                  <>
                    <ProductId id={item.product_id} />
                    <span className="mx-2">/</span>
                    {item.category}
                  </>
                )}
              </p>
            )}
          </div>
          <button
            ref={closeRef}
            type="button"
            onClick={closeItem}
            className="btn-ghost -mr-2 h-11 w-11 px-0"
            aria-label="Close product details"
          >
            <X className="h-5 w-5" aria-hidden />
          </button>
        </header>
        {item ? (
          <DrawerBody item={item} />
        ) : (
          <p className="p-5 text-ink-soft">This product is not in the current snapshot. It may have been replaced by a new upload.</p>
        )}
      </aside>
    </div>
  );
}

function DrawerBody({ item }: { item: Item }) {
  const { settings } = useInventoryData();
  const currency = settings?.currency ?? "INR";
  const stats: [string, string][] = [
    ["System record", formatNumber(item.recorded_stock)],
    ["Expected from transactions", formatNumber(item.expected_stock)],
    ["Counted (shelf + backroom)", `${formatNumber(item.physical_stock)}  (${item.shelf_count} + ${item.backroom_count})`],
    ["On record, not located", formatNumber(item.unaccounted_units)],
    ["Value at risk (estimate)", formatMoney(item.value_at_risk, currency)],
    ["Sales velocity", `${item.sales_velocity} units/day`],
  ];

  return (
    <div className="flex-1 overflow-y-auto overscroll-contain">
      <section className="space-y-4 border-b border-line px-5 py-4">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <FindingTag finding={item.finding} />
          <PriorityBadge priority={item.priority} score={item.score} />
          <StatusBadge status={item.alert?.status ?? null} />
          <ChangeTag item={item} />
        </div>
        <div className="rounded border border-forest/30 bg-forest-tint px-4 py-3">
          <p className="text-sm font-medium text-forest-dark">Recommended action</p>
          <p className="mt-1 text-ink">{item.recommended_action}</p>
        </div>
        {item.alert && <AlertActions item={item} />}
      </section>

      <section className="space-y-3 border-b border-line px-5 py-4" aria-label="Stock position">
        <h3 className="font-semibold">Where the stock is</h3>
        <StockBar item={item} size="lg" />
        <StockBarLegend />
        <dl className="grid grid-cols-1 gap-x-6 gap-y-1.5 pt-1 sm:grid-cols-2">
          {stats.map(([k, v]) => (
            <div key={k} className="flex justify-between gap-3 border-b border-dashed border-line py-1">
              <dt className="text-ink-soft">{k}</dt>
              <dd className="num whitespace-pre text-right font-medium">{v}</dd>
            </div>
          ))}
        </dl>
      </section>

      <ProductHistory item={item} />

      <section className="space-y-2 border-b border-line px-5 py-4">
        <h3 className="font-semibold">Why it was flagged</h3>
        <ul className="list-disc space-y-1.5 pl-5 text-ink">
          {item.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      </section>

      <section className="space-y-2 border-b border-line px-5 py-4">
        <div className="flex items-baseline justify-between gap-3">
          <h3 className="font-semibold">Priority score</h3>
          <span className="num text-lg font-semibold">{item.score}<span className="text-sm font-normal text-ink-faint"> / 100</span></span>
        </div>
        <p className="text-sm text-ink-faint">A ranking aid for deciding what to count first. It is not a probability.</p>
        <table className="w-full text-left">
          <tbody>
            {item.score_breakdown.map((f) => (
              <tr key={f.factor} className="border-t border-line align-top">
                <td className="py-2 pr-3">
                  <p className="font-medium">{f.factor}</p>
                  <p className="text-sm text-ink-soft">{f.detail}</p>
                </td>
                <td className="w-28 py-2">
                  <div className="h-1.5 w-full bg-paper" aria-hidden>
                    <div className="h-full bg-ink-soft" style={{ width: `${(f.points / f.max_points) * 100}%` }} />
                  </div>
                  <p className="num mt-1 text-right text-sm text-ink-soft">
                    {f.points} of {f.max_points}
                  </p>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="space-y-2 px-5 py-4">
        <h3 className="font-semibold">Reconciliation for this period ({item.period_days} days)</h3>
        <table className="w-full max-w-sm">
          <tbody className="[&_td]:py-1">
            <LedgerRow label="Opening stock" value={item.opening_stock} />
            <LedgerRow label="Received" value={item.stock_received} sign="+" />
            <LedgerRow label="Valid returns" value={item.returns} sign="+" />
            <LedgerRow label="Sold" value={item.units_sold} sign="−" />
            <LedgerRow label="Transferred out" value={item.transfers_out} sign="−" />
            <LedgerRow label="Recorded adjustments" value={item.adjustments} sign="−" />
            <tr className="border-t-2 border-ink font-semibold">
              <td>Expected stock</td>
              <td className="num text-right">{item.expected_stock}</td>
            </tr>
          </tbody>
        </table>
        {item.scenario && item.scenario !== "Normal" && (
          <p className="pt-2 text-sm text-ink-faint">Synthetic test label: {item.scenario}</p>
        )}
      </section>
    </div>
  );
}

function LedgerRow({ label, value, sign }: { label: string; value: number; sign?: "+" | "−" }) {
  return (
    <tr>
      <td className="text-ink-soft">{label}</td>
      <td className="num text-right">
        {sign && <span className="mr-1 text-ink-faint">{sign}</span>}
        {value}
      </td>
    </tr>
  );
}

function AlertActions({ item }: { item: Item }) {
  const alert = item.alert!;
  const { updateAlert } = useInventoryData();
  const { notify } = useToast();
  const [mode, setMode] = useState<"idle" | "resolving">("idle");
  const [resolution, setResolution] = useState<Resolution | "">("");
  const [note, setNote] = useState(alert.note);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setMode("idle");
    setNote(alert.note);
    setResolution("");
    setError(null);
  }, [alert.id, alert.status, alert.note]);

  async function send(status: "open" | "investigating" | "resolved", successTitle: string) {
    if (pending) return; // guards double clicks
    setPending(true);
    setError(null);
    try {
      await updateAlert(alert.id, { status, note, resolution: status === "resolved" ? (resolution as Resolution) : null });
      notify("success", successTitle, item.product_name);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The alert could not be updated.");
    } finally {
      setPending(false);
    }
  }

  function submitResolution(e: FormEvent) {
    e.preventDefault();
    if (!resolution) {
      setError("Choose what the count showed.");
      return;
    }
    if (resolution === "confirmed_loss" && !note.trim()) {
      setError("Add a note describing the confirmed loss.");
      return;
    }
    void send("resolved", "Alert resolved");
  }

  if (alert.status === "resolved") {
    return (
      <div className="space-y-2 rounded border border-line px-4 py-3">
        <p>
          <span className="font-medium">Resolved:</span> {alert.resolution ? RESOLUTION_LABELS[alert.resolution] : "No outcome recorded"}
        </p>
        {alert.note && <p className="text-sm text-ink-soft">Note: {alert.note}</p>}
        <p className="text-sm text-ink-faint">Updated {formatDateTime(alert.updated_at)}</p>
        {error && <p className="text-sm text-critical" role="alert">{error}</p>}
        <button type="button" className="btn-secondary" disabled={pending} onClick={() => send("open", "Alert reopened")}>
          {pending ? "Reopening…" : "Reopen alert"}
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {mode === "idle" ? (
        <>
          <div>
            <label htmlFor="alert-note" className="label">
              Investigation note (optional)
            </label>
            <textarea
              id="alert-note"
              className="field min-h-[72px] py-2"
              maxLength={1000}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="For example: counted aisle 4 and the receiving bay"
            />
          </div>
          {error && <p className="text-sm text-critical" role="alert">{error}</p>}
          <div className="flex flex-wrap gap-2">
            {alert.status === "open" ? (
              <button type="button" className="btn-primary" disabled={pending} onClick={() => send("investigating", "Marked as under investigation")}>
                {pending ? "Saving…" : "Start investigation"}
              </button>
            ) : (
              <button type="button" className="btn-secondary" disabled={pending || note === alert.note} onClick={() => send("investigating", "Note saved")}>
                {pending ? "Saving…" : "Save note"}
              </button>
            )}
            <button type="button" className={alert.status === "open" ? "btn-secondary" : "btn-primary"} disabled={pending} onClick={() => setMode("resolving")}>
              Resolve…
            </button>
          </div>
          {alert.status === "investigating" && (
            <p className="text-sm text-ink-faint">Under investigation since {formatDateTime(alert.updated_at)}</p>
          )}
        </>
      ) : (
        <form onSubmit={submitResolution} className="space-y-3 rounded border border-line p-4">
          <fieldset>
            <legend className="label">What did the physical check show?</legend>
            <div className="space-y-1">
              {(Object.keys(RESOLUTION_LABELS) as Resolution[]).map((r) => (
                <label key={r} className="flex min-h-[44px] cursor-pointer items-start gap-3 rounded px-2 py-2 hover:bg-paper">
                  <input
                    type="radio"
                    name="resolution"
                    value={r}
                    checked={resolution === r}
                    onChange={() => setResolution(r)}
                    className="mt-1 h-4 w-4 accent-forest"
                  />
                  <span>
                    <span className="block font-medium">{RESOLUTION_LABELS[r]}</span>
                    <span className="block text-sm text-ink-soft">{RESOLUTION_HELP[r]}</span>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>
          <div>
            <label htmlFor="resolve-note" className="label">
              Note {resolution === "confirmed_loss" ? "(required)" : "(optional)"}
            </label>
            <textarea
              id="resolve-note"
              className="field min-h-[72px] py-2"
              maxLength={1000}
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
          </div>
          {error && <p className="text-sm text-critical" role="alert">{error}</p>}
          <div className="flex flex-wrap gap-2">
            <button type="submit" className="btn-primary" disabled={pending}>
              {pending ? "Resolving…" : "Resolve alert"}
            </button>
            <button type="button" className="btn-ghost" disabled={pending} onClick={() => setMode("idle")}>
              Cancel
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
