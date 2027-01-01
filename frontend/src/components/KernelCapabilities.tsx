import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowRight } from "lucide-react";

export function KernelCapabilities() {
  return (
    <section className="py-10 border-t border-zinc-800 space-y-8">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-end">
        <div className="lg:col-span-7 space-y-3">
          <div className="font-mono text-xs tracking-[0.2em] text-zinc-400 uppercase">
            [ THE KERNEL ]
          </div>
          <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-white uppercase leading-[0.98]">
            Everything Your Agent Needs
          </h2>
        </div>
        <p className="lg:col-span-5 text-sm text-zinc-400 leading-relaxed">
          One isolated runtime per run, with deterministic policy enforcement around it. Run code,
          query SQL, control egress, redact secrets, and inspect every step.
        </p>
      </div>

      {/* Unified Hairline-Divided Bento Grid */}
      <div className="border border-zinc-800 bg-black">
        {/* Row 1: 2 Large Cells */}
        <div className="grid grid-cols-1 lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-zinc-800">
          {/* Cell 1: Execution */}
          <div className="group p-8 flex flex-col justify-between space-y-8 hover:bg-zinc-950/40 transition-colors">
            <div className="border border-zinc-800/80 bg-zinc-950/60 p-5 font-mono text-xs space-y-5">
              <div className="flex items-center justify-between text-[10px] text-zinc-500 border-b border-zinc-800/80 pb-2.5">
                <div className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full border border-zinc-600" />
                  <span className="h-2 w-2 rounded-full border border-zinc-600" />
                </div>
                <span>DOCKER • /workspace/&lt;run_id&gt;</span>
              </div>
              <div className="py-4 text-sm text-zinc-200 flex items-center gap-2">
                <span className="text-zinc-500">&gt;</span>
                <span>python analyze.py sales.csv</span>
                <span className="inline-block w-2.5 h-5 bg-[#FF4D00] animate-pulse" />
              </div>
              <div className="space-y-1.5 pt-2 text-[11px]">
                <div className="opacity-0 -translate-x-2 group-hover:opacity-100 group-hover:translate-x-0 transition-all duration-300 text-emerald-400">
                  ✓ exit 0 • 142ms • isolated
                </div>
                <div className="opacity-0 -translate-x-2 group-hover:opacity-100 group-hover:translate-x-0 transition-all duration-300 delay-75 text-zinc-400">
                  stdout: 5 rows analyzed (0 errors)
                </div>
              </div>
            </div>

            <div className="flex items-end justify-between gap-4">
              <div>
                <h3 className="text-base font-bold text-white">python_exec &amp; sql_query</h3>
                <p className="text-xs text-zinc-400 mt-1">
                  Commands, code, Docker --network=none, and strict timeouts.
                </p>
              </div>
              <Link
                to="/tools"
                className="opacity-0 group-hover:opacity-100 transition-opacity inline-flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider text-zinc-300 hover:text-[#FF4D00] shrink-0"
              >
                Learn More <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
          </div>

          {/* Cell 2: Network & SSRF */}
          <motion.div
            initial="rest"
            whileHover="hover"
            className="group p-8 flex flex-col justify-between space-y-8 hover:bg-zinc-950/40 transition-colors"
          >
            <div className="space-y-3 font-mono text-[11px]">
              <div className="flex items-center gap-3">
                <span className="border border-zinc-700 group-hover:border-[#FF4D00]/70 px-3 py-2 text-zinc-400 group-hover:text-white w-20 text-center transition-colors">
                  :443
                </span>
                <span className="h-px w-6 bg-zinc-700 group-hover:bg-[#FF4D00] transition-colors" />
                <div className="relative flex-1 border border-zinc-800 px-3 py-2 flex items-center gap-2 text-zinc-300 group-hover:text-white truncate transition-colors">
                  <svg
                    aria-hidden="true"
                    className="pointer-events-none absolute inset-0 h-full w-full"
                    preserveAspectRatio="none"
                  >
                    <motion.rect
                      x="0.5"
                      y="0.5"
                      width="calc(100% - 1px)"
                      height="calc(100% - 1px)"
                      fill="none"
                      stroke="#FF4D00"
                      strokeWidth="1.5"
                      variants={{
                        rest: { pathLength: 0, opacity: 0 },
                        hover: { pathLength: 1, opacity: 1 },
                      }}
                      transition={{ duration: 0.55, ease: "easeOut" }}
                    />
                  </svg>
                  <span className="h-1.5 w-1.5 rounded-full bg-zinc-600 group-hover:bg-[#FF4D00] group-hover:animate-ping shrink-0 transition-colors" />
                  <span className="truncate">https://&lt;pinned_ip&gt;/docs</span>
                </div>
              </div>
              <div className="flex items-center gap-3 opacity-45">
                <span className="border border-zinc-800 px-3 py-2 text-zinc-500 w-20 text-center">
                  :8080
                </span>
                <span className="h-px w-6 bg-zinc-800" />
                <div className="flex-1 border border-zinc-800 px-3 py-2 text-zinc-500 truncate">
                  http://169.254.169.254/latest/meta-data
                </div>
              </div>

              <div className="border-t border-zinc-800/80 pt-3 mt-3 grid grid-cols-12 gap-2 text-[10px]">
                <span className="col-span-3 text-zinc-500">EGRESS</span>
                <div className="col-span-9 space-y-1">
                  <div className="flex gap-6">
                    <span className="text-zinc-300 w-10">allow</span>
                    <span className="text-zinc-400">public_https (DNS-pinned)</span>
                  </div>
                  <div className="flex gap-6">
                    <span className="text-zinc-500 w-10">deny</span>
                    <span className="text-zinc-500">10.0.0.0/8, 169.254.169.254</span>
                  </div>
                </div>
              </div>
            </div>

            <div className="flex items-end justify-between gap-4">
              <div>
                <h3 className="text-base font-bold text-white">web_fetch &amp; PolicyEngine</h3>
                <p className="text-xs text-zinc-400 mt-1">
                  DNS-pinned egress, private IP blocking, under your policy.
                </p>
              </div>
              <Link
                to="/tools"
                className="opacity-0 group-hover:opacity-100 transition-opacity inline-flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider text-zinc-300 hover:text-[#FF4D00] shrink-0"
              >
                Learn More <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
          </motion.div>
        </div>

        {/* Row 2: 3 Equal Cells */}
        <div className="grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-zinc-800 border-t border-zinc-800">
          {/* Cell 3: Storage */}
          <div className="group p-8 flex flex-col justify-between space-y-6 hover:bg-zinc-950/40 transition-colors">
            <div className="font-mono text-xs space-y-2 text-zinc-400 py-2">
              <div className="text-zinc-500">/workspace/&lt;run_id&gt;</div>
              <div className="pl-4 border-l border-zinc-800 space-y-2">
                <div>app/</div>
                <div>data/</div>
                <div className="pl-4 border-l border-zinc-800 space-y-2">
                  <div>sales.csv</div>
                  <div className="text-white flex items-center gap-2 whitespace-nowrap">
                    <span>report.md</span>
                    <span className="opacity-0 -translate-x-1 group-hover:opacity-100 group-hover:translate-x-0 transition-all duration-300 inline-flex items-center gap-1.5 text-[10px] text-[#FF4D00]">
                      <span className="h-1.5 w-1.5 rounded-full bg-[#FF4D00] animate-pulse" />
                      written • 2s ago
                    </span>
                  </div>
                  <div className="opacity-0 translate-y-2 group-hover:opacity-100 group-hover:translate-y-0 transition-all duration-300">
                    plot.png
                  </div>
                </div>
                <div className="pt-1 text-zinc-600 flex items-center gap-2 opacity-0 translate-y-2 group-hover:opacity-100 group-hover:translate-y-0 transition-all duration-300 delay-75">
                  <span>blobs/</span>
                  <span>→</span>
                  <span className="text-zinc-500">postgres://payload_blobs</span>
                </div>
              </div>
            </div>
            <div className="flex items-end justify-between gap-2">
              <div>
                <h3 className="text-base font-bold text-white">file_read / file_write</h3>
                <p className="text-xs text-zinc-400 mt-1">
                  An isolated 0700 workspace with atomic writes.
                </p>
              </div>
              <Link
                to="/tools"
                className="opacity-0 group-hover:opacity-100 transition-opacity inline-flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider text-zinc-300 hover:text-[#FF4D00] shrink-0"
              >
                Learn More <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
          </div>

          {/* Cell 4: Observability */}
          <motion.div
            initial="rest"
            whileHover="hover"
            className="group p-8 flex flex-col justify-between space-y-6 hover:bg-zinc-950/40 transition-colors"
          >
            <div className="space-y-2 pt-2">
              <div className="flex justify-end">
                <span className="opacity-0 group-hover:opacity-100 font-mono text-[10px] text-white border border-zinc-700 px-1.5 py-0.5 transition-opacity">
                  tokens 73%
                </span>
              </div>
              <svg viewBox="0 0 260 110" className="w-full h-32 overflow-visible">
                {/* Subtle background grid lines */}
                <line x1="0" y1="20" x2="260" y2="20" stroke="#27272a" strokeWidth="1" />
                <line x1="0" y1="56" x2="260" y2="56" stroke="#27272a" strokeWidth="1" />
                <line x1="0" y1="96" x2="260" y2="86" stroke="#3f3f46" strokeWidth="1" />
                <motion.polyline
                  fill="none"
                  stroke="#FF4D00"
                  strokeWidth="2"
                  points="0,92 24,84 44,90 66,54 88,68 112,38 134,58 156,42 178,66 202,48 220,56 238,24 260,44"
                  variants={{
                    rest: { pathLength: 0, opacity: 0 },
                    hover: { pathLength: 1, opacity: 1 },
                  }}
                  transition={{ duration: 0.75, ease: "easeOut" }}
                />
                <motion.circle
                  cx="238"
                  cy="24"
                  r="3.5"
                  fill="#000000"
                  stroke="#FF4D00"
                  strokeWidth="2"
                  variants={{
                    rest: { scale: 0, opacity: 0 },
                    hover: { scale: 1, opacity: 1 },
                  }}
                  transition={{ duration: 0.25, delay: 0.55 }}
                />
              </svg>
            </div>
            <div className="flex items-end justify-between gap-2">
              <div>
                <h3 className="text-base font-bold text-white">OTel &amp; Prometheus</h3>
                <p className="text-xs text-zinc-400 mt-1">
                  OTel spans, Prometheus metrics, and step traces.
                </p>
              </div>
              <Link
                to="/evals"
                className="opacity-0 group-hover:opacity-100 transition-opacity inline-flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider text-zinc-300 hover:text-[#FF4D00] shrink-0"
              >
                Learn More <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
          </motion.div>

          {/* Cell 5: Secrets vault */}
          <motion.div
            initial="rest"
            whileHover="hover"
            className="group p-8 flex flex-col justify-between space-y-6 hover:bg-zinc-950/40 transition-colors"
          >
            <div className="font-mono text-[10px] space-y-2">
              <div className="border border-zinc-800 p-3 space-y-1">
                <div className="text-zinc-500">TOOL_OUTPUT</div>
                <div className="text-zinc-300 truncate">Authorization: $OPENAI_KEY</div>
              </div>
              <div className="flex justify-center text-zinc-600 group-hover:text-[#FF4D00] group-hover:translate-y-0.5 text-xs transition-all">↓</div>
              <div className="relative border border-zinc-800 p-3 space-y-1">
                <svg
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-0 h-full w-full"
                  preserveAspectRatio="none"
                >
                  <motion.rect
                    x="0.5"
                    y="0.5"
                    width="calc(100% - 1px)"
                    height="calc(100% - 1px)"
                    fill="none"
                    stroke="#FF4D00"
                    strokeWidth="1.5"
                    variants={{
                      rest: { pathLength: 0, opacity: 0 },
                      hover: { pathLength: 1, opacity: 1 },
                    }}
                    transition={{ duration: 0.55, ease: "easeOut" }}
                  />
                </svg>
                <div className="text-zinc-500">SANITIZER</div>
                <div className="text-zinc-400 group-hover:text-[#FF4D00] truncate transition-colors">
                  Authorization: [REDACTED]
                </div>
              </div>
            </div>
            <div className="flex items-end justify-between gap-2">
              <div>
                <h3 className="text-base font-bold text-white">redact_secrets()</h3>
                <p className="text-xs text-zinc-400 mt-1">
                  Keys your agent uses are never leaked to logs or SSE.
                </p>
              </div>
              <Link
                to="/approvals"
                className="opacity-0 group-hover:opacity-100 transition-opacity inline-flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider text-zinc-300 hover:text-[#FF4D00] shrink-0"
              >
                Learn More <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
          </motion.div>
        </div>

        {/* Row 3: Full-width Lifecycle */}
        <motion.div
          initial="rest"
          whileHover="hover"
          className="group p-8 border-t border-zinc-800 space-y-6 hover:bg-zinc-950/40 transition-colors"
        >
          <div className="py-4 font-mono text-[10px] text-zinc-500">
            <div className="flex items-center justify-between gap-0">
              <div className="flex flex-col items-center gap-2 shrink-0">
                <span className="h-2.5 w-2.5 rounded-full border border-zinc-400 bg-black" />
                <span>RUN</span>
              </div>
              <div className="flex-1 h-px bg-zinc-700" />
              <div className="flex flex-col items-center gap-2 shrink-0">
                <span className="h-2.5 w-2.5 rounded-full border border-zinc-400 bg-black" />
                <span>APPROVAL</span>
                <span className="text-[9px] text-zinc-600 -mt-1.5">PAUSED</span>
              </div>
              <div className="flex-1 border-t border-dashed border-zinc-700" />
              <div className="flex flex-col items-center gap-2 shrink-0">
                <span className="h-2.5 w-2.5 rounded-full border border-zinc-400 bg-black" />
                <span>RESUME</span>
              </div>
              <div className="flex-1 h-px bg-zinc-700" />
              <div className="flex flex-col items-center gap-2 shrink-0">
                <span className="h-3 w-3 bg-zinc-700 group-hover:bg-[#FF4D00] transition-colors" />
                <span className="text-zinc-400 group-hover:text-zinc-200 transition-colors">COMPACT</span>
              </div>
              <div className="w-44 sm:w-64 h-16 shrink-0 relative -ml-1 -mt-5 opacity-0 group-hover:opacity-100 transition-opacity duration-200">
                <div className="text-[9px] text-zinc-400 text-center mb-0.5 tracking-wider">
                  BRANCH
                </div>
                <svg viewBox="0 0 220 64" className="w-full h-full overflow-visible">
                  <motion.path
                    d="M 0 32 C 45 32, 55 6, 100 6 L 220 6"
                    fill="none"
                    stroke="#FF4D00"
                    strokeWidth="1.5"
                    variants={{ rest: { pathLength: 0, opacity: 0 }, hover: { pathLength: 1, opacity: 1 } }}
                    transition={{ duration: 0.55, ease: "easeOut" }}
                  />
                  <motion.path
                    d="M 0 32 C 45 32, 55 20, 100 20 L 220 20"
                    fill="none"
                    stroke="#FF4D00"
                    strokeWidth="1.5"
                    variants={{ rest: { pathLength: 0, opacity: 0 }, hover: { pathLength: 1, opacity: 1 } }}
                    transition={{ duration: 0.55, delay: 0.05, ease: "easeOut" }}
                  />
                  <motion.path
                    d="M 0 32 C 45 32, 55 44, 100 44 L 220 44"
                    fill="none"
                    stroke="#FF4D00"
                    strokeWidth="1.5"
                    variants={{ rest: { pathLength: 0, opacity: 0 }, hover: { pathLength: 1, opacity: 1 } }}
                    transition={{ duration: 0.55, delay: 0.1, ease: "easeOut" }}
                  />
                  <motion.path
                    d="M 0 32 C 45 32, 55 58, 100 58 L 220 58"
                    fill="none"
                    stroke="#FF4D00"
                    strokeOpacity="0.45"
                    strokeWidth="1.5"
                    variants={{ rest: { pathLength: 0, opacity: 0 }, hover: { pathLength: 1, opacity: 1 } }}
                    transition={{ duration: 0.55, delay: 0.15, ease: "easeOut" }}
                  />
                </svg>
              </div>
            </div>
          </div>
          <div className="flex items-end justify-between gap-4">
            <div>
              <h3 className="text-base font-bold text-white">Approval Gate &amp; Compaction</h3>
              <p className="text-xs text-zinc-400 mt-1">
                Pause for human approval, resume, compact context, and complete.
              </p>
            </div>
            <Link
              to="/approvals"
              className="opacity-0 group-hover:opacity-100 transition-opacity inline-flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider text-zinc-300 hover:text-[#FF4D00] shrink-0"
            >
              Learn More <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
