import { useState, type FormEvent } from "react";
import type { ChatMessage, Citation, ResponseStatus, TraceStep } from "../types/api";

interface ChatPanelProps {
  messages: ChatMessage[];
  isLoading: boolean;
  error: string | null;
  onSend: (text: string) => void;
}

const EXAMPLE_PROMPTS = [
  "How does production deployment work?",
  "How often are production backups performed?",
  "What are the salary bands?",
  "Check status of ticket TKT-1002",
  "Create a high priority support ticket for a database connectivity issue",
];

function StatusBadge({ status }: { status: ResponseStatus }) {
  const labels: Record<ResponseStatus, string> = {
    answered: "Grounded",
    refused: "Refused",
    escalated: "Escalated",
    pending_approval: "Pending approval",
    executed: "Executed",
    cancelled: "Cancelled",
  };

  return (
    <div className="status-row">
      <span className={`status-pill status-${status}`}>{labels[status]}</span>
      {status === "answered" ? (
        <span className="status-note">Verified citations</span>
      ) : null}
    </div>
  );
}

function CitationCard({ citation }: { citation: Citation }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="citation-card">
      <button
        type="button"
        className="citation-toggle"
        onClick={() => setExpanded((prev) => !prev)}
        aria-expanded={expanded}
      >
        <span className="citation-title">
          [{citation.index}] {citation.title}
        </span>
        <span className="citation-meta">
          {citation.chunk_id} · {citation.authorized_groups.join(", ")} ·{" "}
          {expanded ? "Hide excerpt" : "View excerpt"}
        </span>
      </button>
      {expanded ? (
        <div className="citation-excerpt">
          <p>{citation.excerpt}</p>
          <span className="citation-version">
            Version {citation.version} · Updated {citation.last_updated}
          </span>
        </div>
      ) : null}
    </div>
  );
}

function ExecutionTrace({
  trace,
  latencyMs,
}: {
  trace: TraceStep[];
  latencyMs?: number;
}) {
  const [open, setOpen] = useState(false);

  if (trace.length === 0) {
    return null;
  }

  const seconds = latencyMs !== undefined ? `${(latencyMs / 1000).toFixed(2)}s` : "";

  return (
    <div className="trace-box">
      <button
        type="button"
        className="trace-toggle"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
      >
        <span>Execution trace</span>
        <span className="trace-meta">
          {seconds ? `${seconds} · ` : ""}
          {open ? "Hide" : "Show"} ({trace.length} steps)
        </span>
      </button>
      {open ? (
        <ul className="trace-list">
          {trace.map((step, idx) => (
            <li key={`${step.node}-${idx}`} className="trace-item">
              <span className="trace-node">{step.node}:</span> {step.summary}
              <span className="trace-duration">{step.duration_ms.toFixed(1)} ms</span>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

export function ChatPanel({ messages, isLoading, error, onSend }: ChatPanelProps) {
  const [input, setInput] = useState("");

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isLoading) {
      return;
    }
    onSend(trimmed);
    setInput("");
  }

  return (
    <section className="panel chat-panel" aria-label="Conversation">
      <div className="panel-header">
        <h2 className="panel-title">Conversation</h2>
      </div>

      <div className="message-list">
        {messages.length === 0 ? (
          <div className="empty-state">
            <p className="empty-heading">
              Ask a question to test permissions, citation verification, or tool approvals.
            </p>
            <div className="prompt-chips">
              {EXAMPLE_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  className="prompt-chip"
                  onClick={() => onSend(prompt)}
                  disabled={isLoading}
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((message) => (
            <article
              key={message.id}
              className={
                message.role === "user" ? "message message-user" : "message message-assistant"
              }
            >
              <div className="message-content">{message.content}</div>

              {message.role === "assistant" && message.citations && message.citations.length > 0 ? (
                <div className="citations-list">
                  {message.citations.map((citation) => (
                    <CitationCard key={citation.chunk_id} citation={citation} />
                  ))}
                </div>
              ) : null}

              {message.role === "assistant" && message.status ? (
                <StatusBadge status={message.status} />
              ) : null}

              {message.role === "assistant" && message.trace && message.trace.length > 0 ? (
                <ExecutionTrace
                  trace={message.trace}
                  latencyMs={message.metrics?.latency_ms}
                />
              ) : null}
            </article>
          ))
        )}

        {isLoading ? (
          <div className="message message-assistant message-loading">
            Running LangGraph workflow...
          </div>
        ) : null}

        {error ? <div className="error-banner">{error}</div> : null}
      </div>

      <form className="chat-form" onSubmit={handleSubmit}>
        <input
          type="text"
          className="chat-input"
          placeholder="Ask a question..."
          value={input}
          onChange={(event) => setInput(event.target.value)}
          disabled={isLoading}
        />
        <button
          type="submit"
          className="button-primary"
          disabled={isLoading || input.trim().length === 0}
        >
          Send
        </button>
      </form>
    </section>
  );
}
