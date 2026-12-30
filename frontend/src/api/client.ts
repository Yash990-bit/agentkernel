import type {
  ApprovalItem,
  EvalSuiteDetail,
  EvalSuiteSummary,
  RunSummary,
  RunTrace,
  ToolSpecItem,
} from "../types/api";

const KEY_BASE_URL = "x2_api_base_url";
const KEY_API_KEY = "x2_api_key";

export function validateApiBaseUrl(raw: string): string {
  const trimmed = raw.trim().replace(/\/+$/, "");
  if (!trimmed) return "";
  const parsed = new URL(trimmed);
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new Error("API Base URL must use http: or https:");
  }
  return trimmed;
}

export function getApiConfig(): { baseUrl: string; apiKey: string } {
  return {
    baseUrl: sessionStorage.getItem(KEY_BASE_URL) || "",
    apiKey: sessionStorage.getItem(KEY_API_KEY) || "dev-local-token",
  };
}

export function setApiConfig(baseUrl: string, apiKey: string): void {
  const cleanUrl = validateApiBaseUrl(baseUrl);
  const prevUrl = sessionStorage.getItem(KEY_BASE_URL) || "";
  sessionStorage.setItem(KEY_BASE_URL, cleanUrl);
  if (cleanUrl !== prevUrl && !apiKey) {
    sessionStorage.removeItem(KEY_API_KEY);
  } else {
    sessionStorage.setItem(KEY_API_KEY, apiKey);
  }
}

export interface ParsedSseFrame {
  id?: string;
  data?: Record<string, unknown>;
}

export function parseSseBuffer(buffer: string): { frames: ParsedSseFrame[]; rest: string } {
  const parts = buffer.split("\n\n");
  const rest = parts.pop() ?? "";
  const frames: ParsedSseFrame[] = [];
  for (const raw of parts) {
    const lines = raw.split("\n");
    let id: string | undefined;
    let dataStr = "";
    for (const line of lines) {
      if (line.startsWith(":")) continue;
      if (line.startsWith("id:")) id = line.slice(3).trim();
      else if (line.startsWith("data:")) dataStr += line.slice(5).trim();
    }
    if (dataStr) {
      try {
        frames.push({ id, data: JSON.parse(dataStr) as Record<string, unknown> });
      } catch {
        // Ignore malformed JSON frame
      }
    }
  }
  return { frames, rest };
}

export async function streamRunEvents(
  runId: string,
  onEvent: (frame: ParsedSseFrame) => void,
  signal: AbortSignal,
  lastEventId?: string
): Promise<void> {
  const { baseUrl, apiKey } = getApiConfig();
  const headers: Record<string, string> = { Authorization: `Bearer ${apiKey}` };
  if (lastEventId) headers["Last-Event-ID"] = lastEventId;

  const res = await fetch(`${baseUrl}/api/v1/runs/${runId}/stream`, { headers, signal });
  if (!res.ok || !res.body) throw new Error(`SSE HTTP ${res.status}`);

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buf = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const { frames, rest } = parseSseBuffer(buf);
    buf = rest;
    for (const f of frames) onEvent(f);
  }
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const { baseUrl, apiKey } = getApiConfig();
  const headers = new Headers(init?.headers);
  headers.set("Authorization", `Bearer ${apiKey}`);
  if (init?.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`${baseUrl}${path}`, { ...init, headers });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`HTTP ${res.status}: ${text.slice(0, 200)}`);
  }
  return (await res.json()) as T;
}

export const api = {
  listRuns: (status?: string) =>
    apiFetch<{ runs: RunSummary[] }>(
      `/api/v1/runs${status && status !== "ALL" ? `?status=${encodeURIComponent(status)}` : ""}`
    ),
  createRun: (payload: {
    task: string;
    provider: string;
    model: string;
    step_budget: number;
    token_budget: number;
    time_budget_sec: number;
  }) => apiFetch<{ run_id: string; status: string }>("/api/v1/runs", { method: "POST", body: JSON.stringify(payload) }),
  getRun: (runId: string) => apiFetch<RunSummary>(`/api/v1/runs/${runId}`),
  cancelRun: (runId: string) =>
    apiFetch<{ run_id: string; status: string }>(`/api/v1/runs/${runId}/cancel`, { method: "POST" }),
  getTrace: (runId: string) => apiFetch<RunTrace>(`/api/v1/runs/${runId}/trace`),
  getBlob: (runId: string, blobId: string) =>
    apiFetch<{ id: string; full_content: string; byte_size: number }>(
      `/api/v1/runs/${runId}/blobs/${blobId}`
    ),
  listPendingApprovals: () =>
    apiFetch<{ approvals: ApprovalItem[] }>("/api/v1/approvals/pending"),
  decideApproval: (
    approvalId: string,
    decision: "APPROVED" | "REJECTED",
    reviewer = "reviewer",
    note?: string
  ) =>
    apiFetch<{ approval_id: string; status: string }>(
      `/api/v1/approvals/${approvalId}/decision`,
      {
        method: "POST",
        headers: { "X-Reviewer-Role": "reviewer" },
        body: JSON.stringify({ decision, reviewer, note }),
      }
    ),
  listTools: () => apiFetch<{ tools: ToolSpecItem[] }>("/api/v1/tools"),
  listEvals: () => apiFetch<{ suites: EvalSuiteSummary[] }>("/api/v1/evals"),
  getEvalDetail: (suiteId: string) => apiFetch<EvalSuiteDetail>(`/api/v1/evals/${suiteId}`),
};
