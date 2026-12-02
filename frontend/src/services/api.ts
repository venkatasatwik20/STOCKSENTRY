// Thin fetch wrapper. Every failure becomes an ApiError with a sentence a
// store manager can act on; raw server errors never reach the screen.
import type { AlertUpdate, AnalyseInput, AnalyseResult, Item, Run, Settings, Summary, UploadResult, RowError } from "../types";

export class ApiError extends Error {
  status: number;
  rowErrors: RowError[];
  constructor(message: string, status: number, rowErrors: RowError[] = []) {
    super(message);
    this.status = status;
    this.rowErrors = rowErrors;
  }
}

const BASE = import.meta.env.VITE_API_BASE ?? "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(BASE + path, init);
  } catch {
    throw new ApiError("Cannot reach the STOCKSENTRY server. Check that the backend is running.", 0);
  }
  if (!res.ok) {
    let message = `The server could not complete the request (error ${res.status}).`;
    let rowErrors: RowError[] = [];
    try {
      const body = await res.json();
      if (typeof body.detail === "string") message = body.detail;
      else if (body.detail?.message) {
        message = body.detail.message;
        rowErrors = body.detail.errors ?? [];
      }
    } catch {
      /* body was not JSON; keep the generic message */
    }
    if (res.status >= 500 && !message) message = "Something went wrong on the server. Try again.";
    throw new ApiError(message, res.status, rowErrors);
  }
  return (await res.json()) as T;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  summary: () => request<Summary>("/api/summary"),
  items: () => request<Item[]>("/api/items"),
  runs: () => request<Run[]>("/api/runs"),
  settings: () => request<Settings>("/api/settings"),
  saveSettings: (s: Settings) => request<Settings>("/api/settings", json("PUT", s)),
  updateAlert: (alertId: number, body: AlertUpdate) => request<Item>(`/api/alerts/${alertId}`, json("PATCH", body)),
  analyse: (row: AnalyseInput, signal?: AbortSignal) =>
    request<AnalyseResult>("/api/analyse", { ...json("POST", row), signal }),
  rerun: () => request<{ message: string }>("/api/analysis/rerun", { method: "POST" }),
  resetDemo: () => request<{ message: string }>("/api/demo/reset", { method: "POST" }),
  clearData: () => request<{ message: string }>("/api/demo/clear", { method: "POST" }),
  upload: (file: File, snapshotDate: string) => {
    const form = new FormData();
    form.append("file", file);
    if (snapshotDate) form.append("snapshot_date", snapshotDate);
    return request<UploadResult>("/api/upload", { method: "POST", body: form });
  },
};

/** Download a file from the API, surfacing server errors instead of saving an error page. */
export async function downloadFile(path: string, fallbackName: string): Promise<string> {
  let res: Response;
  try {
    res = await fetch(BASE + path);
  } catch {
    throw new ApiError("Cannot reach the STOCKSENTRY server. Check that the backend is running.", 0);
  }
  if (!res.ok) {
    let message = "The file could not be generated.";
    try {
      const body = await res.json();
      if (typeof body.detail === "string") message = body.detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(message, res.status);
  }
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const match = /filename="?([^";]+)"?/i.exec(disposition);
  const filename = match?.[1] ?? fallbackName;
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return filename;
}
