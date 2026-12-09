import base64
from datetime import date
from uuid import uuid4

import pytest
from pydantic import ValidationError

from noctyrax.advanced_domain import SCENARIOS, TrainingSubmission, training_catalog, training_score
from noctyrax.studio_domain import (
    MAX_FILE,
    FileExport,
    FileInput,
    NoteInput,
    ReportInput,
    TaskChange,
    TaskInput,
    canonical,
    decode_file,
    digest,
    report_series,
)


def test_evidence_exact_bytes_and_limit():
    raw = bytes(range(256)) * 1024
    assert len(raw) == MAX_FILE
    encoded = base64.b64encode(raw).decode()
    assert decode_file(encoded) == raw
    assert digest(raw) == digest(decode_file(encoded))
    with pytest.raises(ValueError):
        decode_file(base64.b64encode(raw + b"x").decode())


@pytest.mark.parametrize("value", ["", "YQ", "YQ===", "YQ==\n", "Y!==", "YR==", "☃"])
def test_evidence_rejects_invalid_or_noncanonical_base64(value):
    with pytest.raises(ValueError):
        decode_file(value)


@pytest.mark.parametrize("filename", ["../x", "C:\\x", "a/b", "<x>", "a\n", "a" * 121])
def test_evidence_filename_is_not_a_path(filename):
    with pytest.raises(ValidationError):
        FileInput(incident_id=uuid4(), filename=filename, provenance="lab", content="YQ==")


def test_manifest_only_is_default():
    assert FileExport(id=uuid4()).include_content is False
    with pytest.raises(ValidationError):
        FileExport(id=uuid4(), include_content="true")


def test_report_integrity_and_calendar_buckets():
    rows = [{"day": date(2026, 12, 8), "metric": "alerts", "count": 3}]
    series = report_series(rows, ["2026-12-07", "2026-12-08"])
    assert series == [{"day": "2026-12-07"}, {"day": "2026-12-08", "alerts": 3}]
    assert digest(canonical({"a": 1, "b": 2})) == digest(canonical({"b": 2, "a": 1}))
    assert digest(canonical({"a": 1})) != digest(canonical({"a": 2}))
    with pytest.raises(ValidationError):
        ReportInput(kind="operations", days=365)
    with pytest.raises(ValidationError):
        ReportInput(kind="operations", tenant_id=uuid4())


def test_case_inputs_and_cancellation_reason():
    target = uuid4()
    assert NoteInput(incident_id=target, kind="handover", body=" note\nline ").body == "note\nline"
    with pytest.raises(ValidationError):
        NoteInput(incident_id=target, kind="handover", body="x\x00")
    with pytest.raises(ValidationError):
        TaskInput(incident_id=target, title="Task", due_hours=169)
    with pytest.raises(ValidationError):
        TaskChange(id=target, action="cancel")
    with pytest.raises(ValidationError):
        TaskChange(id=target, action="claim", reason="unexpected")
    assert TaskChange(id=target, action="cancel", reason="duplicate").reason == "duplicate"


def test_fifteen_synthetic_cases_have_valid_scoring_and_no_answer_keys_in_catalog():
    assert len(SCENARIOS) == 15
    assert len(training_catalog()) == 15
    for scenario, item in SCENARIOS.items():
        answers = [q[2] for q in item["questions"]]
        assert training_score(TrainingSubmission(scenario=scenario, answers=answers)) == 100
    assert all(set(q) == {"prompt", "options"} for s in training_catalog() for q in s["questions"])
    with pytest.raises(ValidationError):
        TrainingSubmission(scenario="unknown", answers=[0, 1, 2])
