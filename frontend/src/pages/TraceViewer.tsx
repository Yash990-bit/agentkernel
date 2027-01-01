import { useCallback, useEffect, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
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
                className="inline-flex items-center gap-1.5 rounded bg-rose-600 px-3 py-1.5 text-xs font-semibold hover:bg-rose-500"
              >
                <AlertTriangle className="h-4 w-4" /> Jump to Failed Step
              </button>
            )}
            <button
              onClick={() => setShowNotes((v) => !v)}
              className="rounded border border-slate-700 px-3 py-1.5 text-xs hover:bg-slate-800"
            >
              Saved Notes ({trace.notes.length})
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

      {/* Main Split: Timeline + Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-5 rounded-lg border border-slate-800 bg-slate-900/40 divide-y divide-slate-800/70 max-h-[70vh] overflow-y-auto">
          {trace.steps.map((s) => {
            const isFailed = run.failed_step_id === s.id || s.status === "DENIED" || s.step_type === "ERROR";
            const isSelected = selectedStep?.id === s.id;
            const latPct = Math.round(((s.latency_ms || 0) / maxLatency) * 100);
            return (
              <button
                key={s.id}
                onClick={() => {
                  setSelectedStep(s);
                  setBlobContent(null);
                }}
                className={`w-full text-left p-3 transition ${
                  isSelected ? "bg-sky-500/10 border-l-2 border-sky-400" : "hover:bg-slate-900"
                } ${isFailed ? "bg-rose-500/10" : ""}`}
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-mono font-semibold text-slate-200">
                    #{s.step_number} {s.step_type}
                  </span>
                  <span
                    className={`font-mono ${
                      isFailed ? "text-rose-400 font-semibold" : "text-slate-400"
                    }`}
                  >
                    {s.status} • {s.latency_ms}ms
                  </span>
                </div>
                {s.tool_name && (
                  <div className="mt-1 text-xs font-mono text-sky-300">{s.tool_name}</div>
                )}
                <div className="mt-1.5 h-1 w-full bg-slate-800 rounded overflow-hidden">
                  <div className="h-full bg-sky-500/70" style={{ width: `${latPct}%` }} />
                </div>
              </button>
            );
          })}
        </div>

        <div className="lg:col-span-7 rounded-lg border border-slate-800 bg-slate-900/40 p-4 space-y-3">
          {selectedStep ? (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
                <div>
                  <h2 className="font-mono text-sm font-semibold">
                    Step #{selectedStep.step_number} — {selectedStep.step_type}
                  </h2>
                  {selectedStep.tool_name && (
                    <div className="text-xs font-mono text-sky-400">{selectedStep.tool_name}</div>
                  )}
                </div>
                <ProvenanceBadge provenance={selectedStep.provenance} />
              </div>

              <pre className="whitespace-pre-wrap break-words rounded bg-slate-950 p-3 text-xs font-mono text-slate-200 max-h-[45vh] overflow-y-auto border border-slate-800">
                {selectedStep.content_text || "(empty)"}
              </pre>

              {selectedStep.is_truncated && selectedStep.full_payload_ref && (
                <div className="space-y-2">
                  <button
                    onClick={() => void loadBlob(selectedStep.full_payload_ref!)}
                    className="rounded border border-amber-500/40 bg-amber-500/10 px-3 py-1.5 text-xs text-amber-300 hover:bg-amber-500/20"
                  >
                    Load Full Blob
                  </button>
                  {blobContent && (
                    <pre className="whitespace-pre-wrap rounded bg-slate-950 p-3 text-xs font-mono text-emerald-300 border border-slate-800 max-h-60 overflow-y-auto">
                      {blobContent}
                    </pre>
                  )}
                </div>
              )}
            </>
          ) : (
            <div className="text-sm text-slate-500">Select a step to inspect.</div>
          )}
        </div>
      </div>

      {showNotes && (
        <div className="rounded-lg border border-slate-800 bg-slate-900/50 p-4 space-y-2">
          <h3 className="text-sm font-semibold">Saved Notes</h3>
          {trace.notes.length === 0 ? (
            <p className="text-xs text-slate-500">No saved notes for this run.</p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {trace.notes.map((n) => (
                <div key={n.key} className="rounded border border-slate-800 bg-slate-950 p-3 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-semibold text-sky-300">{n.key}</span>
                    <ProvenanceBadge provenance={n.provenance} />
                  </div>
                  <p className="text-xs text-slate-300 whitespace-pre-wrap">{n.content}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
