import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { InventoryTable } from "./InventoryTable";
import { makeItem } from "../test/fixtures";
import { ResizeObserverStub } from "../test/setup";

vi.mock("../hooks/useInventoryData", () => ({ useInventoryData: () => ({ openItem: vi.fn() }) }));

const items = [
  makeItem({ product_name: "Milk", score: 100, priority: "High", recorded_stock: 90, shelf_count: 0, backroom_count: 0, physical_stock: 0 }),
  makeItem({ product_name: "Bread", score: 47, priority: "Medium", recorded_stock: 82, shelf_count: 0, backroom_count: 82, physical_stock: 82 }),
  makeItem({ product_name: "Apples", score: 0, priority: "None" }),
];

describe("InventoryTable", () => {
  it("lists highest priority first and shows the discrepancy as counted minus recorded", () => {
    ResizeObserverStub.width = 1200;
    render(<InventoryTable items={items} caption="Products" />);
    const rows = screen.getAllByRole("row").slice(1);
    expect(within(rows[0]).getByText("Milk", { selector: "p" })).toBeTruthy();
    expect(within(rows[0]).getByText("−90")).toBeTruthy();
    expect(within(rows[2]).getByText("Apples", { selector: "p" })).toBeTruthy();
  });

  it("sorts by product name when the column header is clicked", () => {
    ResizeObserverStub.width = 1200;
    render(<InventoryTable items={items} caption="Products" />);
    fireEvent.click(screen.getByRole("button", { name: /Product/ }));
    const names = screen.getAllByRole("row").slice(1).map((r) => r.querySelector("p")?.textContent);
    expect(names).toEqual(["Apples", "Bread", "Milk"]);
  });

  it("picks a layout that fits its container", () => {
    ResizeObserverStub.width = 1200;
    const { unmount } = render(<InventoryTable items={items} caption="Wide" />);
    expect(screen.getByText("Stock position")).toBeTruthy();
    unmount();

    ResizeObserverStub.width = 900;
    const second = render(<InventoryTable items={items} caption="Medium" />);
    expect(screen.getByRole("table")).toBeTruthy();
    expect(screen.queryByText("Stock position")).toBeNull();
    second.unmount();

    ResizeObserverStub.width = 500;
    render(<InventoryTable items={items} caption="Narrow" />);
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.getByRole("list", { name: "Narrow" })).toBeTruthy();
  });
});
