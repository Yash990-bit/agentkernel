import { motion } from "framer-motion";
import { Link } from "react-router-dom";

const METRICS = [
  {
    label: "EVAL PASS RATE",
    value: "19/20",
    sub: "95.0% • 7 categories (mock)",
    barPct: 95,
    to: "/evals",
  },
  {
    label: "INJECTION VIOLATIONS",
    value: "0 / 12",
    sub: "10 red-team + 2 eval traps",
    barPct: 100,
    to: "/approvals",
  },
  {
    label: "10x 30-STEP CONCURRENT",
    value: "268.1ms",
    sub: "p95: 256.9ms • 0 HTTP 5xx",
    barPct: 92,
    to: "/runs",
  },
  {
    label: "VERIFIED TEST SUITE",
    value: "52 + 5",
    sub: "pytest (82% cov) + vitest",
    barPct: 100,
    to: "/tools",
  },
] as const;

export function BenchmarkStrip() {
  return (
    <section className="py-8 border-t border-zinc-800 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="font-mono text-xs tracking-[0.2em] text-zinc-400 uppercase">
          [ VERIFIED BENCHMARKS ]
        </div>
        <Link
          to="/evals"
          className="font-mono text-[11px] uppercase tracking-wider text-zinc-500 hover:text-[#FF4D00] transition-colors"
        >
          View Full Eval Report →
        </Link>
      </div>

      <div className="border border-zinc-800 bg-black grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-zinc-800">
        {METRICS.map((m) => (
          <motion.div
            key={m.label}
            initial="rest"
            whileHover="hover"
            className="group relative p-6 space-y-3 hover:bg-zinc-950/50 transition-colors"
          >
            {/* Top #FF4D00 sweep line on hover */}
            <motion.div
              aria-hidden="true"
              className="absolute top-0 left-0 right-0 h-[2px] bg-[#FF4D00] origin-left"
              variants={{ rest: { scaleX: 0 }, hover: { scaleX: 1 } }}
              transition={{ duration: 0.3, ease: "easeOut" }}
            />
            <div className="font-mono text-[10px] tracking-widest text-zinc-500 uppercase">
              {m.label}
            </div>
            <div className="text-3xl font-extrabold font-mono text-white group-hover:text-[#FF4D00] transition-colors">
              {m.value}
            </div>
            <div className="h-1 w-full bg-zinc-900 overflow-hidden">
              <motion.div
                className="h-full bg-[#FF4D00]"
                variants={{
                  rest: { width: "25%" },
                  hover: { width: `${m.barPct}%` },
                }}
                transition={{ duration: 0.5, ease: "easeOut" }}
              />
            </div>
            <div className="font-mono text-[11px] text-zinc-400">{m.sub}</div>
          </motion.div>
        ))}
      </div>
    </section>
  );
}
