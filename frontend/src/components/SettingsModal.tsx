import { useState } from "react";
import { getApiConfig, setApiConfig } from "../api/client";

export function SettingsModal({ onClose }: { onClose: () => void }) {
  const initial = getApiConfig();
  const [baseUrl, setBaseUrl] = useState(initial.baseUrl);
  const [apiKey, setApiKey] = useState(initial.apiKey);
  const [err, setErr] = useState<string | null>(null);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
      <div className="w-full max-w-md rounded-lg border border-slate-800 bg-slate-900 p-5 space-y-4">
        <h2 className="text-lg font-semibold">API Connection Settings</h2>
        <div className="space-y-2">
          <label className="block text-xs text-slate-400">API Base URL (blank = same origin)</label>
          <input
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
            placeholder="http://localhost:8000"
            className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono"
          />
        </div>
        <div className="space-y-2">
          <label className="block text-xs text-slate-400">API Key (stored in sessionStorage)</label>
          <input
            type="password"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono"
          />
        </div>
        {err && (
          <div className="rounded border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
            {err}
          </div>
        )}
        <div className="flex justify-end gap-2 pt-2">
          <button
            onClick={onClose}
            className="rounded border border-slate-700 px-3 py-1.5 text-sm hover:bg-slate-800"
          >
            Cancel
          </button>
          <button
            onClick={() => {
              try {
                setApiConfig(baseUrl, apiKey);
                onClose();
              } catch (e) {
                setErr(e instanceof Error ? e.message : "Invalid API Base URL");
              }
            }}
            className="rounded bg-sky-600 px-3 py-1.5 text-sm font-medium hover:bg-sky-500"
          >
            Save
          </button>
        </div>
      </div>
    </div>
  );
}
