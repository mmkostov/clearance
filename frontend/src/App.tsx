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

export function App() {
  const [identities, setIdentities] = useState<IdentityInfo[]>([]);
  const [selectedIdentityId, setSelectedIdentityId] = useState("engineering");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [approvals, setApprovals] = useState<ApprovalRecord[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [busyApprovalId, setBusyApprovalId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadApprovals = useCallback(async () => {
    try {
      const pending = await fetchApprovals();
      setApprovals(pending);
    } catch {
      // Backend may still be starting during initial load.
    }
  }, []);

  useEffect(() => {
    let active = true;
    async function bootstrap() {
      try {
        const [identityList, pendingApprovals] = await Promise.all([
          fetchIdentities(),
          fetchApprovals(),
        ]);
        if (!active) {
          return;
        }
        setIdentities(identityList);
        setApprovals(pendingApprovals);
        if (identityList.length > 0 && !identityList.some((i) => i.id === selectedIdentityId)) {
          setSelectedIdentityId(identityList[0].id);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to connect to backend API.");
        }
      }
    }
    bootstrap();
    return () => {
      active = false;
    };
  }, [selectedIdentityId]);

  function resetSession() {
    setConversationId(null);
    setMessages([]);
    setError(null);
  }

  function handleSelectIdentity(nextId: string) {
    if (nextId === selectedIdentityId) {
      return;
    }
    // Always start a separate conversation when switching identities.
    setSelectedIdentityId(nextId);
    resetSession();
  }

  async function handleSend(text: string) {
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
      setError(err instanceof Error ? err.message : "Failed to send message.");
    } finally {
      setIsLoading(false);
    }
  }

  async function handleApprovalDecision(approvalId: string, action: "approve" | "reject") {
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
      setError(err instanceof Error ? err.message : "Failed to process approval decision.");
    } finally {
      setBusyApprovalId(null);
    }
  }

  return (
    <div className="app-shell">
      <Header
        identities={identities}
        selectedIdentityId={selectedIdentityId}
        onSelectIdentity={handleSelectIdentity}
        onNewConversation={resetSession}
      />

      <main className="workspace">
        <ChatPanel
          messages={messages}
          isLoading={isLoading}
          error={error}
          onSend={handleSend}
        />
        <ApprovalsPanel
          approvals={approvals}
          busyApprovalId={busyApprovalId}
          onDecision={handleApprovalDecision}
        />
      </main>
    </div>
  );
}

export default App;
