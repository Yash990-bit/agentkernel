import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, RefreshCw, XCircle } from "lucide-react";
import { api } from "../api/client";
import { StatusBadge, TaintBadge } from "../components/Badges";
import { HeroTerminal, PixelMatrixBackground } from "../components/HeroTerminal";
import type { RunSummary } from "../types/api";

const FILTERS = ["ALL", "RUNNING", "AWAITING_APPROVAL", "COMPLETED", "FAILED", "BUDGET_EXCEEDED"];

export function RunsDashboard() {
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [filter, setFilter] = useState("ALL");
  const [error, setError] = useState<string | null>(null);
  const [showNew, setShowNew] = useState(false);

  const [task, setTask] = useState("");
  const [provider, setProvider] = useState("mock");
  const [model, setModel] = useState("mock-agent-v1");
  const [stepBudget, setStepBudget] = useState(30);
  const [tokenBudget, setTokenBudget] = useState(60000);
  const [timeBudget, setTimeBudget] = useState(180);

  const load = useCallback(async () => {
    try {
      const data = await api.listRuns(filter);
      setRuns(data.runs);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load runs");
    }
  }, [filter]);

  useEffect(() => {
    void load();
    const id = setInterval(() => void load(), 4000);
    return () => clearInterval(id);
  }, [load]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!task.trim()) return;
    await api.createRun({
      task,
      provider,
      model,
      step_budget: stepBudget,
      token_budget: tokenBudget,
      time_budget_sec: timeBudget,
    });
    setTask("");
    setShowNew(false);
    await load();
  }

  return (
    <div className="space-y-8">
      {/* E2B-Style Brutalist Hero + Interactive Terminal */}
      <section className="relative overflow-hidden -mx-6 lg:-mx-12 px-6 lg:px-12 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center py-10 lg:py-14">
        <PixelMatrixBackground />
        <div className="relative z-10 lg:col-span-5 space-y-5">
          <div className="font-mono text-xs tracking-[0.2em] text-zinc-400 uppercase">
            [ X2 AGENT KERNEL ]
          </div>
          <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-white uppercase leading-[0.95]">
            Deterministic Agent Runtime
          </h1>
          <p className="text-base text-zinc-400 leading-relaxed max-w-md">
            X2 runs framework-free AI agents on raw APIs with deterministic taint tracking,
            Docker isolation, and step-level trace observability.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <button
              onClick={() => setShowNew(true)}
              className="group relative overflow-hidden inline-flex items-center gap-2 bg-[#FF4D00] text-white font-mono text-xs font-bold uppercase tracking-widest px-6 py-3 transition"
            >
              <span
                aria-hidden="true"
                className="pixel-hover-bg pointer-events-none absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-200"
                style={{
                  backgroundImage: "radial-gradient(rgba(0,0,0,0.45) 1.3px, transparent 1.3px)",
                  backgroundSize: "5px 5px",
                }}
              />
              <span className="relative z-10">Start A Run</span>
            </button>
            <Link
              to="/tools"
              className="group relative overflow-hidden inline-flex items-center gap-2 border border-zinc-700 hover:border-white text-zinc-200 font-mono text-xs font-semibold uppercase tracking-widest px-6 py-3 transition"
            >
              <span
                aria-hidden="true"
                className="pixel-hover-bg pointer-events-none absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-200"
                style={{
                  backgroundImage: "radial-gradient(rgba(255,77,0,0.35) 1.3px, transparent 1.3px)",
                  backgroundSize: "5px 5px",
                }}
              />
              <span className="relative z-10">Tools Registry</span>
            </Link>
          </div>
        </div>

        <HeroTerminal />
      </section>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-mono font-semibold uppercase tracking-wider">Live Agent Runs</h2>
        <div className="flex items-center gap-2">
          <button
            onClick={() => void load()}
            className="inline-flex items-center gap-1.5 rounded border border-slate-700 px-3 py-1.5 text-sm hover:bg-slate-800"
          >
            <RefreshCw className="h-4 w-4" /> Refresh
          </button>
          <button
            onClick={() => setShowNew(true)}
            className="inline-flex items-center gap-1.5 rounded bg-sky-600 px-3 py-1.5 text-sm font-medium hover:bg-sky-500"
          >
            <Plus className="h-4 w-4" /> New Run
          </button>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`rounded-full px-3 py-1 text-xs font-medium border ${
              filter === f
                ? "bg-sky-600/20 text-sky-300 border-sky-500/40"
                : "bg-slate-900 text-slate-400 border-slate-800 hover:text-slate-200"
            }`}
          >
            {f}
          </button>
        ))}
      </div>

      {error && (
        <div className="rounded border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      <div className="overflow-x-auto rounded-lg border border-slate-800 bg-slate-900/50">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
            <tr>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Taint</th>
              <th className="px-4 py-3">Task</th>
              <th className="px-4 py-3">Provider / Model</th>
              <th className="px-4 py-3">Steps</th>
              <th className="px-4 py-3">Tokens</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {runs.map((r) => (
              <tr key={r.run_id} className="hover:bg-slate-900">
                <td className="px-4 py-3">
                  <StatusBadge status={r.status} />
                </td>
                <td className="px-4 py-3">
                  <TaintBadge tainted={r.taint_state} />
                </td>
                <td className="px-4 py-3 max-w-md truncate">
                  <Link to={`/runs/${r.run_id}`} className="text-sky-400 hover:underline font-medium">
                    {r.task}
                  </Link>
                </td>
                <td className="px-4 py-3 font-mono text-xs text-slate-400">
                  {r.provider}/{r.model}
                </td>
                <td className="px-4 py-3 font-mono text-xs">{r.steps_used}</td>
                <td className="px-4 py-3 font-mono text-xs">{r.total_tokens.toLocaleString()}</td>
                <td className="px-4 py-3 text-right space-x-2">
                  <Link
                    to={`/runs/${r.run_id}`}
                    className="text-xs text-sky-400 hover:underline"
                  >
                    Trace
                  </Link>
                  {(r.status === "RUNNING" || r.status === "AWAITING_APPROVAL") && (
                    <button
                      onClick={() => void api.cancelRun(r.run_id).then(load)}
                      className="inline-flex items-center gap-1 text-xs text-rose-400 hover:text-rose-300"
                    >
                      <XCircle className="h-3.5 w-3.5" /> Cancel
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {runs.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                  No runs found. Click &ldquo;New Run&rdquo; to start one.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {showNew && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form
            onSubmit={(e) => void handleCreate(e)}
            className="w-full max-w-lg rounded-lg border border-slate-800 bg-slate-900 p-5 space-y-4"
          >
            <h2 className="text-lg font-semibold">Start New Agent Run</h2>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Task Prompt</label>
              <textarea
                rows={3}
                value={task}
                onChange={(e) => setTask(e.target.value)}
                required
                placeholder="Analyze top 5 customers by revenue..."
                className="w-full rounded border border-slate-700 bg-slate-950 p-2.5 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-slate-400 mb-1">Provider</label>
                <select
                  value={provider}
                  onChange={(e) => setProvider(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-2 text-sm"
                >
                  <option value="mock">mock</option>
                  <option value="ollama">ollama</option>
                  <option value="openai_compat">openai_compat</option>
                </select>
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Model</label>
                <input
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-2 text-sm font-mono"
                />
              </div>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="block text-xs text-slate-400 mb-1">Max Steps</label>
                <input
                  type="number"
                  min={1}
                  max={100}
                  value={stepBudget}
                  onChange={(e) => setStepBudget(Number(e.target.value))}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-sm font-mono"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Max Tokens</label>
                <input
                  type="number"
                  min={100}
                  max={500000}
                  value={tokenBudget}
                  onChange={(e) => setTokenBudget(Number(e.target.value))}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-sm font-mono"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Wall Sec</label>
                <input
                  type="number"
                  min={5}
                  max={1800}
                  value={timeBudget}
                  onChange={(e) => setTimeBudget(Number(e.target.value))}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-sm font-mono"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowNew(false)}
                className="rounded border border-slate-700 px-3 py-1.5 text-sm hover:bg-slate-800"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded bg-sky-600 px-4 py-1.5 text-sm font-medium hover:bg-sky-500"
              >
                Launch Run
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
