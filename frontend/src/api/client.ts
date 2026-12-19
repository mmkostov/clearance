import type {
  ApprovalDecisionResponse,
  ApprovalRecord,
  ChatResponse,
  IdentityInfo,
} from "../types/api";

const API_BASE = "/api";

async function parseJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed with status ${response.status}`);
  }
  return (await response.json()) as T;
}

export async function fetchIdentities(): Promise<IdentityInfo[]> {
  const response = await fetch(`${API_BASE}/identities`);
  return parseJson<IdentityInfo[]>(response);
}

export async function sendChatMessage(
  identityId: string,
  message: string,
  conversationId: string | null,
): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Demo-Identity": identityId,
    },
    body: JSON.stringify({
      message,
      conversation_id: conversationId,
    }),
  });
  return parseJson<ChatResponse>(response);
}

export async function fetchApprovals(): Promise<ApprovalRecord[]> {
  const response = await fetch(`${API_BASE}/approvals?status=pending`);
  return parseJson<ApprovalRecord[]>(response);
}

export async function decideApproval(
  identityId: string,
  approvalId: string,
  action: "approve" | "reject",
): Promise<ApprovalDecisionResponse> {
  const response = await fetch(`${API_BASE}/approvals/${approvalId}/${action}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Demo-Identity": identityId,
    },
    body: JSON.stringify({}),
  });
  return parseJson<ApprovalDecisionResponse>(response);
}
