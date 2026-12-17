// Interactive demonstration. Every change is sent to POST /api/analyse, which
// runs the same detection engine as the dashboard and stores nothing.
import { useEffect, useRef, useState } from "react";
import { Check, Minus, Plus } from "lucide-react";
import { api, ApiError } from "../services/api";
import type { AnalyseInput, AnalyseResult } from "../types";
import { FindingTag, PriorityBadge } from "../components/Badges";
import { StockBar, StockBarLegend } from "../components/StockBar";
import { formatMoney } from "../utils/format";
import { useInventoryData } from "../hooks/useInventoryData";
import { gsap, prefersReducedMotion } from "./motion";
import { Reveal } from "./Reveal";

type ScenarioKey = "coffee" | "milk" | "shampoo" | "sugar";

const SCENARIOS: Record<ScenarioKey, { label: string; note: string; row: AnalyseInput }> = {
  coffee: {
    label: "Coffee 200g",
    note: "Shelf empty, some stock in the backroom",
    row: { product_name: "Coffee 200g", unit_price: 210, opening_stock: 40, stock_received: 60, units_sold: 35, returns: 0, transfers_out: 0, adjustments: 0, recorded_stock: 65, shelf_count: 0, backroom_count: 42, period_days: 7 },
  },
  milk: {
    label: "Toned Milk 1L",
    note: "Nothing found anywhere",
    row: { product_name: "Toned Milk 1L", unit_price: 58, opening_stock: 164, stock_received: 26, units_sold: 98, returns: 2, transfers_out: 0, adjustments: 4, recorded_stock: 90, shelf_count: 0, backroom_count: 0, period_days: 7 },
  },
  shampoo: {
    label: "Shampoo 340ml",
    note: "Count is right, record is wrong",
    row: { product_name: "Shampoo 340ml", unit_price: 299, opening_stock: 16, stock_received: 12, units_sold: 14, returns: 1, transfers_out: 0, adjustments: 0, recorded_stock: 21, shelf_count: 9, backroom_count: 6, period_days: 7 },
  },
  sugar: {
    label: "Sugar 1kg",
    note: "Everything agrees",
    row: { product_name: "Sugar 1kg", unit_price: 48, opening_stock: 30, stock_received: 24, units_sold: 30, returns: 0, transfers_out: 0, adjustments: 0, recorded_stock: 24, shelf_count: 14, backroom_count: 10, period_days: 7 },
  },
};

const COUNT_FIELDS: { key: keyof AnalyseInput; label: string }[] = [
  { key: "recorded_stock", label: "Recorded stock" },
  { key: "shelf_count", label: "Shelf count" },
  { key: "backroom_count", label: "Backroom count" },
];
const TXN_FIELDS: { key: keyof AnalyseInput; label: string }[] = [
  { key: "opening_stock", label: "Opening stock" },
  { key: "stock_received", label: "Received" },
  { key: "returns", label: "Valid returns" },
  { key: "units_sold", label: "Sold" },
  { key: "transfers_out", label: "Transferred out" },
  { key: "adjustments", label: "Adjustments" },
];

export function DemoSection({ standalone = false }: { standalone?: boolean }) {
  // On /demo this is the page's main heading.
  const Heading = standalone ? "h1" : "h2";
  const { settings } = useInventoryData();
  const [scenario, setScenario] = useState<ScenarioKey>("coffee");
  const [row, setRow] = useState<AnalyseInput>(SCENARIOS.coffee.row);
  const [result, setResult] = useState<AnalyseResult | null>(null);
  const [status, setStatus] = useState<"idle" | "working" | "error">("working");
  const [error, setError] = useState("");
  const scoreRef = useRef<HTMLSpanElement>(null);
  const lastScore = useRef(0);

  // Debounced analysis; a newer request cancels the older one.
  useEffect(() => {
    const ctrl = new AbortController();
    setStatus("working");
    const t = window.setTimeout(async () => {
      try {
        const res = await api.analyse(row, ctrl.signal);
        if (ctrl.signal.aborted) return;
        setResult(res);
        setStatus("idle");
      } catch (err) {
        if (ctrl.signal.aborted) return;
        setStatus("error");
        setError(err instanceof ApiError ? err.message : "The analysis could not run.");
      }
    }, 220);
    return () => {
      window.clearTimeout(t);
      ctrl.abort();
    };
  }, [row]);

  // Count the score up or down so the change is visible.
  useEffect(() => {
    if (!result || !scoreRef.current) return;
    const el = scoreRef.current;
    if (prefersReducedMotion()) {
      el.textContent = String(result.score);
      lastScore.current = result.score;
      return;
    }
    const state = { v: lastScore.current };
    const tween = gsap.to(state, {
      v: result.score,
      duration: 0.5,
      ease: "power2.out",
      onUpdate: () => {
        el.textContent = String(Math.round(state.v));
      },
    });
    lastScore.current = result.score;
    return () => {
      tween.kill();
    };
  }, [result]);

  function choose(key: ScenarioKey) {
    setScenario(key);
    setRow(SCENARIOS[key].row);
  }

  function setField(key: keyof AnalyseInput, value: number) {
    const min = key === "adjustments" ? -9999 : 0;
    const v = Number.isFinite(value) ? Math.max(min, Math.min(9999, Math.round(value))) : 0;
    setRow((r) => ({ ...r, [key]: v }));
  }

  const edited = JSON.stringify(row) !== JSON.stringify(SCENARIOS[scenario].row);
  const r = result;
  const flags = new Set(r?.flags ?? []);

  return (
    <section id="demo" aria-labelledby="demo-title" className={`scroll-mt-20 border-y border-line ${standalone ? "bg-paper" : "bg-surface"}`}>
      <div className="mx-auto max-w-[1200px] px-5 py-16 sm:px-8 lg:py-24">
        <Reveal className="grid gap-4 lg:grid-cols-[1fr_1fr] lg:gap-16">
          <Heading id="demo-title" className="font-display text-[clamp(2rem,4vw,3rem)] font-bold leading-[1.05]">
            Try it on one product
          </Heading>
          <div className="self-end">
            <p className="max-w-prose text-md leading-relaxed text-ink-soft">
              Pick a scenario or change the counts. Each change runs the same detection engine the dashboard uses.
            </p>
            <p className="mt-2 inline-block rounded-sm bg-amber-tint px-2 py-1 text-sm text-ink">
              Demonstration with synthetic numbers, not retailer data. Nothing is saved.
            </p>
          </div>
        </Reveal>

        <div className="mt-10 grid gap-6 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)] lg:gap-8">
          {/* ------------------------------------------------------ inputs */}
          <div className="space-y-6">
            <fieldset>
              <legend className="label">Scenario</legend>
              <div className="grid grid-cols-2 gap-2">
                {(Object.keys(SCENARIOS) as ScenarioKey[]).map((k) => (
                  <label
                    key={k}
                    className={`flex min-h-[64px] cursor-pointer flex-col justify-center rounded-md border px-3 py-2 ${
                      scenario === k ? "border-forest bg-forest-tint" : "border-line-strong bg-surface hover:border-ink-faint"
                    }`}
                  >
                    <input type="radio" name="scenario" value={k} checked={scenario === k} onChange={() => choose(k)} className="sr-only" />
                    <span className="font-medium text-ink">{SCENARIOS[k].label}</span>
                    <span className="text-sm text-ink-soft">{SCENARIOS[k].note}</span>
                  </label>
                ))}
              </div>
            </fieldset>

            <fieldset>
              <legend className="label">Counts</legend>
              <div className="space-y-2">
                {COUNT_FIELDS.map((f) => (
                  <Stepper key={f.key} id={`demo-${f.key}`} label={f.label} value={row[f.key] as number} onChange={(v) => setField(f.key, v)} />
                ))}
              </div>
            </fieldset>

            <details className="group rounded-md border border-line bg-surface">
              <summary className="flex min-h-[48px] cursor-pointer list-none items-center justify-between px-4 font-medium">
                Transactions for the week
                <span aria-hidden className="text-ink-faint transition-transform group-open:rotate-45">
                  <Plus className="h-4 w-4" />
                </span>
              </summary>
              <div className="space-y-2 border-t border-line p-4">
                {TXN_FIELDS.map((f) => (
                  <Stepper key={f.key} id={`demo-${f.key}`} label={f.label} value={row[f.key] as number} onChange={(v) => setField(f.key, v)} min={f.key === "adjustments" ? -9999 : 0} />
                ))}
                <Stepper id="demo-price" label="Unit price (₹)" value={row.unit_price} onChange={(v) => setField("unit_price", v)} />
              </div>
            </details>

            {edited && (
              <button type="button" className="btn-ghost" onClick={() => setRow(SCENARIOS[scenario].row)}>
                Reset {SCENARIOS[scenario].label}
              </button>
            )}
          </div>

          {/* ------------------------------------------------------ results */}
          <div className="rounded-md border border-ledger bg-paper" aria-busy={status === "working"}>
            <p className="sr-only" aria-live="polite">
              {r && status === "idle" ? `${r.finding_label}, priority ${r.priority}, score ${r.score}. ${r.recommended_action}` : ""}
            </p>
            <div className="flex items-center justify-between gap-3 rounded-t-md bg-ledger px-5 py-3 text-white">
              <p className="font-semibold">What STOCKSENTRY sees</p>
              <p className="text-sm text-ledger-300">{status === "working" ? "Analysing…" : status === "error" ? "Not available" : "Live engine result"}</p>
            </div>

            {status === "error" ? (
              <div className="p-5" role="alert">
                <p className="font-medium text-critical">{error}</p>
                <p className="mt-1 text-ink-soft">The demo needs the STOCKSENTRY server. Start the backend and try again.</p>
              </div>
            ) : !r ? (
              <div className="space-y-3 p-5">
                <div className="skeleton h-16" />
                <div className="skeleton h-6" />
                <div className="skeleton h-24" />
              </div>
            ) : (
              <div className={`space-y-5 p-5 transition-opacity ${status === "working" ? "opacity-70" : ""}`}>
                <dl className="grid grid-cols-3 divide-x divide-line rounded border border-line bg-surface">
                  <Num label="System record" value={row.recorded_stock} />
                  <Num label="Expected" value={r.expected_stock} />
                  <Num label="Counted" value={r.physical_stock} />
                </dl>

                <div className="space-y-2">
                  <StockBar
                    item={{ recorded_stock: row.recorded_stock, expected_stock: r.expected_stock, shelf_count: row.shelf_count, backroom_count: row.backroom_count, physical_stock: r.physical_stock }}
                    size="lg"
                  />
                  <StockBarLegend />
                </div>

                <ul className="space-y-2">
                  <CheckRow on={flags.has("SHELF_EMPTY_RECORD_POSITIVE")} text="Shelf is empty while the system shows stock" />
                  <CheckRow
                    on={flags.has("BACKROOM_AVAILABLE")}
                    text={flags.has("BACKROOM_AVAILABLE") ? `Backroom can refill the shelf: ${row.backroom_count} units` : "Backroom stock available to refill the shelf"}
                  />
                  <CheckRow
                    on={r.unaccounted_units > 0}
                    text={
                      r.unaccounted_units > 0
                        ? `Still to reconcile: ${r.unaccounted_units} units on record not located (${formatMoney(r.value_at_risk, settings?.currency)})`
                        : "No units left to reconcile"
                    }
                  />
                </ul>

                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
                  <FindingTag finding={r.finding} />
                  <div className="flex items-center gap-3">
                    <PriorityBadge priority={r.priority} />
                    <span className="num font-display text-2xl font-bold">
                      <span ref={scoreRef}>{r.score}</span>
                      <span className="text-sm font-normal text-ink-faint"> / 100</span>
                    </span>
                  </div>
                </div>

                <div className="rounded border border-forest/30 bg-forest-tint px-4 py-3">
                  <p className="text-sm font-medium text-forest-dark">Recommended action</p>
                  <p className="mt-1 text-ink">{r.recommended_action}</p>
                </div>

                <details className="group">
                  <summary className="flex min-h-[44px] cursor-pointer list-none items-center gap-2 font-medium text-forest">
                    <span aria-hidden className="transition-transform group-open:rotate-90">›</span>
                    Why this result
                  </summary>
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-ink-soft">
                    {r.reasons.map((x) => (
                      <li key={x}>{x}</li>
                    ))}
                  </ul>
                  <table className="mt-4 w-full text-left text-sm">
                    <caption className="sr-only">Score breakdown</caption>
                    <tbody>
                      {r.score_breakdown.map((f) => (
                        <tr key={f.factor} className="border-t border-line">
                          <td className="py-1.5 pr-3">{f.factor}</td>
                          <td className="num py-1.5 text-right text-ink-soft">
                            {f.points} / {f.max_points}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </details>
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}

function Stepper({ id, label, value, onChange, min = 0 }: { id: string; label: string; value: number; onChange: (v: number) => void; min?: number }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <label htmlFor={id} className="text-ink">
        {label}
      </label>
      <div className="flex items-center">
        <button type="button" className="btn-secondary h-11 w-11 rounded-r-none px-0" aria-label={`Decrease ${label}`} onClick={() => onChange(value - 1)} disabled={value <= min}>
          <Minus className="h-4 w-4" aria-hidden />
        </button>
        <input
          id={id}
          type="number"
          inputMode="numeric"
          className="num h-11 w-20 border-y border-line-strong bg-surface text-center text-md focus:border-forest focus:outline-none focus:ring-2 focus:ring-forest/25"
          value={value}
          min={min}
          onChange={(e) => onChange(e.target.value === "" ? 0 : Number(e.target.value))}
        />
        <button type="button" className="btn-secondary h-11 w-11 rounded-l-none px-0" aria-label={`Increase ${label}`} onClick={() => onChange(value + 1)}>
          <Plus className="h-4 w-4" aria-hidden />
        </button>
      </div>
    </div>
  );
}

function Num({ label, value }: { label: string; value: number }) {
  return (
    <div className="px-3 py-2.5">
      <dt className="text-sm text-ink-soft">{label}</dt>
      <dd className="num font-display text-2xl font-bold">{value}</dd>
    </div>
  );
}

function CheckRow({ on, text }: { on: boolean; text: string }) {
  return (
    <li className={`flex items-start gap-2.5 ${on ? "text-ink" : "text-ink-faint"}`}>
      <span
        aria-hidden
        className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border ${on ? "border-forest bg-forest text-white" : "border-line-strong"}`}
      >
        {on && <Check className="h-3 w-3" />}
      </span>
      <span>
        <span className="sr-only">{on ? "Yes: " : "No: "}</span>
        {text}
      </span>
    </li>
  );
}
