"""Deterministic detection, transition and evidence contracts."""
import hashlib
from uuid import UUID

import pytest

from noctyrax.detection import match_rule
from noctyrax.soc_domain import allowed_transition, canonical_snapshot


@pytest.mark.parametrize("severity", ["info", "low", "medium", "unknown"])
def test_no_alert_for_unmatched_severity(severity):
    assert match_rule(severity) is None


@pytest.mark.parametrize("severity,score", [("high", 70), ("critical", 90)])
def test_reported_severity_priority(severity, score):
    rule = match_rule(severity)
    assert rule is not None
    assert rule.risk_score == score
    assert rule.code == f"reported-{severity}-v1"


@pytest.mark.parametrize("old,new,expected", [
    ("open", "in_review", True),
    ("in_review", "escalated", True),
    ("open", "false_positive", True),
    ("false_positive", "in_review", True),
    ("escalated", "false_positive", False),
    ("in_review", "open", False),
    ("open", "open", False),
    ("unknown", "escalated", False),
])
def test_alert_state_transition(old, new, expected):
    assert allowed_transition(old, new) is expected


def test_canonical_metadata_digest():
    identifier = UUID("11111111-1111-4111-8111-111111111111")
    first = {"id": identifier, "source": "lab.sensor"}
    second = {"source": "lab.sensor", "id": identifier}
    payload, digest = canonical_snapshot(first)
    assert canonical_snapshot(second) == (payload, digest)
    assert digest == hashlib.sha256(payload.encode()).hexdigest()
    assert canonical_snapshot({**first, "source": "changed"})[1] != digest
