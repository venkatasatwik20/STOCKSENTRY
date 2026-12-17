import { useEffect, useRef, type ReactNode } from "react";
import { useInventoryData } from "../hooks/useInventoryData";

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <span className="flex items-center gap-2.5">
      <svg viewBox="0 0 32 32" className="h-7 w-7 shrink-0" aria-hidden>
        <rect width="32" height="32" rx="5" fill="#28634E" />
        <rect x="7" y="8" width="18" height="4" fill="#E3EEE7" />
        <rect x="7" y="14" width="10" height="4" fill="#E3EEE7" />
        <rect x="18.5" y="14.5" width="6" height="3" fill="none" stroke="#E3EEE7" strokeWidth="1" strokeDasharray="1.5 1" />
        <rect x="7" y="20" width="18" height="4" fill="#E3EEE7" />
      </svg>
      {!compact && <span className="text-md font-semibold tracking-wide text-white">STOCKSENTRY</span>}
    </span>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`skeleton ${className}`} aria-hidden />;
}

export function PageSkeleton() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Loading inventory data">
      <Skeleton className="h-24 w-full" />
      <div className="grid gap-4 lg:grid-cols-3">
        <Skeleton className="h-64 lg:col-span-2" />
        <Skeleton className="h-64" />
      </div>
      <Skeleton className="h-72 w-full" />
    </div>
  );
}

export function Panel({
  title,
  description,
  actions,
  children,
  className = "",
  bodyClassName = "p-4 sm:p-5",
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
}) {
  return (
    <section className={`panel ${className}`} aria-label={title}>
      <header className="panel-head">
        <div className="min-w-0">
          <h2 className="panel-title">{title}</h2>
          {description && <p className="text-sm text-ink-faint">{description}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </header>
      <div className={bodyClassName}>{children}</div>
    </section>
  );
}

/** Accessible modal confirmation (no browser confirm() dialogs). */
export function ConfirmDialog({
  open,
  title,
  body,
  confirmLabel,
  tone = "primary",
  pending,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  body: string;
  confirmLabel: string;
  tone?: "primary" | "danger";
  pending?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const cancelRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    cancelRef.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && !pending && onCancel();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, pending, onCancel]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-ledger/40 p-4" onClick={() => !pending && onCancel()}>
      <div
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="confirm-title"
        aria-describedby="confirm-body"
        className="w-full max-w-md rounded-md border border-line bg-surface p-5 shadow-pop"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 id="confirm-title" className="text-lg font-semibold">
          {title}
        </h2>
        <p id="confirm-body" className="mt-2 text-ink-soft">
          {body}
        </p>
        <div className="mt-5 flex flex-wrap justify-end gap-2">
          <button ref={cancelRef} type="button" className="btn-secondary" onClick={onCancel} disabled={pending}>
            Cancel
          </button>
          <button
            type="button"
            className={tone === "danger" ? "btn-danger" : "btn-primary"}
            onClick={onConfirm}
            disabled={pending}
          >
            {pending ? "Working…" : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

/** Labels synthetic demo data wherever it is shown (file name or SYN- product IDs). */
export function SyntheticNote({ filename }: { filename?: string }) {
  const { items } = useInventoryData();
  const synthetic = filename?.includes("synthetic") || items.some((i) => i.product_id.startsWith("SYN-"));
  if (!synthetic) return null;
  return (
    <p className="border-l-2 border-amber bg-amber-tint px-3 py-2 text-sm text-ink">
      Showing synthetic demonstration data. It is not from a real store.
    </p>
  );
}

/** A product's own code (SKU). Synthetic demo codes ("SYN-…") are placeholders, so they are not shown. */
export function ProductId({ id }: { id: string }) {
  if (id.startsWith("SYN-")) return null;
  return <span className="sku">{id}</span>;
}
