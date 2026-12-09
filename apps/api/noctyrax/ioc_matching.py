"""Exact source-identifier matches; not a claim of compromise."""

from sqlalchemy import text

from noctyrax.intelligence_domain import normalize_indicator


def source_candidates(source):
    candidates = []
    for kind in ("ip", "domain", "sha256"):
        try:
            candidates.append((kind, normalize_indicator(kind, source)))
        except ValueError:
            continue
    return candidates


def link_source_indicators(db, tenant, member, event_id, source):
    count = 0
    for kind, value in source_candidates(source):
        rows = db.execute(text("""
            INSERT INTO noctyrax.indicator_observations
                (tenant_id,created_by,indicator_id,event_id,rationale)
            SELECT tenant_id,:member,id,:event,
                   'Exact normalized source identifier match at ingestion; requires analyst review.'
            FROM noctyrax.indicators
            WHERE tenant_id=:tenant AND kind=:kind AND value=:value AND status='active'
            ON CONFLICT (tenant_id,indicator_id,event_id) DO NOTHING RETURNING id
        """), {"tenant": tenant, "member": member, "event": event_id,
               "kind": kind, "value": value}).all()
        count += len(rows)
    return count
