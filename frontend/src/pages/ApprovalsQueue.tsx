import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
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
    <div className="space-y-5">
      <div className="flex items-center justify-between border-b border-zinc-800 pb-4">
        <h1 className="font-mono text-sm font-bold uppercase tracking-widest text-white">
          [ Pending Approvals ]
        </h1>
        <input
          value={reviewer}
          onChange={(e) => setReviewer(e.target.value)}
          placeholder="Reviewer name"
          className="border border-zinc-800 bg-black px-3 py-1.5 font-mono text-xs text-zinc-200 focus:border-[#FF4D00] focus:outline-none"
        />
      </div>

      {notice && (
        <div className="border border-amber-500/40 bg-amber-500/10 px-3 py-2 font-mono text-xs text-amber-300">
          {notice}
        </div>
      )}

      {items.length === 0 ? (
        <div className="border border-zinc-800 bg-black p-10 text-center font-mono text-xs text-zinc-500">
          No pending approvals.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((a) => (
            <motion.div
              key={a.id}
              initial="rest"
              whileHover="hover"
              className="group relative border border-zinc-800 bg-black p-4 space-y-3 hover:bg-zinc-950/50 transition-colors"
            >
              <motion.div
                aria-hidden="true"
                className="absolute top-0 left-0 right-0 h-[2px] bg-[#FF4D00] origin-left"
                variants={{ rest: { scaleX: 0 }, hover: { scaleX: 1 } }}
                transition={{ duration: 0.28, ease: "easeOut" }}
              />
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <RiskBadge risk={a.risk_level} />
                  <span className="font-mono text-sm font-semibold text-[#FF4D00]">{a.tool_name}</span>
                  {a.run_id && (
                    <Link to={`/runs/${a.run_id}`} className="font-mono text-xs text-zinc-400 hover:text-white hover:underline">
                      Run {a.run_id.slice(0, 8)}
                    </Link>
                  )}
                </div>
                <div className="flex gap-2">
                  <button
                    disabled={inFlight.has(a.id)}
                    onClick={() => void decide(a.id, "APPROVED")}
                    className="group relative overflow-hidden inline-flex items-center gap-1 bg-emerald-600 px-3 py-1.5 font-mono text-xs font-bold uppercase tracking-wider text-black hover:bg-emerald-500 disabled:opacity-50"
                  >
                    <span
                      aria-hidden="true"
                      className="pixel-hover-bg pointer-events-none absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-200"
                      style={{
                        backgroundImage: "radial-gradient(rgba(0,0,0,0.4) 1.3px, transparent 1.3px)",
                        backgroundSize: "5px 5px",
                      }}
                    />
                    <span className="relative z-10 inline-flex items-center gap-1">
                      <CheckCircle className="h-3.5 w-3.5" /> Approve
                    </span>
                  </button>
                  <button
                    disabled={inFlight.has(a.id)}
                    onClick={() => void decide(a.id, "REJECTED")}
                    className="group relative overflow-hidden inline-flex items-center gap-1 bg-rose-600 px-3 py-1.5 font-mono text-xs font-bold uppercase tracking-wider text-white hover:bg-rose-500 disabled:opacity-50"
                  >
                    <span
                      aria-hidden="true"
                      className="pixel-hover-bg pointer-events-none absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-200"
                      style={{
                        backgroundImage: "radial-gradient(rgba(0,0,0,0.4) 1.3px, transparent 1.3px)",
                        backgroundSize: "5px 5px",
                      }}
                    />
                    <span className="relative z-10 inline-flex items-center gap-1">
                      <XCircle className="h-3.5 w-3.5" /> Reject
                    </span>
                  </button>
                </div>
              </div>
              {a.trigger_reason && <p className="text-xs text-amber-300">{a.trigger_reason}</p>}
              <pre className="rounded bg-slate-950 p-2.5 text-xs font-mono border border-slate-800 overflow-x-auto">
                {JSON.stringify(a.validated_args || {}, null, 2)}
              </pre>
            </motion.div>
          ))}
        </div>
      )}
    </div>
  );
}
