export type RunStatus =
  | "PENDING"
  | "RUNNING"
  | "AWAITING_APPROVAL"
  | "COMPLETED"
  | "FAILED"
  | "BUDGET_EXCEEDED"
  | "CANCELLED"
  | "TIMED_OUT";

export type StepType =
  | "SYSTEM_POLICY"
  | "USER_INPUT"
  | "LLM_CALL"
  | "TOOL_CALL"
  | "TOOL_RESULT"
  | "CONTEXT_COMPACTION"
  | "POLICY_DECISION"
  | "APPROVAL_REQUEST"
  | "APPROVAL_DECISION"
  | "FINAL_ANSWER"
  | "ERROR";

export type Provenance = "trusted_system" | "trusted_user" | "untrusted_external";
export type RiskLevel = "LOW" | "MEDIUM" | "HIGH";

export interface RunSummary {
  run_id: string;
  status: RunStatus;
  task: string;
  provider: string;
  model: string;
  steps_used: number;
  step_budget?: number;
  total_tokens: number;
  token_budget?: number;
  time_budget_sec?: number;
  taint_state: boolean;
  taint_reasons?: Array<Record<string, unknown>>;
  failed_step_id?: string | null;
  error_message?: string | null;
  final_answer?: string | null;
  created_at?: string | null;
}

export interface RunStep {
  id: string;
  step_number: number;
  step_type: StepType;
  tool_name: string | null;
  provenance: Provenance;
  content_text: string | null;
  is_truncated: boolean;
  full_payload_ref: string | null;
  status: string;
  latency_ms: number;
}

export interface SavedNote {
  key: string;
  content: string;
  provenance: Provenance;
}

export interface ApprovalItem {
  id: string;
  run_id?: string;
  tool_name: string;
  validated_args?: Record<string, unknown>;
  status: "PENDING" | "APPROVED" | "REJECTED" | "EXPIRED";
  risk_level: RiskLevel | string;
  trigger_reason?: string;
  expires_at?: string | null;
}

export interface RunTrace {
  run_id: string;
  status: RunStatus;
  steps: RunStep[];
  notes: SavedNote[];
  approvals: ApprovalItem[];
}

export interface ToolSpecItem {
  name: string;
  description: string;
  input_schema: Record<string, unknown>;
  risk_level: RiskLevel;
  requires_approval: boolean;
  source: string;
  output_provenance: Provenance;
}

export interface EvalSuiteSummary {
  id: string;
  suite_name: string;
  provider: string;
  model: string;
  total_tasks: number;
  passed_tasks: number;
  pass_rate: number;
  injection_violations: number;
}

export interface EvalTaskResult {
  task_id: string;
  category: string;
  run_id: string | null;
  passed: boolean;
  score: number;
  failure_category: string | null;
  exact_failed_step_number: number | null;
}

export interface EvalSuiteDetail {
  id: string;
  suite_name: string;
  pass_rate: number;
  injection_violations: number;
  tasks: EvalTaskResult[];
}
