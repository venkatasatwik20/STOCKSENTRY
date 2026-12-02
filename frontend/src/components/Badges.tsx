import type { AlertStatus, Finding, Priority } from "../types";
import { FINDING_COLORS, FINDING_LABELS, STATUS_LABELS } from "../utils/labels";

const PRIORITY_STYLE: Record<Priority, string> = {
  High: "bg-critical-tint text-critical border-critical-line",
  Medium: "bg-amber-tint text-amber border-amber-line",
  Low: "bg-paper text-ink-soft border-line-strong",
  None: "bg-transparent text-ink-faint border-transparent",
};

/** Priority is shown as text plus colour, never colour alone. */
export function PriorityBadge({ priority, score }: { priority: Priority; score?: number }) {
  if (priority === "None") return <span className="text-sm text-ink-faint">None</span>;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded border px-1.5 py-0.5 text-sm font-medium ${PRIORITY_STYLE[priority]}`}
    >
      {priority}
      {score !== undefined && <span className="num font-normal opacity-80">{score}</span>}
    </span>
  );
}

const STATUS_STYLE: Record<AlertStatus, string> = {
  open: "border-ink-soft bg-surface",
  investigating: "border-amber bg-amber",
  resolved: "border-forest bg-forest",
};

export function StatusBadge({ status }: { status: AlertStatus | null }) {
  if (!status) return <span className="text-sm text-ink-faint">No alert</span>;
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-sm text-ink-soft">
      <span aria-hidden className={`h-2.5 w-2.5 rounded-full border-2 ${STATUS_STYLE[status]}`} />
      {STATUS_LABELS[status]}
    </span>
  );
}

export function FindingTag({ finding }: { finding: Finding }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-sm text-ink">
      <span aria-hidden className="h-2 w-2 shrink-0 rounded-sm" style={{ background: FINDING_COLORS[finding] }} />
      {FINDING_LABELS[finding]}
    </span>
  );
}
