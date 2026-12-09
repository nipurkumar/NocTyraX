"""R8 database drift probes; restricted to the disposable test stack."""

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session
from test_postgres import live as live  # noqa: PLC0414

from noctyrax.db import RuntimeIsolationError, assert_runtime


@pytest.mark.integration
@pytest.mark.parametrize(
    ("alter", "undo"),
    [
        (
            "GRANT UPDATE (definition) ON noctyrax.advanced_definitions TO noctyrax_runtime",
            "REVOKE UPDATE (definition) ON noctyrax.advanced_definitions FROM noctyrax_runtime",
        ),
        (
            "CREATE POLICY advanced_probe ON noctyrax.training_attempts TO noctyrax_runtime USING (true)",
            "DROP POLICY advanced_probe ON noctyrax.training_attempts",
        ),
        (
            "GRANT UPDATE (requested_by) ON noctyrax.playbook_runs TO noctyrax_runtime",
            "REVOKE UPDATE (requested_by) ON noctyrax.playbook_runs FROM noctyrax_runtime",
        ),
        (
            "CREATE POLICY r8_probe ON noctyrax.alerts TO noctyrax_runtime USING (true)",
            "DROP POLICY r8_probe ON noctyrax.alerts",
        ),
        (
            "GRANT UPDATE (snapshot) ON noctyrax.evidence_snapshots TO noctyrax_runtime",
            "REVOKE UPDATE (snapshot) ON noctyrax.evidence_snapshots FROM noctyrax_runtime",
        ),
        (
            "GRANT UPDATE (value) ON noctyrax.indicators TO noctyrax_runtime",
            "REVOKE UPDATE (value) ON noctyrax.indicators FROM noctyrax_runtime",
        ),
        (
            "CREATE POLICY intel_probe ON noctyrax.technique_assessments TO noctyrax_runtime USING (true)",
            "DROP POLICY intel_probe ON noctyrax.technique_assessments",
        ),
        (
            "GRANT DELETE ON noctyrax.soc_reports TO noctyrax_runtime",
            "REVOKE DELETE ON noctyrax.soc_reports FROM noctyrax_runtime",
        ),
    ],
)
def test_runtime_rejects_operational_privilege_drift(live, alter, undo):
    _, owner, engine, _ = live
    with Session(engine) as session:
        assert_runtime(session)
    # The live fixture verifies both URLs name noctyrax_test before yielding.
    # Commit the temporary DDL so the independent runtime connection can see it.
    with owner.begin() as connection:
        connection.execute(text(alter))
    try:
        with Session(engine) as session, pytest.raises(RuntimeIsolationError):
            assert_runtime(session)
    finally:
        with owner.begin() as connection:
            connection.execute(text(undo))
    with Session(engine) as session:
        assert_runtime(session)
