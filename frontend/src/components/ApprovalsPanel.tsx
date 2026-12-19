import { memo } from "react";
import type { ApprovalRecord } from "../types/api";
import { EmptyDeskIcon, RefreshIcon } from "./icons";

interface ApprovalsPanelProps {
  approvals: ApprovalRecord[];
  busyApprovalId: string | null;
  backendStatus: "connecting" | "online" | "offline";
  onRetryConnection: () => void;
  onDecision: (approvalId: string, action: "approve" | "reject") => void;
}

const TOOL_LABELS: Record<string, string> = {
  create_ticket: "Create support ticket",
  send_internal_message: "Send internal message",
};

const ApprovalCard = memo(function ApprovalCard({
  approval,
  busy,
  onDecision,
}: {
  approval: ApprovalRecord;
  busy: boolean;
  onDecision: (approvalId: string, action: "approve" | "reject") => void;
}) {
  return (
    <article className="ticket-card">
      <div className="ticket-head">
        <span className="ticket-title">
          {TOOL_LABELS[approval.tool_name] ?? approval.tool_name}
        </span>
        <span className="ticket-badge">Review</span>
      </div>

      <p className="ticket-requester">
        Requested by {approval.requested_by_groups.join(", ")}
      </p>

      <dl className="ticket-fields">
        {Object.entries(approval.tool_args).map(([key, value]) => (
          <div key={key} className="ticket-field">
            <dt>{key}</dt>
            <dd>{String(value)}</dd>
          </div>
        ))}
      </dl>

      <div className="ticket-actions">
        <button
          type="button"
          className="btn-approve"
          disabled={busy}
          onClick={() => onDecision(approval.id, "approve")}
        >
          {busy ? "Processing…" : "Approve"}
        </button>
        <button
          type="button"
          className="btn-reject"
          disabled={busy}
          onClick={() => onDecision(approval.id, "reject")}
        >
          Reject
        </button>
      </div>
    </article>
  );
});

export function ApprovalsPanel({
  approvals,
  busyApprovalId,
  backendStatus,
  onRetryConnection,
  onDecision,
}: ApprovalsPanelProps) {
  const countText =
    approvals.length === 1
      ? "1 action awaiting review"
      : `${approvals.length} actions awaiting review`;

  return (
    <aside className="desk" aria-label="Approval desk">
      <div className="desk-header">
        <h2 className="desk-title">Approval desk</h2>
        <span
          className={approvals.length > 0 ? "desk-count has-items tabular" : "desk-count tabular"}
          role="status"
          aria-atomic="true"
          aria-label={countText}
        >
          {approvals.length}
        </span>
      </div>

      <div className="desk-body">
        {approvals.length === 0 ? (
          <div className="desk-empty">
            <EmptyDeskIcon className="desk-empty-icon" />
            <p className="desk-empty-title">Queue is clear</p>
            <p className="desk-empty-copy">
              Write actions pause here before running so a human can approve or reject them.
            </p>
          </div>
        ) : (
          <div className="ticket-list">
            {approvals.map((approval) => (
              <ApprovalCard
                key={approval.id}
                approval={approval}
                busy={busyApprovalId === approval.id}
                onDecision={onDecision}
              />
            ))}
          </div>
        )}
      </div>

      <div className="desk-footer">
        <div className="conn-row">
          <span
            className={`conn-dot conn-${backendStatus}`}
            aria-hidden="true"
          />
          <span className="conn-label">
            {backendStatus === "online"
              ? "API connected"
              : backendStatus === "connecting"
                ? "Connecting…"
                : "API offline"}
          </span>
          {backendStatus === "offline" ? (
            <button
              type="button"
              className="btn-retry"
              onClick={onRetryConnection}
              aria-label="Retry API connection"
            >
              <RefreshIcon />
              <span>Retry</span>
            </button>
          ) : null}
        </div>
        <p className="desk-disclaimer">
          Synthetic demo workspace for Northstar Software.
        </p>
      </div>
    </aside>
  );
}
