"""Predefined demo identities for Clearance.

NOTE: This switcher is strictly for demonstration purposes and is not a
production authentication mechanism. Unknown identities fail closed.
"""

from pydantic import BaseModel, ConfigDict


class Identity(BaseModel):
    """Represents a resolved caller identity and its permission groups."""

    model_config = ConfigDict(frozen=True)

    id: str
    user_id: str
    display_name: str
    role_label: str
    description: str
    permission_groups: tuple[str, ...]


DEMO_IDENTITIES: dict[str, Identity] = {
    "general": Identity(
        id="general",
        user_id="user_general_01",
        display_name="General Employee",
        role_label="General",
        description="Access to general company policies, onboarding, and IT basics.",
        permission_groups=("general",),
    ),
    "engineering": Identity(
        id="engineering",
        user_id="user_engineering_01",
        display_name="Engineering Staff",
        role_label="Engineering",
        description="Access to general and engineering runbooks, deployments, and incident docs.",
        permission_groups=("general", "engineering"),
    ),
    "hr-finance": Identity(
        id="hr-finance",
        user_id="user_hr_finance_01",
        display_name="HR & Finance Staff",
        role_label="HR & Finance",
        description="Access to general, HR compensation, payroll, and finance policies.",
        permission_groups=("general", "hr-finance"),
    ),
}


def resolve_identity(identity_id: str | None) -> Identity | None:
    """Resolve a demo identity key; return None on missing or unknown key."""
    if not identity_id:
        return None
    normalized = identity_id.strip().lower()
    return DEMO_IDENTITIES.get(normalized)


def list_identities() -> list[Identity]:
    """Return all available demo identities in stable display order."""
    return [
        DEMO_IDENTITIES["general"],
        DEMO_IDENTITIES["engineering"],
        DEMO_IDENTITIES["hr-finance"],
    ]
