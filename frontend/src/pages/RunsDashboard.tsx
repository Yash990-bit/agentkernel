import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, RefreshCw, XCircle } from "lucide-react";
import { api } from "../api/client";
import { StatusBadge, TaintBadge } from "../components/Badges";
import { ArchitectureStack } from "../components/ArchitectureStack";
import { BenchmarkStrip } from "../components/BenchmarkStrip";
import { HeroTerminal, PixelMatrixBackground } from "../components/HeroTerminal";
import { KernelCapabilities } from "../components/KernelCapabilities";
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

      <ArchitectureStack />

      <KernelCapabilities />

      <BenchmarkStrip />

      <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-zinc-800">
        <h2 className="text-sm font-mono font-bold uppercase tracking-widest text-zinc-200">
          [ Live Agent Runs ]
        </h2>
        <div className="flex items-center gap-2">
          <button
            onClick={() => void load()}
            className="inline-flex items-center gap-1.5 border border-zinc-800 bg-black px-3 py-1.5 font-mono text-xs uppercase tracking-wider text-zinc-300 hover:border-zinc-600 transition"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
          <button
            onClick={() => setShowNew(true)}
            className="inline-flex items-center gap-1.5 bg-[#FF4D00] hover:bg-[#e64500] px-3 py-1.5 font-mono text-xs font-bold uppercase tracking-wider text-black transition"
          >
            <Plus className="h-3.5 w-3.5" /> New Run
          </button>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`px-3 py-1 font-mono text-[11px] uppercase tracking-wider border transition ${
              filter === f
                ? "bg-zinc-900 text-white border-[#FF4D00]"
                : "bg-black text-zinc-500 border-zinc-800 hover:text-zinc-300 hover:border-zinc-700"
            }`}
          >
            {f}
          </button>
        ))}
      </div>

      {error && (
        <div className="border border-rose-500/40 bg-rose-500/10 p-3 font-mono text-xs text-rose-300">
          {error}
        </div>
      )}

      <div className="overflow-x-auto border border-zinc-800 bg-black">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-zinc-800 bg-zinc-950 font-mono text-[11px] uppercase tracking-wider text-zinc-400">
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
          <tbody className="divide-y divide-zinc-800/80">
            {runs.map((r) => (
              <tr key={r.run_id} className="hover:bg-zinc-950 transition-colors">
                <td className="px-4 py-3">
                  <StatusBadge status={r.status} />
                </td>
                <td className="px-4 py-3">
                  <TaintBadge tainted={r.taint_state} />
                </td>
                <td className="px-4 py-3 max-w-md truncate">
                  <Link to={`/runs/${r.run_id}`} className="text-zinc-100 hover:text-[#FF4D00] font-medium transition-colors">
                    {r.task}
                  </Link>
                </td>
                <td className="px-4 py-3 font-mono text-xs text-zinc-400">
                  {r.provider}/{r.model}
                </td>
                <td className="px-4 py-3 font-mono text-xs text-zinc-300">{r.steps_used}</td>
                <td className="px-4 py-3 font-mono text-xs text-zinc-300">{r.total_tokens.toLocaleString()}</td>
                <td className="px-4 py-3 text-right space-x-3 font-mono text-xs">
                  <Link
                    to={`/runs/${r.run_id}`}
                    className="text-[#FF4D00] hover:underline uppercase"
                  >
                    Trace
                  </Link>
                  {(r.status === "RUNNING" || r.status === "AWAITING_APPROVAL") && (
                    <button
                      onClick={() => void api.cancelRun(r.run_id).then(load)}
                      className="inline-flex items-center gap-1 text-rose-400 hover:text-rose-300 uppercase"
                    >
                      <XCircle className="h-3.5 w-3.5" /> Cancel
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {runs.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-10 text-center font-mono text-xs text-zinc-500">
                  No runs found. Click &ldquo;Start A Run&rdquo; or &ldquo;New Run&rdquo; to execute an agent.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {showNew && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4">
          <form
            onSubmit={(e) => void handleCreate(e)}
            className="w-full max-w-lg border border-zinc-800 bg-zinc-950 p-6 space-y-4 shadow-2xl"
          >
            <h2 className="font-mono text-sm font-bold uppercase tracking-widest text-white border-b border-zinc-800 pb-3">
              [ Start New Agent Run ]
            </h2>
            <div>
              <label className="block font-mono text-[11px] uppercase tracking-wider text-zinc-400 mb-1.5">
                Task Prompt
              </label>
              <textarea
                rows={3}
                value={task}
                onChange={(e) => setTask(e.target.value)}
                required
                placeholder="Analyze top 5 customers by revenue..."
                className="w-full border border-zinc-800 bg-black p-2.5 text-sm text-zinc-100 focus:border-[#FF4D00] focus:outline-none"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block font-mono text-[11px] uppercase tracking-wider text-zinc-400 mb-1.5">
                  Provider
                </label>
                <select
                  value={provider}
                  onChange={(e) => setProvider(e.target.value)}
                  className="w-full border border-zinc-800 bg-black px-2.5 py-2 text-sm text-zinc-100 font-mono focus:border-[#FF4D00] focus:outline-none"
                >
                  <option value="mock">mock</option>
                  <option value="ollama">ollama</option>
                  <option value="openai_compat">openai_compat</option>
                </select>
              </div>
              <div>
                <label className="block font-mono text-[11px] uppercase tracking-wider text-zinc-400 mb-1.5">
                  Model
                </label>
                <input
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                  className="w-full border border-zinc-800 bg-black px-2.5 py-2 text-sm text-zinc-100 font-mono focus:border-[#FF4D00] focus:outline-none"
                />
              </div>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="block font-mono text-[11px] uppercase tracking-wider text-zinc-400 mb-1.5">
                  Max Steps
                </label>
                <input
                  type="number"
                  min={1}
                  max={100}
                  value={stepBudget}
                  onChange={(e) => setStepBudget(Number(e.target.value))}
                  className="w-full border border-zinc-800 bg-black px-2.5 py-1.5 text-sm text-zinc-100 font-mono focus:border-[#FF4D00] focus:outline-none"
                />
              </div>
              <div>
                <label className="block font-mono text-[11px] uppercase tracking-wider text-zinc-400 mb-1.5">
                  Max Tokens
                </label>
                <input
                  type="number"
                  min={100}
                  max={500000}
                  value={tokenBudget}
                  onChange={(e) => setTokenBudget(Number(e.target.value))}
                  className="w-full border border-zinc-800 bg-black px-2.5 py-1.5 text-sm text-zinc-100 font-mono focus:border-[#FF4D00] focus:outline-none"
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
