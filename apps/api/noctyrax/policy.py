from dataclasses import dataclass
from uuid import UUID

from noctyrax.roles import (
    ORGANIZATION_PERMISSIONS,
    PRIVILEGED_PERMISSIONS,
)


@dataclass(frozen=True)
class AccessContext:
    user_id: UUID
    tenant_id: UUID
    membership_id: UUID
    grants: frozenset[str]
    factor_level: str
    mfa_enrolled: bool


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


def authorize(
    context: AccessContext,
    permission: str,
    *,
    resource_tenant_id: UUID,
    resource_allowed: bool = False,
    explicit_deny: bool = False,
) -> Decision:
    """Evaluate trusted policy inputs, never client-supplied claims."""

    if context.tenant_id != resource_tenant_id:
        return Decision(False, "tenant_mismatch")

    if explicit_deny:
        return Decision(False, "explicit_deny")

    if permission not in ORGANIZATION_PERMISSIONS:
        return Decision(False, "unknown_permission")

    if permission not in context.grants:
        return Decision(False, "permission_missing")

    privileged = bool(context.grants & PRIVILEGED_PERMISSIONS)

    if privileged and (not context.mfa_enrolled or context.factor_level != "mfa"):
        return Decision(False, "mfa_required")

    if not resource_allowed:
        return Decision(False, "resource_denied")

    return Decision(True, "allowed")
