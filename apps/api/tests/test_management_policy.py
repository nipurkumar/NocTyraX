"""Organization management policy regression tests."""

from dataclasses import replace
from uuid import uuid4

import pytest

from noctyrax.management_policy import (
    authorize_management,
    authorize_member_removal,
    authorize_role_assignment,
)
from noctyrax.policy import AccessContext
from noctyrax.roles import ROLE_TEMPLATES


@pytest.fixture
def admin():
    return AccessContext(
        user_id=uuid4(),
        tenant_id=uuid4(),
        membership_id=uuid4(),
        grants=ROLE_TEMPLATES["Organization Administrator"],
        factor_level="mfa",
        mfa_enrolled=True,
    )


def test_admin_can_manage_members(admin):
    assert authorize_management(admin, "users.manage").allowed


def test_password_only_admin_denied(admin):
    context = replace(admin, factor_level="password")

    assert not authorize_management(context, "users.manage").allowed


def test_analyst_cannot_assign_roles(admin):
    context = replace(
        admin,
        grants=ROLE_TEMPLATES["SOC L1 Analyst"],
    )

    assert not authorize_role_assignment(
        context,
        "SOC L2 Analyst",
        target_mfa_enrolled=True,
    ).allowed


def test_nonprivileged_assignment(admin):
    assert authorize_role_assignment(
        admin,
        "SOC L1 Analyst",
        target_mfa_enrolled=False,
    ).allowed


def test_privileged_assignment_requires_mfa(admin):
    result = authorize_role_assignment(
        admin,
        "SOC Manager",
        target_mfa_enrolled=False,
    )

    assert not result.allowed
    assert result.reason == "target_mfa_required"


def test_privileged_assignment_with_mfa(admin):
    assert authorize_role_assignment(
        admin,
        "SOC Manager",
        target_mfa_enrolled=True,
    ).allowed


def test_self_assignment_denied(admin):
    assert not authorize_role_assignment(
        admin,
        "SOC L3 Analyst",
        target_mfa_enrolled=True,
        assigning_self=True,
    ).allowed


@pytest.mark.parametrize(
    "role",
    [
        "Platform Super Administrator",
        "Unknown Role",
        "Demo Visitor",
        "Organization Administrator",
    ],
)
def test_restricted_role_assignment(admin, role):
    assert not authorize_role_assignment(
        admin,
        role,
        target_mfa_enrolled=True,
    ).allowed


def test_last_administrator_protected(admin):
    result = authorize_member_removal(
        admin,
        removing_self=False,
        target_is_admin=True,
        active_admin_count=1,
    )

    assert not result.allowed
    assert result.reason == "last_administrator"


def test_self_removal_denied(admin):
    assert not authorize_member_removal(
        admin,
        removing_self=True,
        target_is_admin=True,
        active_admin_count=2,
    ).allowed


def test_normal_member_removal(admin):
    assert authorize_member_removal(
        admin,
        removing_self=False,
        target_is_admin=False,
        active_admin_count=1,
    ).allowed


def test_admin_has_no_evidence_access(admin):
    assert not authorize_management(admin, "evidence.read").allowed
