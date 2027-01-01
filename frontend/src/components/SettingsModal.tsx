import { useState } from "react";
import { motion } from "framer-motion";
import { getApiConfig, setApiConfig } from "../api/client";
import { PixelMatrixBackground } from "./HeroTerminal";

export function SettingsModal({ onClose }: { onClose: () => void }) {
  const initial = getApiConfig();
  const [baseUrl, setBaseUrl] = useState(initial.baseUrl);
  const [apiKey, setApiKey] = useState(initial.apiKey);
  const [err, setErr] = useState<string | null>(null);

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.2 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-4 overflow-hidden"
    >
      <PixelMatrixBackground />
      <motion.div
        initial={{ opacity: 0, scale: 0.96, y: 10 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ duration: 0.2, ease: "easeOut" }}
        className="relative z-10 w-full max-w-md border border-zinc-800 bg-zinc-950 p-6 space-y-4 shadow-2xl"
      >
        <h2 className="font-mono text-sm font-bold uppercase tracking-widest text-white border-b border-zinc-800 pb-3">
          [ API Connection Settings ]
        </h2>
        <div className="space-y-1.5">
          <label className="block font-mono text-[11px] uppercase tracking-wider text-zinc-400">
            API Base URL (blank = same origin)
          </label>
          <input
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
            placeholder="http://localhost:8000"
            className="w-full border border-zinc-800 bg-black px-3 py-2 text-sm text-zinc-100 font-mono focus:border-[#FF4D00] focus:outline-none"
          />
        </div>
        <div className="space-y-1.5">
          <label className="block font-mono text-[11px] uppercase tracking-wider text-zinc-400">
            API Key (stored in sessionStorage)
          </label>
          <input
            type="password"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            className="w-full border border-zinc-800 bg-black px-3 py-2 text-sm text-zinc-100 font-mono focus:border-[#FF4D00] focus:outline-none"
          />
        </div>
        {err && (
          <div className="border border-rose-500/40 bg-rose-500/10 px-3 py-2 font-mono text-xs text-rose-300">
            {err}
          </div>
        )}
        <div className="flex justify-end gap-2 pt-2">
          <button
            type="button"
            onClick={onClose}
            className="group relative overflow-hidden border border-zinc-800 bg-black px-4 py-2 font-mono text-xs uppercase tracking-wider text-zinc-300 hover:border-zinc-600 transition"
          >
            <span
              aria-hidden="true"
              className="pixel-hover-bg pointer-events-none absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-200"
              style={{
                backgroundImage: "radial-gradient(rgba(255,77,0,0.35) 1.3px, transparent 1.3px)",
                backgroundSize: "5px 5px",
              }}
            />
            <span className="relative z-10">Cancel</span>
          </button>
          <button
            type="button"
            onClick={() => {
              try {
                setApiConfig(baseUrl, apiKey);
                onClose();
              } catch (e) {
                setErr(e instanceof Error ? e.message : "Invalid API Base URL");
              }
            }}
            className="group relative overflow-hidden bg-[#FF4D00] px-5 py-2 font-mono text-xs font-bold uppercase tracking-wider text-black transition"
          >
            <span
              aria-hidden="true"
              className="pixel-hover-bg pointer-events-none absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-200"
              style={{
                backgroundImage: "radial-gradient(rgba(0,0,0,0.45) 1.3px, transparent 1.3px)",
                backgroundSize: "5px 5px",
              }}
            />
            <span className="relative z-10">Save</span>
          </button>
        </div>
      </motion.div>
    </motion.div>
  );
}
