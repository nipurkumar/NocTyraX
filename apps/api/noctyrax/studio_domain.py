"""Pure validation and canonical integrity helpers for the operations studio."""

import base64
import binascii
import hashlib
import json
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

MAX_FILE = 262144
MAX_ENCODED = 4 * ((MAX_FILE + 2) // 3)
ReportKind = Literal["operations", "executive", "incident", "intelligence", "detection", "analyst", "assets", "audit"]
REPORT_GRANTS = {
    "operations": (), "executive": (), "incident": ("incidents.read",),
    "intelligence": ("intelligence.read",), "detection": ("detection.read",),
    "analyst": (), "assets": ("assets.read",), "audit": ("audit.read",),
}


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("*")
    @classmethod
    def safe_text(cls, value):
        if isinstance(value, str) and any((ord(c) < 32 and c not in "\n\r\t") or ord(c) == 127 for c in value):
            raise ValueError("Unsupported control character")
        return value


class Target(Input):
    id: UUID


class FileExport(Target):
    include_content: Annotated[bool, Field(strict=True)] = False


class ReportInput(Input):
    kind: ReportKind
    days: Literal[7, 14, 30] = 7


class NoteInput(Input):
    incident_id: UUID
    kind: Literal["observation", "handover", "decision"]
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1600)]


class TaskInput(Input):
    incident_id: UUID
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    due_hours: Annotated[int, Field(strict=True, ge=1, le=168)]


class TaskChange(Target):
    action: Literal["claim", "complete", "release", "cancel"]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=400)] = ""

    @model_validator(mode="after")
    def cancellation_reason(self):
        if (self.action == "cancel") != bool(self.reason):
            raise ValueError("Cancellation requires a reason")
        return self


def decode_file(value: str) -> bytes:
    if not value or len(value) > MAX_ENCODED:
        raise ValueError("Evidence size exceeds limit")
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("Invalid evidence encoding") from None
    if not 1 <= len(raw) <= MAX_FILE or base64.b64encode(raw).decode("ascii") != value:
        raise ValueError("Invalid evidence encoding or size")
    return raw


class FileInput(Input):
    incident_id: UUID
    filename: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_. -]{0,119}$")]
    provenance: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
    content: Annotated[str, StringConstraints(min_length=4, max_length=MAX_ENCODED)]

    @field_validator("content")
    @classmethod
    def validate_content(cls, value):
        decode_file(value)
        return value


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def canonical(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def report_series(rows, days):
    """Zero-fill actual UTC buckets; never fabricate observed activity."""
    result = {day: {} for day in days}
    for row in rows:
        key = row["day"].isoformat()
        if key in result:
            result[key][row["metric"]] = int(row["count"])
    return [{"day": day, **metrics} for day, metrics in result.items()]
