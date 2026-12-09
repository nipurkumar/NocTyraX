from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from noctyrax.advanced_domain import (
    Hunt,
    Playbook,
    SigmaRule,
    TrainingSubmission,
    correlate,
    eligible,
    matches,
    training_catalog,
    training_score,
)


def rule(selection, condition="selection"):
    return SigmaRule.model_validate({
        "title": "test", "detection": {"selection": selection, "condition": condition},
    })


def test_sigma_and_or():
    value = rule({"category": "network", "severity": ["high", "critical"]})
    assert matches(value, {"category": "network", "severity": "high"})
    assert matches(value, {"category": "network", "severity": "critical"})
    assert not matches(value, {"category": "system", "severity": "high"})
    assert not matches(value, {"category": "network", "severity": "low"})
    assert not matches(value, {"category": "network"})


@pytest.mark.parametrize("selection", [
    {}, {"source|contains": "lab"}, {"severity": "unknown"}, {"source": "*"},
    {"category": []}, {"source": ["a", "a"]}, {"source": ["x"] * 11},
    {"command": "anything"}, {"category": "NETWORK"},
])
def test_sigma_rejects_unsupported(selection):
    with pytest.raises(ValidationError):
        rule(selection)


def test_sigma_rejects_condition():
    with pytest.raises(ValidationError):
        rule({"category": "network"}, "not selection")


@pytest.mark.parametrize("payload", [
    {"hours": 0}, {"hours": 169}, {"hours": "24"}, {"source": "a*"},
    {"category": "anything"}, {"sql": "select 1"},
])
def test_hunt_bounds(payload):
    with pytest.raises(ValidationError):
        Hunt.model_validate(payload)


def test_correlation_source_and_window():
    start = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)
    rows = [
        {"id": uuid4(), "source": "lab.a", "category": "network",
         "severity": "critical", "occurred_at": start},
        {"id": uuid4(), "source": "lab.a", "category": "authentication",
         "severity": "low", "occurred_at": start + timedelta(minutes=14)},
        {"id": uuid4(), "source": "lab.a", "category": "network",
         "severity": "critical", "occurred_at": start + timedelta(minutes=15)},
        {"id": uuid4(), "source": "lab.b", "category": "network",
         "severity": "critical", "occurred_at": start},
    ]
    result = correlate(rows)
    assert len(result) == 1
    assert result[0]["event_count"] == 2
    assert result[0]["risk_score"] == 93
    assert set(result[0]["event_ids"]) == {str(row["id"]) for row in rows[:2]}
    assert correlate([]) == []


def test_playbook_condition_and_action_allowlist():
    playbook = Playbook(name="review", minimum_severity="high", action="review_network")
    assert eligible(playbook, "high") and eligible(playbook, "critical")
    assert not eligible(playbook, "medium")
    with pytest.raises(ValidationError):
        Playbook(name="invalid", minimum_severity="high", action="run_shell")


def test_training_scoring_and_catalog():
    assert training_score(TrainingSubmission(scenario="lab-auth", answers=[0, 1, 2])) == 100
    assert training_score(TrainingSubmission(scenario="lab-auth", answers=[1, 0, 0])) == 0
    assert training_score(TrainingSubmission(scenario="lab-auth", answers=[0, 0, 0])) == 33
    assert all(set(q) == {"prompt", "options"} for s in training_catalog() for q in s["questions"])
    with pytest.raises(ValidationError):
        TrainingSubmission(scenario="lab-auth", answers=[0, 1, 3])
