import { act, render, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DataProvider, useInventoryData } from "./useInventoryData";
import { api } from "../services/api";
import type { Summary } from "../types";

const emptySummary = (n: number): Summary => ({
  has_data: true, run: null, total_products: n, requiring_verification: 0, high_priority: 0, open_high_priority: 0,
  value_at_risk: 0, recorded_total: 0, expected_total: 0, physical_total: 0, findings: [], priorities: [], statuses: [], previous_run: null, recurring_products: 0, new_this_snapshot: 0,
});

describe("DataProvider refresh", () => {
  it("does not return data older than the refresh request (stale-data fix)", async () => {
    // Each summary call reports how many calls have happened, so we can tell old from new data.
    let calls = 0;
    let release: (() => void) | null = null;
    vi.spyOn(api, "summary").mockImplementation(() => {
      calls += 1;
      const n = calls;
      if (n === 2) return new Promise((res) => (release = () => res(emptySummary(n))));
      return Promise.resolve(emptySummary(n));
    });
    vi.spyOn(api, "items").mockResolvedValue([]);
    vi.spyOn(api, "runs").mockResolvedValue([]);
    vi.spyOn(api, "settings").mockResolvedValue({ tolerance_units: 0, high_threshold: 70, medium_threshold: 40, currency: "INR" });

    let ctx!: ReturnType<typeof useInventoryData>;
    function Probe() {
      ctx = useInventoryData();
      return null;
    }
    render(
      <DataProvider>
        <Probe />
      </DataProvider>,
    );
    await waitFor(() => expect(ctx.summary?.total_products).toBe(1));

    // Refresh #2 starts and hangs; while it is in flight a change happens and refresh is requested again.
    let first!: Promise<void>, second!: Promise<void>;
    act(() => {
      first = ctx.refresh();
      second = ctx.refresh();
    });
    await act(async () => {
      release!();
      await first;
      await second;
    });
    expect(calls).toBe(3); // a follow-up fetch ran
    expect(ctx.summary?.total_products).toBe(3); // and its data is what is shown
  });
});
