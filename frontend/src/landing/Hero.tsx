import { useRef } from "react";
import { Link } from "react-router-dom";
import { BarChart3, Bell, FileText, LayoutGrid, Package } from "lucide-react";
import { useInventoryData } from "../hooks/useInventoryData";
import { FindingTag, PriorityBadge } from "../components/Badges";
import { StockBar } from "../components/StockBar";
import { BrandMark } from "./BrandMark";
import { gsap, prefersReducedMotion, useGSAP } from "./motion";
import { formatMoney, formatNumber } from "../utils/format";
import { FINDING_COLORS } from "../utils/labels";
import type { Finding } from "../types";

export function Hero() {
  const root = useRef<HTMLElement>(null);

  // One orchestrated entrance: copy first, then the product rises into place.
  useGSAP(
    () => {
      if (prefersReducedMotion()) return;
      const tl = gsap.timeline({ defaults: { ease: "power3.out" } });
      tl.from("[data-hero-copy] > *", { y: 18, opacity: 0, duration: 0.6, stagger: 0.07, clearProps: "transform,opacity" }).from(
        "[data-hero-preview]",
        { y: 48, opacity: 0, duration: 0.9, clearProps: "transform,opacity" },
        "-=0.35",
      );
      // Rows exist only once the demo data has loaded (usually instantly from cache).
      const rows = gsap.utils.toArray<HTMLElement>("[data-preview-row]");
      if (rows.length) tl.from(rows, { opacity: 0, x: -8, duration: 0.4, stagger: 0.06, clearProps: "transform,opacity" }, "-=0.45");
    },
    { scope: root },
  );

  return (
    <section ref={root} aria-labelledby="hero-title" className="overflow-hidden">
      <div className="mx-auto max-w-[1200px] px-5 pb-10 pt-10 sm:px-8 lg:pt-16">
        <div data-hero-copy className="grid gap-x-12 gap-y-6 lg:grid-cols-[1.25fr_1fr] lg:items-end">
          <p className="text-sm font-semibold uppercase tracking-[0.14em] text-forest lg:col-span-2">Retail inventory intelligence</p>
          <h1 id="hero-title" className="font-display text-[clamp(2.5rem,6.2vw,4.6rem)] font-bold leading-[1.02] text-ink">
            Your inventory says it&rsquo;s there.
            <br />
            Is it really?
          </h1>
          <div className="lg:pb-2">
            <p className="max-w-[34rem] text-md leading-relaxed text-ink-soft sm:text-[1.0625rem]">
              For supermarkets and retail stores: STOCKSENTRY finds the products your system says are in stock but customers
              cannot buy, explains why, and tells your team what to check first.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link to="/overview" className="btn-primary min-h-[48px] px-5 text-md">
                Open the live dashboard
              </Link>
              <a href="#demo" className="btn-secondary min-h-[48px] px-5 text-md">
                Try it on one product
              </a>
            </div>
            <p className="mt-4 text-sm text-ink-faint">Working prototype on synthetic data. No sign-up needed.</p>
          </div>
        </div>

        <div id="platform" data-hero-preview className="mt-10 scroll-mt-20 lg:mt-14">
          <ProductPreview />
        </div>
      </div>
    </section>
  );
}

/** A compact, read-only view of the real dashboard, fed by the running app. */
function ProductPreview() {
  const { summary, items, settings, loading } = useInventoryData();
  const currency = settings?.currency ?? "INR";
  const flagged = items.filter((i) => i.score > 0);
  const queue = flagged.filter((i) => i.alert && i.alert.status !== "resolved").slice(0, 3);
  const rows = flagged.slice(0, 5);
  const scaleMax = Math.max(1, ...rows.map((r) => Math.max(r.recorded_stock, r.physical_stock, r.expected_stock)));
  const total = summary?.total_products || 1;

  return (
    <figure className="overflow-hidden rounded-md border border-ledger bg-ledger shadow-[0_24px_60px_-24px_rgba(32,41,35,0.45)]">
      {/* window bar */}
      <div className="flex items-center justify-between gap-3 px-4 py-2.5">
        <div className="flex items-center gap-3">
          <span className="origin-left scale-[0.8]">
            <BrandMark tone="light" />
          </span>
          <span className="hidden text-sm text-ledger-300 sm:inline">Overview</span>
        </div>
        <span className="whitespace-nowrap rounded-sm bg-amber-fill/20 px-2 py-0.5 text-xs font-medium text-[#F3D9AE]">Synthetic demo data</span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-[52px_1fr]">
        <div aria-hidden className="hidden flex-col items-center gap-4 pt-4 text-ledger-300 md:flex">
          <LayoutGrid className="h-[18px] w-[18px] text-white" />
          <Package className="h-[18px] w-[18px]" />
          <Bell className="h-[18px] w-[18px]" />
          <BarChart3 className="h-[18px] w-[18px]" />
          <FileText className="h-[18px] w-[18px]" />
        </div>

        <div className="min-w-0 rounded-tl-md bg-paper p-3 sm:p-4">
          {loading ? (
            <div className="space-y-3" aria-busy="true" aria-label="Loading preview">
              <div className="skeleton h-20" />
              <div className="skeleton h-48" />
            </div>
          ) : !summary?.has_data ? (
            <div className="px-4 py-10 text-center">
              <p className="text-ink">No snapshot loaded in this instance yet.</p>
              <Link to="/overview" className="link mt-2 inline-block">
                Open the dashboard to load the demo data
              </Link>
            </div>
          ) : (
            <div className="space-y-3">
              <dl className="grid grid-cols-2 border border-line bg-surface lg:grid-cols-4">
                <Kpi label="Products analysed" value={formatNumber(summary.total_products)} />
                <Kpi label="Need verification" value={formatNumber(summary.requiring_verification)} className="border-l border-line" />
                <Kpi
                  label="High-priority alerts"
                  value={formatNumber(summary.open_high_priority)}
                  tone="critical"
                  className="border-t border-line lg:border-l lg:border-t-0"
                />
                <Kpi
                  label="Inventory at risk (estimate)"
                  value={formatMoney(summary.value_at_risk, currency)}
                  className="border-l border-t border-line lg:border-t-0"
                />
              </dl>

              <div className="grid gap-3 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.6fr)]">
                <section className="border border-line bg-surface" aria-label="Verify first">
                  <header className="flex items-center justify-between border-b border-line px-3 py-2">
                    <p className="text-sm font-semibold">Verify first</p>
                    <p className="text-xs text-ink-faint">Highest score</p>
                  </header>
                  <ul>
                    {queue.map((i) => (
                      <li key={i.id} data-preview-row className="border-b border-line px-3 py-2 last:border-0">
                        <div className="flex items-start justify-between gap-2">
                          <p className="min-w-0 truncate text-sm font-medium">{i.product_name}</p>
                          <PriorityBadge priority={i.priority} score={i.score} />
                        </div>
                        <FindingTag finding={i.finding} />
                      </li>
                    ))}
                  </ul>
                  <div className="border-t border-line px-3 py-2.5">
                    <p className="mb-1.5 text-xs text-ink-soft">Inventory health</p>
                    <div className="flex h-2 gap-px overflow-hidden rounded-sm" aria-hidden>
                      {summary.findings
                        .filter((f) => f.count > 0)
                        .map((f) => (
                          <div key={f.key} style={{ width: `${(f.count / total) * 100}%`, background: FINDING_COLORS[f.key as Finding] }} />
                        ))}
                    </div>
                  </div>
                </section>

                <section className="hidden border border-line bg-surface md:block" aria-label="Recorded stock versus shelf stock">
                  <header className="flex items-center justify-between border-b border-line px-3 py-2">
                    <p className="text-sm font-semibold">Recorded stock vs shelf</p>
                    <p className="text-xs text-ink-faint">Dashed = on record, not located</p>
                  </header>
                  <table className="w-full text-left text-sm">
                    <thead className="text-xs text-ink-soft">
                      <tr className="border-b border-line">
                        <th className="px-3 py-1.5 font-medium">Product</th>
                        <th className="px-2 py-1.5 text-right font-medium">Recorded</th>
                        <th className="px-2 py-1.5 text-right font-medium">Shelf</th>
                        <th className="px-2 py-1.5 text-right font-medium">Backroom</th>
                        <th className="w-[30%] px-3 py-1.5 font-medium">Position</th>
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((i) => (
                        <tr key={i.id} data-preview-row className="border-b border-line last:border-0">
                          <td className="max-w-[160px] truncate px-3 py-2 font-medium">{i.product_name}</td>
                          <td className="px-2 py-2 text-right">{i.recorded_stock}</td>
                          <td className={`px-2 py-2 text-right ${i.shelf_count === 0 ? "font-semibold text-critical" : ""}`}>{i.shelf_count}</td>
                          <td className="px-2 py-2 text-right">{i.backroom_count}</td>
                          <td className="px-3 py-2">
                            <StockBar item={i} scaleMax={scaleMax} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </section>
              </div>
            </div>
          )}
        </div>
      </div>
      <figcaption className="sr-only">
        Preview of the STOCKSENTRY dashboard showing live results from the synthetic demo dataset.
      </figcaption>
    </figure>
  );
}

function Kpi({ label, value, tone, className = "" }: { label: string; value: string; tone?: "critical"; className?: string }) {
  return (
    <div className={`px-3 py-2.5 ${className}`}>
      <dt className="text-xs text-ink-soft">{label}</dt>
      <dd className={`num font-display text-xl font-bold sm:text-2xl ${tone === "critical" ? "text-critical" : "text-ink"}`}>{value}</dd>
    </div>
  );
}
