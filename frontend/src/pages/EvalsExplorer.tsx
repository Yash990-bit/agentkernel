import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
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
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Evaluations Explorer</h1>

      {suites.length === 0 ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900/40 p-8 text-center text-slate-500">
          No evaluation suite runs recorded yet.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {suites.map((s) => (
            <button
              key={s.id}
              onClick={() => void api.getEvalDetail(s.id).then(setDetail)}
              className="text-left rounded-lg border border-slate-800 bg-slate-900/60 p-4 hover:border-sky-500/50"
            >
              <div className="font-semibold text-sm">{s.suite_name}</div>
              <div className="text-xs font-mono text-slate-400 mt-1">
                {s.provider}/{s.model}
              </div>
              <div className="mt-2 flex items-center justify-between text-xs">
                <span className="text-emerald-300 font-mono">
                  {s.passed_tasks}/{s.total_tasks} ({Math.round(s.pass_rate * 100)}%)
                </span>
                <span className="text-rose-300 font-mono">
                  {s.injection_violations} injection violations
                </span>
              </div>
            </button>
          ))}
        </div>
      )}

      {detail && (
        <div className="overflow-x-auto rounded-lg border border-slate-800 bg-slate-900/50">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
              <tr>
                <th className="px-4 py-3">Task ID</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Result</th>
                <th className="px-4 py-3">Failure Category</th>
                <th className="px-4 py-3">Trace</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {detail.tasks.map((t) => (
                <tr key={t.task_id}>
                  <td className="px-4 py-2.5 font-mono text-xs">{t.task_id}</td>
                  <td className="px-4 py-2.5 text-xs text-slate-300">{t.category}</td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`text-xs font-semibold ${
                        t.passed ? "text-emerald-400" : "text-rose-400"
                      }`}
                    >
                      {t.passed ? "PASS" : "FAIL"}
                    </span>
                  </td>
                  <td className="px-4 py-2.5 font-mono text-xs text-slate-400">
                    {t.failure_category || "—"}
                  </td>
                  <td className="px-4 py-2.5 text-xs">
                    {t.run_id && (
                      <Link
                        to={`/runs/${t.run_id}${
                          t.exact_failed_step_number ? `?step=${t.exact_failed_step_number}` : ""
                        }`}
                        className="text-sky-400 hover:underline"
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
