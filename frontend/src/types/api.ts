export type ResponseStatus =
  | "answered"
  | "refused"
  | "escalated"
  | "pending_approval"
  | "executed"
  | "cancelled";

export interface IdentityInfo {
  id: string;
  user_id: string;
  display_name: string;
  role_label: string;
  description: string;
  permission_groups: string[];
}

export interface Citation {
  index: number;
  doc_id: string;
  chunk_id: string;
  title: string;
  authorized_groups: string[];
  version: string;
  last_updated: string;
  excerpt: string;
}

export interface TraceStep {
  node: string;
  summary: string;
  duration_ms: number;
}

export interface UsageMetrics {
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number;
  latency_ms: number;
}

export interface ChatResponse {
  conversation_id: string;
  request_id: string;
  answer: string;
  status: ResponseStatus;
  citations: Citation[];
  trace: TraceStep[];
  pending_approval_id: string | null;
  execution_result: Record<string, unknown> | null;
  metrics: UsageMetrics;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  status?: ResponseStatus;
  citations?: Citation[];
  trace?: TraceStep[];
  pending_approval_id?: string | null;
  metrics?: UsageMetrics;
}

export interface ApprovalRecord {
  id: string;
  conversation_id: string;
  requested_by_user_id: string;
  requested_by_groups: string[];
  tool_name: string;
  tool_args: Record<string, unknown>;
  status: "pending" | "approved" | "rejected" | "executed" | "cancelled" | "failed";
  decision_by: string | null;
  decision_note: string | null;
  execution_result: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface ApprovalDecisionResponse {
  approval: ApprovalRecord;
  answer: string;
  status: ResponseStatus;
  execution_result: Record<string, unknown> | null;
  trace: TraceStep[];
}
