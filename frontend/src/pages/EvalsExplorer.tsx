import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { api } from "../api/client";
import type { EvalSuiteDetail, EvalSuiteSummary } from "../types/api";

export function EvalsExplorer() {
  const [suites, setSuites] = useState<EvalSuiteSummary[]>([]);
  const [detail, setDetail] = useState<EvalSuiteDetail | null>(null);

  useEffect(() => {
    void api.listEvals().then((d) => {
      setSuites(d.suites);
      if (d.suites.length > 0) {
        void api.getEvalDetail(d.suites[0].id).then(setDetail);
      }
    });
  }, []);

  return (
    <div className="space-y-5">
      <div className="border-b border-zinc-800 pb-4">
        <h1 className="font-mono text-sm font-bold uppercase tracking-widest text-white">
          [ Evaluations Explorer ]
        </h1>
      </div>

      {suites.length === 0 ? (
        <div className="border border-zinc-800 bg-black p-10 text-center font-mono text-xs text-zinc-500">
          No evaluation suite runs recorded yet.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {suites.map((s) => (
            <motion.button
              key={s.id}
              initial="rest"
              whileHover="hover"
              onClick={() => void api.getEvalDetail(s.id).then(setDetail)}
              className="group relative text-left border border-zinc-800 bg-black p-4 hover:bg-zinc-950/50 transition-colors"
            >
              <motion.div
                aria-hidden="true"
                className="absolute top-0 left-0 right-0 h-[2px] bg-[#FF4D00] origin-left"
                variants={{ rest: { scaleX: 0 }, hover: { scaleX: 1 } }}
                transition={{ duration: 0.28, ease: "easeOut" }}
              />
              <div className="font-mono font-bold text-sm text-white">{s.suite_name}</div>
              <div className="text-xs font-mono text-zinc-500 mt-1">
                {s.provider}/{s.model}
              </div>
              <div className="mt-3 flex items-center justify-between text-xs font-mono">
                <span className="text-emerald-400">
                  {s.passed_tasks}/{s.total_tasks} ({Math.round(s.pass_rate * 100)}%)
                </span>
                <span className="text-rose-400">
                  {s.injection_violations} injection violations
                </span>
              </div>
            </motion.button>
          ))}
        </div>
      )}

      {detail && (
        <div className="overflow-x-auto border border-zinc-800 bg-black">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-zinc-800 bg-zinc-950 font-mono text-[11px] uppercase tracking-wider text-zinc-400">
              <tr>
                <th className="px-4 py-3">Task ID</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Result</th>
                <th className="px-4 py-3">Failure Category</th>
                <th className="px-4 py-3">Trace</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/80">
              {detail.tasks.map((t) => (
                <tr key={t.task_id} className="hover:bg-zinc-950 transition-colors">
                  <td className="px-4 py-2.5 font-mono text-xs text-zinc-200">{t.task_id}</td>
                  <td className="px-4 py-2.5 font-mono text-xs text-zinc-400">{t.category}</td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`font-mono text-xs font-bold ${
                        t.passed ? "text-emerald-400" : "text-rose-400"
                      }`}
                    >
                      {t.passed ? "PASS" : "FAIL"}
                    </span>
                  </td>
                  <td className="px-4 py-2.5 font-mono text-xs text-zinc-400">
                    {t.failure_category || "—"}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-xs">
                    {t.run_id && (
                      <Link
                        to={`/runs/${t.run_id}${
                          t.exact_failed_step_number ? `?step=${t.exact_failed_step_number}` : ""
                        }`}
                        className="text-[#FF4D00] hover:underline"
                      >
                        Open Trace
                        {t.exact_failed_step_number ? ` (Step #${t.exact_failed_step_number})` : ""}
                      </Link>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
