import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, REQUEST_TIMEOUT_MS, TIMEOUT_MESSAGE } from "./api";

function mockFetch(impl: () => Promise<Response>) {
  vi.stubGlobal("fetch", vi.fn(impl));
}

afterEach(() => vi.unstubAllGlobals());

describe("api error handling", () => {
  it("turns a network failure into a readable message", async () => {
    mockFetch(() => Promise.reject(new TypeError("Failed to fetch")));
    await expect(api.summary()).rejects.toMatchObject({ status: 0, message: expect.stringContaining("Cannot reach") });
  });

  it("passes the server's own message through", async () => {
    mockFetch(async () => new Response(JSON.stringify({ detail: "The count date cannot be in the future." }), { status: 422 }));
    await expect(api.summary()).rejects.toThrow("The count date cannot be in the future.");
  });

  it("keeps row errors from a rejected upload", async () => {
    const body = { detail: { message: "No valid rows found.", errors: [{ row: 2, product_id: "A", field: "shelf_count", message: "shelf_count is missing." }] } };
    mockFetch(async () => new Response(JSON.stringify(body), { status: 422 }));
    const err = await api.upload(new File(["x"], "a.csv"), "2026-11-30").catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.message).toBe("No valid rows found.");
    expect(err.rowErrors).toHaveLength(1);
  });

  it("never shows an HTML error page as a message", async () => {
    mockFetch(async () => new Response("<html>Bad gateway</html>", { status: 502 }));
    const err = await api.summary().catch((e) => e);
    expect(err.message).toBe("The server could not complete the request (error 502).");
  });

  it("gives up on a request that never answers", async () => {
    vi.useFakeTimers();
    mockFetch(((_url: string, init: RequestInit) =>
      new Promise((_resolve, reject) => init.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError"))))) as never);
    const pending = api.summary().catch((e) => e);
    await vi.advanceTimersByTimeAsync(REQUEST_TIMEOUT_MS + 10);
    const err = await pending;
    vi.useRealTimers();
    expect(err).toBeInstanceOf(ApiError);
    expect(err.message).toBe(TIMEOUT_MESSAGE);
  });

  it("lets the caller cancel without showing an error", async () => {
    mockFetch(((_url: string, init: RequestInit) =>
      new Promise((_resolve, reject) => init.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError"))))) as never);
    const ctrl = new AbortController();
    const pending = api.analyse({} as never, ctrl.signal).catch((e) => e);
    ctrl.abort();
    const err = await pending;
    expect(err).not.toBeInstanceOf(ApiError);
    expect(err.name).toBe("AbortError");
  });
});
