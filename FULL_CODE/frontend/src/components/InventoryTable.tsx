// Product table. Picks its layout from the width of its own container (not the
// screen), so it fits wherever it is placed: full table when there is room, the
// same table without the stock-position column when space is tighter, and
// stacked rows in narrow spaces. Nothing can spill outside the panel.
import { ProductId } from "./Common";
import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { ArrowDown, ArrowUp, ChevronsUpDown } from "lucide-react";
import { useInventoryData } from "../hooks/useInventoryData";
import type { Item } from "../types";
import { formatSigned } from "../utils/format";
import { FindingTag, PriorityBadge, StatusBadge, ChangeTag } from "./Badges";
import { StockBar } from "./StockBar";

type SortKey = "score" | "product_name" | "recorded_stock" | "shelf_count" | "backroom_count" | "discrepancy";

const discrepancy = (i: Item) => i.recorded_stock - i.physical_stock;

// Minimum container widths (px) each layout needs; measured in the browser with a
// little headroom. Below TABLE_MIN the stacked layout is used.
const TABLE_WITH_BAR_MIN = 1000;
const TABLE_MIN = 840;

type Layout = "table-bar" | "table" | "stacked";

function useContainerLayout(allowBar: boolean) {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState<number>(() => (typeof window !== "undefined" ? window.innerWidth : 1280));
  // Measure before the first paint so the wrong layout never flashes.
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    setWidth(el.clientWidth);
    const ro = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const layout: Layout = allowBar && width >= TABLE_WITH_BAR_MIN ? "table-bar" : width >= TABLE_MIN ? "table" : "stacked";
  return { ref, layout, width };
}

export function InventoryTable({
  items,
  caption,
  showFinding = true,
  showStockBar = true,
}: {
  items: Item[];
  caption: string;
  showFinding?: boolean;
  showStockBar?: boolean;
}) {
  const { openItem } = useInventoryData();
  const { ref: boxRef, layout, width } = useContainerLayout(showStockBar);
  const barColumn = layout === "table-bar";
  const [sort, setSort] = useState<{ key: SortKey; dir: "asc" | "desc" }>({ key: "score", dir: "desc" });

  const sorted = useMemo(() => {
    const val = (i: Item): number | string => (sort.key === "discrepancy" ? discrepancy(i) : i[sort.key]);
    return [...items].sort((a, b) => {
      const va = val(a);
      const vb = val(b);
      const cmp = typeof va === "string" ? va.localeCompare(vb as string) : (va as number) - (vb as number);
      return (sort.dir === "asc" ? cmp : -cmp) || a.product_id.localeCompare(b.product_id);
    });
  }, [items, sort]);

  const scaleMax = useMemo(() => Math.max(1, ...items.map((i) => Math.max(i.recorded_stock, i.physical_stock, i.expected_stock))), [items]);

  const toggle = (key: SortKey) =>
    setSort((s) => (s.key === key ? { key, dir: s.dir === "asc" ? "desc" : "asc" } : { key, dir: key === "product_name" ? "asc" : "desc" }));

  const Th = ({ k, children, align = "right" }: { k: SortKey; children: string; align?: "left" | "right" }) => {
    const active = sort.key === k;
    const Icon = active ? (sort.dir === "asc" ? ArrowUp : ArrowDown) : ChevronsUpDown;
    return (
      <th
        scope="col"
        aria-sort={active ? (sort.dir === "asc" ? "ascending" : "descending") : "none"}
        className={`px-3 py-1 font-medium ${align === "right" ? "text-right" : "text-left"}`}
      >
        <button
          type="button"
          onClick={() => toggle(k)}
          className={`inline-flex min-h-[28px] items-center gap-1 rounded hover:text-ink ${align === "right" ? "flex-row-reverse" : ""}`}
        >
          {children}
          <Icon className={`h-3.5 w-3.5 ${active ? "text-ink" : "text-ink-faint"}`} aria-hidden />
        </button>
      </th>
    );
  };

  if (items.length === 0) {
    return <p className="px-5 py-10 text-center text-ink-soft">No products match the current filters.</p>;
  }

  return (
    <div ref={boxRef} className="w-full min-w-0">
      {/* Wide screens */}
      {layout !== "stacked" && (
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left">
          <caption className="sr-only">{caption}</caption>
          <thead className="border-b border-line bg-paper/60 text-sm text-ink-soft">
            <tr>
              <Th k="product_name" align="left">Product</Th>
              <Th k="recorded_stock">Recorded</Th>
              <Th k="shelf_count">Shelf</Th>
              <Th k="backroom_count">Backroom</Th>
              <Th k="discrepancy">Discrepancy</Th>
              {barColumn && (
                <th scope="col" className="w-36 whitespace-nowrap px-3 py-2 font-medium">
                  Stock position
                </th>
              )}
              <Th k="score" align="left">Priority</Th>
              <th scope="col" className="px-3 py-2 font-medium">Status</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                <span className="sr-only">Action</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((i) => {
              const d = discrepancy(i);
              return (
                <tr
                  key={i.id}
                  className={`border-b border-line last:border-0 hover:bg-paper/70 ${i.priority === "High" && i.alert?.status !== "resolved" ? "shadow-[inset_3px_0_0_#A94740]" : ""}`}
                >
                  <td className="max-w-[280px] px-3 py-2.5">
                    <p className="truncate font-medium" title={i.product_name}>{i.product_name}</p>
                    <p className="flex flex-wrap items-center gap-x-2">
                      <ProductId id={i.product_id} />
                      <ChangeTag item={i} />
                      {showFinding && i.finding !== "healthy" && <FindingTag finding={i.finding} />}
                    </p>
                  </td>
                  <td className="px-3 py-2.5 text-right">{i.recorded_stock}</td>
                  <td className={`px-3 py-2.5 text-right ${i.shelf_count === 0 ? "font-semibold text-critical" : ""}`}>{i.shelf_count}</td>
                  <td className="px-3 py-2.5 text-right">{i.backroom_count}</td>
                  <td className={`px-3 py-2.5 text-right ${d > 0 ? "font-medium text-critical" : d < 0 ? "text-amber" : "text-ink-faint"}`}>
                    {formatSigned(-d)}
                  </td>
                  {barColumn && (
                    <td className="px-3 py-2.5">
                      <StockBar item={i} scaleMax={scaleMax} />
                    </td>
                  )}
                  <td className="px-3 py-2.5">
                    <PriorityBadge priority={i.priority} score={i.score > 0 ? i.score : undefined} />
                  </td>
                  <td className="px-3 py-2.5">
                    <StatusBadge status={i.alert?.status ?? null} />
                  </td>
                  <td className="px-3 py-1.5 text-right">
                    <button type="button" className="btn-secondary min-h-[36px] px-3" onClick={() => openItem(i.id)}>
                      {i.alert && i.alert.status !== "resolved" ? "Review" : "Details"}
                      <span className="sr-only"> {i.product_name}</span>
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      )}

      {/* Narrow containers: stacked rows */}
      {layout === "stacked" && (
      <ul
        className={`grid divide-y divide-line ${width >= 640 ? "grid-cols-2 divide-y-0 [&>li:nth-child(odd)]:border-r [&>li]:border-b [&>li]:border-line" : ""}`}
        aria-label={caption}
      >
        {sorted.map((i) => {
          const d = discrepancy(i);
          return (
            <li key={i.id}>
              <button
                type="button"
                onClick={() => openItem(i.id)}
                className={`block w-full px-4 py-3 text-left hover:bg-paper ${i.priority === "High" && i.alert?.status !== "resolved" ? "shadow-[inset_3px_0_0_#A94740]" : ""}`}
              >
                <span className="flex items-start justify-between gap-3">
                  <span className="min-w-0">
                    <span className="block font-medium">{i.product_name}</span>
                    <ProductId id={i.product_id} />
                    <ChangeTag item={i} />
                  </span>
                  <PriorityBadge priority={i.priority} score={i.score > 0 ? i.score : undefined} />
                </span>
                {showFinding && i.finding !== "healthy" && (
                  <span className="mt-1 block">
                    <FindingTag finding={i.finding} />
                  </span>
                )}
                <span className="mt-2 block">
                  <StockBar item={i} scaleMax={scaleMax} />
                </span>
                <span className="num mt-2 grid grid-cols-4 gap-2 text-sm">
                  <Mini label="Recorded" value={String(i.recorded_stock)} />
                  <Mini label="Shelf" value={String(i.shelf_count)} strong={i.shelf_count === 0} />
                  <Mini label="Backroom" value={String(i.backroom_count)} />
                  <Mini label="Gap" value={formatSigned(-d)} strong={d > 0} />
                </span>
                <span className="mt-2 flex items-center justify-between">
                  <StatusBadge status={i.alert?.status ?? null} />
                  <span className="text-sm font-medium text-forest">Open details</span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>
      )}
    </div>
  );
}

function Mini({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <span>
      <span className="block text-xs text-ink-faint">{label}</span>
      <span className={`block font-medium ${strong ? "text-critical" : ""}`}>{value}</span>
    </span>
  );
}
