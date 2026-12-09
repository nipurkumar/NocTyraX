from dataclasses import replace
from uuid import uuid4

import pytest

from noctyrax.policy import AccessContext, authorize
from noctyrax.roles import (
    ORGANIZATION_PERMISSIONS,
    PRIVILEGED_PERMISSIONS,
    ROLE_TEMPLATES,
)


@pytest.fixture
def context():
    return AccessContext(
        user_id=uuid4(),
        tenant_id=uuid4(),
        membership_id=uuid4(),
        grants=ROLE_TEMPLATES["SOC L1 Analyst"],
        factor_level="password",
        mfa_enrolled=False,
    )


def test_role_templates():
    assert len(ROLE_TEMPLATES) == 8
    assert len(ORGANIZATION_PERMISSIONS) == 38
    assert PRIVILEGED_PERMISSIONS <= ORGANIZATION_PERMISSIONS

    for grants in ROLE_TEMPLATES.values():
        assert grants <= ORGANIZATION_PERMISSIONS


def test_administrator_has_no_implicit_evidence_access():
    grants = ROLE_TEMPLATES["Organization Administrator"]

    assert "evidence.read" not in grants
    assert "evidence.export" not in grants
    assert "platform.manage" not in grants


def test_l1_cannot_investigate_evidence():
    grants = ROLE_TEMPLATES["SOC L1 Analyst"]

    assert "evidence.read" not in grants
    assert "incidents.close" not in grants
    assert "automation.execute" not in grants


def test_valid_permission(context):
    decision = authorize(
        context,
        "alerts.read",
        resource_tenant_id=context.tenant_id,
        resource_allowed=True,
    )

    assert decision.allowed


def test_missing_permission(context):
    decision = authorize(
        context,
        "evidence.read",
        resource_tenant_id=context.tenant_id,
        resource_allowed=True,
    )

    assert not decision.allowed
    assert decision.reason == "permission_missing"


def test_cross_tenant_denied(context):
    decision = authorize(
        context,
        "alerts.read",
        resource_tenant_id=uuid4(),
        resource_allowed=True,
    )

    assert not decision.allowed
    assert decision.reason == "tenant_mismatch"


def test_resource_default_deny(context):
    decision = authorize(
        context,
        "alerts.read",
        resource_tenant_id=context.tenant_id,
    )

    assert not decision.allowed
    assert decision.reason == "resource_denied"


def test_explicit_deny_wins(context):
    decision = authorize(
        context,
        "alerts.read",
        resource_tenant_id=context.tenant_id,
        resource_allowed=True,
        explicit_deny=True,
    )

    assert not decision.allowed


def test_privileged_role_requires_mfa(context):
    admin = replace(
        context,
        grants=ROLE_TEMPLATES["Organization Administrator"],
    )

    decision = authorize(
        admin,
        "users.manage",
        resource_tenant_id=admin.tenant_id,
        resource_allowed=True,
    )

    assert not decision.allowed
    assert decision.reason == "mfa_required"


def test_privileged_role_with_mfa(context):
    admin = replace(
        context,
        grants=ROLE_TEMPLATES["Organization Administrator"],
        factor_level="mfa",
        mfa_enrolled=True,
    )

    decision = authorize(
        admin,
        "users.manage",
        resource_tenant_id=admin.tenant_id,
        resource_allowed=True,
    )

    assert decision.allowed


def test_platform_permission_rejected(context):
    context = replace(
        context,
        grants=frozenset({"platform.manage"}),
    )

    decision = authorize(
        context,
        "platform.manage",
        resource_tenant_id=context.tenant_id,
        resource_allowed=True,
    )

    assert not decision.allowed
    assert decision.reason == "unknown_permission"
