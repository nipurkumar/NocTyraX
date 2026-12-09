"""Bounded metadata analysis and synthetic training; no network or command execution."""

import re
from collections import defaultdict
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from noctyrax.training_scenarios import EXTRA_SCENARIOS

Category = Literal["authentication", "network", "endpoint", "application", "system"]
Severity = Literal["info", "low", "medium", "high", "critical"]
Source = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.-]{1,80}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Action = Literal["review_endpoint", "review_network", "review_account"]
WEIGHTS = {"info": 0, "low": 20, "medium": 40, "high": 65, "critical": 85}
RECOMMENDATIONS = {
    "review_endpoint": "Review authorized endpoint evidence and document the next manual action.",
    "review_network": "Review authorized network observations and document the next manual action.",
    "review_account": "Review authorized account activity and document the next manual action.",
}


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("*")
    @classmethod
    def no_control_chars(cls, value):
        if isinstance(value, str) and any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Control characters are not supported")
        return value


class Hunt(Input):
    hours: int = Field(default=24, ge=1, le=168, strict=True)
    source: Source | None = None
    category: Category | None = None
    severity: Severity | None = None


class SavedHunt(Input):
    name: Name
    query: Hunt


class SigmaDetection(Input):
    selection: dict[str, str | list[str]]
    condition: Literal["selection"]

    @field_validator("selection")
    @classmethod
    def restricted_fields(cls, selection):
        if not 1 <= len(selection) <= 3:
            raise ValueError("Select one to three metadata fields")
        for field, values in selection.items():
            values = values if isinstance(values, list) else [values]
            if not 1 <= len(values) <= 10 or len(set(values)) != len(values):
                raise ValueError("One to ten distinct exact values per field")
            for value in values:
                if field == "source":
                    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value):
                        raise ValueError("Invalid exact source")
                elif field == "category":
                    if value not in ("authentication", "network", "endpoint", "application", "system"):
                        raise ValueError("Invalid category")
                elif field == "severity":
                    if value not in WEIGHTS:
                        raise ValueError("Invalid severity")
                else:
                    raise ValueError("Unsupported Sigma field or modifier")
        return selection


class SigmaRule(Input):
    title: Name
    detection: SigmaDetection


class Playbook(Input):
    name: Name
    minimum_severity: Severity
    action: Action


class Asset(Input):
    name: Source
    kind: Literal["endpoint", "server", "network", "application", "other"]
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=240)] = ""


class Integration(Input):
    name: Source
    adapter: Literal["manual_metadata", "planned_syslog", "planned_edr", "planned_siem"]
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=240)] = ""


def matches(rule: SigmaRule, event: dict) -> bool:
    return all(
        event.get(field) in (values if isinstance(values, list) else [values])
        for field, values in rule.detection.selection.items()
    )


def correlate(events: list[dict]) -> list[dict]:
    """Group actual observed source IDs in fixed 15-minute UTC buckets."""
    groups = defaultdict(list)
    for event in events:
        bucket = int(event["occurred_at"].timestamp()) // 900 * 900
        groups[(event["source"], bucket)].append(event)
    result = []
    for (source, bucket), rows in groups.items():
        if len(rows) < 2:
            continue
        categories = sorted({row["category"] for row in rows})
        score = min(100, max(WEIGHTS[row["severity"]] for row in rows)
                    + min(15, 3 * (len(rows) - 1)) + min(10, 5 * (len(categories) - 1)))
        result.append({
            "source": source, "window_start": datetime.fromtimestamp(bucket, UTC),
            "event_count": len(rows), "categories": categories, "risk_score": score,
            "event_ids": sorted(str(row["id"]) for row in rows),
            "timeline": [
                {"id": str(row["id"]), "category": row["category"],
                 "severity": row["severity"], "occurred_at": row["occurred_at"]}
                for row in sorted(rows, key=lambda item: (item["occurred_at"], str(item["id"])))
            ],
        })
    return sorted(result, key=lambda row: (-row["risk_score"], row["source"], row["window_start"]))


def eligible(playbook: Playbook, severity: str) -> bool:
    return WEIGHTS[severity] >= WEIGHTS[playbook.minimum_severity]


SCENARIOS = {
    "lab-auth": {
        "title": "Authentication anomaly",
        "context": "Synthetic account shows repeated failed logins followed by a successful login.",
        "questions": [
            ("What should you do first?", ["Verify the account and source context", "Delete the account", "Ignore the failures"], 0),
            ("What is the appropriate conclusion?", ["Compromise is confirmed", "Suspicious activity needs investigation", "All successful logins are safe"], 1),
            ("What should you preserve?", ["Only a screenshot", "Nothing until confirmed", "Relevant timestamps and authorized event records"], 2),
        ],
    },
    "lab-network": {
        "title": "Network observation",
        "context": "Synthetic endpoint reports repeated connections to an unfamiliar destination.",
        "questions": [
            ("What is the next step?", ["Block all traffic immediately", "Validate the destination and business context", "Publish the destination publicly"], 1),
            ("How should you record an IOC?", ["With provenance and confidence", "As confirmed malware automatically", "Without any source"], 0),
            ("Before an external response?", ["Execute a command from the alert", "Skip review", "Obtain authorization and follow the approved procedure"], 2),
        ],
    },
}


SCENARIOS.update({key: {"title": title, "context": context, "questions": questions}
                  for key, (title, context, questions) in EXTRA_SCENARIOS.items()})


class TrainingSubmission(Input):
    scenario: Annotated[str, StringConstraints(min_length=1, max_length=32)]
    answers: list[Annotated[int, Field(ge=0, le=2, strict=True)]] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def valid_count(self):
        if self.scenario not in SCENARIOS or len(self.answers) != len(SCENARIOS[self.scenario]["questions"]):
            raise ValueError("Answer every question")
        return self


def training_catalog():
    return [{"id": key, "title": item["title"], "context": item["context"],
             "questions": [{"prompt": q, "options": options} for q, options, _ in item["questions"]]}
            for key, item in SCENARIOS.items()]


def training_score(submission: TrainingSubmission) -> int:
    questions = SCENARIOS[submission.scenario]["questions"]
    return round(100 * sum(answer == q[2] for answer, q in zip(submission.answers, questions, strict=True))
                 / len(questions))
