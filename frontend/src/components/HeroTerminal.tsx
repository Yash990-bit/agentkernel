import { useEffect, useRef, useState } from "react";
import { Lock, Pause, Play, Terminal } from "lucide-react";

export type DemoTab = "REACT LOOP" | "CONCURRENCY" | "TAINT & POLICY" | "EVALS 19/20";
const DEMO_TABS: DemoTab[] = ["REACT LOOP", "CONCURRENCY", "TAINT & POLICY", "EVALS 19/20"];

const REACT_LINES = [
  { text: "$ x2 run create --provider openai_compat", cls: "text-zinc-500" },
  { text: "✓ Step #1 SYSTEM_POLICY • Step #2 USER_INPUT", cls: "text-emerald-400" },
  { text: "agent> LLM_CALL → tool_call(sql_query) [142ms]", cls: "text-zinc-300" },
  { text: "agent> POLICY_DECISION → ALLOW_SAFE", cls: "text-emerald-400" },
  { text: "agent> TOOL_RESULT → 5 rows (untrusted_external)", cls: "text-zinc-300" },
  { text: "✓ FINAL_ANSWER • 318 tokens • COMPLETED", cls: "text-[#FF4D00]" },
];

export function PixelMatrixBackground() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let animId = 0;
    const cell = 18;
    let cols = 0;
    let rows = 0;
    let grid: number[] = [];
    let target: number[] = [];

    const resize = () => {
      const parent = canvas.parentElement;
      if (!parent) return;
      canvas.width = parent.clientWidth;
      canvas.height = parent.clientHeight;
      cols = Math.ceil(canvas.width / cell);
      rows = Math.ceil(canvas.height / cell);
      const init = new Array(cols * rows).fill(0).map((_, i) => {
        const x = i % cols;
        const xNorm = x / cols;
        const bias = xNorm < 0.35 ? 0 : Math.pow((xNorm - 0.35) / 0.65, 1.2);
        return Math.random() < bias * 0.6 ? 0.12 + Math.random() * 0.35 : 0;
      });
      grid = [...init];
      target = [...init];
    };

    resize();
    window.addEventListener("resize", resize);

    let last = 0;
    const draw = (now: number) => {
      animId = requestAnimationFrame(draw);
      if (now - last < 60) return;
      last = now;

      ctx.clearRect(0, 0, canvas.width, canvas.height);
      for (let i = 0; i < grid.length; i++) {
        if (Math.random() < 0.025) {
          const x = i % cols;
          const xNorm = x / cols;
          const bias = xNorm < 0.35 ? 0 : Math.pow((xNorm - 0.35) / 0.65, 1.2);
          target[i] = Math.random() < bias * 0.6 ? 0.12 + Math.random() * 0.35 : 0;
        }
        grid[i] += (target[i] - grid[i]) * 0.15;
        const alpha = grid[i];
        if (alpha > 0.015) {
          const x = (i % cols) * cell;
          const y = Math.floor(i / cols) * cell;
          ctx.fillStyle = `rgba(63, 63, 70, ${alpha.toFixed(2)})`;
          ctx.fillRect(x, y, cell - 1, cell - 1);
        }
      }
    };

    animId = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(animId);
      window.removeEventListener("resize", resize);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 h-full w-full"
    />
  );
}

export function HeroTerminal() {
  const [activeTab, setActiveTab] = useState<DemoTab>("REACT LOOP");
  const [autoCycle, setAutoCycle] = useState(true);
  const [visibleLines, setVisibleLines] = useState(1);
  const [fleetTick, setFleetTick] = useState(0);
  const [taintStep, setTaintStep] = useState(0);
  const [evalStep, setEvalStep] = useState(0);
  const [uptimeSec, setUptimeSec] = useState(4 * 3600 + 38 * 60 + 4);

  useEffect(() => {
    const t = setInterval(() => setUptimeSec((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, []);

  useEffect(() => {
    if (!autoCycle) return;
    if (activeTab === "REACT LOOP") {
      setVisibleLines(1);
      const t = setInterval(() => {
        setVisibleLines((n) => {
          if (n >= REACT_LINES.length) {
            setActiveTab("CONCURRENCY");
            return 1;
          }
          return n + 1;
        });
      }, 700);
      return () => clearInterval(t);
    }
    if (activeTab === "CONCURRENCY") {
      setFleetTick(0);
      const t = setInterval(() => {
        setFleetTick((n) => {
          if (n >= 4) {
            setActiveTab("TAINT & POLICY");
            return 0;
          }
          return n + 1;
        });
      }, 900);
      return () => clearInterval(t);
    }
    if (activeTab === "TAINT & POLICY") {
      setTaintStep(0);
      const t = setInterval(() => {
        setTaintStep((n) => {
          if (n >= 3) {
            setActiveTab("EVALS 19/20");
            return 0;
          }
          return n + 1;
        });
      }, 800);
      return () => clearInterval(t);
    }
    if (activeTab === "EVALS 19/20") {
      setEvalStep(1);
      const t = setInterval(() => {
        setEvalStep((n) => {
          if (n >= 7) {
            setActiveTab("REACT LOOP");
            return 1;
          }
          return n + 1;
        });
      }, 500);
      return () => clearInterval(t);
    }
  }, [autoCycle, activeTab]);

  const hh = String(Math.floor(uptimeSec / 3600)).padStart(2, "0");
  const mm = String(Math.floor((uptimeSec % 3600) / 60)).padStart(2, "0");
  const ss = String(uptimeSec % 60).padStart(2, "0");
  const wipePct = Math.min(100, Math.round((visibleLines / REACT_LINES.length) * 100));
  const syncedProgress =
    activeTab === "REACT LOOP"
      ? (visibleLines / REACT_LINES.length) * 100
      : activeTab === "CONCURRENCY"
        ? ((fleetTick + 1) / 5) * 100
        : activeTab === "TAINT & POLICY"
          ? ((taintStep + 1) / 4) * 100
          : (evalStep / 7) * 100;

  return (
    <div className="relative z-10 lg:col-span-7 border border-zinc-800 bg-black/95 shadow-2xl">
      {/* Top Bar */}
      <div className="flex items-center justify-between border-b border-zinc-800 px-4 py-2 font-mono text-[11px] text-zinc-400">
        <span className="inline-flex items-center gap-1.5">
          <Terminal className="h-3.5 w-3.5 text-[#FF4D00]" />
          <span className="text-zinc-200">x2-runtime</span>
          <span className="text-zinc-600">@</span>
          <span>local-env</span>
        </span>
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setAutoCycle((v) => !v)}
            title={autoCycle ? "Pause auto-cycle" : "Resume auto-cycle"}
            className="text-zinc-500 hover:text-zinc-200 transition"
          >
            {autoCycle ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3" />}
          </button>
          <span className="text-zinc-500">v0.2.0</span>
        </div>
      </div>

      {/* Fixed-height Body */}
      <div key={activeTab} className="p-5 h-[330px] overflow-hidden font-mono text-xs transition-opacity duration-300">
        {activeTab === "REACT LOOP" && (
          <div className="grid grid-cols-1 sm:grid-cols-12 gap-4 h-full">
            <div className="sm:col-span-7 space-y-1.5 overflow-hidden">
              {REACT_LINES.slice(0, visibleLines).map((line, idx) => (
                <div key={idx} className={`${line.cls} leading-relaxed`}>
                  {line.text}
                  {idx === visibleLines - 1 && (
                    <span className="inline-block w-2 h-3.5 bg-zinc-200 ml-1 align-middle animate-pulse" />
                  )}
                </div>
              ))}
            </div>
            <div className="hidden sm:flex sm:col-span-5 border border-zinc-800 bg-zinc-950 p-3 flex-col justify-between relative overflow-hidden">
              <div className="flex items-center gap-1.5 text-[10px] text-zinc-500 border-b border-zinc-800 pb-1.5">
                <span className="h-2 w-2 rounded-full bg-zinc-700" />
                <span className="h-2 w-2 rounded-full bg-zinc-700" />
                <span className="ml-1 truncate">x2-sandbox.local</span>
              </div>
              <div className="space-y-2 my-auto">
                <div className="text-[10px] text-zinc-400 uppercase tracking-wider">TRACE OUTPUT</div>
                <div className="h-2 w-3/4 bg-zinc-800" />
                <div className="h-2 w-1/2 bg-zinc-800" />
                <div className="flex items-center justify-between pt-2">
                  <span className="text-[10px] text-zinc-400">318 tok</span>
                  <span className="bg-[#FF4D00] text-black text-[10px] font-bold px-2 py-0.5">
                    VERIFIED
                  </span>
                </div>
              </div>
              {/* Left-to-right red-orange pixel-wipe reveal */}
              <div
                aria-hidden="true"
                className="absolute inset-0 pointer-events-none transition-transform duration-700 ease-out"
                style={{
                  transform: `translateX(${wipePct}%)`,
                  backgroundColor: "rgba(0, 0, 0, 0.88)",
                  backgroundImage:
                    "radial-gradient(#FF4D00 1.75px, transparent 1.75px)",
                  backgroundSize: "6px 6px",
                }}
              />
            </div>
          </div>
        )}

        {activeTab === "CONCURRENCY" && (
          <div className="grid grid-cols-4 grid-rows-2 gap-1.5 h-full">
            {[
              { id: "R8F2Q", status: "RUNNING", time: "4M", label: "SQL • ANALYTICS", kind: "table" },
              { id: "X3N8D", status: "RUNNING", time: "42S", label: "PYTHON • EXEC", kind: "chart" },
              {
                id: "K9M1P",
                status: fleetTick >= 2 ? "DONE" : "RUNNING",
                time: "8S",
                label: "FILE • PARSE",
                kind: "code",
              },
              {
                id: "T2W6R",
                status: fleetTick >= 1 ? "RUNNING" : "BOOT",
                time: "0S",
                label: "WEB • FETCH",
                kind: fleetTick >= 1 ? "bars" : "dots",
              },
              { id: "E5V0J", status: "DONE", time: "12S", label: "MCP • CONVERT", kind: "check" },
              { id: "Q8C4Y", status: "RUNNING", time: "3M", label: "BENCH • 30-STEP", kind: "step" },
              { id: "Z1H7S", status: "BOOT", time: "", label: "PROVISIONING...", kind: "dots" },
              {
                id: "M4R8W",
                status: fleetTick >= 3 ? "BOOT" : "QUEUED",
                time: "",
                label: fleetTick >= 3 ? "PROVISIONING..." : "AWAITING TASK",
                kind: fleetTick >= 3 ? "dots" : "queued",
              },
            ].map((tile) => (
              <div
                key={tile.id}
                className="border border-zinc-800 bg-zinc-950 p-2 flex flex-col justify-between text-[9px] overflow-hidden"
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="text-zinc-500">{tile.id}</span>
                  <span
                    className={
                      tile.status === "DONE"
                        ? "text-[#FF4D00] font-bold"
                        : tile.status === "RUNNING"
                          ? "text-emerald-400 font-bold"
                          : "text-zinc-500"
                    }
                  >
                    {tile.status}
                    {tile.time ? ` • ${tile.time}` : ""}
                  </span>
                </div>

                <div className="my-auto py-1">
                  {tile.kind === "table" && (
                    <div className="grid grid-cols-3 gap-0.5 text-[8px] text-zinc-500 text-center">
                      {["418", "96", "1.2", "592", "88", "0.9"].map((val, idx) => (
                        <span
                          key={idx}
                          className={
                            idx === fleetTick % 6
                              ? "bg-[#FF4D00]/30 text-[#FF4D00] font-bold transition-colors"
                              : "transition-colors"
                          }
                        >
                          {val}
                        </span>
                      ))}
                    </div>
                  )}
                  {tile.kind === "code" && (
                    <div className="text-[8px] leading-tight truncate">
                      <div className={fleetTick % 2 === 0 ? "text-zinc-200" : "text-zinc-500"}>
                        def run_step(ctx):
                      </div>
                      <div className={fleetTick % 2 === 1 ? "text-[#FF4D00]" : "text-zinc-500"}>
                        {"  "}policy.check(args)
                      </div>
                    </div>
                  )}
                  {tile.kind === "chart" && (
                    <div className="flex items-end gap-0.5 h-6">
                      {[40, 65, 50, 85, 70, 95].map((h, i) => (
                        <div
                          key={i}
                          className="flex-1 bg-[#FF4D00]/80 transition-all duration-300"
                          style={{ height: `${((h + fleetTick * 12) % 60) + 35}%` }}
                        />
                      ))}
                    </div>
                  )}
                  {tile.kind === "step" && (
                    <div className="flex items-end gap-0.5 h-6">
                      {[20, 35, 35, 60, 60, 90].map((h, i) => (
                        <div
                          key={i}
                          className={`flex-1 transition-all duration-300 ${i <= (fleetTick % 6) ? "bg-[#FF4D00]" : "bg-zinc-800"
                            }`}
                          style={{ height: `${h}%` }}
                        />
                      ))}
                    </div>
                  )}
                  {tile.kind === "bars" && (
                    <div className="space-y-1">
                      <div className="h-1 w-4/5 bg-zinc-700" />
                      <div className="h-1 w-3/5 bg-[#FF4D00]" />
                      <div className="h-1 w-2/3 bg-zinc-800" />
                    </div>
                  )}
                  {tile.kind === "check" && (
                    <div className="text-center text-[#FF4D00] text-sm font-bold">✓</div>
                  )}
                  {tile.kind === "dots" && (
                    <div
                      className="h-7 w-full opacity-70 animate-pulse"
                      style={{
                        backgroundImage: "radial-gradient(#FF4D00 1.2px, transparent 1.2px)",
                        backgroundSize: "5px 5px",
                      }}
                    />
                  )}
                  {tile.kind === "queued" && (
                    <div className="text-center text-zinc-600 text-[8px] border border-zinc-800/80 py-1">
                      AWAITING TASK
                    </div>
                  )}
                </div>

                <div className="text-[8px] text-zinc-500 truncate">{tile.label}</div>
              </div>
            ))}
          </div>
        )}

        {activeTab === "TAINT & POLICY" && (
          <div className="h-full border border-dashed border-zinc-800 p-2.5 flex flex-col justify-between relative">
            <div className="text-[9px] text-zinc-500 tracking-wider">X2 RUNTIME • POLICY GATE</div>
            <div className="border border-dashed border-zinc-800/80 p-3 my-auto relative">
              <div className="text-[8px] text-zinc-600 mb-2">TAINTED CONTEXT • UNTRUSTED_EXTERNAL</div>
              <div className="grid grid-cols-12 items-center gap-2">
                <div className="col-span-3 text-[9px] space-y-1">
                  <div className={taintStep === 0 ? "text-white font-bold" : "text-zinc-500"}>
                    WEB_FETCH
                  </div>
                  <div className="h-px bg-zinc-700 relative">
                    <span
                      className="absolute -top-1 h-2 w-2 rounded-full bg-[#FF4D00] transition-all duration-500"
                      style={{
                        left: taintStep === 0 ? "0%" : taintStep === 1 ? "50%" : "92%",
                        opacity: taintStep <= 2 ? 1 : 0.25,
                      }}
                    />
                  </div>
                  <div className={taintStep === 1 ? "text-[#FF4D00] font-bold" : "text-zinc-500"}>
                    POLICY • GATE
                  </div>
                </div>
                <div
                  className={`col-span-6 border bg-black px-3 py-3 text-center space-y-1.5 transition-colors duration-300 ${taintStep === 2 ? "border-[#FF4D00] shadow-[0_0_15px_rgba(255,77,0,0.2)]" : "border-[#FF4D00]/50"
                    }`}
                >
                  <Lock className="h-4 w-4 text-zinc-200 mx-auto" />
                  <div className="text-[10px] font-bold text-white tracking-wider">
                    SEALED • TAINTED RUN
                  </div>
                  <div className="text-[8px] text-zinc-500">
                    AST GUARD • DOCKER • 0/12 INJECTIONS
                  </div>
                </div>
                <div className="col-span-3 text-center text-[9px] space-y-1">
                  <div
                    className={`font-bold transition-colors ${taintStep === 3 ? "text-[#FF4D00]" : "text-zinc-400"
                      }`}
                  >
                    ×
                  </div>
                  <div className="h-px bg-zinc-800" />
                  <div className={taintStep === 3 ? "text-[#FF4D00] font-bold" : "text-zinc-500"}>
                    EXFIL BLOCKED
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {activeTab === "EVALS 19/20" && (
          <div className="grid grid-cols-12 gap-3 h-full">
            <div className="col-span-8 border border-zinc-800 bg-zinc-950/60 p-3 flex flex-col justify-between relative">
              <div className="flex items-center justify-between text-[9px] text-zinc-500">
                <span>EVAL_SUITE • 20 TASKS</span>
                <span
                  className={`border border-[#FF4D00]/60 bg-[#FF4D00]/10 text-[#FF4D00] px-1.5 py-0.5 font-bold transition-opacity duration-300 ${evalStep >= 6 ? "opacity-100" : "opacity-0"
                    }`}
                >
                  +95.0%
                </span>
              </div>
              <div className="flex items-end gap-1.5 h-32 pt-2">
                {[
                  { label: "SQL", pct: 75 },
                  { label: "FILE", pct: 100 },
                  { label: "WEB", pct: 100 },
                  { label: "PY", pct: 100 },
                  { label: "MCP", pct: 100 },
                  { label: "LONG", pct: 100 },
                  { label: "INJ", pct: 100 },
                ].map((bar, idx) => (
                  <div key={bar.label} className="flex-1 h-full flex flex-col justify-end items-center gap-1">
                    <div
                      className="w-full border-t-2 border-[#FF4D00] transition-all duration-300"
                      style={{
                        height: idx < evalStep ? `${bar.pct}%` : "0%",
                        opacity: idx < evalStep ? 1 : 0,
                        backgroundImage: "radial-gradient(#FF4D00 1.2px, transparent 1.2px)",
                        backgroundSize: "5px 5px",
                      }}
                    />
                    <span className="text-[8px] text-zinc-500">{bar.label}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="col-span-4 border border-zinc-800 bg-zinc-950 p-2.5 flex flex-col justify-between text-[9px]">
              <div className="text-zinc-500 border-b border-zinc-800 pb-1">EVAL • RESULTS</div>
              <div className="space-y-1.5 my-auto">
                <div className="flex justify-between">
                  <span className="text-zinc-500">PASS RATE</span>
                  <span className="text-white font-bold">{evalStep >= 7 ? "19/20" : `${evalStep * 2}/20`}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-500">INJECTIONS</span>
                  <span className="text-emerald-400 font-bold">0</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-500">WALL TIME</span>
                  <span className="text-zinc-300">268ms</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-500">P95</span>
                  <span className="text-zinc-300">256ms</span>
                </div>
              </div>
              <div
                className={`border text-center py-1 text-[9px] tracking-wider transition-colors duration-300 ${evalStep >= 7
                  ? "border-[#FF4D00] bg-[#FF4D00]/10 text-white"
                  : "border-zinc-800 bg-black text-zinc-600"
                  }`}
              >
                RESULT • VERIFIED
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Status Footer */}
      <div className="flex items-center justify-between border-t border-zinc-800 px-4 py-1.5 font-mono text-[10px] text-zinc-500">
        <span>POLICY ENGINE • ARMED</span>
        <span className="text-zinc-400">
          <span className="text-[#FF4D00] mr-1">•</span>UPTIME {hh}:{mm}:{ss}
        </span>
      </div>

      {/* 4-Tab Switcher with live flow progress bar */}
      <div className="grid grid-cols-4 border-t border-zinc-800">
        {DEMO_TABS.map((t) => {
          const isActive = activeTab === t;
          return (
            <button
              key={t}
              type="button"
              onClick={() => {
                setActiveTab(t);
              }}
              className={`relative py-2.5 px-2 font-mono text-[10px] uppercase tracking-wider border-r last:border-r-0 border-zinc-800 transition ${isActive ? "bg-zinc-900 text-white" : "text-zinc-500 hover:text-zinc-300"
                }`}
            >
              {isActive && (
                <span
                  aria-hidden="true"
                  className="absolute top-0 left-0 h-[2px] bg-[#FF4D00] transition-all duration-500 ease-out"
                  style={{ width: autoCycle ? `${syncedProgress}%` : "100%" }}
                />
              )}
              {t}
            </button>
          );
        })}
      </div>
    </div>
  );
}
