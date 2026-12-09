"""Organization administration and role delegation policies."""

from noctyrax.policy import AccessContext, Decision, authorize
from noctyrax.roles import (
    PRIVILEGED_PERMISSIONS,
    ROLE_TEMPLATES,
)

ADMIN_ROLE = "Organization Administrator"


def authorize_management(
    context: AccessContext,
    permission: str,
) -> Decision:
    """Authorize organization-scoped administrative operations."""

    return authorize(
        context,
        permission,
        resource_tenant_id=context.tenant_id,
        resource_allowed=True,
    )


def authorize_role_assignment(
    context: AccessContext,
    role_name: str,
    *,
    target_mfa_enrolled: bool,
    assigning_self: bool = False,
) -> Decision:
    """Evaluate delegation of a predefined organization role."""

    decision = authorize_management(
        context,
        "roles.manage",
    )

    if not decision.allowed:
        return decision

    if assigning_self:
        return Decision(False, "self_assignment_denied")

    grants = ROLE_TEMPLATES.get(role_name)

    if grants is None:
        return Decision(False, "unknown_role")

    if role_name == ADMIN_ROLE:
        return Decision(
            False,
            "administrator_transfer_required",
        )

    if grants & PRIVILEGED_PERMISSIONS and not target_mfa_enrolled:
        return Decision(False, "target_mfa_required")

    return Decision(True, "allowed")


def authorize_member_removal(
    context: AccessContext,
    *,
    removing_self: bool,
    target_is_admin: bool,
    active_admin_count: int,
) -> Decision:
    """Protect organization ownership continuity."""

    decision = authorize_management(
        context,
        "users.manage",
    )

    if not decision.allowed:
        return decision

    if removing_self:
        return Decision(False, "self_removal_denied")

    if target_is_admin and active_admin_count <= 1:
        return Decision(False, "last_administrator")

    return Decision(True, "allowed")
