import { useCallback, useEffect, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, ShieldAlert } from "lucide-react";
import { api, streamRunEvents } from "../api/client";
import { BudgetBar, ProvenanceBadge, StatusBadge, TaintBadge } from "../components/Badges";
import type { RunStep, RunSummary, RunTrace } from "../types/api";

export function TraceViewer() {
  const { runId } = useParams<{ runId: string }>();
  const [searchParams] = useSearchParams();
  const [run, setRun] = useState<RunSummary | null>(null);
  const [trace, setTrace] = useState<RunTrace | null>(null);
  const [selectedStep, setSelectedStep] = useState<RunStep | null>(null);
  const [blobContent, setBlobContent] = useState<string | null>(null);
  const [showNotes, setShowNotes] = useState(false);

  const load = useCallback(async () => {
    if (!runId) return;
    const [r, t] = await Promise.all([api.getRun(runId), api.getTrace(runId)]);
    setRun(r);
    setTrace(t);
    const targetStep = searchParams.get("step");
    if (targetStep) {
      const found = t.steps.find((s) => String(s.step_number) === targetStep);
      if (found) setSelectedStep(found);
    } else if (!selectedStep && t.steps.length > 0) {
      setSelectedStep(t.steps[0]);
    }
  }, [runId, searchParams, selectedStep]);

  useEffect(() => {
    void load();
    if (!runId) return;
    if (run && run.status !== "RUNNING" && run.status !== "AWAITING_APPROVAL") return;

    const ac = new AbortController();
    void streamRunEvents(
      runId,
      () => {
        void load();
      },
      ac.signal
    ).catch(() => {
      // Fallback polling handles transient stream errors
    });

    const id = setInterval(() => {
      void load();
    }, 2500);
    return () => {
      ac.abort();
      clearInterval(id);
    };
  }, [load, run, runId]);

  if (!run || !trace) {
    return <div className="p-6 font-mono text-xs text-zinc-500">Loading trace...</div>;
  }

  const maxLatency = Math.max(1, ...trace.steps.map((s) => s.latency_ms || 0));

  function jumpToFailedStep() {
    if (!run?.failed_step_id || !trace) return;
    const failed = trace.steps.find((s) => s.id === run.failed_step_id);
    if (failed) setSelectedStep(failed);
  }

  async function loadBlob(blobId: string) {
    if (!runId) return;
    const b = await api.getBlob(runId, blobId);
    setBlobContent(b.full_content);
  }

  return (
    <div className="space-y-4">
      {/* Header Summary */}
      <div className="border border-zinc-800 bg-black p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <StatusBadge status={run.status} />
              <TaintBadge tainted={run.taint_state} />
              <span className="font-mono text-xs text-zinc-400">
                {run.provider}/{run.model}
              </span>
            </div>
            <h1 className="text-base font-semibold text-white">{run.task}</h1>
          </div>
          <div className="flex items-center gap-2">
            {run.failed_step_id && (
              <button
                onClick={jumpToFailedStep}
                className="group relative overflow-hidden inline-flex items-center gap-1.5 bg-[#FF4D00] px-3 py-1.5 font-mono text-xs font-bold uppercase tracking-wider text-black transition"
              >
                <span
                  aria-hidden="true"
                  className="pixel-hover-bg pointer-events-none absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-200"
                  style={{
                    backgroundImage: "radial-gradient(rgba(0,0,0,0.4) 1.3px, transparent 1.3px)",
                    backgroundSize: "5px 5px",
                  }}
                />
                <span className="relative z-10 inline-flex items-center gap-1.5">
                  <AlertTriangle className="h-3.5 w-3.5" /> Jump to Failed Step
                </span>
              </button>
            )}
            <button
              onClick={() => setShowNotes((v) => !v)}
              className="group relative overflow-hidden border border-zinc-800 bg-black px-3 py-1.5 font-mono text-xs uppercase tracking-wider text-zinc-300 hover:border-[#FF4D00] transition"
            >
              <span
                aria-hidden="true"
                className="pixel-hover-bg pointer-events-none absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-200"
                style={{
                  backgroundImage: "radial-gradient(rgba(255,77,0,0.35) 1.3px, transparent 1.3px)",
                  backgroundSize: "5px 5px",
                }}
              />
              <span className="relative z-10">Saved Notes ({trace.notes.length})</span>
            </button>
          </div>
        </div>

        {run.taint_state && (
          <div className="flex items-center gap-2 rounded border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
            <ShieldAlert className="h-4 w-4 shrink-0 text-rose-400" />
            <span>
              Run tainted by untrusted external data. Reasons:{" "}
              <code className="font-mono">{JSON.stringify(run.taint_reasons || [])}</code>
            </span>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
          <BudgetBar label="Steps" used={run.steps_used} max={run.step_budget || 30} />
          <BudgetBar label="Tokens" used={run.total_tokens} max={run.token_budget || 60000} />
        </div>
      </div>

      {/* Execution Architecture Pipeline */}
      <div className="border border-zinc-800 bg-black p-4 space-y-2.5 overflow-x-auto">
        <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-widest text-zinc-500">
          <span>[ EXECUTION ARCHITECTURE • REACT STATE MACHINE ]</span>
          <span className="text-zinc-400">
            {trace.steps.length} STEPS • {run.taint_state ? "TAINTED" : "CLEAN"}
          </span>
        </div>
        <div className="flex items-center justify-between gap-2 min-w-[620px] pt-1">
          {[
            { key: "SYSTEM_POLICY", label: "POLICY", match: ["SYSTEM_POLICY"] },
            { key: "USER_INPUT", label: "INPUT", match: ["USER_INPUT"] },
            { key: "LLM_CALL", label: "LLM", match: ["LLM_CALL"] },
            { key: "POLICY_DECISION", label: "GATE", match: ["POLICY_DECISION"] },
            { key: "TOOL_CALL", label: "SANDBOX", match: ["TOOL_CALL", "TOOL_RESULT"] },
            { key: "FINAL_ANSWER", label: "OUTPUT", match: ["FINAL_ANSWER", "ERROR"] },
          ]
            .filter((node) => trace.steps.some((s) => node.match.includes(s.step_type)))
            .map((node, idx, arr) => {
              const seen = true;
            const isCurrent = selectedStep && node.match.includes(selectedStep.step_type);
            const isErrorNode =
              node.key === "FINAL_ANSWER" &&
              trace.steps.some((s) => s.step_type === "ERROR" || s.status === "DENIED");
            return (
              <div key={node.key} className="flex items-center flex-1 last:flex-none gap-2">
                <motion.div
                  animate={{
                    borderColor: isCurrent
                      ? "#FF4D00"
                      : isErrorNode
                      ? "#f43f5e"
                      : seen
                      ? "#52525b"
                      : "#27272a",
                  }}
                  className={`px-2.5 py-1.5 border font-mono text-[10px] tracking-wider whitespace-nowrap transition-colors ${
                    isCurrent
                      ? "bg-[#FF4D00]/15 text-[#FF4D00] font-bold shadow-[0_0_12px_rgba(255,77,0,0.2)]"
                      : isErrorNode
                      ? "bg-rose-500/10 text-rose-400"
                      : seen
                      ? "bg-zinc-950 text-zinc-200"
                      : "bg-black text-zinc-600"
                  }`}
                >
                  {`0${idx + 1} ${node.label}`}
                </motion.div>
                {idx < arr.length - 1 && (
                  <div
                    className={`h-px flex-1 ${
                      seen ? "bg-[#FF4D00]/50" : "bg-zinc-800"
                    }`}
                  />
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Main Split: Timeline + Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-5 border border-zinc-800 bg-black divide-y divide-zinc-800/80 max-h-[70vh] overflow-y-auto">
          {trace.steps.map((s, idx) => {
            const isFailed = run.failed_step_id === s.id || s.status === "DENIED" || s.step_type === "ERROR";
            const isSelected = selectedStep?.id === s.id;
            const latPct = Math.round(((s.latency_ms || 0) / maxLatency) * 100);
            return (
              <motion.button
                key={s.id}
                initial={{ opacity: 0, x: -6 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ duration: 0.18, delay: Math.min(idx * 0.03, 0.3) }}
                onClick={() => {
                  setSelectedStep(s);
                  setBlobContent(null);
                }}
                className={`w-full text-left p-3.5 transition-colors border-l-2 ${
                  isSelected
                    ? "bg-[#FF4D00]/10 border-l-[#FF4D00]"
                    : isFailed
                    ? "bg-rose-500/10 border-l-rose-500 hover:bg-rose-500/15"
                    : "border-l-transparent hover:bg-zinc-950"
                }`}
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-mono font-bold text-zinc-100">
                    #{s.step_number} {s.step_type}
                  </span>
                  <span
                    className={`font-mono text-[11px] ${
                      isFailed ? "text-rose-400 font-bold" : "text-zinc-500"
                    }`}
                  >
                    {s.status} • {s.latency_ms}ms
                  </span>
                </div>
                {s.tool_name && (
                  <div className="mt-1 text-xs font-mono text-[#FF4D00]">{s.tool_name}</div>
                )}
                <div className="mt-2 h-1 w-full bg-zinc-900 overflow-hidden">
                  <div
                    className={`h-full ${isFailed ? "bg-rose-500" : "bg-[#FF4D00]/80"}`}
                    style={{ width: `${latPct}%` }}
                  />
                </div>
              </motion.button>
            );
          })}
        </div>

        <div className="lg:col-span-7 border border-zinc-800 bg-black p-5 space-y-3 overflow-hidden">
          <AnimatePresence mode="wait">
            {selectedStep ? (
              <motion.div
                key={selectedStep.id}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.16 }}
                className="space-y-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800 pb-3">
                  <div>
                    <h2 className="font-mono text-sm font-bold text-white">
                      Step #{selectedStep.step_number} — {selectedStep.step_type}
                    </h2>
                    {selectedStep.tool_name && (
                      <div className="text-xs font-mono text-[#FF4D00] mt-0.5">
                        {selectedStep.tool_name}
                      </div>
                    )}
                  </div>
                  <ProvenanceBadge provenance={selectedStep.provenance} />
                </div>

                <pre className="whitespace-pre-wrap break-words bg-zinc-950 p-3.5 text-xs font-mono text-zinc-200 max-h-[45vh] overflow-y-auto border border-zinc-800">
                  {selectedStep.content_text || "(empty)"}
                </pre>

                {selectedStep.is_truncated && selectedStep.full_payload_ref && (
                  <div className="space-y-2">
                    <button
                      onClick={() => void loadBlob(selectedStep.full_payload_ref!)}
                      className="border border-[#FF4D00]/50 bg-[#FF4D00]/10 px-3 py-1.5 font-mono text-xs text-[#FF4D00] hover:bg-[#FF4D00]/20 transition"
                    >
                      Load Full Blob
                    </button>
                    {blobContent && (
                      <pre className="whitespace-pre-wrap bg-zinc-950 p-3.5 text-xs font-mono text-emerald-400 border border-zinc-800 max-h-60 overflow-y-auto">
                        {blobContent}
                      </pre>
                    )}
                  </div>
                )}
              </motion.div>
            ) : (
              <div className="font-mono text-xs text-zinc-500">Select a step to inspect.</div>
            )}
          </AnimatePresence>
        </div>
      </div>

      {showNotes && (
        <div className="border border-zinc-800 bg-black p-4 space-y-3">
          <h3 className="font-mono text-xs font-bold uppercase tracking-widest text-white">
            [ Saved Notes ]
          </h3>
          {trace.notes.length === 0 ? (
            <p className="font-mono text-xs text-zinc-500">No saved notes for this run.</p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {trace.notes.map((n) => (
                <div key={n.key} className="border border-zinc-800 bg-zinc-950 p-3 space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-bold text-[#FF4D00]">{n.key}</span>
                    <ProvenanceBadge provenance={n.provenance} />
                  </div>
                  <p className="text-xs text-zinc-300 whitespace-pre-wrap">{n.content}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
