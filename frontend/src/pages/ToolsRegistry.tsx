import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ChevronDown } from "lucide-react";
import { api } from "../api/client";
import { ProvenanceBadge, RiskBadge } from "../components/Badges";
import type { ToolSpecItem } from "../types/api";

export function ToolsRegistry() {
  const [tools, setTools] = useState<ToolSpecItem[]>([]);
  const [query, setQuery] = useState("");
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  useEffect(() => {
    void api.listTools().then((d) => setTools(d.tools));
  }, []);

  const filtered = tools.filter(
    (t) =>
      t.name.toLowerCase().includes(query.toLowerCase()) ||
      t.description.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800 pb-4">
        <h1 className="font-mono text-sm font-bold uppercase tracking-widest text-white">
          [ Tools Registry ({filtered.length}) ]
        </h1>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search tools..."
          className="w-64 border border-zinc-800 bg-black px-3 py-1.5 font-mono text-xs text-zinc-200 focus:border-[#FF4D00] focus:outline-none"
        />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {filtered.map((t) => {
          const isOpen = !!expanded[t.name];
          return (
            <motion.div
              key={t.name}
              initial="rest"
              whileHover="hover"
              className="group relative border border-zinc-800 bg-black p-5 space-y-3 hover:bg-zinc-950/50 transition-colors"
            >
              <motion.div
                aria-hidden="true"
                className="absolute top-0 left-0 right-0 h-[2px] bg-[#FF4D00] origin-left"
                variants={{ rest: { scaleX: 0 }, hover: { scaleX: 1 } }}
                transition={{ duration: 0.28, ease: "easeOut" }}
              />
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-sm font-bold text-[#FF4D00]">{t.name}</span>
                <div className="flex items-center gap-1.5">
                  <RiskBadge risk={t.risk_level} />
                  <ProvenanceBadge provenance={t.output_provenance} />
                </div>
              </div>
              <p className="text-xs text-zinc-300 leading-relaxed">{t.description}</p>
              <div className="flex items-center justify-between pt-1 border-t border-zinc-800/80">
                <span className="text-[11px] text-zinc-500 font-mono">
                  source={t.source} • approval={String(t.requires_approval)}
                </span>
                <button
                  type="button"
                  onClick={() => setExpanded((prev) => ({ ...prev, [t.name]: !isOpen }))}
                  className="inline-flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider text-zinc-400 hover:text-[#FF4D00] transition-colors"
                >
                  {isOpen ? "Hide Schema" : "View Schema"}
                  <ChevronDown className={`h-3 w-3 transition-transform ${isOpen ? "rotate-180" : ""}`} />
                </button>
              </div>
              <AnimatePresence>
                {isOpen && (
                  <motion.pre
                    initial={{ opacity: 0, height: 0 }}
                    animate={{ opacity: 1, height: "auto" }}
                    exit={{ opacity: 0, height: 0 }}
                    transition={{ duration: 0.2 }}
                    className="bg-zinc-950 p-3 text-[11px] font-mono text-zinc-400 border border-zinc-800 overflow-x-auto max-h-48"
                  >
                    {JSON.stringify(t.input_schema, null, 2)}
                  </motion.pre>
                )}
              </AnimatePresence>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
