"""Pure SOC state transitions and deterministic metadata hashing."""
import hashlib
import json


def allowed_transition(old: str, new: str) -> bool:
    return new in {
        "open": {"in_review", "false_positive", "escalated"},
        "in_review": {"false_positive", "escalated"},
        "false_positive": {"in_review"},
        "escalated": set(),
    }.get(old, set())


def canonical_snapshot(row) -> tuple[str, str]:
    payload = json.dumps(dict(row), sort_keys=True, separators=(",", ":"), default=str)
    return payload, hashlib.sha256(payload.encode("utf-8")).hexdigest()
