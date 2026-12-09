"""Verify provisioning and application role consistency."""

import re
from pathlib import Path

from noctyrax.roles import (
    ORGANIZATION_PERMISSIONS,
    PRIVILEGED_PERMISSIONS,
    ROLE_TEMPLATES,
)

MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "migrations"
    / "versions"
    / "0007_organization_provisioning.py"
)


def test_provisioning_role_templates_match():
    source = MIGRATION.read_text(encoding="utf-8")

    block = re.search(
        r"FROM\s*\(\s*VALUES\s*(.*?)"
        r"\)\s*AS\s+templates\s*\(role_name,\s*grants\)",
        source,
        re.DOTALL | re.IGNORECASE,
    )

    assert block is not None, "Role template SQL block missing"

    rows = re.findall(
        r"\(\s*'([^']+)'\s*,\s*((?:'[^']*'\s*)+)\)",
        block.group(1),
    )

    assert len(rows) == len(ROLE_TEMPLATES)

    templates = {}

    for name, literals in rows:
        assert name not in templates, f"Duplicate role: {name}"

        grants = "".join(re.findall(r"'([^']*)'", literals)).split()

        assert len(grants) == len(set(grants)), f"Duplicate permissions in {name}"

        templates[name] = frozenset(grants)

    assert templates == dict(ROLE_TEMPLATES)


def test_all_role_permissions_are_known():
    for permissions in ROLE_TEMPLATES.values():
        assert permissions <= ORGANIZATION_PERMISSIONS


def test_privileged_permissions_are_known():
    assert PRIVILEGED_PERMISSIONS <= ORGANIZATION_PERMISSIONS


def test_administrator_has_no_automatic_evidence_access():
    permissions = ROLE_TEMPLATES["Organization Administrator"]

    assert not any(permission.startswith("evidence.") for permission in permissions)


def test_auditor_is_read_only():
    assert all(permission.endswith(".read") for permission in ROLE_TEMPLATES["Security Auditor"])


def test_no_platform_permission_in_organization_roles():
    for permissions in ROLE_TEMPLATES.values():
        assert not any(permission.startswith("platform.") for permission in permissions)


def test_eight_organization_role_templates():
    assert len(ROLE_TEMPLATES) == 8
