import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Cpu, Database, Lock, ShieldCheck, Terminal } from "lucide-react";

const LAYERS = [
  {
    id: "agents",
    badge: "[ YOUR AGENTS ]",
    title: "Any model, zero frameworks.",
    subtitle: "Raw httpx • OpenAI-Compat • Ollama • Mock",
    rows: [
      { k: "ReAct Loop", v: "Explicit state machine (no LangGraph)" },
      { k: "Budgets", v: "30 steps • 60k tokens • 180s monotonic" },
      { k: "Context", v: "3-level compaction + saved_notes" },
      { k: "Loop Guard", v: "Canonical arg hash + repeat warning" },
    ],
  },
  {
    id: "boundary",
    badge: "[ X2 • THE BOUNDARY ]",
    title: "Deterministic policy per tool call.",
    subtitle: "ADR-002 Taint Tracking • Docker Sandbox",
    rows: [
      { k: "PolicyEngine", v: "ALLOW / REQUIRE_APPROVAL / DENY" },
      { k: "Taint Gate", v: "UNTRUSTED_EXTERNAL → escalates writes" },
      { k: "Tool Registry", v: "Draft 2020-12 JSON Schema + 64KB cap" },
      { k: "Python Sandbox", v: "Docker --network=none --read-only" },
    ],
  },
  {
    id: "infra",
    badge: "[ THE INFRASTRUCTURE ]",
    title: "PostgreSQL trace + MCP + OTel.",
    subtitle: "Append-only steps • SSE • Prometheus",
    rows: [
      { k: "Trace Store", v: "PostgreSQL 16 + Alembic + Blob store" },
      { k: "MCP Client", v: "Raw JSON-RPC 2.0 (stdio + Streamable HTTP)" },
      { k: "Sanitizer", v: "redact_secrets() on logs, SSE & blobs" },
      { k: "Observability", v: "OpenTelemetry + Prometheus + Grafana" },
    ],
  },
] as const;

export function ArchitectureStack() {
  const [activeIdx, setActiveIdx] = useState(1);

  useEffect(() => {
    const t = setInterval(() => {
      setActiveIdx((i) => (i + 1) % LAYERS.length);
    }, 4000);
    return () => clearInterval(t);
  }, []);

  const active = LAYERS[activeIdx];

  return (
    <section className="py-10 border-t border-zinc-800 space-y-8">
      <div className="space-y-3 max-w-2xl">
        <div className="font-mono text-xs tracking-[0.2em] text-zinc-400 uppercase">
          [ WHERE X2 FITS ]
        </div>
        <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-white uppercase leading-[0.98]">
          Your Agent Is The Product.
          <br />
          X2 Is Where It Runs.
        </h2>
        <p className="text-sm text-zinc-400 leading-relaxed">
          You bring the prompt and model. X2 runs the isolated runtime underneath — deterministic
          taint tracking, Docker sandboxing, and step-level trace observability.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
        {/* Left: 3-Layer Isometric 3D Stack */}
        <div className="lg:col-span-7 relative flex flex-col items-center justify-center py-12 select-none overflow-hidden">
          {/* Floating side badges like the video */}
          <motion.div
            animate={{ opacity: activeIdx >= 1 ? 1 : 0.35, x: activeIdx >= 1 ? 0 : -6 }}
            transition={{ duration: 0.4 }}
            className="hidden sm:flex items-center gap-1.5 absolute left-4 bottom-12 border border-zinc-800 bg-black/90 px-2.5 py-1 font-mono text-[9px] text-zinc-400"
          >
            <span className="h-1.5 w-1.5 rounded-full bg-[#FF4D00] animate-pulse" />
            MCP TOOLS <span className="text-zinc-600">• 20+</span>
          </motion.div>
          <motion.div
            animate={{ opacity: activeIdx >= 1 ? 1 : 0.35, x: activeIdx >= 1 ? 0 : 6 }}
            transition={{ duration: 0.4 }}
            className="hidden sm:flex items-center gap-1.5 absolute right-4 bottom-16 border border-zinc-800 bg-black/90 px-2.5 py-1 font-mono text-[9px] text-zinc-400"
          >
            <Lock className="h-2.5 w-2.5 text-[#FF4D00]" />
            SECRETS <span className="text-zinc-600">• REDACTED</span>
          </motion.div>

          <div
            className="w-full max-w-md flex flex-col items-center gap-3"
            style={{
              transform: "perspective(900px) rotateX(42deg) rotateZ(-20deg)",
              transformStyle: "preserve-3d",
            }}
          >
          {/* Layer 0: Your Agents */}
          <motion.button
            type="button"
            onClick={() => setActiveIdx(0)}
            animate={{ y: activeIdx === 0 ? -10 : 0, scale: activeIdx === 0 ? 1.03 : 0.98 }}
            transition={{ type: "spring", stiffness: 260, damping: 20 }}
            className={`w-full max-w-md border px-5 py-4 text-left transition-colors duration-300 ${
              activeIdx === 0
                ? "border-white bg-zinc-900 shadow-xl"
                : "border-zinc-800 bg-zinc-950/80 opacity-75 hover:opacity-100"
            }`}
          >
            <div className="flex items-center justify-between font-mono text-xs">
              <span className="inline-flex items-center gap-2 text-white font-bold">
                <Cpu className="h-4 w-4 text-zinc-400" /> YOUR AGENTS
              </span>
              <span className="text-zinc-500 text-[10px]">openai_compat • ollama • mock</span>
            </div>
          </motion.button>

          {/* Layer 1: X2 Boundary (#FF4D00) */}
          <motion.button
            type="button"
            onClick={() => setActiveIdx(1)}
            animate={{ y: activeIdx === 1 ? -10 : 0, scale: activeIdx === 1 ? 1.03 : 0.98 }}
            transition={{ type: "spring", stiffness: 260, damping: 20 }}
            className={`w-full max-w-md border px-5 py-5 text-left transition-colors duration-300 ${
              activeIdx === 1
                ? "border-[#FF4D00] bg-[#FF4D00] text-black shadow-[0_0_30px_rgba(255,77,0,0.25)]"
                : "border-[#FF4D00]/50 bg-[#FF4D00]/15 text-[#FF4D00] hover:bg-[#FF4D00]/25"
            }`}
          >
            <div className="flex items-center justify-between font-mono text-xs">
              <span className="inline-flex items-center gap-2 font-extrabold tracking-wider">
                <ShieldCheck className="h-4 w-4" /> X2 • THE BOUNDARY
              </span>
              <span className="text-[10px] font-bold uppercase">
                PolicyEngine • Sandbox
              </span>
            </div>
            <div className="grid grid-cols-4 gap-2 mt-3 pt-2 border-t border-current/20 font-mono text-[10px]">
              <span className="inline-flex items-center gap-1">
                <Lock className="h-3 w-3" /> Taint
              </span>
              <span className="inline-flex items-center gap-1">
                <Terminal className="h-3 w-3" /> Docker
              </span>
              <span>Schema</span>
              <span>SQL RO</span>
            </div>
          </motion.button>

          {/* Layer 2: Infrastructure */}
          <motion.button
            type="button"
            onClick={() => setActiveIdx(2)}
            animate={{ y: activeIdx === 2 ? -10 : 0, scale: activeIdx === 2 ? 1.03 : 0.98 }}
            transition={{ type: "spring", stiffness: 260, damping: 20 }}
            className={`w-full max-w-md border px-5 py-4 text-left transition-colors duration-300 ${
              activeIdx === 2
                ? "border-white bg-zinc-900 shadow-xl"
                : "border-zinc-800 bg-zinc-950/80 opacity-75 hover:opacity-100"
            }`}
          >
            <div className="flex items-center justify-between font-mono text-xs">
              <span className="inline-flex items-center gap-2 text-white font-bold">
                <Database className="h-4 w-4 text-zinc-400" /> THE INFRASTRUCTURE
              </span>
              <span className="text-zinc-500 text-[10px]">Postgres • MCP • OTel</span>
            </div>
          </motion.button>
          </div>
        </div>

        {/* Right: Active Layer Details */}
        <div className="lg:col-span-5 border border-zinc-800 bg-black p-6 overflow-hidden relative">
          <AnimatePresence mode="wait">
            <motion.div
              key={active.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.25, ease: "easeOut" }}
              className="space-y-4"
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs text-[#FF4D00] tracking-widest">{active.badge}</span>
                <div className="flex items-center gap-1.5 font-mono text-[10px]">
                  {LAYERS.map((layer, idx) => (
                    <button
                      key={layer.id}
                      type="button"
                      onClick={() => setActiveIdx(idx)}
                      className={`px-1.5 py-0.5 border transition ${
                        idx === activeIdx
                          ? "border-[#FF4D00] text-[#FF4D00] bg-[#FF4D00]/10"
                          : "border-zinc-800 text-zinc-600 hover:text-zinc-300"
                      }`}
                    >
                      0{idx + 1}
                    </button>
                  ))}
                </div>
              </div>
              <div>
                <h3 className="text-xl font-bold text-white">{active.title}</h3>
                <p className="font-mono text-xs text-zinc-500 mt-1">{active.subtitle}</p>
              </div>
              <div className="divide-y divide-zinc-800/80 border-t border-zinc-800 pt-2">
                {active.rows.map((r, idx) => (
                  <motion.div
                    key={r.k}
                    initial={{ opacity: 0, x: 8 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ duration: 0.2, delay: idx * 0.05 }}
                    className="py-2.5 flex items-center justify-between gap-4 font-mono text-xs"
                  >
                    <span className="text-zinc-400">{r.k}</span>
                    <span className="text-white text-right">{r.v}</span>
                  </motion.div>
                ))}
              </div>
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </section>
  );
}
