import { memo, useCallback, type KeyboardEvent } from "react";
import type { IdentityInfo } from "../types/api";
import { ClearanceMark, PlusIcon } from "./icons";

interface HeaderProps {
  identities: IdentityInfo[];
  selectedIdentityId: string;
  onSelectIdentity: (identityId: string) => void;
  onNewConversation: () => void;
  hasMessages: boolean;
}

const IDENTITY_DOT_COLORS: Record<string, string> = {
  general: "#4f6461",
  engineering: "#0e5a4c",
  "hr-finance": "#3f4e78",
};

export const Header = memo(function Header({
  identities,
  selectedIdentityId,
  onSelectIdentity,
  onNewConversation,
  hasMessages,
}: HeaderProps) {
  const active = identities.find((item) => item.id === selectedIdentityId);

  const handleRadioKeyDown = useCallback(
    (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
      if (identities.length === 0) {
        return;
      }
      let nextIndex: number | null = null;
      if (event.key === "ArrowRight" || event.key === "ArrowDown") {
        nextIndex = (index + 1) % identities.length;
      } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
        nextIndex = (index - 1 + identities.length) % identities.length;
      }
      if (nextIndex !== null) {
        event.preventDefault();
        const nextIdentity = identities[nextIndex];
        onSelectIdentity(nextIdentity.id);
        const target = event.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>(
          '[role="radio"]',
        )[nextIndex];
        target?.focus();
      }
    },
    [identities, onSelectIdentity],
  );

  return (
    <header className="topbar">
      <div className="topbar-left">
        <a
          href="#conversation"
          className="brand"
          translate="no"
          onClick={(event) => {
            event.preventDefault();
            onNewConversation();
          }}
        >
          <ClearanceMark className="brand-mark" />
          <span className="brand-name">Clearance</span>
        </a>
        <span className="demo-tag">Sandbox</span>
      </div>

      <div className="topbar-center">
        <div
          className="identity-segment"
          role="radiogroup"
          aria-label="Active permission group"
        >
          {identities.map((identity, idx) => {
            const isSelected = identity.id === selectedIdentityId;
            const dotColor = IDENTITY_DOT_COLORS[identity.id] ?? "#4f6461";
            return (
              <button
                key={identity.id}
                type="button"
                role="radio"
                aria-checked={isSelected}
                tabIndex={isSelected ? 0 : -1}
                className={isSelected ? "segment-btn is-active" : "segment-btn"}
                title={identity.description}
                onClick={() => onSelectIdentity(identity.id)}
                onKeyDown={(event) => handleRadioKeyDown(event, idx)}
              >
                <span
                  className="segment-dot"
                  style={{ backgroundColor: dotColor }}
                  aria-hidden="true"
                />
                <span>{identity.role_label}</span>
              </button>
            );
          })}
        </div>
      </div>

      <div className="topbar-right">
        {active ? (
          <span className="scope-hint" title={active.description}>
            Access: {active.permission_groups.join(", ")}
          </span>
        ) : null}

        <button
          type="button"
          className="btn-ghost"
          onClick={onNewConversation}
          disabled={!hasMessages}
          aria-label="Start new conversation"
        >
          <PlusIcon />
          <span>New chat</span>
        </button>
      </div>
    </header>
  );
});
