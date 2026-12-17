// CSV import: choose file -> validate and analyse -> review results.
import { useRef, useState, type DragEvent, type FormEvent } from "react";
import { FileUp } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useInventoryData } from "../hooks/useInventoryData";
import { useToast } from "../hooks/useToast";
import { api, ApiError, downloadFile } from "../services/api";
import type { RowError, UploadResult } from "../types";
import { todayIso } from "../utils/format";

type Step = "choose" | "working" | "done";

const MAX_UPLOAD_BYTES = 2 * 1024 * 1024; // must match the server limit

const STEPS: { key: Step; label: string }[] = [
  { key: "choose", label: "Choose file" },
  { key: "working", label: "Validate and analyse" },
  { key: "done", label: "Review results" },
];

export function UploadPanel({ onClose }: { onClose?: () => void }) {
  const { refresh, summary } = useInventoryData();
  const { notify } = useToast();
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [snapshot, setSnapshot] = useState(todayIso());
  const [step, setStep] = useState<Step>("choose");
  const [result, setResult] = useState<UploadResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [rowErrors, setRowErrors] = useState<RowError[]>([]);
  const [dragging, setDragging] = useState(false);

  const minDate = summary?.run?.snapshot_date;

  function pick(f: File | undefined | null) {
    setError(null);
    setRowErrors([]);
    setResult(null);
    setStep("choose");
    if (!f) return;
    if (!f.name.toLowerCase().endsWith(".csv")) {
      setFile(null);
      setError("Choose a .csv file. Excel workbooks must be saved as CSV first.");
      return;
    }
    if (f.size > MAX_UPLOAD_BYTES) {
      setFile(null);
      setError("The file is larger than 2 MB. Split it into smaller snapshots.");
      return;
    }
    if (f.size === 0) {
      setFile(null);
      setError("The file is empty.");
      return;
    }
    setFile(f);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!file || step === "working") return; // prevents double submission
    setStep("working");
    setError(null);
    setRowErrors([]);
    try {
      const res = await api.upload(file, snapshot);
      setResult(res);
      setRowErrors(res.errors);
      setStep("done");
      await refresh();
      notify(
        "success",
        "Inventory analysed",
        `${res.rows_imported} ${res.rows_imported === 1 ? "product" : "products"} imported, ${res.flagged_products} need verification` +
          (res.high_priority ? `, ${res.high_priority} high priority.` : "."),
      );
    } catch (err) {
      setStep("choose");
      if (err instanceof ApiError) {
        setError(err.message);
        setRowErrors(err.rowErrors);
      } else setError("The file could not be uploaded.");
    }
  }

  async function sample(path: string, name: string) {
    try {
      const saved = await downloadFile(path, name);
      notify("success", "Sample downloaded", saved);
    } catch (err) {
      notify("error", "Download failed", err instanceof ApiError ? err.message : undefined);
    }
  }

  const stepIndex = STEPS.findIndex((s) => s.key === step);

  return (
    <div className="space-y-4">
      <ol className="flex flex-wrap gap-x-5 gap-y-1 text-sm" aria-label="Import progress">
        {STEPS.map((s, i) => (
          <li key={s.key} className={`flex items-center gap-2 ${i <= stepIndex ? "text-ink" : "text-ink-faint"}`} aria-current={i === stepIndex ? "step" : undefined}>
            <span
              className={`num flex h-6 w-6 items-center justify-center rounded-full border text-xs font-semibold ${
                i < stepIndex || step === "done" ? "border-forest bg-forest text-white" : i === stepIndex ? "border-forest text-forest" : "border-line-strong"
              }`}
            >
              {i + 1}
            </span>
            {s.label}
          </li>
        ))}
      </ol>

      <form onSubmit={submit} className="space-y-4">
        <div
          onDragOver={(e: DragEvent) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e: DragEvent) => {
            e.preventDefault();
            setDragging(false);
            pick(e.dataTransfer.files?.[0]);
          }}
          className={`flex flex-col items-center gap-2 rounded border-2 border-dashed px-4 py-6 text-center ${
            dragging ? "border-forest bg-forest-tint" : "border-line-strong bg-paper/50"
          }`}
        >
          <FileUp className="h-6 w-6 text-ink-faint" aria-hidden />
          <p className="text-ink">{file ? <span className="font-medium">{file.name}</span> : "Drop a CSV file here, or"}</p>
          <input
            ref={inputRef}
            id="csv-file"
            type="file"
            accept=".csv,text/csv"
            className="sr-only"
            onChange={(e) => {
              pick(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          <button type="button" className="btn-secondary" onClick={() => inputRef.current?.click()} disabled={step === "working"}>
            {file ? "Choose a different file" : "Choose CSV file"}
          </button>
          <p className="text-sm text-ink-faint">Up to 2 MB, one row per product.</p>
        </div>

        <div className="grid gap-3 sm:grid-cols-[200px_1fr] sm:items-end">
          <div>
            <label htmlFor="snapshot-date" className="label">
              Count date
            </label>
            <input
              id="snapshot-date"
              type="date"
              className="field"
              value={snapshot}
              min={minDate}
              max={todayIso()}
              onChange={(e) => setSnapshot(e.target.value)}
              required
            />
          </div>
          <p className="text-sm text-ink-faint">
            The file becomes the current snapshot. Earlier snapshots stay in the trend history.
          </p>
        </div>

        {error && (
          <div role="alert" className="border-l-2 border-critical bg-critical-tint px-3 py-2">
            <p className="font-medium text-critical">{error}</p>
          </div>
        )}

        <div className="flex flex-wrap gap-2">
          <button type="submit" className="btn-primary" disabled={!file || step === "working"}>
            {step === "working" ? "Validating and analysing…" : "Upload and analyse"}
          </button>
          {onClose && (
            <button type="button" className="btn-ghost" onClick={onClose} disabled={step === "working"}>
              Close
            </button>
          )}
        </div>
      </form>

      {result && step === "done" && (
        <div className="space-y-3 border-t border-line pt-4" role="status">
          <p className="font-medium">
            {result.rows_imported} of {result.rows_received} rows imported. {result.flagged_products} products need verification
            {result.high_priority ? `, ${result.high_priority} high priority` : ""}.
          </p>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn-primary" onClick={() => navigate("/alerts")}>
              Review alerts
            </button>
            <button type="button" className="btn-secondary" onClick={() => navigate("/overview")}>
              Go to overview
            </button>
          </div>
        </div>
      )}

      {rowErrors.length > 0 && (
        <div className="space-y-2">
          <p className="font-medium text-ink">
            {new Set(rowErrors.map((e) => e.row)).size} row(s) were not imported. Fix them in the file and upload again:
          </p>
          <div className="max-h-56 overflow-auto rounded border border-line">
            <table className="w-full text-left text-sm">
              <thead className="sticky top-0 bg-paper text-ink-soft">
                <tr>
                  <th className="px-3 py-1.5 font-medium">Row</th>
                  <th className="px-3 py-1.5 font-medium">Product</th>
                  <th className="px-3 py-1.5 font-medium">Problem</th>
                </tr>
              </thead>
              <tbody>
                {rowErrors.map((e, i) => (
                  <tr key={i} className="border-t border-line">
                    <td className="px-3 py-1.5">{e.row ?? "–"}</td>
                    <td className="px-3 py-1.5 font-mono">{e.product_id ?? "–"}</td>
                    <td className="px-3 py-1.5">{e.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="border-t border-line pt-3 text-sm text-ink-soft">
        <p>
          Required columns: product_id, product_name, opening_stock, stock_received, units_sold, returns, transfers_out,
          recorded_stock, shelf_count, backroom_count. Optional: category, unit_price, adjustments, period_days.
        </p>
        <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1">
          <button type="button" className="link min-h-[32px]" onClick={() => sample("/api/sample-csv", "sample.csv")}>
            Download sample CSV (synthetic)
          </button>
          <button type="button" className="link min-h-[32px]" onClick={() => sample("/api/sample-csv/invalid", "invalid.csv")}>
            Download a file with errors (for testing)
          </button>
        </div>
      </div>
    </div>
  );
}
