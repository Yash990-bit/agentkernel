import type { Provenance, RiskLevel, RunStatus } from "../types/api";

export function StatusBadge({ status }: { status: RunStatus | string }) {
  const styles: Record<string, string> = {
    COMPLETED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
    RUNNING: "bg-sky-500/15 text-sky-300 border-sky-500/30",
    AWAITING_APPROVAL: "bg-amber-500/15 text-amber-300 border-amber-500/30",
    FAILED: "bg-rose-500/20 text-rose-300 border-rose-500/40",
    BUDGET_EXCEEDED: "bg-orange-500/20 text-orange-300 border-orange-500/40",
    TIMED_OUT: "bg-orange-500/20 text-orange-300 border-orange-500/40",
    CANCELLED: "bg-slate-500/20 text-slate-300 border-slate-500/30",
    PENDING: "bg-slate-500/15 text-slate-300 border-slate-500/30",
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 text-xs font-medium rounded border ${
        styles[status] || "bg-slate-800 text-slate-300 border-slate-700"
      }`}
    >
      {status}
    </span>
  );
}

export function TaintBadge({ tainted }: { tainted: boolean }) {
  return tainted ? (
    <span className="inline-flex items-center px-2 py-0.5 text-xs font-semibold rounded border bg-rose-500/20 text-rose-300 border-rose-500/40">
      TAINTED
    </span>
  ) : (
    <span className="inline-flex items-center px-2 py-0.5 text-xs font-medium rounded border bg-emerald-500/10 text-emerald-300 border-emerald-500/30">
      CLEAN
    </span>
  );
}

export function RiskBadge({ risk }: { risk: RiskLevel | string }) {
  const cls =
    risk === "HIGH"
      ? "bg-rose-500/20 text-rose-300 border-rose-500/40"
      : risk === "MEDIUM"
      ? "bg-amber-500/15 text-amber-300 border-amber-500/30"
      : "bg-emerald-500/15 text-emerald-300 border-emerald-500/30";
  return (
    <span className={`inline-flex items-center px-2 py-0.5 text-xs font-medium rounded border ${cls}`}>
      {risk}
    </span>
  );
}

export function ProvenanceBadge({ provenance }: { provenance: Provenance | string }) {
  const cls =
    provenance === "untrusted_external"
      ? "bg-rose-500/15 text-rose-300 border-rose-500/30"
      : "bg-slate-800 text-slate-300 border-slate-700";
  return (
    <span className={`inline-flex items-center px-2 py-0.5 text-xs font-mono rounded border ${cls}`}>
      {provenance}
    </span>
  );
}

export function BudgetBar({
  label,
  used,
  max,
}: {
  label: string;
  used: number;
  max: number;
}) {
  const pct = max > 0 ? Math.min(100, Math.round((used / max) * 100)) : 0;
  const barColor = pct >= 90 ? "bg-rose-500" : pct >= 70 ? "bg-amber-500" : "bg-sky-500";
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs text-slate-400">
        <span>{label}</span>
        <span className="font-mono">
          {used} / {max}
        </span>
      </div>
      <div className="h-1.5 w-full bg-slate-800 rounded overflow-hidden">
        <div className={`h-full ${barColor}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
