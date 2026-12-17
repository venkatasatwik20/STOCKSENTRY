import { useEffect, useState, type FormEvent } from "react";
import { useInventoryData } from "../hooks/useInventoryData";
import { useToast } from "../hooks/useToast";
import { api, ApiError } from "../services/api";
import { ConfirmDialog, PageSkeleton, Panel } from "../components/Common";
import { LoadError } from "./EmptyState";
import type { Settings as SettingsT } from "../types";

export function Settings() {
  const { settings, summary, loading, error, refresh } = useInventoryData();
  const { notify } = useToast();
  const [form, setForm] = useState<SettingsT | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [confirm, setConfirm] = useState<"reset" | "clear" | null>(null);
  const [dataPending, setDataPending] = useState(false);

  useEffect(() => {
    if (settings) setForm(settings);
  }, [settings]);

  if (loading || !form) return error ? <LoadError message={error} /> : <PageSkeleton />;

  const dirty = settings && JSON.stringify(settings) !== JSON.stringify(form);

  function setNum(key: keyof SettingsT, raw: string) {
    setForm((f) => (f ? { ...f, [key]: raw === "" ? ("" as unknown as number) : Number(raw) } : f));
  }

  async function save(e: FormEvent) {
    e.preventDefault();
    if (!form || saving) return;
    const { tolerance_units: t, high_threshold: h, medium_threshold: m } = form;
    if (![t, h, m].every((v) => Number.isInteger(v))) return setFormError("Enter whole numbers in every field.");
    if (t < 0 || t > 1000) return setFormError("Tolerance must be between 0 and 1000 units.");
    if (h < 1 || h > 100 || m < 1 || m > 100) return setFormError("Thresholds must be between 1 and 100.");
    if (m >= h) return setFormError("The Medium threshold must be lower than the High threshold.");
    setFormError(null);
    setSaving(true);
    try {
      await api.saveSettings(form);
      await refresh();
      notify("success", "Settings saved", "Every product in the current snapshot was re-scored.");
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Settings could not be saved.");
    } finally {
      setSaving(false);
    }
  }

  async function runData(kind: "reset" | "clear") {
    setDataPending(true);
    try {
      const res = kind === "reset" ? await api.resetDemo() : await api.clearData();
      await refresh();
      notify("success", kind === "reset" ? "Demo data restored" : "Data cleared", res.message);
      setConfirm(null);
    } catch (err) {
      notify("error", "Action failed", err instanceof ApiError ? err.message : undefined);
    } finally {
      setDataPending(false);
    }
  }

  return (
    <div className="max-w-3xl space-y-4 sm:space-y-5">
      <Panel title="Detection settings" description="Saved settings re-score the current snapshot immediately">
        <form onSubmit={save} className="space-y-4" noValidate>
          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label htmlFor="tol" className="label">Count tolerance (units)</label>
              <input id="tol" type="number" inputMode="numeric" min={0} max={1000} className="field" value={form.tolerance_units} onChange={(e) => setNum("tolerance_units", e.target.value)} />
              <p className="mt-1 text-sm text-ink-faint">Gaps this small are ignored.</p>
            </div>
            <div>
              <label htmlFor="high" className="label">High priority from</label>
              <input id="high" type="number" inputMode="numeric" min={1} max={100} className="field" value={form.high_threshold} onChange={(e) => setNum("high_threshold", e.target.value)} />
              <p className="mt-1 text-sm text-ink-faint">Score out of 100.</p>
            </div>
            <div>
              <label htmlFor="medium" className="label">Medium priority from</label>
              <input id="medium" type="number" inputMode="numeric" min={1} max={100} className="field" value={form.medium_threshold} onChange={(e) => setNum("medium_threshold", e.target.value)} />
              <p className="mt-1 text-sm text-ink-faint">Must be below High.</p>
            </div>
          </div>
          <div className="sm:w-1/3">
            <label htmlFor="currency" className="label">Currency for value estimates</label>
            <select id="currency" className="field" value={form.currency} onChange={(e) => setForm({ ...form, currency: e.target.value })}>
              <option value="INR">Indian rupee (₹)</option>
              <option value="USD">US dollar ($)</option>
              <option value="EUR">Euro (€)</option>
              <option value="GBP">Pound sterling (£)</option>
            </select>
          </div>
          {formError && <p role="alert" className="text-critical">{formError}</p>}
          <div className="flex flex-wrap gap-2">
            <button type="submit" className="btn-primary" disabled={saving || !dirty}>
              {saving ? "Saving and re-scoring…" : "Save settings"}
            </button>
            <button type="button" className="btn-ghost" disabled={saving || !dirty} onClick={() => { setForm(settings); setFormError(null); }}>
              Discard changes
            </button>
          </div>
        </form>
      </Panel>

      <Panel title="Demo data" description="For testing and presentations">
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="max-w-md">
              <p className="font-medium">Restore synthetic demo data</p>
              <p className="text-sm text-ink-soft">Replaces everything with four synthetic weekly snapshots and resets alert statuses.</p>
            </div>
            <button type="button" className="btn-secondary" onClick={() => setConfirm("reset")}>
              Restore demo data
            </button>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
            <div className="max-w-md">
              <p className="font-medium">Clear all data</p>
              <p className="text-sm text-ink-soft">
                Deletes every snapshot, alert and note{summary?.has_data ? "" : " (there is no data right now)"}. Settings are kept.
              </p>
            </div>
            <button type="button" className="btn-danger" onClick={() => setConfirm("clear")} disabled={!summary?.has_data}>
              Clear all data
            </button>
          </div>
        </div>
      </Panel>

      <ConfirmDialog
        open={confirm === "reset"}
        title="Restore demo data?"
        body="All current snapshots, alert statuses and notes will be replaced by the synthetic demo data."
        confirmLabel="Restore demo data"
        pending={dataPending}
        onConfirm={() => runData("reset")}
        onCancel={() => setConfirm(null)}
      />
      <ConfirmDialog
        open={confirm === "clear"}
        title="Clear all data?"
        body="Every snapshot, alert and note will be permanently deleted. This cannot be undone."
        confirmLabel="Clear all data"
        tone="danger"
        pending={dataPending}
        onConfirm={() => runData("clear")}
        onCancel={() => setConfirm(null)}
      />
    </div>
  );
}
