"""Independent expectations for operational role authorization."""

from uuid import uuid4

import pytest

from noctyrax.policy import AccessContext, authorize
from noctyrax.roles import PRIVILEGED_PERMISSIONS, ROLE_TEMPLATES

# Independent expected operational read matrix, not derived from permission grants.
READS = {
    "events": ("events.read",),
    "alerts": ("alerts.read",),
    "incidents": ("incidents.read",),
    "graph": ("incidents.read", "alerts.read", "events.read", "correlation.read"),
    "evidence": ("evidence.read",),
    "reports": ("reports.read",),
    "audit": ("audit.read",),
}
EXPECTED = {
    "Organization Administrator": set(),
    "SOC Manager": {"alerts", "incidents", "reports"},
    "SOC L1 Analyst": {"alerts", "incidents"},
    "SOC L2 Analyst": {"events", "alerts", "incidents", "graph", "evidence"},
    "SOC L3 Analyst": {"events", "alerts", "incidents", "graph", "evidence"},
    "Threat Hunter": {"events"},
    "Incident Commander": {"alerts", "incidents", "evidence", "reports"},
    "Security Auditor": {"reports", "audit"},
}


@pytest.mark.parametrize("role", sorted(EXPECTED))
def test_operational_read_matrix(role):
    tenant, user, member, other = (uuid4() for _ in range(4))
    grants = ROLE_TEMPLATES[role]
    context = AccessContext(user, tenant, member, grants, "mfa", True)
    observed = {
        route
        for route, permissions in READS.items()
        if all(
            authorize(context, permission, resource_tenant_id=tenant, resource_allowed=True).allowed
            for permission in permissions
        )
    }
    assert observed == EXPECTED[role]
    for permission in grants:
        assert not authorize(
            context, permission, resource_tenant_id=other, resource_allowed=True
        ).allowed
        assert not authorize(
            context, permission, resource_tenant_id=tenant, resource_allowed=False
        ).allowed
        assert not authorize(
            context, permission, resource_tenant_id=tenant, resource_allowed=True,
            explicit_deny=True,
        ).allowed
        if grants & PRIVILEGED_PERMISSIONS:
            weak = AccessContext(user, tenant, member, grants, "password", True)
            assert not authorize(
                weak, permission, resource_tenant_id=tenant, resource_allowed=True
            ).allowed
