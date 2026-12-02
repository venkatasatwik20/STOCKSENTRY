import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { UploadPanel } from "./UploadPanel";
import { api } from "../services/api";

const refresh = vi.fn().mockResolvedValue(undefined);
vi.mock("../hooks/useInventoryData", () => ({ useInventoryData: () => ({ refresh, summary: null }) }));
vi.mock("../hooks/useToast", () => ({ useToast: () => ({ notify: vi.fn() }) }));

function setup() {
  render(
    <MemoryRouter>
      <UploadPanel />
    </MemoryRouter>,
  );
  return document.getElementById("csv-file") as HTMLInputElement;
}

describe("UploadPanel", () => {
  it("rejects a non-CSV file before uploading", () => {
    const input = setup();
    fireEvent.change(input, { target: { files: [new File(["x"], "stock.xlsx")] } });
    expect(screen.getByRole("alert").textContent).toMatch(/\.csv file/);
    expect((screen.getByRole("button", { name: "Upload and analyse" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("rejects a file over 2 MB in the browser", () => {
    const input = setup();
    const big = new File([new Uint8Array(2 * 1024 * 1024 + 1)], "big.csv");
    fireEvent.change(input, { target: { files: [big] } });
    expect(screen.getByRole("alert").textContent).toMatch(/larger than 2 MB/);
  });

  it("sends the file once even if the button is clicked twice", async () => {
    let finish!: () => void;
    const spy = vi.spyOn(api, "upload").mockImplementation(
      () =>
        new Promise((res) => {
          finish = () =>
            res({
              run: {} as never, rows_received: 1, rows_imported: 1, rows_rejected: 0, errors: [], flagged_products: 0, high_priority: 0,
            });
        }),
    );
    const input = setup();
    fireEvent.change(input, { target: { files: [new File(["a,b"], "ok.csv")] } });
    const button = screen.getByRole("button", { name: "Upload and analyse" });
    fireEvent.click(button);
    fireEvent.click(button);
    expect(spy).toHaveBeenCalledTimes(1);
    finish();
    await waitFor(() => expect(screen.getByText(/1 of 1 rows imported/)).toBeTruthy());
  });
});
