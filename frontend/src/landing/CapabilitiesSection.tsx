import { ProductId } from "../components/Common";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useInventoryData } from "../hooks/useInventoryData";
import { StockBar, StockBarLegend } from "../components/StockBar";
import { FINDING_COLORS, FINDING_LABELS, FINDING_ORDER } from "../utils/labels";
import { Reveal } from "./Reveal";

export function CapabilitiesSection() {
  const { items } = useInventoryData();
  const top = items.filter((i) => i.score > 0)[0];

  return (
    <section id="capabilities" aria-labelledby="cap-title" className="scroll-mt-20">
      <div className="mx-auto max-w-[1200px] px-5 py-16 sm:px-8 lg:py-24">
        <Reveal className="flex flex-wrap items-end justify-between gap-6">
          <h2 id="cap-title" className="max-w-2xl font-display text-[clamp(2rem,4vw,3rem)] font-bold leading-[1.05]">
            What the platform does
          </h2>
          <a href="#demo" className="btn-secondary min-h-[44px]">
            Try the interactive demo
          </a>
        </Reveal>

        <div className="mt-12 grid gap-x-10 gap-y-12 lg:grid-cols-12">
          {/* 1. Reconciliation */}
          <Capability className="lg:col-span-7" title="Inventory reconciliation" body="Rebuilds what should be in the store from every stock movement, then compares it with the system record and the count.">
            <table className="w-full max-w-md text-left">
              <caption className="sr-only">Example reconciliation for Coffee 200g (synthetic)</caption>
              <tbody className="[&_td]:py-1.5">
                <LedgerRow label="Opening stock" value="40" />
                <LedgerRow label="Received" value="+ 60" />
                <LedgerRow label="Valid returns" value="+ 0" />
                <LedgerRow label="Sold" value="− 35" />
                <LedgerRow label="Transfers and adjustments" value="− 0" />
                <tr className="border-t-2 border-ink font-semibold">
                  <td>Expected stock</td>
                  <td className="num text-right">65</td>
                </tr>
                <tr className="text-ink-soft">
                  <td>System record</td>
                  <td className="num text-right">65</td>
                </tr>
                <tr className="text-critical">
                  <td>Counted on shelf + backroom</td>
                  <td className="num text-right font-semibold">0 + 42</td>
                </tr>
              </tbody>
            </table>
          </Capability>

          {/* 2 + 3. Shelf and backroom */}
          <Capability
            className="lg:col-span-5"
            title="Shelf availability and backroom visibility"
            body="Shelf and backroom are counted separately, so an empty shelf with stock behind the door becomes a replenishment task, not a false alarm."
          >
            <div className="space-y-3 rounded-md border border-line bg-surface p-4">
              <p className="text-sm font-medium">Coffee 200g, synthetic example</p>
              <StockBar item={{ recorded_stock: 65, expected_stock: 65, shelf_count: 0, backroom_count: 42, physical_stock: 42 }} size="lg" />
              <StockBarLegend />
            </div>
          </Capability>

          {/* 4. Detection */}
          <Capability
            className="lg:col-span-5"
            title="Discrepancy detection"
            body="Every product lands in exactly one finding, checked in a fixed order so the result is predictable and testable."
          >
            <ul className="grid gap-x-4 gap-y-2 sm:grid-cols-2">
              {FINDING_ORDER.map((f) => (
                <li key={f} className="flex items-center gap-2 text-sm">
                  <span aria-hidden className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: FINDING_COLORS[f] }} />
                  {FINDING_LABELS[f]}
                </li>
              ))}
            </ul>
          </Capability>

          {/* 5. Scoring */}
          <Capability
            className="lg:col-span-7"
            title="Explainable priority scoring"
            body="Five capped factors add up to a 0–100 score. Every alert shows its own breakdown. It ranks what to count first; it is not a probability."
          >
            {top ? (
              <figure className="rounded-md border border-line bg-surface p-4">
                <figcaption className="mb-3 flex items-baseline justify-between gap-3 text-sm">
                  <span>
                    <span className="font-semibold">{top.product_name}</span> <ProductId id={top.product_id} />
                  </span>
                  <span className="num font-display text-lg font-bold">
                    {top.score}
                    <span className="text-sm font-normal text-ink-faint"> / 100</span>
                  </span>
                </figcaption>
                <ul className="grid gap-x-6 gap-y-2.5 sm:grid-cols-2">
                  {top.score_breakdown.map((f) => (
                    <li key={f.factor}>
                      <div className="flex justify-between text-sm">
                        <span>{f.factor}</span>
                        <span className="num text-ink-soft">
                          {f.points} / {f.max_points}
                        </span>
                      </div>
                      <div className="mt-1 h-1.5 bg-paper" aria-hidden>
                        <div className="h-full bg-ledger-600" style={{ width: `${(f.points / f.max_points) * 100}%` }} />
                      </div>
                    </li>
                  ))}
                </ul>
                <p className="mt-3 text-xs text-ink-faint">Live from the synthetic demo dataset.</p>
              </figure>
            ) : (
              <p className="text-sm text-ink-soft">Load the demo data in the dashboard to see a live breakdown here.</p>
            )}
          </Capability>

          {/* 6. Alerts */}
          <Capability
            className="lg:col-span-6"
            title="Actionable alerts"
            body="Each flagged product carries a recommended action. Alerts stay suspected until someone checks the store and records what they found."
          >
            <ol className="flex flex-wrap items-center gap-2 text-sm" aria-label="Alert states">
              {["Open", "Under investigation", "Resolved"].map((s, i) => (
                <li key={s} className="flex items-center gap-2">
                  <span className="rounded border border-line-strong bg-surface px-2.5 py-1 font-medium">{s}</span>
                  {i < 2 && <span aria-hidden className="text-ink-faint">→</span>}
                </li>
              ))}
            </ol>
            <p className="mt-3 text-sm text-ink-soft">
              Outcomes: stock found, record corrected, loss confirmed (with a note), or no discrepancy on recount.
            </p>
          </Capability>

          {/* 7. Reports */}
          <Capability
            className="lg:col-span-6"
            title="Inventory reports"
            body="Export the discrepancies, filtered by priority and status, as a CSV that opens in Excel or Google Sheets."
          >
            <div className="overflow-hidden rounded-md border border-line bg-surface">
              <div className="grid grid-cols-4 border-b border-line bg-paper px-3 py-1.5 text-xs font-medium text-ink-soft">
                <span>product</span>
                <span>finding</span>
                <span>score</span>
                <span>action</span>
              </div>
              <div className="grid grid-cols-4 px-3 py-2 text-xs text-ink">
                <span className="truncate">Toned Milk 1L</span>
                <span className="truncate">Phantom</span>
                <span className="num">100</span>
                <span className="truncate">Count every location…</span>
              </div>
            </div>
            <Link to="/reports" className="link mt-3 inline-block text-sm">
              Open reports in the dashboard
            </Link>
          </Capability>
        </div>
      </div>
    </section>
  );
}

function Capability({ title, body, children, className = "" }: { title: string; body: string; children: ReactNode; className?: string }) {
  return (
    <Reveal className={`border-t border-ink pt-5 ${className}`}>
      <h3 className="font-display text-xl font-bold">{title}</h3>
      <p className="mt-2 max-w-prose text-ink-soft">{body}</p>
      <div className="mt-5">{children}</div>
    </Reveal>
  );
}

function LedgerRow({ label, value }: { label: string; value: string }) {
  return (
    <tr>
      <td className="text-ink-soft">{label}</td>
      <td className="num text-right">{value}</td>
    </tr>
  );
}
