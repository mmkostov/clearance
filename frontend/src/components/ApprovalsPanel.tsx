import type { ApprovalRecord } from "../types/api";

interface ApprovalsPanelProps {
  approvals: ApprovalRecord[];
  busyApprovalId: string | null;
  onDecision: (approvalId: string, action: "approve" | "reject") => void;
}

const TOOL_LABELS: Record<string, string> = {
  create_ticket: "Create support ticket",
  send_internal_message: "Send internal message",
};

export function ApprovalsPanel({
  approvals,
  busyApprovalId,
  onDecision,
}: ApprovalsPanelProps) {
  return (
    <aside className="panel approvals-panel" aria-label="Approvals">
      <div className="panel-header approvals-header">
        <h2 className="panel-title">Approvals</h2>
        <span className="count-badge">{approvals.length}</span>
      </div>

      <div className="approvals-body">
        {approvals.length === 0 ? (
          <p className="empty-approvals">No actions awaiting human review.</p>
        ) : (
          approvals.map((approval) => {
            const busy = busyApprovalId === approval.id;
            return (
              <article key={approval.id} className="approval-card">
                <div className="approval-title">
                  {TOOL_LABELS[approval.tool_name] ?? approval.tool_name}
                </div>
                <div className="approval-requester">
                  Requested by {approval.requested_by_groups.join(", ")}
                </div>

                <dl className="approval-args">
                  {Object.entries(approval.tool_args).map(([key, value]) => (
                    <div key={key} className="approval-arg-row">
                      <dt>{key}</dt>
                      <dd>{String(value)}</dd>
                    </div>
                  ))}
                </dl>

                <div className="approval-status-line">Pending review</div>

                <div className="approval-actions">
                  <button
                    type="button"
                    className="button-primary"
                    disabled={busy}
                    onClick={() => onDecision(approval.id, "approve")}
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    className="button-secondary"
                    disabled={busy}
                    onClick={() => onDecision(approval.id, "reject")}
                  >
                    Reject
                  </button>
                </div>
              </article>
            );
          })
        )}
      </div>

      <p className="disclaimer">Illustrative interface using synthetic content.</p>
    </aside>
  );
}
