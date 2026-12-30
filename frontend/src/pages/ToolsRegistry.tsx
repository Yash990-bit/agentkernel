import { useEffect, useState } from "react";
import { api } from "../api/client";
import { ProvenanceBadge, RiskBadge } from "../components/Badges";
import type { ToolSpecItem } from "../types/api";

export function ToolsRegistry() {
  const [tools, setTools] = useState<ToolSpecItem[]>([]);
  const [query, setQuery] = useState("");

  useEffect(() => {
    void api.listTools().then((d) => setTools(d.tools));
  }, []);

  const filtered = tools.filter(
    (t) =>
      t.name.toLowerCase().includes(query.toLowerCase()) ||
      t.description.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-xl font-semibold">Tools Registry ({filtered.length})</h1>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search tools..."
          className="w-64 rounded border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm"
        />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {filtered.map((t) => (
          <div key={t.name} className="rounded-lg border border-slate-800 bg-slate-900/50 p-4 space-y-2">
            <div className="flex items-center justify-between">
              <span className="font-mono text-sm font-semibold text-sky-300">{t.name}</span>
              <div className="flex items-center gap-1.5">
                <RiskBadge risk={t.risk_level} />
                <ProvenanceBadge provenance={t.output_provenance} />
              </div>
            </div>
            <p className="text-xs text-slate-300">{t.description}</p>
            <div className="text-xs text-slate-500 font-mono">
              source={t.source} • approval={String(t.requires_approval)}
            </div>
            <pre className="rounded bg-slate-950 p-2 text-[11px] font-mono text-slate-400 border border-slate-800 overflow-x-auto max-h-36">
              {JSON.stringify(t.input_schema, null, 2)}
            </pre>
          </div>
        ))}
      </div>
    </div>
  );
}
