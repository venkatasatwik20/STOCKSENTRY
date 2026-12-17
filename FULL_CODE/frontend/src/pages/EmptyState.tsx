import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useInventoryData } from "../hooks/useInventoryData";
import { useToast } from "../hooks/useToast";
import { api, ApiError } from "../services/api";

/** Shown instead of a blank dashboard when no snapshot exists yet. */
export function EmptyState() {
  const { refresh } = useInventoryData();
  const { notify } = useToast();
  const navigate = useNavigate();
  const [pending, setPending] = useState(false);

  async function loadDemo() {
    if (pending) return;
    setPending(true);
    try {
      const res = await api.resetDemo();
      await refresh();
      notify("success", "Demo data loaded", res.message);
    } catch (err) {
      notify("error", "Demo data could not be loaded", err instanceof ApiError ? err.message : undefined);
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="panel mx-auto max-w-2xl px-6 py-10">
      <h2 className="text-xl font-semibold">No inventory snapshot yet</h2>
      <p className="mt-2 max-w-prose text-ink-soft">
        STOCKSENTRY compares three numbers for every product: what the system records, what transactions say should be
        there, and what staff counted on the shelf and in the backroom. Import a count to see which products customers
        cannot find.
      </p>
      <div className="mt-6 flex flex-wrap gap-2">
        <button type="button" className="btn-primary" onClick={() => navigate("/inventory?import=1")}>
          Import a CSV count
        </button>
        <button type="button" className="btn-secondary" onClick={loadDemo} disabled={pending}>
          {pending ? "Loading demo data…" : "Load synthetic demo data"}
        </button>
      </div>
      <p className="mt-3 text-sm text-ink-faint">The demo data is invented for testing. It is not from a real store.</p>
    </section>
  );
}

export function LoadError({ message }: { message: string }) {
  const { refresh, refreshing } = useInventoryData();
  return (
    <section role="alert" className="panel mx-auto max-w-2xl border-critical-line px-6 py-8">
      <h2 className="text-lg font-semibold">Inventory data could not be loaded</h2>
      <p className="mt-2 text-ink-soft">{message}</p>
      <button type="button" className="btn-primary mt-5" onClick={() => void refresh()} disabled={refreshing}>
        {refreshing ? "Retrying…" : "Try again"}
      </button>
    </section>
  );
}
