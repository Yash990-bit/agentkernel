import { useEffect, useState } from "react";
import { BrowserRouter, Link, NavLink, Route, Routes } from "react-router-dom";
import { Activity, CheckSquare, FlaskConical, Settings, Wrench } from "lucide-react";
import { api } from "./api/client";
import { SettingsModal } from "./components/SettingsModal";
import { ApprovalsQueue } from "./pages/ApprovalsQueue";
import { EvalsExplorer } from "./pages/EvalsExplorer";
import { RunsDashboard } from "./pages/RunsDashboard";
import { ToolsRegistry } from "./pages/ToolsRegistry";
import { TraceViewer } from "./pages/TraceViewer";

export function App() {
  const [pendingCount, setPendingCount] = useState(0);
  const [showSettings, setShowSettings] = useState(false);

  useEffect(() => {
    const poll = () => {
      void api
        .listPendingApprovals()
        .then((d) => setPendingCount(d.approvals.length))
        .catch(() => {});
    };
    poll();
    const id = setInterval(poll, 5000);
    return () => clearInterval(id);
  }, []);

  const navCls = ({ isActive }: { isActive: boolean }) =>
    `inline-flex items-center gap-1.5 px-3 py-1.5 font-mono text-xs uppercase tracking-wider border transition ${
      isActive
        ? "bg-[#FF4D00]/15 text-[#FF4D00] border-[#FF4D00]/60"
        : "text-zinc-400 border-transparent hover:text-white hover:border-zinc-800"
    }`;

  return (
    <BrowserRouter>
      <div className="min-h-screen flex flex-col bg-black text-zinc-100">
        <header className="border-b border-zinc-800 bg-black/95 backdrop-blur px-6 py-3 flex items-center justify-between">
          <div className="flex items-center gap-8">
            <Link
              to="/"
              className="font-mono font-bold text-white tracking-widest text-sm hover:opacity-80 transition-opacity"
            >
              X2<span className="text-[#FF4D00]">_</span>KERNEL
            </Link>
            <nav className="flex items-center gap-1 font-mono text-xs uppercase tracking-wider">
              <NavLink to="/" end className={navCls}>
                <Activity className="h-4 w-4" /> Runs
              </NavLink>
              <NavLink to="/approvals" className={navCls}>
                <CheckSquare className="h-4 w-4" /> Approvals
                {pendingCount > 0 && (
                  <span className="ml-1 rounded-full bg-amber-500 px-1.5 py-0.2 text-[10px] font-bold text-slate-950">
                    {pendingCount}
                  </span>
                )}
              </NavLink>
              <NavLink to="/evals" className={navCls}>
                <FlaskConical className="h-4 w-4" /> Evals
              </NavLink>
              <NavLink to="/tools" className={navCls}>
                <Wrench className="h-4 w-4" /> Tools
              </NavLink>
            </nav>
          </div>
          <button
            onClick={() => setShowSettings(true)}
            className="inline-flex items-center gap-1.5 rounded border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
          >
            <Settings className="h-3.5 w-3.5" /> API Settings
          </button>
        </header>

        <main className="flex-1 w-full px-6 lg:px-12 py-6">
          <Routes>
            <Route path="/" element={<RunsDashboard />} />
            <Route path="/runs/:runId" element={<TraceViewer />} />
            <Route path="/approvals" element={<ApprovalsQueue />} />
            <Route path="/evals" element={<EvalsExplorer />} />
            <Route path="/tools" element={<ToolsRegistry />} />
          </Routes>
        </main>
      </div>
      {showSettings && <SettingsModal onClose={() => setShowSettings(false)} />}
    </BrowserRouter>
  );
}

export default App;
