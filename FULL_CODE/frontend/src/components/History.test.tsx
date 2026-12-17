import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChangeTag } from "./Badges";
import { ProductHistory } from "./ProductHistory";
import { api } from "../services/api";
import { makeItem } from "../test/fixtures";
import type { HistoryPoint } from "../types";

const point = (date: string, recorded: number, counted: number): HistoryPoint => ({
  run_id: Number(date.slice(-2)),
  snapshot_date: date,
  recorded_stock: recorded,
  expected_stock: recorded,
  physical_stock: counted,
  shelf_count: counted,
  backroom_count: 0,
  finding: counted < recorded ? "phantom_stock_out" : "healthy",
  finding_label: counted < recorded ? "Suspected phantom stock-out" : "No discrepancy",
  score: counted < recorded ? 90 : 0,
  priority: counted < recorded ? "High" : "None",
});

afterEach(() => vi.restoreAllMocks());

describe("ChangeTag", () => {
  it("marks recurring products and says why", () => {
    render(<ChangeTag item={{ recurring: true, new_this_snapshot: false, recent_flags: 3, recent_window: 4 }} />);
    expect(screen.getByText("Recurring")).toBeTruthy();
    expect(screen.getByText(/flagged in 3 of the last 4 snapshots/)).toBeTruthy();
  });

  it("marks newly flagged products", () => {
    render(<ChangeTag item={{ recurring: false, new_this_snapshot: true, recent_flags: 1, recent_window: 4 }} />);
    expect(screen.getByText("New")).toBeTruthy();
  });

  it("shows nothing for an ordinary product", () => {
    const { container } = render(<ChangeTag item={{ recurring: false, new_this_snapshot: false, recent_flags: 0, recent_window: 4 }} />);
    expect(container.childNodes.length).toBe(0);
  });
});

describe("ProductHistory", () => {
  it("draws the record against the count and counts the short snapshots", async () => {
    vi.spyOn(api, "history").mockResolvedValue([
      point("2026-11-09", 160, 160),
      point("2026-11-16", 164, 164),
      point("2026-11-23", 164, 120),
      point("2026-11-30", 90, 0),
    ]);
    render(<ProductHistory item={makeItem({ id: 7 })} />);
    expect(await screen.findByRole("img")).toBeTruthy();
    expect(screen.getByText("2 of 4")).toBeTruthy();
    expect(screen.getByRole("table", { hidden: true }).textContent).toContain("Suspected phantom stock-out");
  });

  it("explains when there is no history yet", async () => {
    vi.spyOn(api, "history").mockResolvedValue([point("2026-11-30", 90, 0)]);
    render(<ProductHistory item={makeItem({ id: 8 })} />);
    expect(await screen.findByText(/first snapshot for this product/)).toBeTruthy();
  });
});
