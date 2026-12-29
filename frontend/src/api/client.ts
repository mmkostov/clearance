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
    let message = `Request failed (${response.status}).`;
    if (text) {
      try {
        const parsed = JSON.parse(text) as { detail?: string };
        message = parsed.detail ?? message;
      } catch {
        message = text;
      }
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export async function fetchIdentities(signal?: AbortSignal): Promise<IdentityInfo[]> {
  const response = await fetch(`${API_BASE}/identities`, { signal });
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

export async function fetchApprovals(signal?: AbortSignal): Promise<ApprovalRecord[]> {
  const response = await fetch(`${API_BASE}/approvals?status=pending`, { signal });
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
