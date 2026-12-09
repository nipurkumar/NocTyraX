from types import MappingProxyType

ROLE_TEMPLATES = MappingProxyType(
    {
        "Organization Administrator": frozenset(
            [
                "organization.manage",
                "users.manage",
                "roles.manage",
                "teams.manage",
                "integrations.manage",
                "assets.read",
            ]
        ),
        "SOC Manager": frozenset(
            [
                "alerts.read",
                "alerts.triage",
                "alerts.assign",
                "alerts.escalate",
                "incidents.read",
                "incidents.create",
                "incidents.assign",
                "reports.read",
                "reports.generate",
                "automation.approve",
            ]
        ),
        "SOC L1 Analyst": frozenset(
            ["alerts.read", "alerts.triage", "alerts.escalate", "incidents.read"]
        ),
        "SOC L2 Analyst": frozenset(
            [
                "alerts.read",
                "alerts.triage",
                "alerts.escalate",
                "incidents.read",
                "incidents.create",
                "incidents.investigate",
                "evidence.read",
                "evidence.upload",
                "events.read",
                "correlation.read",
            ]
        ),
        "SOC L3 Analyst": frozenset(
            [
                "alerts.read",
                "alerts.triage",
                "alerts.assign",
                "alerts.escalate",
                "incidents.read",
                "incidents.investigate",
                "evidence.read",
                "evidence.upload",
                "events.read",
                "correlation.read",
                "intelligence.read",
                "detection.read",
                "detection.create",
                "detection.test",
                "automation.read",
                "automation.create",
                "automation.execute",
            ]
        ),
        "Threat Hunter": frozenset(
            [
                "events.read",
                "hunting.execute",
                "intelligence.read",
                "intelligence.manage",
                "attack.read",
                "detection.read",
                "detection.create",
                "detection.test",
                "correlation.read",
            ]
        ),
        "Incident Commander": frozenset(
            [
                "alerts.read",
                "alerts.escalate",
                "incidents.read",
                "incidents.create",
                "incidents.assign",
                "incidents.investigate",
                "incidents.close",
                "evidence.read",
                "evidence.upload",
                "evidence.export",
                "reports.read",
                "reports.generate",
                "automation.read",
                "automation.approve",
            ]
        ),
        "Security Auditor": frozenset(["audit.read", "reports.read", "detection.read"]),
    }
)

ORGANIZATION_PERMISSIONS = frozenset(
    [
        "ai.request",
        "alerts.assign",
        "alerts.escalate",
        "alerts.read",
        "alerts.triage",
        "assets.manage",
        "assets.read",
        "attack.read",
        "audit.read",
        "automation.approve",
        "automation.create",
        "automation.execute",
        "automation.read",
        "correlation.read",
        "detection.create",
        "detection.publish",
        "detection.read",
        "detection.test",
        "events.read",
        "evidence.exchange",
        "evidence.export",
        "evidence.read",
        "evidence.upload",
        "hunting.execute",
        "incidents.assign",
        "incidents.close",
        "incidents.create",
        "incidents.investigate",
        "incidents.read",
        "integrations.manage",
        "intelligence.manage",
        "intelligence.read",
        "organization.manage",
        "reports.generate",
        "reports.read",
        "roles.manage",
        "teams.manage",
        "users.manage",
    ]
)

PRIVILEGED_PERMISSIONS = frozenset(
    [
        "organization.manage",
        "users.manage",
        "roles.manage",
        "teams.manage",
        "integrations.manage",
        "assets.manage",
        "intelligence.manage",
        "automation.approve",
        "automation.create",
        "automation.execute",
        "detection.create",
        "detection.publish",
        "evidence.exchange",
        "evidence.export",
        "incidents.assign",
        "incidents.close",
        "alerts.assign",
        "audit.read",
        "ai.request",
    ]
)

ORGANIZATION_ADMIN_ACTIONS = frozenset(
    ["organization.manage", "users.manage", "roles.manage", "teams.manage", "integrations.manage"]
)
