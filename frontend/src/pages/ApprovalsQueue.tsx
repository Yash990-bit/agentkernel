import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle, XCircle } from "lucide-react";
import { api } from "../api/client";
import { RiskBadge } from "../components/Badges";
import type { ApprovalItem } from "../types/api";

export function ApprovalsQueue() {
  const [items, setItems] = useState<ApprovalItem[]>([]);
  const [reviewer, setReviewer] = useState("reviewer");
  const [inFlight, setInFlight] = useState<Set<string>>(new Set());
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    const data = await api.listPendingApprovals();
    setItems(data.approvals);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function decide(id: string, decision: "APPROVED" | "REJECTED") {
    setInFlight((prev) => new Set(prev).add(id));
    setNotice(null);
    try {
      await api.decideApproval(id, decision, reviewer);
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Failed";
      if (msg.includes("409")) {
        setNotice("Approval was already decided or expired. Refreshing queue.");
      } else {
        setNotice(msg);
      }
    } finally {
      setInFlight((prev) => {
        const next = new Set(prev);
        next.delete(id);
        return next;
      });
      await load();
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold">Pending Approvals</h1>
        <input
          value={reviewer}
          onChange={(e) => setReviewer(e.target.value)}
          placeholder="Reviewer name"
          className="rounded border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm"
        />
      </div>

      {notice && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-300">
          {notice}
        </div>
      )}

      {items.length === 0 ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900/40 p-8 text-center text-slate-500">
          No pending approvals.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((a) => (
            <div key={a.id} className="rounded-lg border border-slate-800 bg-slate-900/60 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <RiskBadge risk={a.risk_level} />
                  <span className="font-mono text-sm font-semibold text-sky-300">{a.tool_name}</span>
                  {a.run_id && (
                    <Link to={`/runs/${a.run_id}`} className="text-xs text-slate-400 hover:underline">
                      Run {a.run_id.slice(0, 8)}
                    </Link>
                  )}
                </div>
                <div className="flex gap-2">
                  <button
                    disabled={inFlight.has(a.id)}
                    onClick={() => void decide(a.id, "APPROVED")}
                    className="inline-flex items-center gap-1 rounded bg-emerald-600 px-3 py-1.5 text-xs font-medium hover:bg-emerald-500 disabled:opacity-50"
                  >
                    <CheckCircle className="h-3.5 w-3.5" /> Approve
                  </button>
                  <button
                    disabled={inFlight.has(a.id)}
                    onClick={() => void decide(a.id, "REJECTED")}
                    className="inline-flex items-center gap-1 rounded bg-rose-600 px-3 py-1.5 text-xs font-medium hover:bg-rose-500 disabled:opacity-50"
                  >
                    <XCircle className="h-3.5 w-3.5" /> Reject
                  </button>
                </div>
              </div>
              {a.trigger_reason && <p className="text-xs text-amber-300">{a.trigger_reason}</p>}
              <pre className="rounded bg-slate-950 p-2.5 text-xs font-mono border border-slate-800 overflow-x-auto">
                {JSON.stringify(a.validated_args || {}, null, 2)}
              </pre>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
