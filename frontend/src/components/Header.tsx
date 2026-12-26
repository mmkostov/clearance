import type { IdentityInfo } from "../types/api";

interface HeaderProps {
  identities: IdentityInfo[];
  selectedIdentityId: string;
  onSelectIdentity: (identityId: string) => void;
  onNewConversation: () => void;
}

export function Header({
  identities,
  selectedIdentityId,
  onSelectIdentity,
  onNewConversation,
}: HeaderProps) {
  const active = identities.find((item) => item.id === selectedIdentityId);

  return (
    <header className="header">
      <div className="header-brand">
        <h1 className="brand-title">Clearance</h1>
        <span className="demo-badge">Demo</span>
      </div>

      <div className="header-controls">
        <label className="control-label" htmlFor="identity-select">
          Permission group
        </label>
        <select
          id="identity-select"
          className="identity-select"
          value={selectedIdentityId}
          onChange={(event) => onSelectIdentity(event.target.value)}
        >
          {identities.map((identity) => (
            <option key={identity.id} value={identity.id}>
              {identity.role_label}
            </option>
          ))}
        </select>

        {active ? (
          <span className="group-summary" title={active.description}>
            Groups: {active.permission_groups.join(", ")}
          </span>
        ) : null}

        <button
          type="button"
          className="button-secondary"
          onClick={onNewConversation}
        >
          New chat
        </button>
      </div>
    </header>
  );
}
