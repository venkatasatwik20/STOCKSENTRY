// Untrusted CSV text must render as text, never as markup (stored/DOM XSS).
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { InventoryTable } from "./InventoryTable";
import { makeItem } from "../test/fixtures";
import { ResizeObserverStub } from "../test/setup";

vi.mock("../hooks/useInventoryData", () => ({ useInventoryData: () => ({ openItem: vi.fn() }) }));

const PAYLOAD = '<img src=x onerror="window.__xss=1"><script>window.__xss=2</script>';

describe("XSS safety", () => {
  it.each([1200, 900, 500])("shows a malicious product name as plain text at width %i", (width) => {
    ResizeObserverStub.width = width;
    const { container } = render(
      <InventoryTable items={[makeItem({ product_name: PAYLOAD, category: PAYLOAD, product_id: PAYLOAD })]} caption="Products" />,
    );
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("script")).toBeNull();
    expect(screen.getAllByText(PAYLOAD, { exact: false }).length).toBeGreaterThan(0);
    expect((window as unknown as { __xss?: number }).__xss).toBeUndefined();
  });
});

describe("Product codes", () => {
  it("hides synthetic SYN- codes but shows real ones", () => {
    ResizeObserverStub.width = 1200;
    const { container } = render(
      <InventoryTable items={[makeItem({ id: 1, product_id: "SYN-1001" }), makeItem({ id: 2, product_id: "SKU-778" })]} caption="Products" />,
    );
    expect(container.textContent).not.toContain("SYN-1001");
    expect(container.textContent).toContain("SKU-778");
  });
});
