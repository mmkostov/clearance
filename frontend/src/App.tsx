import { useCallback, useEffect, useState } from "react";
import {
  decideApproval,
  fetchApprovals,
  fetchIdentities,
  sendChatMessage,
} from "./api/client";
import { ApprovalsPanel } from "./components/ApprovalsPanel";
import { ChatPanel } from "./components/ChatPanel";
import { Header } from "./components/Header";
import type { ApprovalRecord, ChatMessage, IdentityInfo } from "./types/api";

// Mirrors the backend demo identities so the switcher remains interactive during offline previews.
const FALLBACK_IDENTITIES: IdentityInfo[] = [
  {
    id: "general",
    user_id: "user_general_01",
    display_name: "General Employee",
    role_label: "General",
    description: "Access to general company policies, onboarding, and IT basics.",
    permission_groups: ["general"],
  },
  {
    id: "engineering",
    user_id: "user_engineering_01",
    display_name: "Engineering Staff",
    role_label: "Engineering",
    description: "Access to general and engineering runbooks, deployments, and incident docs.",
    permission_groups: ["general", "engineering"],
  },
  {
    id: "hr-finance",
    user_id: "user_hr_finance_01",
    display_name: "HR & Finance Staff",
    role_label: "HR & Finance",
    description: "Access to general, HR compensation, payroll, and finance policies.",
    permission_groups: ["general", "hr-finance"],
  },
];

export function App() {
  const [identities, setIdentities] = useState<IdentityInfo[]>(FALLBACK_IDENTITIES);
  const [selectedIdentityId, setSelectedIdentityId] = useState("engineering");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [approvals, setApprovals] = useState<ApprovalRecord[]>([]);
  const [backendStatus, setBackendStatus] = useState<"connecting" | "online" | "offline">(
    "connecting",
  );
  const [isLoading, setIsLoading] = useState(false);
  const [busyApprovalId, setBusyApprovalId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const bootstrap = useCallback(async (signal?: AbortSignal) => {
    setBackendStatus("connecting");
    try {
      const [identityList, pendingApprovals] = await Promise.all([
        fetchIdentities(signal),
        fetchApprovals(signal),
      ]);
      if (signal?.aborted) {
        return;
      }
      if (identityList.length > 0) {
        setIdentities(identityList);
      }
      setApprovals(pendingApprovals);
      setBackendStatus("online");
      setError(null);
    } catch {
      if (signal?.aborted) {
        return;
      }
      setBackendStatus("offline");
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void bootstrap(controller.signal);
    return () => controller.abort();
  }, [bootstrap]);

  const loadApprovals = useCallback(async () => {
    try {
      const pending = await fetchApprovals();
      setApprovals(pending);
      setBackendStatus("online");
    } catch {
      setBackendStatus("offline");
    }
  }, []);

  const resetSession = useCallback(() => {
    setConversationId(null);
    setMessages([]);
    setError(null);
  }, []);

  const handleSelectIdentity = useCallback(
    (nextId: string) => {
      if (nextId === selectedIdentityId) {
        return;
      }
      setSelectedIdentityId(nextId);
      resetSession();
    },
    [selectedIdentityId, resetSession],
  );

  const handleSend = useCallback(
    async (text: string) => {
      setError(null);
      const userMessage: ChatMessage = {
        id: `user-${Date.now()}`,
        role: "user",
        content: text,
      };
      setMessages((prev) => [...prev, userMessage]);
      setIsLoading(true);

      try {
        const result = await sendChatMessage(selectedIdentityId, text, conversationId);
        setBackendStatus("online");
        setConversationId(result.conversation_id);
        const assistantMessage: ChatMessage = {
          id: result.request_id,
          role: "assistant",
          content: result.answer,
          status: result.status,
          citations: result.citations,
          trace: result.trace,
          pending_approval_id: result.pending_approval_id,
          metrics: result.metrics,
        };
        setMessages((prev) => [...prev, assistantMessage]);

        if (result.status === "pending_approval") {
          await loadApprovals();
        }
      } catch (err) {
        setBackendStatus("offline");
        const detail =
          err instanceof Error && err.message
            ? err.message
            : "Could not reach the Clearance API.";
        setError(
          `${detail} Start the backend on port 8000, then try again.`,
        );
      } finally {
        setIsLoading(false);
      }
    },
    [selectedIdentityId, conversationId, loadApprovals],
  );

  const handleApprovalDecision = useCallback(
    async (approvalId: string, action: "approve" | "reject") => {
      setBusyApprovalId(approvalId);
      setError(null);
      try {
        const decision = await decideApproval(selectedIdentityId, approvalId, action);
        setApprovals((prev) => prev.filter((item) => item.id !== approvalId));
        if (decision.approval.conversation_id === conversationId) {
          setMessages((prev) => [
            ...prev,
            {
              id: `apr-result-${approvalId}`,
              role: "assistant",
              content: decision.answer,
              status: decision.status,
              citations: [],
              trace: decision.trace,
            },
          ]);
        }
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Could not process the approval decision. Check the API and retry.",
        );
      } finally {
        setBusyApprovalId(null);
      }
    },
    [selectedIdentityId, conversationId],
  );

  const activeIdentity =
    identities.find((item) => item.id === selectedIdentityId) ?? identities[0];

  return (
    <div className="app-shell">
      <a className="skip-link" href="#conversation">
        Skip to conversation
      </a>

      <Header
        identities={identities}
        selectedIdentityId={selectedIdentityId}
        onSelectIdentity={handleSelectIdentity}
        onNewConversation={resetSession}
        hasMessages={messages.length > 0}
      />

      <main className="workspace">
        <ChatPanel
          messages={messages}
          activeRoleLabel={activeIdentity?.role_label ?? "Engineering"}
          isLoading={isLoading}
          error={error}
          onSend={handleSend}
          onDismissError={() => setError(null)}
        />
        <ApprovalsPanel
          approvals={approvals}
          busyApprovalId={busyApprovalId}
          backendStatus={backendStatus}
          onRetryConnection={() => void bootstrap()}
          onDecision={handleApprovalDecision}
        />
      </main>
    </div>
  );
}

export default App;
