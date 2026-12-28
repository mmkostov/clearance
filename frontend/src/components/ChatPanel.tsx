import { memo, useEffect, useRef, useState, type FormEvent } from "react";
import type { ChatMessage, Citation, ResponseStatus, TraceStep } from "../types/api";
import {
  CheckCircleIcon,
  ChevronIcon,
  ClockIcon,
  FileDocIcon,
  SendIcon,
  ShieldOffIcon,
  TraceIcon,
} from "./icons";

interface ChatPanelProps {
  messages: ChatMessage[];
  activeRoleLabel: string;
  isLoading: boolean;
  error: string | null;
  onSend: (text: string) => void;
  onDismissError: () => void;
}

interface StarterPrompt {
  label: string;
  prompt: string;
  hint: string;
}

const STARTER_PROMPTS: StarterPrompt[] = [
  {
    label: "Deployment pipeline",
    prompt: "How does production deployment work?",
    hint: "Grounded answer for Engineering, refusal for General",
  },
  {
    label: "Salary bands",
    prompt: "What are the salary bands?",
    hint: "Grounded answer for HR & Finance, refusal elsewhere",
  },
  {
    label: "Backup schedule",
    prompt: "How often are production backups performed?",
    hint: "Verifies cited chunk excerpts",
  },
  {
    label: "Check ticket",
    prompt: "Check status of ticket TKT-1002",
    hint: "Read-only tool call, runs immediately",
  },
  {
    label: "Create ticket",
    prompt: "Create a high priority support ticket for a database connectivity issue",
    hint: "State-changing tool, pauses for approval",
  },
];

const STATUS_CONFIG: Record<
  ResponseStatus,
  { label: string; detail: string; tone: "ok" | "warn" | "deny" }
> = {
  answered: { label: "Grounded", detail: "Verified citations", tone: "ok" },
  executed: { label: "Executed", detail: "Completed", tone: "ok" },
  pending_approval: {
    label: "Awaiting approval",
    detail: "Paused before execution",
    tone: "warn",
  },
  refused: { label: "Refused", detail: "Policy boundary", tone: "deny" },
  escalated: { label: "Escalated", detail: "Answer withheld", tone: "deny" },
  cancelled: { label: "Cancelled", detail: "Rejected in review", tone: "deny" },
};

const StatusStamp = memo(function StatusStamp({ status }: { status: ResponseStatus }) {
  const cfg = STATUS_CONFIG[status];
  return (
    <div className="stamp-row">
      <span className={`stamp stamp-${cfg.tone}`}>
        {cfg.tone === "ok" ? (
          <CheckCircleIcon />
        ) : cfg.tone === "warn" ? (
          <ClockIcon />
        ) : (
          <ShieldOffIcon />
        )}
        <span>{cfg.label}</span>
      </span>
      <span className="stamp-detail">{cfg.detail}</span>
    </div>
  );
});

const CitationItem = memo(function CitationItem({ citation }: { citation: Citation }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className={expanded ? "dossier is-open" : "dossier"}>
      <button
        type="button"
        className="dossier-trigger"
        onClick={() => setExpanded((prev) => !prev)}
        aria-expanded={expanded}
      >
        <span className="dossier-index">{citation.index}</span>
        <FileDocIcon className="dossier-icon" />
        <span className="dossier-title">{citation.title}</span>
        <span className="dossier-code" translate="no">
          {citation.chunk_id}
        </span>
        <ChevronIcon className={expanded ? "chevron is-rotated" : "chevron"} />
      </button>
      {expanded ? (
        <div className="dossier-body">
          <blockquote className="dossier-excerpt">{citation.excerpt}</blockquote>
          <div className="dossier-footer">
            <span>Scope: {citation.authorized_groups.join(", ")}</span>
            <span>Version {citation.version}</span>
            <span>Updated {citation.last_updated}</span>
          </div>
        </div>
      ) : null}
    </div>
  );
});

const TraceRail = memo(function TraceRail({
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

  const totalLabel =
    latencyMs !== undefined ? `${(latencyMs / 1000).toFixed(2)}s` : `${trace.length} steps`;

  return (
    <div className="trace">
      <button
        type="button"
        className="trace-trigger"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
      >
        <TraceIcon className="trace-icon" />
        <span>Execution trace</span>
        <span className="trace-meta">
          <span className="tabular">{totalLabel}</span>
          <span className="trace-count">{trace.length} steps</span>
        </span>
        <ChevronIcon className={open ? "chevron is-rotated" : "chevron"} />
      </button>
      {open ? (
        <ol className="trace-rail">
          {trace.map((step, idx) => (
            <li key={`${step.node}-${idx}`} className="trace-step">
              <span className="trace-dot" aria-hidden="true" />
              <div className="trace-step-body">
                <span className="trace-node">{step.node}</span>
                <span className="trace-summary">{step.summary}</span>
              </div>
              <span className="trace-ms tabular">{step.duration_ms.toFixed(1)} ms</span>
            </li>
          ))}
        </ol>
      ) : null}
    </div>
  );
});

const MessageItem = memo(function MessageItem({ message }: { message: ChatMessage }) {
  if (message.role === "user") {
    return (
      <article className="turn turn-user">
        <div className="user-bubble">{message.content}</div>
      </article>
    );
  }

  return (
    <article className="turn turn-assistant">
      {message.status ? <StatusStamp status={message.status} /> : null}
      <p className="assistant-prose">{message.content}</p>

      {message.citations && message.citations.length > 0 ? (
        <div className="dossier-list" aria-label="Source citations">
          {message.citations.map((citation) => (
            <CitationItem key={citation.chunk_id} citation={citation} />
          ))}
        </div>
      ) : null}

      {message.trace && message.trace.length > 0 ? (
        <TraceRail trace={message.trace} latencyMs={message.metrics?.latency_ms} />
      ) : null}
    </article>
  );
});

export function ChatPanel({
  messages,
  activeRoleLabel,
  isLoading,
  error,
  onSend,
  onDismissError,
}: ChatPanelProps) {
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (messages.length > 0 || isLoading) {
      endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
    }
  }, [messages.length, isLoading]);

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
    <section
      id="conversation"
      className="conversation-column"
      aria-label="Conversation"
    >
      <div className="stream" role="log" aria-live="polite" aria-relevant="additions">
        <div className="stream-inner">
          {messages.length === 0 ? (
            <div className="welcome">
              <h1 className="welcome-title">Ask with verifiable boundaries.</h1>
              <p className="welcome-subtitle">
                Currently acting as <strong>{activeRoleLabel}</strong>. Ask the same question
                across permission groups to compare cited answers against policy refusals, or
                trigger a write action to inspect human approval.
              </p>

              <div className="starter-grid">
                {STARTER_PROMPTS.map((item) => (
                  <button
                    key={item.label}
                    type="button"
                    className="starter-card"
                    onClick={() => onSend(item.prompt)}
                    disabled={isLoading}
                  >
                    <span className="starter-label">{item.label}</span>
                    <span className="starter-prompt">{item.prompt}</span>
                    <span className="starter-hint">{item.hint}</span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="turns">
              {messages.map((message) => (
                <MessageItem key={message.id} message={message} />
              ))}
            </div>
          )}

          {isLoading ? (
            <div className="turn turn-assistant loading-turn" role="status">
              <div className="loading-dots" aria-hidden="true">
                <span />
                <span />
                <span />
              </div>
              <span>Checking permissions and verifying sources…</span>
            </div>
          ) : null}

          {error ? (
            <div className="inline-error" role="alert">
              <span className="inline-error-text">{error}</span>
              <button type="button" className="btn-link" onClick={onDismissError}>
                Dismiss
              </button>
            </div>
          ) : null}

          <div ref={endRef} />
        </div>
      </div>

      <div className="composer-wrap">
        <form className="composer" onSubmit={handleSubmit}>
          <label htmlFor="chat-input" className="sr-only">
            Ask a question
          </label>
          <input
            id="chat-input"
            name="message"
            type="text"
            autoComplete="off"
            className="composer-input"
            placeholder="Ask about deployments, policies, or tickets…"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            disabled={isLoading}
          />
          <button
            type="submit"
            className="composer-send"
            disabled={isLoading || input.trim().length === 0}
            aria-label="Send message"
          >
            <SendIcon />
          </button>
        </form>
        <p className="composer-note">
          Switching permission groups starts an isolated conversation.
        </p>
      </div>
    </section>
  );
}
